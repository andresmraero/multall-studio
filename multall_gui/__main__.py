"""Multall Studio — desktop interface for multall_tool.

    python -m multall_gui [project.json]
    python -m multall_gui --selftest      checks the installation (writes selftest.log)
    python -m multall_gui --version
"""
from __future__ import annotations

import multiprocessing
import sys


def _setup_logging() -> None:
    """Without a console (pythonw / the packaged .exe) messages and errors go to
    multall_studio.log in the user's data folder (Help → Open log folder)."""
    import faulthandler
    import time
    from .settings import user_data_dir
    if sys.stdout is not None and sys.stderr is not None and not getattr(sys, "frozen", False):
        return
    try:
        log = open(user_data_dir() / "multall_studio.log", "a", encoding="utf-8", buffering=1)
    except OSError:
        return
    sys.stdout = sys.stderr = log
    faulthandler.enable(log)
    print(f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')} Multall Studio start =====")


def _excepthook(kind, value, tb) -> None:
    """Unexpected errors: logged with the traceback and shown in a message box instead
    of closing the program."""
    import traceback
    text = "".join(traceback.format_exception(kind, value, tb))
    print(text, file=sys.stderr)
    try:
        from PySide6 import QtWidgets
        from .settings import user_data_dir
        if QtWidgets.QApplication.instance() is not None:
            box = QtWidgets.QMessageBox(QtWidgets.QMessageBox.Critical, "Unexpected error",
                                        f"{kind.__name__}: {value}\n\nThe program keeps running. The details are "
                                        f"in {user_data_dir() / 'multall_studio.log'}.")
            box.setDetailedText(text)
            box.exec()
    except Exception:  # noqa: BLE001
        pass


def main(argv=None) -> int:
    multiprocessing.freeze_support()          # needed for parallel sweeps in a frozen .exe
    argv = list(sys.argv if argv is None else argv)
    if "--version" in argv:
        from . import __version__
        print(f"Multall Studio {__version__}")
        return 0
    selftest = "--selftest" in argv
    _setup_logging()
    sys.excepthook = _excepthook
    import matplotlib
    matplotlib.use("QtAgg")
    from PySide6 import QtCore, QtGui, QtWidgets

    from . import theme
    from .main_window import MainWindow
    from .settings import app_dir

    if sys.platform == "win32":               # own taskbar icon instead of python's
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("MultallTools.MultallStudio")
        except Exception:  # noqa: BLE001
            pass
    QtWidgets.QApplication.setHighDpiScaleFactorRoundingPolicy(
        QtCore.Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QtWidgets.QApplication(argv)
    app.setApplicationName("Multall Studio")
    app.setOrganizationName("MultallTools")
    icon = app_dir() / "multall_gui" / "resources" / "icon.png"
    if not icon.exists():
        icon = __import__("pathlib").Path(__file__).parent / "resources" / "icon.png"
    if icon.exists():
        app.setWindowIcon(QtGui.QIcon(str(icon)))
    theme.apply(app)
    w = MainWindow()
    if selftest:
        from .selftest import run_selftest
        w.show()
        return run_selftest(app, w)
    files = [a for a in argv[1:] if a.lower().endswith(".json")]
    if files:
        w.open_project(files[0], ask=False)
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
