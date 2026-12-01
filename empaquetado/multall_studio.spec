# PyInstaller: 'Multall Studio.exe' (interfaz, sin consola) y 'multall_tool.exe' (línea de
# comandos) en una sola carpeta. Se ejecuta desde construir.bat:
#     python -m PyInstaller --noconfirm --clean empaquetado/multall_studio.spec
import sys
from pathlib import Path

ROOT = Path(SPECPATH).parent
ICON = str(Path(SPECPATH) / "multall_studio.ico")
WIN = sys.platform == "win32"

EXCLUDES = ["tkinter", "_tkinter", "PyQt5", "PyQt6", "PySide2", "IPython", "jupyter", "jupyter_client", "notebook",
            "sphinx", "pytest", "black", "numba", "llvmlite", "sklearn", "statsmodels", "tables", "h5py",
            "pyarrow", "sqlalchemy", "bokeh", "plotly", "dask", "distributed", "cv2", "torch",
            "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtQuick", "PySide6.QtQml",
            "PySide6.Qt3DCore", "PySide6.QtMultimedia", "PySide6.QtCharts", "PySide6.QtDataVisualization",
            "PySide6.QtPdf", "PySide6.QtBluetooth", "PySide6.QtPositioning", "PySide6.QtSql"]
HIDDEN = ["multall_tool", "multall_tool.explore", "multall_tool.post", "multall_tool.geometry3d",
          "multall_gui.selftest", "matplotlib.backends.backend_qtagg", "matplotlib.backends.backend_agg",
          "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets", "scipy.stats", "scipy.interpolate",
          "scipy.io", "scipy.stats.qmc", "openpyxl", "pandas"]
DATAS = [(str(ROOT / "multall_gui" / "resources"), "multall_gui/resources")]

a_gui = Analysis([str(Path(SPECPATH) / "entry_gui.py")], pathex=[str(ROOT)], hiddenimports=HIDDEN,
                 datas=DATAS, excludes=EXCLUDES, noarchive=False)
a_cli = Analysis([str(Path(SPECPATH) / "entry_cli.py")], pathex=[str(ROOT)],
                 hiddenimports=[h for h in HIDDEN if not h.startswith(("PySide6", "multall_gui", "matplotlib.backends.backend_qt"))],
                 datas=[], excludes=EXCLUDES + ["PySide6"], noarchive=False)

# Modo UTF-8 de Python: ficheros y consola en UTF-8 aunque Windows use cp1252 (φ, ψ, η...)
UTF8 = [("X utf8", None, "OPTION")]

exe_gui = EXE(PYZ(a_gui.pure), a_gui.scripts, UTF8, exclude_binaries=True, name="Multall Studio",
              console=False, icon=ICON, upx=False)
exe_cli = EXE(PYZ(a_cli.pure), a_cli.scripts, UTF8, exclude_binaries=True, name="multall_tool",
              console=True, icon=ICON, upx=False)
coll = COLLECT(exe_gui, a_gui.binaries, a_gui.datas, exe_cli, a_cli.binaries, a_cli.datas,
               upx=False, name="Multall Studio")
