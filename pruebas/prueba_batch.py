"""Prueba del modo Batch study en este PC (lanza procesos con 'spawn' desde la interfaz).

    python pruebas/prueba_batch.py        (o _prueba_batch.bat)

Crea pruebas/diag_out/batch/ con un proyecto, lanza un estudio de 4 casos cortos (300 pasos,
2 procesos), lo para a mitad, lo continúa y escribe batch.log y capturas PNG.
"""
import re
import shutil
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
OUT = HERE / "pruebas" / "diag_out"
LOG = OUT / "batch.log"


def main():
    import matplotlib
    matplotlib.use("QtAgg")
    from PySide6 import QtWidgets
    from multall_gui import theme
    from multall_gui.main_window import MainWindow
    app = QtWidgets.QApplication(sys.argv)
    theme.apply(app)
    W = OUT / "batch"
    shutil.rmtree(W, ignore_errors=True)
    W.mkdir(parents=True)
    fails = []

    def log(msg):
        print(msg, flush=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(msg + "\n")

    def check(c, m):
        log(("OK     " if c else "FALLO  ") + m)
        if not c:
            fails.append(m)

    def pump(t):
        end = time.time() + t
        while time.time() < end:
            app.processEvents()
            time.sleep(0.02)

    def wait(cond, tmax):
        t0 = time.time()
        while time.time() - t0 < tmax:
            pump(0.3)
            if cond():
                return True
        return False

    w = MainWindow()
    w.show()
    w.open_project(str(HERE / "ejemplos" / "proyecto_tfg_3etapas.json"), ask=False)
    w.doc.project.workdir = "runs"
    w.doc.save(W / "base.json")
    w._open_batch()
    pump(1)
    B, su = w.batch, w.batch.setup
    su.name.setText("prueba")
    su.vars.rows[0].vals.setText("0.38, 0.42")
    su.vars.rows[0]._values_edited()
    su.vars.rows[1].vals.setText("1.1, 1.2")
    su.vars.rows[1]._values_edited()
    su.steps_on.setChecked(True)
    su.steps.setValue(300)
    su.jobs.setValue(2)
    pump(1)
    log("resumen: " + su.summary.text())
    check(len(B._rows) == 4, "4 casos")
    t0 = time.time()
    B.start()
    pump(1)
    check(wait(lambda: any(r.status == "running" for r in B._rows), 60), "casos en marcha (procesos spawn)")
    B.run.select_case(next(r.name for r in B._rows if r.status == "running"))
    check(wait(lambda: re.search(r"step [1-9]", B.run.conv_title.text()), 120),
          "convergencia en vivo: " + B.run.conv_title.text())
    w.grab().save(str(OUT / "batch_1_running.png"))
    check(wait(lambda: sum(r.status in ("converged", "stable", "not_converged") for r in B._rows) >= 2, 600),
          f"dos casos terminados en {time.time() - t0:.0f} s")
    B.stop()
    check(wait(lambda: not B.running, 200), "parada: " + B.run.state.text())
    log("   estados: " + str([r.status for r in B._rows]))
    B.continue_unconverged(200)
    pump(1)
    check(wait(lambda: not B.running, 900), "continuar terminó: " + B.run.state.text())
    log("   estados: " + str([(r.status, (r.result or {}).get("steps")) for r in B._rows]))
    check(all(r.result for r in B._rows), "los 4 casos tienen resultados")
    check((W / "runs" / "prueba" / "results.csv").exists(), "results.csv")
    B.run.tabs.setCurrentIndex(1)
    pump(1)
    w.grab().save(str(OUT / "batch_2_done.png"))
    try:
        from multall_gui.panels.batch_run import write_xlsx
        write_xlsx(B.run.results(), W / "resultados.xlsx", B.run.model.pkeys, B.run.folder)
        check(True, "Excel exportado")
    except ImportError as e:
        check(False, f"Excel: falta openpyxl ({e})")
    w.doc._set_dirty(False)
    log(f"tiempo total {time.time() - t0:.0f} s")
    log("BATCH_OK" if not fails else f"BATCH_FALLOS: {fails}")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    LOG.unlink(missing_ok=True)
    try:
        main()
    except Exception:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(traceback.format_exc() + "\nBATCH_FAIL\n")
        raise
