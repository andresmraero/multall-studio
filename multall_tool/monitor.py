"""Seguimiento en vivo de un caso mientras corre.

Lee stage.log y multall.log de forma incremental (solo lo nuevo desde la última
lectura), de modo que se puede llamar a poll() cada segundo sin coste aunque el
log tenga varios MB. No depende de Qt: la interfaz llama a poll() con un temporizador.

    mon = CaseMonitor("runs/tfg_3etapas")
    snap = mon.poll()
    snap.phase, snap.step, snap.progress, snap.remaining_s, snap.hist, snap.eta
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Tuple

import numpy as np

from .results import _HIST, _RE, _TABLE_STEP

_MACHINE = "THE FOLLOWING RESULTS ARE FOR THE WHOLE MACHINE"


@dataclass
class Snapshot:
    phase: str                    # waiting | meangen | stagen | multall | done
    step: int = 0                 # último paso (contando ejecuciones anteriores si es continuación)
    nsteps_max: Optional[int] = None
    total_steps: Optional[int] = None     # nsteps_max + pasos de la ejecución previa (continuación)
    conlim: Optional[float] = None
    progress: float = 0.0         # 0..1 respecto a nsteps_max
    hist: np.ndarray = field(default_factory=lambda: np.empty((0, 5)))   # step, emax, eavg, econt, flow
    eta: np.ndarray = field(default_factory=lambda: np.empty((0, 3)))    # step, eta_tt, power_kw
    steps_per_s: Optional[float] = None
    remaining_s: Optional[float] = None
    elapsed_s: float = 0.0
    status: Optional[str] = None  # estado final (result.json) cuando phase == "done"
    message: str = ""

    @property
    def eavg(self) -> Optional[float]:
        return float(self.hist[-1, 2]) if len(self.hist) else None

    @property
    def flow(self) -> Optional[float]:
        return float(self.hist[-1, 4]) if len(self.hist) else None

    @property
    def eta_tt(self) -> Optional[float]:
        return float(self.eta[-1, 1]) if len(self.eta) else None

    @property
    def power_kw(self) -> Optional[float]:
        return float(self.eta[-1, 2]) if len(self.eta) else None


class _Tail:
    """Lee un fichero de texto incrementalmente (devuelve solo líneas completas)."""

    def __init__(self, path: Path, since: Optional[float] = None):
        self.path = Path(path)
        self.since = since
        self.pos = 0
        self.buf = ""
        self.rewound = False

    def read(self) -> str:
        """Nuevo texto. Si el fichero se ha reescrito desde la última lectura, pone
        self.rewound = True (quien acumula datos debe descartarlos)."""
        try:
            st = self.path.stat()
        except FileNotFoundError:
            if self.pos:                        # borrado (se está relanzando el caso)
                self.pos, self.buf, self.rewound = 0, "", True
            return ""
        if self.since is not None and st.st_mtime < self.since:
            if self.pos:
                self.pos, self.buf, self.rewound = 0, "", True
            return ""                           # fichero de un cálculo anterior: se ignora
        if st.st_size < self.pos:
            self.pos, self.buf = 0, ""          # fichero reescrito
            self.rewound = True
        if st.st_size == self.pos:
            return ""
        with open(self.path, "rb") as f:
            f.seek(self.pos)
            data = f.read()
        self.pos += len(data)
        text = self.buf + data.decode("latin-1", errors="ignore")
        cut = text.rfind("\n")
        if cut == -1:
            self.buf = text
            return ""
        self.buf = text[cut + 1:]
        return text[:cut + 1]


class _EtaParser:
    """Extrae (paso, η_tt, potencia) de los bloques 'WHOLE MACHINE' de multall.log
    a medida que se completan."""

    def __init__(self):
        self.pending = ""
        self.last_step = 0
        self.rows: List[Tuple[float, float, float]] = []

    def feed(self, text: str) -> None:
        s = self.pending + text
        pos = 0
        while True:
            i = s.find(_MACHINE, pos)
            seg = s[pos:] if i == -1 else s[pos:i]
            steps = list(_TABLE_STEP.finditer(seg))
            if steps:
                self.last_step = int(steps[-1].group(1))
            if i == -1:
                # guardar un margen por si un bloque o una línea de tabla queda partida
                keep = max(pos, len(s) - 400)
                self.pending = s[keep:]
                return
            p = _RE["power_kw"].search(s, i)
            e = _RE["eta_tt"].search(s, i)
            nxt = s.find(_MACHINE, i + len(_MACHINE))
            if p is None or e is None or (nxt != -1 and p.start() > nxt):
                self.pending = s[i:]            # bloque incompleto: esperar más texto
                return
            self.rows.append((self.last_step, float(e.group(1)), float(p.group(1))))
            pos = p.end()


class CaseMonitor:
    """Sigue un caso en case_dir. Si existe una ejecución previa (stage.prev.log, al
    continuar desde flow_out), su historial se muestra antes, con los pasos desplazados."""

    def __init__(self, case_dir: str | Path, nsteps_max: Optional[int] = None,
                 conlim: Optional[float] = None, include_previous: bool = True,
                 since: Optional[float] = None):
        """since: hora (time.time()) de lanzamiento del cálculo; los logs más antiguos
        son de una ejecución anterior y no se muestran."""
        self.dir = Path(case_dir)
        self.since = since
        self.nsteps_max, self.conlim = nsteps_max, conlim
        self.include_previous = include_previous
        self.t0 = time.time()
        self._reset()

    def _reset(self):
        self._stage = _Tail(self.dir / "stage.log", self.since)
        self._mlog = _Tail(self.dir / "multall.log", self.since)
        self._eta = _EtaParser()
        self._hist: List[Tuple[float, ...]] = []
        self._offset = 0
        self._prev_hist = np.empty((0, 5))
        self._prev_eta = np.empty((0, 3))
        self._rate: List[Tuple[float, int]] = []   # (tiempo, paso) para estimar la velocidad
        self._prev_loaded = False
        self._prev_sig = None
        self._started = time.time()

    def _load_previous(self):
        from .results import parse_eta_history, parse_stage_log
        self._prev_loaded = True
        sp = self.dir / "stage.prev.log"
        if not (self.include_previous and sp.exists()):
            return
        h = parse_stage_log(sp)
        if len(h):
            self._prev_hist = h
            self._offset = int(h[-1, 0])
        from .results import load_prev_eta
        self._prev_eta = load_prev_eta(self.dir)

    def _read_controls(self):
        if self.nsteps_max is not None and self.conlim is not None:
            return
        f = self.dir / "stage_new.dat"
        if not f.exists():
            return
        try:
            from .stage_file import StageFile
            n, c = StageFile(f).nsteps_conlim
            self.nsteps_max = self.nsteps_max or n
            self.conlim = self.conlim or c
        except Exception:                      # noqa: BLE001 - el fichero puede estar a medio escribir
            pass

    def _phase(self) -> str:
        d = self.dir
        fresh = lambda f: f.exists() and (self.since is None or f.stat().st_mtime >= self.since)
        rj, sl = d / "result.json", d / "stage.log"
        if fresh(rj) and (not fresh(sl) or rj.stat().st_mtime >= sl.stat().st_mtime):
            return "done"
        if fresh(sl):
            return "multall"
        if not (fresh(d / "meangen.in") or fresh(d / "meangen.log") or fresh(d / "stagen.dat")):
            return "waiting"
        if (d / "stagen.dat").exists() and not (d / "stage_new.dat").exists():
            return "stagen"
        if (d / "meangen.in").exists() or (d / "meangen.log").exists():
            return "meangen" if not (d / "stagen.dat").exists() else "stagen"
        return "waiting"

    def _prev_signature(self):
        p = self.dir / "stage.prev.log"
        try:
            st = p.stat()
            return (st.st_size, st.st_mtime)
        except FileNotFoundError:
            return None

    def poll(self) -> Snapshot:
        sig = self._prev_signature()
        if self._prev_loaded and sig != self._prev_sig:
            # a continuation renamed the logs after this monitor started: start over
            self._reset()
        if not self._prev_loaded:
            self._prev_sig = sig
            self._load_previous()
        self._read_controls()
        new_stage, new_mlog = self._stage.read(), self._mlog.read()
        if self._stage.rewound or self._mlog.rewound:
            self._reset()                           # los logs se reescribieron: empezar de cero
            self._load_previous()
            self._prev_sig = self._prev_signature()
            new_stage, new_mlog = self._stage.read(), self._mlog.read()
        for line in new_stage.splitlines():
            m = _HIST.search(line)
            if m:
                e1, e2, e3, fl, st = m.groups()
                self._hist.append((int(st) + self._offset, float(e1), float(e2), float(e3), float(fl)))
        self._eta.feed(new_mlog)

        hist = np.array(self._hist, dtype=float).reshape(-1, 5)
        if len(self._prev_hist):
            hist = np.vstack([self._prev_hist, hist])
        eta = np.array(self._eta.rows, dtype=float).reshape(-1, 3)
        if len(eta):
            eta[:, 0] += self._offset
        if len(self._prev_eta):
            eta = np.vstack([self._prev_eta, eta])

        snap = Snapshot(phase=self._phase(), hist=hist, eta=eta,
                        nsteps_max=self.nsteps_max, conlim=self.conlim,
                        elapsed_s=time.time() - self.t0)
        if len(hist):
            snap.step = int(hist[-1, 0])
            now = time.time()
            if not self._rate or self._rate[-1][1] != snap.step:
                self._rate.append((now, snap.step))
                self._rate = self._rate[-30:]
            if len(self._rate) >= 2 and self._rate[-1][0] > self._rate[0][0]:
                (ta, sa), (tb, sb) = self._rate[0], self._rate[-1]
                snap.steps_per_s = (sb - sa) / (tb - ta)
        total = (self.nsteps_max or 0) + self._offset
        snap.total_steps = total or None
        if total:
            done_steps = snap.step
            snap.progress = min(1.0, done_steps / total)
            if snap.steps_per_s and snap.steps_per_s > 0 and snap.phase == "multall":
                snap.remaining_s = max(0.0, (total - done_steps) / snap.steps_per_s)
        if snap.phase == "done":
            snap.progress = 1.0
            snap.remaining_s = 0.0
            try:
                import json
                r = json.loads((self.dir / "result.json").read_text(encoding="utf-8"))
                snap.status, snap.message = r.get("status"), r.get("message", "")
            except Exception:                  # noqa: BLE001
                pass
        return snap


def format_duration(s: Optional[float]) -> str:
    if s is None:
        return "—"
    s = int(round(s))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h}h {m:02d}m" if h else (f"{m}m {sec:02d}s" if m else f"{sec}s")
