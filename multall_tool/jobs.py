"""Gestor de trabajos en segundo plano: casos individuales, continuaciones y barridos.

No depende de Qt. Cada trabajo corre en un hilo propio (los cálculos los hacen los
ejecutables en subprocesos, y los barridos usan su propio pool de procesos), así que
la interfaz solo tiene que consultar el estado:

    jm = JobManager(max_running=1)
    job = jm.submit_case(project, base_dir=".", case_dir="runs/diseno")
    job.snapshot()          # estado, progreso, tiempo restante, resultado...
    job.monitor().poll()    # historial de residuos y η (casos)
    jm.stop(job.id)         # parada limpia (stopit) y estado 'cancelled'

Los trabajos que no caben (max_running) esperan en cola en orden de llegada.
on_change(job) se llama desde los hilos de trabajo cuando cambia el estado; en Qt hay
que reenviarlo al hilo de la interfaz con una señal.
"""
from __future__ import annotations

import itertools
import json
import os
import threading
import time
import traceback
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional

from .config import Project
from .monitor import CaseMonitor, Snapshot

QUEUED, RUNNING, DONE, FAILED, CANCELLED = "queued", "running", "done", "failed", "cancelled"
FINISHED = {DONE, FAILED, CANCELLED}

# Rendimiento de referencia: celdas·paso por segundo y por proceso (medido en el PC del
# usuario: malla 37×646×37 a ≈ 7 pasos/s con el multall.exe de fuentes_windows).
DEFAULT_THROUGHPUT = 6.2e6


