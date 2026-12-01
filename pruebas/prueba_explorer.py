"""Prueba de la página Explore con los estudios reales que haya en este PC.

    python pruebas/prueba_explorer.py      (o _prueba_explorer.bat)

Recorre los estudios de ejemplos/runs y de pruebas/diag_out, dibuja cada pestaña,
escribe el informe y guarda capturas en pruebas/diag_out/explorer/ y el registro en explorer.log.
"""
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
OUT = HERE / "pruebas" / "diag_out"
LOG = OUT / "explorer.log"


def log(msg):
    print(msg, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(msg + "\n")


def main():
    import matplotlib
    matplotlib.use("QtAgg")
    from PySide6 import QtWidgets
    from multall_gui import theme
    from multall_gui.main_window import MainWindow
    from multall_tool import explore as X
    app = QtWidgets.QApplication(sys.argv)
    theme.apply(app)
    shots = OUT / "explorer"
    shots.mkdir(parents=True, exist_ok=True)

    def pump(t):
        end = time.time() + t
        while time.time() < end:
            app.processEvents()
            time.sleep(0.02)

    w = MainWindow()
    w.show()
    w.open_project(str(HERE / "ejemplos" / "proyecto_tfg_3etapas.json"), ask=False)
    w._open_explore()
    pump(1)
    E = w.explorer
    studies = [p.parent for p in sorted((HERE / "ejemplos" / "runs").glob("*/sweep.json"))]
    studies += [p.parent for p in sorted(OUT.rglob("sweep.json")) if "explorer" not in str(p)]
    log(f"estudios encontrados: {[str(s.relative_to(HERE)) for s in studies]}")
    fails = 0
    for k, st in enumerate(studies, 1):
        try:
            t0 = time.time()
            E.open_study(str(st))
            pump(0.6)
            for b in E.status_boxes.values():
                b.setChecked(True)
            pump(0.3)
            log(f"[{st.name}] {E.info.text()} | {E.count.text()}")
            for i, name in enumerate(("data", "plot", "stats", "sens")):
                E.tabs.setCurrentIndex(i)
                pump(1.0)
                w.grab().save(str(shots / f"{k:02d}_{st.name}_{name}.png"))
            out = X.write_report(st, statuses=X.STATUSES)
            log(f"   informe: {sorted(p.name for p in out.iterdir())}  ({time.time() - t0:.1f} s)")
        except Exception:
            fails += 1
            log(f"   FALLO en {st}:\n{traceback.format_exc()}")
    w.doc._set_dirty(False)
    log("EXPLORER_OK" if fails == 0 else f"EXPLORER_FALLOS: {fails}")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    LOG.unlink(missing_ok=True)
    try:
        main()
    except Exception:
        log(traceback.format_exc() + "\nEXPLORER_FAIL")
