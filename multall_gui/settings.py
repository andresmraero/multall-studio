"""Application settings (stored with QSettings: registry on Windows, ini on Linux)."""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import List

from PySide6 import QtCore

ORG, APP = "MultallTools", "Multall Studio"


def app_dir() -> Path:
    """Folder that contains multall_tool/, multall_gui/, bin/, ejemplos/.
    (With PyInstaller it is the folder of the executable.)"""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def user_data_dir() -> Path:
    """Per-user folder for logs (…/AppData/Local/Multall Studio on Windows)."""
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".local", "share")
    d = Path(base) / "Multall Studio"
    d.mkdir(parents=True, exist_ok=True)
    return d


def documents_dir() -> Path:
    """…/Documents/Multall Studio: where examples are copied if the program folder is read-only."""
    try:
        from PySide6.QtCore import QStandardPaths
        docs = QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)
    except Exception:  # noqa: BLE001
        docs = ""
    return Path(docs or os.path.expanduser("~")) / "Multall Studio"


def _writable(d: Path) -> bool:
    try:
        d.mkdir(parents=True, exist_ok=True)
        t = d / ".write_test"
        t.write_text("x", encoding="utf-8")
        t.unlink()
        return True
    except OSError:
        return False


def examples_dir() -> Path:
    """Folder with the example projects: the source tree's 'ejemplos' folder when running
    from source; in the packaged program (or a read-only folder) the examples are copied once
    to Documents/Multall Studio/ejemplos, so their results are written there, not inside the
    program folder."""
    import shutil
    src = app_dir() / "ejemplos"
    # the packaged program keeps user data out of its own folder (it may be replaced on update)
    if not getattr(sys, "frozen", False) and _writable(src):
        return src
    dst = documents_dir() / "ejemplos"
    dst.mkdir(parents=True, exist_ok=True)
    for f in src.glob("*.json"):
        if not (dst / f.name).exists():
            shutil.copy2(f, dst / f.name)
    return dst


def manual_path(lang: str = "es") -> Path:
    """User manual: Spanish (Manual_Multall_Studio.pdf) or English (Manual_Multall_Studio_EN.pdf)."""
    return app_dir() / "docs" / ("Manual_Multall_Studio_EN.pdf" if lang == "en" else "Manual_Multall_Studio.pdf")


class AppSettings:
    def __init__(self):
        self.q = QtCore.QSettings(ORG, APP)

    # executables -------------------------------------------------------
    @property
    def exe_folder(self) -> str:
        return str(self.q.value("exe_folder", str(app_dir() / "bin")))

    @exe_folder.setter
    def exe_folder(self, v: str) -> None:
        self.q.setValue("exe_folder", v)

    @property
    def default_jobs(self) -> int:
        return int(self.q.value("default_jobs", max(1, min(4, (os.cpu_count() or 2) // 2))))

    @default_jobs.setter
    def default_jobs(self, v: int) -> None:
        self.q.setValue("default_jobs", int(v))

    # recent projects ---------------------------------------------------
    def recent(self) -> List[str]:
        v = self.q.value("recent", [])
        if isinstance(v, str):
            v = [v]
        return [p for p in (v or []) if Path(p).exists()]

    def add_recent(self, path: str | Path) -> None:
        p = str(Path(path).resolve())
        lst = [x for x in self.recent() if x != p]
        self.q.setValue("recent", [p] + lst[:9])

    # window ------------------------------------------------------------
    def save_geometry(self, key: str, data: QtCore.QByteArray) -> None:
        self.q.setValue(f"geom/{key}", data)

    def geometry(self, key: str):
        return self.q.value(f"geom/{key}")