def estimate_seconds(n_cases: int, nsteps: int, cells: float, jobs: int = 1,
                     throughput: float = DEFAULT_THROUGHPUT) -> float:
    """Tiempo estimado de n_cases casos de nsteps pasos con 'cells' celdas cada uno."""
    jobs = max(1, min(jobs, n_cases or 1, os.cpu_count() or 1))
    per_case = nsteps * cells / throughput
    waves = -(-n_cases // jobs)
    return waves * per_case


@dataclass
class JobInfo:
    """Lo que la interfaz necesita para pintar un trabajo (copia, sin referencias vivas)."""
    id: int
    kind: str                       # case | continue | sweep
    name: str
    folder: str
    status: str
    created: float
    started: Optional[float]
    finished: Optional[float]
    total: int
    completed: int
    progress: float                 # 0..1
    elapsed_s: Optional[float]
    remaining_s: Optional[float]
    message: str = ""
    error: str = ""
    result: Optional[Dict] = None   # caso: dict de CaseResult; barrido: resumen por estado
    running_cases: List[str] = field(default_factory=list)


class Job:
    _ids = itertools.count(1)

    def __init__(self, kind: str, name: str, folder: Path, target: Callable[["Job"], None],
                 total: int = 1, nsteps: Optional[int] = None):
        self.id = next(Job._ids)
        self.kind, self.name, self.folder = kind, name, Path(folder)
        self._target = target
        self.status = QUEUED
        self.created = time.time()
        self.started: Optional[float] = None
        self.finished: Optional[float] = None
        self.total, self.completed = total, 0
        self.nsteps = nsteps
        self.result: Optional[object] = None
        self.message = ""
        self.error = ""
        self.cancel = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._monitor: Optional[CaseMonitor] = None
        self._case_monitors: Dict[str, CaseMonitor] = {}
        self._case_times: List[float] = []
        self._jobs = 1
        self._lock = threading.Lock()

    # ---------------------------------------------------------------- estado
    def monitor(self) -> Optional[CaseMonitor]:
        """Monitor del caso (trabajos 'case' y 'continue')."""
        if self.kind == "sweep":
            return None
        if self._monitor is None:
            # since: ignorar los logs de cálculos anteriores en la misma carpeta
            self._monitor = CaseMonitor(self.folder, nsteps_max=self.nsteps, since=self.created)
        return self._monitor

    def running_cases(self) -> List[Path]:
        """Carpetas de caso de un barrido que están calculando ahora."""
        if self.kind != "sweep" or self.status != RUNNING or not self.folder.exists():
            return []
        out = []
        for d in self.folder.iterdir():
            # project.json lo escribe run_case al empezar (también en off-design, sin meangen.in);
            # continue_case lo deja pero reescribe los logs
            if not d.is_dir() or (d / "result.json").exists() or not (d / "project.json").exists():
                continue
            t = max((f.stat().st_mtime for f in (d / "project.json", d / "stage.log", d / "multall.log")
                     if f.exists()), default=0)
            if t >= (self.started or 0) - 1:
                out.append(d)
        return sorted(out)

    def case_monitor(self, case_dir: Path) -> CaseMonitor:
        k = str(case_dir)
        if k not in self._case_monitors:
            self._case_monitors[k] = CaseMonitor(case_dir, since=(self.started or 0) - 1)
        return self._case_monitors[k]

    def snapshot(self) -> JobInfo:
        now = time.time()
        elapsed = (self.finished or now) - self.started if self.started else None
        progress, remaining = 0.0, None
        running = []
        if self.status in FINISHED:
            progress = 1.0 if self.status == DONE else (self.completed / self.total if self.total else 0)
            remaining = 0.0
        elif self.status == RUNNING:
            if self.kind == "sweep":
                partial = 0.0
                for d in self.running_cases():
                    s = self.case_monitor(d).poll()
                    partial += s.progress
                    running.append(d.name)
                progress = min(1.0, (self.completed + partial) / self.total) if self.total else 0.0
                if self._case_times:
                    avg = sum(self._case_times) / len(self._case_times)
                    left = self.total - self.completed - partial
                    remaining = max(0.0, left * avg / max(1, self._jobs))
                elif progress > 0.02 and elapsed:
                    remaining = elapsed * (1 - progress) / progress
            else:
                s = self.monitor().poll()
                progress, remaining = s.progress, s.remaining_s
        res = self.result
        if self.kind == "sweep" and isinstance(res, list):
            counts: Dict[str, int] = {}
            for r in res:
                counts[r.get("status", "?")] = counts.get(r.get("status", "?"), 0) + 1
            res = {"cases": len(res), "by_status": counts}
        return JobInfo(self.id, self.kind, self.name, str(self.folder), self.status, self.created,
                       self.started, self.finished, self.total, self.completed, progress, elapsed,
                       remaining, self.message, self.error, res if isinstance(res, dict) else None,
                       running)

    # --------------------------------------------------------------- control
    def _run(self, on_change: Callable[["Job"], None], done_cb: Callable[["Job"], None]) -> None:
        self.status, self.started = RUNNING, time.time()
        on_change(self)
        try:
            self._target(self)
            if self.cancel.is_set():
                self.status = CANCELLED
                self.message = self.message or "stopped by the user"
            elif self.status == RUNNING:
                self.status = DONE
        except Exception as e:                      # noqa: BLE001 - se muestra en la interfaz
            self.status = FAILED
            self.error = f"{type(e).__name__}: {e}"
            self.message = traceback.format_exc(limit=4)
        self.finished = time.time()
        on_change(self)
        done_cb(self)

    def stop(self) -> None:
        self.cancel.set()
        if self.kind == "sweep":
            (self.folder / "STOP").parent.mkdir(parents=True, exist_ok=True)
            (self.folder / "STOP").write_text("stop\n", encoding="utf-8")


class JobManager:
    def __init__(self, max_running: int = 1, on_change: Optional[Callable[[Job], None]] = None):
        self.max_running = max_running
        self.on_change = on_change or (lambda j: None)
        self._jobs: Dict[int, Job] = {}
        self._queue: List[Job] = []
        self._lock = threading.RLock()

    # -------------------------------------------------------------- envío
    def submit_case(self, project: Project, base_dir: str | Path = ".", case_dir: str | Path | None = None,
                    name: Optional[str] = None, params: Optional[Dict] = None,
                    base_stage_file: Optional[str] = None, offdesign: Optional[Dict] = None) -> Job:
        from .runner import CaseSpec, run_case
        base_dir = Path(base_dir).resolve()
        name = name or project.name
        if case_dir is None:
            case_dir = (base_dir / project.workdir / name)
        case_dir = Path(case_dir).resolve()
        spec = CaseSpec(name, project.copy(), dict(params or {}), base_stage_file, offdesign)

        def target(job: Job):
            res = run_case(spec, case_dir, base_dir, cancel=job.cancel)
            job.result = asdict(res)
            job.completed = 1
            job.message = res.message
            if res.status == "failed" and not job.cancel.is_set():
                job.status, job.error = FAILED, res.message
        return self._add(Job("case", name, case_dir, target, nsteps=project.solver.nsteps_max))

    def submit_continue(self, project: Project, case_dir: str | Path, base_dir: str | Path = ".",
                        extra_steps: int = 2000, name: Optional[str] = None) -> Job:
        from .runner import continue_case
        case_dir, base_dir = Path(case_dir).resolve(), Path(base_dir).resolve()

        def target(job: Job):
            res = continue_case(project, case_dir, base_dir, extra_steps, cancel=job.cancel)
            job.result = asdict(res)
            job.completed = 1
            job.message = res.message
        job = Job("continue", name or case_dir.name, case_dir, target, nsteps=extra_steps)
        return self._add(job)

    def submit_sweep(self, project: Project, sweep: Dict, out_dir: str | Path, base_dir: str | Path = ".",
                     jobs: Optional[int] = None, resume: bool = True,
                     continue_steps: Optional[int] = None, name: Optional[str] = None) -> Job:
        from .sweeps import build_cases, run_sweep
        base_dir, out_dir = Path(base_dir).resolve(), Path(out_dir).resolve()
        total = len(build_cases(project, sweep, base_dir))
        n_jobs = jobs or int(sweep.get("jobs", 1))

        def target(job: Job):
            job._jobs = n_jobs
            t_last = [time.time()]

            def progress(done: int, tot: int, r: Dict):
                job.completed, job.total = done, tot
                if r.get("wall_time_s") and job.started and time.time() - job.started > 1:
                    job._case_times.append(float(r["wall_time_s"]))
                job.message = f"{done}/{tot}: {r.get('case', '')} → {r.get('status', '')}"
                t_last[0] = time.time()
                self.on_change(job)
            job.result = run_sweep(project, sweep, out_dir, base_dir, jobs=n_jobs, resume=resume,
                                   progress=progress, continue_steps=continue_steps)
            (out_dir / "STOP").unlink(missing_ok=True)
        return self._add(Job("sweep", name or out_dir.name, out_dir, target, total=total,
                             nsteps=project.solver.nsteps_max))

    # ------------------------------------------------------------ gestión
    def _add(self, job: Job) -> Job:
        with self._lock:
            self._jobs[job.id] = job
            self._queue.append(job)
        self.on_change(job)
        self._schedule()
        return job

    def _running(self) -> List[Job]:
        return [j for j in self._jobs.values() if j.status == RUNNING]

    def _schedule(self) -> None:
        with self._lock:
            while self._queue and len(self._running()) < self.max_running:
                job = self._queue.pop(0)
                if job.cancel.is_set():
                    job.status, job.finished = CANCELLED, time.time()
                    self.on_change(job)
                    continue
                folder_busy = any(j.folder == job.folder for j in self._running())
                if folder_busy:          # nunca dos trabajos en la misma carpeta
                    self._queue.insert(0, job)
                    break
                job.status = RUNNING     # reservar el hueco antes de arrancar el hilo
                job._thread = threading.Thread(target=job._run, args=(self.on_change, self._finished),
                                               name=f"job-{job.id}", daemon=True)
                job._thread.start()

    def _finished(self, job: Job) -> None:
        self._schedule()

    def jobs(self) -> List[Job]:
        return sorted(self._jobs.values(), key=lambda j: j.id)

    def get(self, job_id: int) -> Job:
        return self._jobs[job_id]

    def stop(self, job_id: int) -> None:
        job = self._jobs[job_id]
        with self._lock:
            if job in self._queue:
                self._queue.remove(job)
                job.cancel.set()
                job.status, job.finished = CANCELLED, time.time()
                self.on_change(job)
                return
        job.stop()

    def stop_all(self) -> None:
        for j in list(self._jobs.values()):
            if j.status in (QUEUED, RUNNING):
                self.stop(j.id)

    def wait(self, job_id: int, timeout: Optional[float] = None) -> bool:
        job = self._jobs[job_id]
        t0 = time.time()
        while job.status not in FINISHED:
            if timeout is not None and time.time() - t0 > timeout:
                return False
            if job._thread is not None:
                job._thread.join(0.2)
            else:
                time.sleep(0.2)
        return True

    def remove_finished(self) -> None:
        with self._lock:
            for k in [k for k, j in self._jobs.items() if j.status in FINISHED]:
                del self._jobs[k]

    def busy(self) -> bool:
        return any(j.status in (QUEUED, RUNNING) for j in self._jobs.values())
