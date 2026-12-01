"""Diagnostic of the main window and the OpenGL 3D viewer (writes PNGs and a log).

    python pruebas/diag_3d.py
"""
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
OUT = HERE / "pruebas" / "diag_out"
OUT.mkdir(exist_ok=True)


def main():
    import matplotlib
    matplotlib.use("QtAgg")
    from PySide6 import QtWidgets, QtCore, QtGui
    from multall_gui import theme
    from multall_gui.main_window import MainWindow
    app = QtWidgets.QApplication(sys.argv)
    theme.apply(app)

    def pump(t):
        end = time.time() + t
        while time.time() < end:
            app.processEvents()
            time.sleep(0.02)

    w = MainWindow()
    print("saved geometry:", w.settings.geometry("main") is not None, flush=True)
    w.show()
    pump(1.5)
    scr = w.screen()
    print("visible", w.isVisible(), "minimized", w.isMinimized(), "state", int(w.windowState().value),
          "geometry", w.geometry().getRect(), "frame", w.frameGeometry().getRect(), flush=True)
    print("screens", [(s.name(), s.geometry().getRect()) for s in app.screens()], "window screen",
          scr.name() if scr else None, flush=True)
    w.grab().save(str(OUT / "01_home.png"))
    w.open_project(str(HERE / "ejemplos" / "proyecto_tfg_3etapas.json"), ask=False)
    pump(1.0)
    pg = w.single
    v = pg.view3d
    pg.right.setCurrentWidget(v)
    pump(1.0)
    print("viewer object:", v.viewer is not None, flush=True)
    if v.viewer is not None:
        print("GL valid", v.viewer.isValid(), "shaders ok", v.viewer.ok, flush=True)
        ctx = v.viewer.context() if v.viewer.isValid() else None
        if ctx is not None:
            v.viewer.makeCurrent()
            f = ctx.functions()
            print("GL", f.glGetString(0x1F00), f.glGetString(0x1F01), f.glGetString(0x1F02), flush=True)
            v.viewer.doneCurrent()
    for src, fld, name in (("design", "", "02_design_full"), ("grid", "pstat", "03_grid_pstat")):
        v.source.setCurrentIndex(0 if src == "design" else 1)
        if fld:
            v.field.setCurrentIndex(v.field.findData(fld))
        v.geom = None
        v.load()
        t0 = time.time()
        while (v.geom is None or (src == "grid" and v.geom.source != "grid")) and time.time() - t0 < 60:
            pump(0.1)
        pump(1.5)
        print(name, "->", v.info.text(), flush=True)
        t0 = time.time()
        if v.viewer is not None and v.stack.currentWidget() is v.viewer:
            img = v.viewer.snapshot()
            print("  frame", img.width(), "x", img.height(), "in", round(time.time() - t0, 2), "s", flush=True)
            img.save(str(OUT / f"{name}_gl.png"))
        w.grab().save(str(OUT / f"{name}_window.png"))
    # close-up and sector
    if v.viewer is not None:
        v.sector.setChecked(True)
        v.nblades.setValue(4)
        v.viewer.zoom_to_blades()
        pump(0.8)
        v.viewer.snapshot().save(str(OUT / "04_closeup_gl.png"))
        v.viewer.set_view("axial")
        v.full.setChecked(True)
        pump(0.8)
        v.viewer.snapshot().save(str(OUT / "05_axial_gl.png"))
    w.doc._set_dirty(False)
    print("DIAG_OK", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        print("DIAG_FAIL")
