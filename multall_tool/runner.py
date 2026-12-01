"""Ejecución de MEANGEN → STAGEN → MULTALL en una carpeta de caso.

- Meangen y Multall abren /dev/tty: en Linux/macOS se lanzan con un
  pseudo-terminal propio como terminal de control (sin depender de 'script').
- Rutas absolutas a los ejecutables: no hace falta copiarlos ni hacer chmod.
- Cada paso guarda su log; un fallo se reporta con el paso y el motivo.
- Multall se puede parar limpiamente escribiendo 1 en 'stopit'.
"""
from __future__ import annotations

import json
import os
import subprocess
import threading
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Callable, Dict, Optional

from .config import Project
from .meangen_io import write_meangen_in
from .results import CaseResult, collect_results
from .stage_file import StageFile, StagenFile


# Salidas de un cálculo (Meangen, Stagen, Multall y postproceso) que se borran al relanzar un caso
OUTPUTS = ("result.json", "stage.log", "multall.log", "stage.prev.log", "multall.prev.log", "eta.prev.csv",
           "multall.tty.log", "meangen.tty.log", "flow_out", "grid_out", "global.plt", "loss-co.plt",
           "mixbconds", "results.out", "stage_new.dat", "stage_old.dat", "stagen.out", "stagen.dat",
           "meangen.out", "meangen.log", "stagen.log", "flow.vts", "multall_export.mat", "stopit")


def clean_outputs(case_dir: Path) -> None:
    import shutil
    for n in OUTPUTS:
        (Path(case_dir) / n).unlink(missing_ok=True)
    shutil.rmtree(Path(case_dir) / "figs", ignore_errors=True)


class StepError(RuntimeError):
    def __init__(self, step: str, msg: str):
        super().__init__(f"[{step}] {msg}")
        self.step = step


