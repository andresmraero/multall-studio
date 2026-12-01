"""The open project: a multall_tool.Project plus its file path, dirty flag and signals.

Every edit from the UI goes through ProjectDocument.set(), so all panels see the
same state and get a `changed` signal to refresh (preview, title bar…).
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from PySide6 import QtCore

from multall_tool.config import Project, get_param, set_param

from .settings import AppSettings, app_dir, examples_dir


class ProjectDocument(QtCore.QObject):
    changed = QtCore.Signal(str)        # dotted path of the parameter that changed ('' = several)
    loaded = QtCore.Signal()            # a different project was loaded / created
    dirty_changed = QtCore.Signal(bool)

    def __init__(self, settings: AppSettings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.project = Project()
        self.path: Optional[Path] = None
        self._dirty = False

    # ---------------------------------------------------------------- state
    @property
    def dirty(self) -> bool:
        return self._dirty

    def _set_dirty(self, v: bool) -> None:
        if v != self._dirty:
            self._dirty = v
            self.dirty_changed.emit(v)

    @property
    def base_dir(self) -> Path:
        """Folder that relative paths in the project are resolved against."""
        return self.path.parent if self.path else examples_dir()

    @property
    def case_dir(self) -> Path:
        name = (self.project.name or "case").strip().replace(" ", "_")
        return (self.base_dir / self.project.workdir / name).resolve()

    @property
    def title(self) -> str:
        return self.path.name if self.path else "Untitled project"

    def get(self, path: str) -> Any:
        return get_param(self.project, path)

    def set(self, path: str, value: Any) -> None:
        try:
            if get_param(self.project, path) == value:
                return
        except (AttributeError, IndexError, KeyError):
            pass
        set_param(self.project, path, value)
        self._set_dirty(True)
        self.changed.emit(path)

    def touch(self) -> None:
        """Mark modified after a structural change done directly on self.project."""
        self._set_dirty(True)
        self.changed.emit("")

    # ------------------------------------------------------------- file I/O
    @staticmethod
    def template(kind: str = "T") -> Project:
        """Starting design: the TFG turbine or the example compressor (Meangen's
        compressor defaults: thin blades, QO angles 88/92/92/88, 5° deviation)."""
        name = "proyecto_compresor_3etapas.json" if kind == "C" else "proyecto_tfg_3etapas.json"
        for folder in (app_dir() / "ejemplos", examples_dir()):
            if (folder / name).exists():
                return Project.load(folder / name)
        return Project()

    def apply_template(self, kind: str) -> None:
        """Machine, gas and inlet from the template of that kind; name, solver, tip gap,
        executables and results folder stay as they are."""
        tpl = self.template(kind)
        self.project.machine, self.project.gas, self.project.inlet = tpl.machine, tpl.gas, tpl.inlet
        self.touch()
        self.loaded.emit()

    def new_from_template(self, kind: str = "T") -> None:
        self.project = self.template(kind)
        self.project.name = "new_compressor" if kind == "C" else "new_design"
        self.project.description = ""
        self.project.workdir = "runs"          # results next to the project file
        self.path = None
        self.ensure_executables()
        self._set_dirty(True)
        self.loaded.emit()

    def open(self, path: str | Path) -> None:
        path = Path(path).resolve()
        self.project = Project.load(path)
        self.path = path
        fixed = self.ensure_executables()
        self._set_dirty(fixed)
        self.settings.add_recent(path)
        self.loaded.emit()

    def save(self, path: Optional[str | Path] = None) -> Path:
        if path is not None:
            new = Path(path).resolve()
            if new.parent != self.base_dir:
                self._rebase_paths(self.base_dir, new.parent)
            self.path = new
        if self.path is None:
            raise ValueError("no file name")
        self.project.save(self.path)
        self.settings.add_recent(self.path)
        self._set_dirty(False)
        return self.path

    def ensure_executables(self) -> bool:
        """If the project's executables can't be found, point it at the app's bin
        folder (Settings). Returns True if the project was changed."""
        exes = self.project.executables.resolve(self.base_dir)
        if all(p.is_file() for p in exes.values()):
            return False
        folder = Path(self.settings.exe_folder)
        cand = self.project.executables.__class__(**{**self.project.executables.__dict__,
                                                     "folder": str(folder)})
        if all(p.is_file() for p in cand.resolve(self.base_dir).values()):
            self.project.executables.folder = str(folder)
            return True
        return False

    def _rebase_paths(self, old: Path, new: Path) -> None:
        """Keep relative executable / workdir paths valid when saving elsewhere."""
        ex = self.project.executables
        if not Path(ex.folder).is_absolute():
            ex.folder = str((old / ex.folder).resolve())
