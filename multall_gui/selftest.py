"""Installation self-test: `Multall Studio.exe --selftest` (or python -m multall_gui --selftest).

Runs, in a temporary folder, everything the program needs on this computer — the three
solvers, the 1D and exact previews, a short case with its figures, a two-case parallel
sweep (separate processes), the results explorer and the 3D geometry — and writes
selftest.log in the log folder (and next to the program if it can). Exit code 0 = all OK.
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import time
import traceback
from pathlib import Path

from PySide6 import QtWidgets

from . import __version__
from .settings import app_dir, examples_dir, user_data_dir


def run_selftest(app: QtWidgets.QApplication, window) -> int:
    lines: list[str] = []
    fails = 0

    def log(msg: str):
        lines.append(msg)
        print(msg, flush=True)

    def pump(t: float):
        end = time.time() + t
        while time.time() < end:
            app.processEvents()
            time.sleep(0.02)

    def check(name: str, fn):
        nonlocal fails
        t0 = time.time()
        try:
            info = fn()
            log(f"OK     {name} ({time.time() - t0:.1f} s){' — ' + str(info) if info else ''}")
        except Exception as e:  # noqa: BLE001
            fails += 1
            log(f"FALLO  {name}: {type(e).__name__}: {e}")
            log(traceback.format_exc())
        pump(0.05)

    log(f"Multall Studio {__version__} — self-test {time.strftime('%Y-%m-%d %H:%M:%S')}")
    log(f"program folder: {app_dir()}   frozen: {getattr(sys, 'frozen', False)}   python {sys.version.split()[0]}")
    tmp = Path(tempfile.mkdtemp(prefix="multall_selftest_"))
    from multall_tool.config import Project
    proj = {}

    def files():
        exes = window.settings.exe_folder
        missing = [n for n in ("meangen", "stagen", "multall") if not any(
            (Path(exes) / f"{n}{ext}").exists() for ext in (".exe", "", ".x"))]
        if missing:
            raise FileNotFoundError(f"missing in {exes}: {missing}")
        ex = examples_dir() / "proyecto_tfg_3etapas.json"
        if not ex.exists():
            raise FileNotFoundError(ex)
        p = Project.load(ex)
        p.executables.folder = str(Path(exes).resolve())
        if not (Path(exes) / "multall.exe").exists() and (Path(exes) / "multall.x").exists():
            p.executables.multall = "multall.x"
        p.workdir = "runs"
        p.save(tmp / "test.json")
        proj["p"] = p
        return f"executables in {exes}"
    check("executables and example project", files)

    def previews():
        from multall_tool.preview import exact_preview, quick_preview
        q = quick_preview(proj["p"])
        e = exact_preview(proj["p"], tmp)
        if not e.ok or e.grid is None:
            raise RuntimeError("; ".join(str(i) for i in e.issues))
        return f"1D power {q.power_kw:.0f} kW, Meangen + Stagen grid {e.grid}"
    check("1D preview and Meangen + Stagen check", previews)

    def single():
        from multall_tool.jobs import JobManager
        p = proj["p"].copy()
        p.solver.nsteps_max = 40
        jm = JobManager()
        job = jm.submit_case(p, tmp, tmp / "runs" / "case", name="case")
        t0 = time.time()
        while job.status not in ("done", "failed", "cancelled") and time.time() - t0 < 300:
            pump(0.3)
        r = job.result or {}
        if r.get("status") in (None, "failed"):
            raise RuntimeError(r.get("message") or job.error)
        from multall_tool.post import iter_figures
        n = sum(1 for _ in iter_figures(str(tmp / "runs" / "case")))
        return f"{r.get('steps')} steps, η_tt {r.get('eta_tt'):.4f}, {n} figures"
    check("Multall: short case and figures", single)

    def sweep():
        from multall_tool.jobs import JobManager
        p = proj["p"].copy()
        p.solver.nsteps_max = 20
        jm = JobManager()
        job = jm.submit_sweep(p, {"type": "grid", "params": {"phi": [0.38, 0.42]}}, tmp / "runs" / "sweep",
                              tmp, jobs=2)
        t0 = time.time()
        while job.status not in ("done", "failed", "cancelled") and time.time() - t0 < 400:
            pump(0.3)
        if job.status != "done":
            raise RuntimeError(job.error or job.message or job.status)
        res = [json.loads(f.read_text(encoding="utf-8")) for f in (tmp / "runs" / "sweep").glob("*/result.json")]
        bad = [r["case"] for r in res if r.get("status") == "failed"]
        if len(res) != 2 or bad:
            raise RuntimeError(f"{len(res)} results, failed: {bad}")
        return "2 cases in 2 processes"
    check("parallel sweep (2 processes)", sweep)

    def explore():
        from multall_tool import explore as X
        df = X.load_study(tmp / "runs" / "sweep")
        out = X.write_report(tmp / "runs" / "sweep", statuses=X.STATUSES)
        return f"{len(df)} cases, report {sorted(p.name for p in out.iterdir())[:2]}…"
    check("results explorer and report", explore)

    def geometry():
        from multall_tool.geometry3d import from_stage_file
        g = from_stage_file(tmp / "runs" / "case" / "stage_new.dat")
        return f"{len(g.blades)} blade rows"
    check("3D blade geometry", geometry)

    def opengl():
        v = getattr(window.single, "view3d", None)
        if v is None or v.viewer is None:
            return "no OpenGL viewer (the 3D tab uses the matplotlib view)"
        window.stack.setCurrentWidget(window.single)      # the widget must be on screen to get a context
        window.single.right.setCurrentWidget(v)
        pump(1.5)
        ctx = v.viewer.context() if v.viewer.isValid() else None
        if ctx is None:
            return "OpenGL context not available (the 3D tab uses the matplotlib view)"
        v.viewer.makeCurrent()
        f = ctx.functions()
        info = f"{f.glGetString(0x1F01)} — OpenGL {f.glGetString(0x1F02)}"
        v.viewer.doneCurrent()
        return info
    check("OpenGL for the 3D view", opengl)

    def manual():
        from .settings import manual_path
        found = {lang: manual_path(lang).exists() for lang in ("en", "es")}
        if not any(found.values()):
            raise FileNotFoundError(manual_path("en").parent)
        return ", ".join(f"{manual_path(k).name} {'found' if v else 'NOT FOUND'}" for k, v in found.items())
    check("user manual", manual)

    log("SELFTEST_OK" if fails == 0 else f"SELFTEST_FALLOS: {fails}")
    text = "\n".join(lines) + "\n"
    for d in (user_data_dir(), app_dir()):
        try:
            (d / "selftest.log").write_text(text, encoding="utf-8")
        except OSError:
            pass
    shutil.rmtree(tmp, ignore_errors=True)
    window.doc._set_dirty(False)
    window.close()
    return 0 if fails == 0 else 1
