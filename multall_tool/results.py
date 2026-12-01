"""Lectura única de resultados de Multall (sustituye a las 13 copias del parser)
y diagnóstico de convergencia.

- multall.log: último bloque 'FOR THE WHOLE MACHINE' y último bloque por etapa.
- stage.log: historial de residuos y gasto.
- Estado: converged / stable (agotó NSTEPS_MAX pero el gasto es estable y la
  continuidad es aceptable) / not_converged / failed.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np

_NUM = r"([-+]?\d*\.?\d+(?:[Ee][-+]?\d+)?)"
_FIELDS = {
    # turbine: POinlet/POexit; compressor: POexit/POinlet (both > 1)
    "pressure_ratio": rf"PRESSURE RATIO, PO(?:inlet/POexit|exit/POinlet)\s*=\s*{_NUM}",
    "p0_in_out": rf"INLET AND EXIT STAGNATION PRESSURES\s*=\s*{_NUM}\s+{_NUM}",
    "p_in_out": rf"INLET AND EXIT STATIC PRESSURES\s*=\s*{_NUM}\s+{_NUM}",
    "t0_in_out": rf"INLET AND EXIT STAGNATION TEMPERATURES\s*=\s*{_NUM}\s+{_NUM}",
    "mass_in_out": rf"INLET AND OUTLET MASS FLOW RATES\s*=\s*{_NUM}\s+{_NUM}",
    "eta_tt": rf"TOTAL TO TOTAL ISENTROPIC EFFICIENCY\s*=\s*{_NUM}",
    "eta_ts": rf"TOTAL TO STATIC ISENTROPIC EFFICIENCY\s*=\s*{_NUM}",
    "eta_poly": rf"TOTAL TO TOTAL POLYTROPIC EFFICIENCY\s*=\s*{_NUM}",
    "reaction": rf"AVERAGE STAGE REACTION BASED ON MASS AVERAGED TEMPERATURES\s*=\s*{_NUM}",
    "stage_work_kw": rf"STAGE WORK NEGLECTING ANY BLEED OR COOLING FLOWS\s*=\s*{_NUM}",
    "power_kw": rf"OVERALL POWER OUTPUT\s*=\s*{_NUM}",
    "cp_gamma": rf"GAS PROPERTIES AT STAGE INLET, CP =\s*{_NUM}\s+GAMMA =\s*{_NUM}",
}
_RE = {k: re.compile(v) for k, v in _FIELDS.items()}
_HIST = re.compile(r"EMAX,EAVG,ECONT\s*([-+]?\d*\.\d+E[-+]\d+)\s*([-+]?\d*\.\d+E[-+]\d+)\s*"
                   r"([-+]?\d*\.\d+E[-+]\d+)\s*FLOW\s*([-+]?\d*\.\d+E[-+]\d+)\s*STEP\s*(\d+)")


def _parse_block(text: str) -> Dict[str, float]:
    out: Dict[str, float] = {}
    for k, rx in _RE.items():
        m = rx.search(text)
        if not m:
            continue
        g = [float(x) for x in m.groups()]
        if k.endswith("_in_out"):
            out[k.replace("_in_out", "_in")] = g[0]
            out[k.replace("_in_out", "_out")] = g[1]
        elif k == "cp_gamma":
            out["cp"], out["gamma"] = g
        else:
            out[k] = g[0]
    return out


def parse_multall_log(path: str | Path) -> Dict[str, object]:
    """Devuelve {'machine': {...}, 'stages': [{...}, ...]} con los últimos valores."""
    text = Path(path).read_text(errors="ignore", encoding="utf-8")
    out: Dict[str, object] = {"machine": {}, "stages": []}
    i = text.rfind("THE FOLLOWING RESULTS ARE FOR THE WHOLE MACHINE")
    if i == -1:
        return out
    machine = _parse_block(text[i:])
    out["machine"] = machine
    # Último ciclo de bloques por etapa: los que preceden al último bloque 'whole machine'
    head = text[:i]
    starts = [m.start() for m in re.finditer(r"RESULTS FOR STAGE NUMBER\s+(\d+)", head)]
    nums = [int(m.group(1)) for m in re.finditer(r"RESULTS FOR STAGE NUMBER\s+(\d+)", head)]
    if starts:
        n_st = max(nums)
        last = starts[-n_st:]
        bounds = last[1:] + [len(head)]
        out["stages"] = [_parse_block(head[a:b]) for a, b in zip(last, bounds)]
    return out


_TABLE_STEP = re.compile(r"\n\s*(\d+)\s+-?\d+\.\d+\s+\d+\s+\d+\s+\d+\s+\d+\.\d+")


def parse_eta_history(path: str | Path) -> np.ndarray:
    """Historial de η_tt y potencia de la máquina (Multall los imprime cada ~200 pasos).
    Columnas [paso, eta_tt, power_kw]."""
    text = Path(path).read_text(errors="ignore", encoding="utf-8")
    out = []
    for m in re.finditer("THE FOLLOWING RESULTS ARE FOR THE WHOLE MACHINE", text):
        seg = text[m.start():m.start() + 4000]
        e = _RE["eta_tt"].search(seg)
        p = _RE["power_kw"].search(seg)
        steps = list(_TABLE_STEP.finditer(text, 0, m.start()))
        if e and steps:
            out.append((int(steps[-1].group(1)), float(e.group(1)), float(p.group(1)) if p else np.nan))
    return np.array(out, dtype=float).reshape(-1, 3)


def load_prev_eta(case_dir: str | Path) -> np.ndarray:
    """η history of the earlier runs of a continued case: eta.prev.csv (several continuations,
    cumulative steps) or, after a single continuation, multall.prev.log."""
    d = Path(case_dir)
    if (d / "eta.prev.csv").exists():
        a = np.loadtxt(d / "eta.prev.csv", delimiter=",", ndmin=2)
        return a.reshape(-1, 3)
    if (d / "multall.prev.log").exists():
        return parse_eta_history(d / "multall.prev.log")
    return np.empty((0, 3))


def parse_stage_log(path: str | Path) -> np.ndarray:
    """Historial: columnas [step, emax, eavg, econt, flow]."""
    rows = []
    for line in Path(path).read_text(errors="ignore", encoding="utf-8").splitlines():
        m = _HIST.search(line)
        if m:
            e1, e2, e3, fl, st = m.groups()
            rows.append((int(st), float(e1), float(e2), float(e3), float(fl)))
    return np.array(rows, dtype=float).reshape(-1, 5)


@dataclass
class CaseResult:
    case: str = ""
    status: str = "failed"           # converged | stable | not_converged | failed
    message: str = ""
    params: Dict[str, float] = field(default_factory=dict)
    eta_tt: Optional[float] = None
    eta_ts: Optional[float] = None
    eta_poly: Optional[float] = None
    pressure_ratio: Optional[float] = None
    power_kw: Optional[float] = None
    mass_flow: Optional[float] = None
    p0_in: Optional[float] = None
    p0_out: Optional[float] = None
    p_out: Optional[float] = None
    t0_in: Optional[float] = None
    t0_out: Optional[float] = None
    cp: Optional[float] = None
    steps: Optional[int] = None
    nsteps_max: Optional[int] = None
    eavg: Optional[float] = None
    econt: Optional[float] = None
    flow_variation: Optional[float] = None
    eta_drift: Optional[float] = None
    stage_eta_tt: List[float] = field(default_factory=list)
    stage_work_kw: List[float] = field(default_factory=list)
    stage_reaction: List[float] = field(default_factory=list)
    wall_time_s: Optional[float] = None
    grid: List[int] = field(default_factory=list)          # [IM, JM, KM] of the case
    grid_points: Optional[int] = None                      # IM × JM × KM


def assess_convergence(hist: np.ndarray, nsteps_max: int, conlim: float,
                       window_frac: float = 0.10, flow_tol: float = 0.005,
                       econt_max: float = 0.01) -> tuple[str, str, float]:
    if hist.size == 0:
        return "failed", "stage.log is empty", math.nan
    last = hist[-1]
    step, eavg, econt = int(last[0]), abs(last[2]), abs(last[3])
    n0 = max(0, int(len(hist) * (1 - window_frac)))
    fl = hist[n0:, 4]
    var = float((fl.max() - fl.min()) / max(abs(fl.mean()), 1e-30))
    if not np.all(np.isfinite(hist[-1])):
        return "failed", "non-finite residuals", var
    min_recent = float(np.min(np.abs(hist[-5:, 2])))
    if step < nsteps_max - 1:
        if min_recent <= conlim * 1.001:
            return "converged", f"EAVG={min_recent:.4g} ≤ CONLIM={conlim:g} at step {step}", var
        return "stopped", f"stopped at step {step} before converging (stopit or time limit)", var
    if var <= flow_tol and econt <= econt_max:
        return "stable", (f"reached {step} steps without CONLIM (EAVG={eavg:.3g}); "
                          f"mass flow steady ({100*var:.2f} %) and ECONT={econt:.3g}"), var
    return "not_converged", (f"reached {step} steps; EAVG={eavg:.3g}, ECONT={econt:.3g}, "
                             f"mass-flow variation {100*var:.2f} %"), var


def collect_results(case_dir: str | Path, solver, rc: int = 0) -> CaseResult:
    from .stage_file import StageFile
    case_dir = Path(case_dir)
    res = CaseResult()
    log = case_dir / "multall.log"
    if not log.exists():
        res.message = "multall.log not found"
        return res
    sfile = StageFile(case_dir / "stage_new.dat")
    nmax, conlim = sfile.nsteps_conlim
    res.nsteps_max = nmax
    try:
        res.grid = list(sfile.grid_dims())
        res.grid_points = res.grid[0] * res.grid[1] * res.grid[2]
    except Exception:  # noqa: BLE001 - informative only
        pass
    hist = parse_stage_log(case_dir / "stage.log") if (case_dir / "stage.log").exists() else np.empty((0, 5))
    status, msg, var = assess_convergence(hist, nmax, conlim, solver.flow_window_frac,
                                          solver.flow_tolerance, solver.econt_max)
    if hist.size:
        res.steps, res.eavg, res.econt = int(hist[-1, 0]), float(hist[-1, 2]), float(hist[-1, 3])
    prev = case_dir / "stage.prev.log"          # caso continuado desde flow_out: pasos totales
    if hist.size and prev.exists():
        ph = parse_stage_log(prev)
        if len(ph):
            res.steps += int(ph[-1, 0])
            res.nsteps_max = nmax + int(ph[-1, 0])
            msg = msg.replace("reached ", f"{res.steps} steps in total; last run reached ", 1)
            local = int(hist[-1, 0])            # converged / stopped "at step N": give the total too
            msg = msg.replace(f"at step {local}", f"at step {res.steps} ({local} of the last run)", 1)
    res.flow_variation = var
    data = parse_multall_log(log)
    m = data["machine"]
    if not m:
        res.status = "failed"
        res.message = f"Multall ended (rc={rc}) without a results block; " + msg
        return res
    res.status, res.message = status, msg
    eh = parse_eta_history(log)
    if len(eh) >= 2:
        win = eh[eh[:, 0] >= eh[-1, 0] - solver.eta_window_steps]
        res.eta_drift = float(win[:, 1].max() - win[:, 1].min())
        if status == "stable" and res.eta_drift > solver.eta_tolerance:
            res.status = "not_converged"
            res.message = (f"mass flow steady but η_tt still drifts {res.eta_drift:.4f} over the last "
                           f"{solver.eta_window_steps} steps (> {solver.eta_tolerance}); " + msg)
    res.eta_tt, res.eta_ts, res.eta_poly = m.get("eta_tt"), m.get("eta_ts"), m.get("eta_poly")
    res.pressure_ratio, res.power_kw = m.get("pressure_ratio"), m.get("power_kw")
    res.mass_flow = m.get("mass_out")
    res.p0_in, res.p0_out, res.p_out = m.get("p0_in"), m.get("p0_out"), m.get("p_out")
    res.t0_in, res.t0_out, res.cp = m.get("t0_in"), m.get("t0_out"), m.get("cp")
    for s in data["stages"]:
        res.stage_eta_tt.append(s.get("eta_tt"))
        res.stage_work_kw.append(s.get("stage_work_kw"))
        res.stage_reaction.append(s.get("reaction"))
    if rc != 0:
        res.message += f" (rc={rc})"
    return res