def run_program(exe: Path, cwd: Path, stdin_bytes: bytes, log_path: Path,
                use_pty: bool, timeout: Optional[float] = None,
                cancel: Optional[threading.Event] = None) -> int:
    """Ejecuta 'exe' en 'cwd' con la entrada dada; stdout+stderr a log_path."""
    exe = Path(exe)
    if not exe.is_file():
        raise FileNotFoundError(f"No existe el ejecutable {exe}")
    stdin_file = cwd / f".stdin_{exe.stem}"
    stdin_file.write_bytes(stdin_bytes)
    master = slave = None
    kwargs = {}
    if use_pty and os.name == "posix":
        import fcntl, pty, termios
        master, slave = pty.openpty()

        def _ctty(fd=slave):
            os.setsid()
            fcntl.ioctl(fd, termios.TIOCSCTTY, 0)
        kwargs = dict(preexec_fn=_ctty, pass_fds=(slave,))
    elif os.name != "posix":
        kwargs = dict(creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    t0 = time.time()
    # gfortran guarda la salida en bloques de varios KB: stage.log y multall.log solo
    # se actualizarían cada cientos de pasos (y se perderían los últimos si el proceso
    # se mata). Sin búfer, el monitor ve cada paso al momento.
    env = dict(os.environ, GFORTRAN_UNBUFFERED_ALL="y")
    with open(stdin_file, "rb") as fin, open(log_path, "wb") as flog:
        proc = subprocess.Popen([str(exe)], cwd=str(cwd), stdin=fin, stdout=flog,
                                stderr=subprocess.STDOUT, env=env, **kwargs)
        reader = None
        if master is not None:
            os.close(slave)
            tty_log = open(cwd / f"{exe.stem}.tty.log", "wb")

            def _drain():
                while True:
                    try:
                        data = os.read(master, 4096)
                    except OSError:
                        break
                    if not data:
                        break
                    tty_log.write(data)
            reader = threading.Thread(target=_drain, daemon=True)
            reader.start()
        stop_sent = False
        while proc.poll() is None:
            time.sleep(0.5)
            expired = timeout is not None and time.time() - t0 > timeout
            if (expired or (cancel is not None and cancel.is_set())) and not stop_sent:
                (cwd / "stopit").write_text("1\n", encoding="utf-8")      # parada limpia de Multall
                stop_sent, t_stop = True, time.time()
            if stop_sent and time.time() - t_stop > 60:
                proc.kill()
        rc = proc.returncode
        if reader is not None:
            reader.join(timeout=5)
            os.close(master)
            tty_log.close()
    stdin_file.unlink(missing_ok=True)
    return rc


@dataclass
class CaseSpec:
    """Qué se ejecuta en un caso."""
    name: str
    project: Project
    params: Dict[str, float] = field(default_factory=dict)       # valores barridos (para el CSV)
    base_stage_file: Optional[str] = None                        # off-design: partir de este stage_new.dat
    offdesign: Optional[Dict[str, float]] = None                 # rpm_scale, pdown_scale, pt_scale, tt_scale


def run_case(spec: CaseSpec, case_dir: Path, base_dir: Path,
             cancel: Optional[threading.Event] = None,
             on_step: Optional[Callable[[str], None]] = None) -> CaseResult:
    """Ejecuta un caso completo y devuelve sus resultados (también en result.json)."""
    p = spec.project
    case_dir = Path(case_dir)
    case_dir.mkdir(parents=True, exist_ok=True)
    exes = p.executables.resolve(base_dir)
    use_pty = p.executables.pty_enabled()
    (case_dir / "project.json").write_text(json.dumps(p.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    (case_dir / "params.json").write_text(json.dumps(spec.params, indent=2), encoding="utf-8")
    note = lambda s: on_step and on_step(s)
    base_bytes = Path(spec.base_stage_file).read_bytes() if spec.base_stage_file else None
    clean_outputs(case_dir)            # un caso nuevo sobrescribe: nada del cálculo anterior debe quedar
    t0 = time.time()
    try:
        if spec.base_stage_file is None:
            note("meangen")
            write_meangen_in(p, case_dir)
            (case_dir / "stagen.dat").unlink(missing_ok=True)
            rc = run_program(exes["meangen"], case_dir, b"F\n", case_dir / "meangen.log", use_pty)
            if rc != 0 or not (case_dir / "stagen.dat").exists():
                raise StepError("meangen", f"rc={rc}; see meangen.log")
            sf = StagenFile(case_dir / "stagen.dat")
            sf.set_grid(p.grid)                          # before the tip gap, which depends on KM
            if p.tip_gap.enabled:
                sf.set_tip_gap(p.tip_gap.frac_le, p.tip_gap.n_cells, p.tip_gap.rows)
            sf.save()
            note("stagen")
            (case_dir / "stage_new.dat").unlink(missing_ok=True)
            rc = run_program(exes["stagen"], case_dir, (case_dir / "stagen.dat").read_bytes(),
                             case_dir / "stagen.log", use_pty=False)
            if rc != 0 or not (case_dir / "stage_new.dat").exists():
                raise StepError("stagen", f"rc={rc}; see stagen.log")
        else:
            Path(case_dir / "stage_new.dat").write_bytes(base_bytes)

        st = StageFile(case_dir / "stage_new.dat")
        check_grid(st, p)
        # a new case starts from Multall's initial guess: the base stage_new.dat of an off-design
        # study may come from a continued case, with IF_RESTART = 1 and no flow_out here
        st.set_restart(False)
        if spec.offdesign:
            st.apply_offdesign(**spec.offdesign)
        if p.tip_gap.enabled and p.tip_gap.frac_te != p.tip_gap.frac_le:
            _set_fractip_te(st, p.tip_gap.frac_te)
        st.set_controls(nsteps=p.solver.nsteps_max, conlim=p.solver.conlim,
                        cfl=p.solver.cfl, ilos=p.solver.ilos)
        st.save()
        (case_dir / "intype").write_text("N\n", encoding="utf-8")
        (case_dir / "stopit").write_text("0\n", encoding="utf-8")
        note("multall")
        rc = run_program(exes["multall"], case_dir, (case_dir / "stage_new.dat").read_bytes(),
                         case_dir / "multall.log", use_pty, timeout=p.solver.timeout_s, cancel=cancel)
        res = collect_results(case_dir, p.solver, rc=rc)
    except StepError as e:
        res = CaseResult(status="failed", message=str(e))
    except Exception as e:                       # noqa: BLE001 - se informa en el CSV
        res = CaseResult(status="failed", message=f"{type(e).__name__}: {e}")
    res.case = spec.name
    res.params = dict(spec.params)
    res.wall_time_s = round(time.time() - t0, 1)
    (case_dir / "result.json").write_text(json.dumps(asdict(res), indent=2), encoding="utf-8")
    note(res.status)
    return res


def _fold_previous_run(case_dir: Path) -> None:
    """Before a continuation, the last run becomes 'previous'. If there already was a previous
    history (second, third… continuation), the last run is appended to it with cumulative step
    numbers, so the total step count and the plots keep the whole history."""
    import numpy as np
    from .results import _HIST, load_prev_eta, parse_eta_history, parse_stage_log
    sl, ml = case_dir / "stage.log", case_dir / "multall.log"
    sp, mp = case_dir / "stage.prev.log", case_dir / "multall.prev.log"
    if sp.exists() and sl.exists():
        old = parse_stage_log(sp)
        off = int(old[-1, 0]) if len(old) else 0
        prev_eta = load_prev_eta(case_dir)
        lines = sp.read_text(errors="ignore", encoding="utf-8").rstrip("\n").splitlines()
        for line in sl.read_text(errors="ignore", encoding="utf-8").splitlines():
            m = _HIST.search(line)
            if m:
                line = line[:m.start(5)] + f"{int(m.group(5)) + off:5d}" + line[m.end(5):]
            lines.append(line)
        sp.write_text("\n".join(lines) + "\n", encoding="utf-8")
        sl.unlink()
        eta = parse_eta_history(ml) if ml.exists() else np.empty((0, 3))
        if len(eta):
            eta[:, 0] += off
        allv = np.vstack([prev_eta, eta]) if len(prev_eta) or len(eta) else np.empty((0, 3))
        np.savetxt(case_dir / "eta.prev.csv", allv, delimiter=",", fmt="%.8g")
        if ml.exists():
            ml.replace(mp)                     # latest full log kept for reference
        return
    for f in ("eta.prev.csv",):
        (case_dir / f).unlink(missing_ok=True)
    for log in ("multall.log", "stage.log"):
        if (case_dir / log).exists():
            (case_dir / log).replace(case_dir / log.replace(".log", ".prev.log"))


def continue_case(project: Project, case_dir: Path, base_dir: Path, extra_steps: int,
                  cancel: Optional[threading.Event] = None, name: Optional[str] = None,
                  params: Optional[Dict[str, float]] = None) -> CaseResult:
    """Continúa un caso desde su flow_out (IF_RESTART = 1) durante extra_steps pasos.
    Los logs de la ejecución anterior se conservan como *.prev.log."""
    case_dir = Path(case_dir)
    if not (case_dir / "flow_out").exists():
        raise FileNotFoundError(f"{case_dir} no tiene flow_out para continuar")
    t0 = time.time()
    prev = json.loads((case_dir / "result.json").read_text(encoding="utf-8")) if (case_dir / "result.json").exists() else {}
    (case_dir / "result.json").unlink(missing_ok=True)
    _fold_previous_run(case_dir)
    st = StageFile(case_dir / "stage_new.dat")
    st.set_restart(True)
    st.set_controls(nsteps=int(extra_steps))
    st.save()
    (case_dir / "stopit").write_text("0\n", encoding="utf-8")
    exes = project.executables.resolve(base_dir)
    rc = run_program(exes["multall"], case_dir, (case_dir / "stage_new.dat").read_bytes(),
                     case_dir / "multall.log", project.executables.pty_enabled(),
                     timeout=project.solver.timeout_s, cancel=cancel)
    res = collect_results(case_dir, project.solver, rc=rc)
    res.case = name or prev.get("case", case_dir.name)
    res.params = params if params is not None else prev.get("params", {})
    res.wall_time_s = round((prev.get("wall_time_s") or 0) + time.time() - t0, 1)
    res.message += f" [continued +{extra_steps} steps from flow_out]"
    (case_dir / "result.json").write_text(json.dumps(asdict(res), indent=2), encoding="utf-8")
    return res


def generate_grid(project: Project, base_dir: Path, out_dir: Path) -> Path:
    """Generates the computational grid of a design without computing the flow: Meangen,
    Stagen (with the project's grid and tip gap) and one Multall step, which writes grid_out.
    Returns out_dir (with grid_out, flow_out and stage_new.dat). Takes a few seconds."""
    from .preview import exact_preview
    out_dir = Path(out_dir)
    if out_dir.exists():
        for f in ("grid_out", "flow_out", "stage_new.dat"):
            (out_dir / f).unlink(missing_ok=True)
    pv = exact_preview(project, base_dir, workdir=out_dir)
    if not (out_dir / "stage_new.dat").exists():
        raise StepError("stagen", "; ".join(str(i) for i in pv.issues if i.level == "error") or "Stagen failed")
    st = StageFile(out_dir / "stage_new.dat")
    check_grid(st, project)
    st.set_restart(False)
    st.set_controls(nsteps=1)
    st.save()
    (out_dir / "intype").write_text("N\n", encoding="utf-8")
    (out_dir / "stopit").write_text("0\n", encoding="utf-8")
    exes = project.executables.resolve(Path(base_dir))
    rc = run_program(exes["multall"], out_dir, (out_dir / "stage_new.dat").read_bytes(), out_dir / "multall.log",
                     project.executables.pty_enabled(), timeout=180)
    if not (out_dir / "grid_out").exists():
        raise StepError("multall", f"Multall did not write the grid (rc={rc}); see {out_dir / 'multall.log'}")
    return out_dir


def check_grid(st: StageFile, project: Project) -> tuple[int, int, int]:
    """Comprueba que la malla cabe en los arrays con los que se compiló Multall.
    Sin esta comprobación Multall se detiene con un error poco claro o escribe fuera
    de los arrays."""
    dims = st.grid_dims()
    lim = project.executables.grid_limits()
    over = [f"{n}={d} > {m}" for n, d, m in zip(("IM", "JM", "KM"), dims, lim) if d > m]
    if over:
        raise StepError("grid", "the grid exceeds the array limits of the Multall executable ("
                        + ", ".join(over) + "). Reduce the number of stages or grid points, or "
                        "recompile Multall with larger ID/JD/KD (fuentes_windows/commall-open-20.9).")
    return dims


def _set_fractip_te(st: StageFile, frac_te: float) -> None:
    for i, l in enumerate(st.lines):
        if "FRACTIP1, FRACTIP2" in l:
            j = st._data_after(i)
            v = [float(x) for x in st.lines[j].split()[:2]]
            st.lines[j] = f"  {v[0]:.6f}  {frac_te:.6f}\n"
