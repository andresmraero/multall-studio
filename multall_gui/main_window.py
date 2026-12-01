"""Main window: home screen, Single design and Batch study pages, menus and project files."""
from __future__ import annotations

import sys

from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets

from multall_tool.jobs import JobManager

from .batch_page import BatchStudyPage
from .document import ProjectDocument
from .explorer_page import ExplorerPage
from .pages import HomePage, SingleDesignPage
from .settings import AppSettings, app_dir, documents_dir, examples_dir, manual_path, user_data_dir
from .widgets.common import button

FILTER = "Multall project (*.json)"


class SettingsDialog(QtWidgets.QDialog):
    def __init__(self, settings: AppSettings, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.settings = settings
        lay = QtWidgets.QFormLayout(self)
        row = QtWidgets.QHBoxLayout()
        self.exe = QtWidgets.QLineEdit(settings.exe_folder)
        b = button("Browse…")
        b.clicked.connect(self._browse)
        row.addWidget(self.exe, 1)
        row.addWidget(b)
        lay.addRow("Executables folder", row)
        lay.addRow("", QtWidgets.QLabel("Folder with meangen, stagen and multall (.exe on Windows). Used when a "
                                        "project's own executables are not found."))
        self.jobs = QtWidgets.QSpinBox()
        self.jobs.setRange(1, 64)
        self.jobs.setValue(settings.default_jobs)
        lay.addRow("Parallel cases (batch)", self.jobs)
        bb = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addRow(bb)
        self.resize(640, 160)

    def _browse(self):
        d = QtWidgets.QFileDialog.getExistingDirectory(self, "Executables folder", self.exe.text())
        if d:
            self.exe.setText(d)

    def accept(self):
        self.settings.exe_folder = self.exe.text().strip()
        self.settings.default_jobs = self.jobs.value()
        super().accept()


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.settings = AppSettings()
        self.doc = ProjectDocument(self.settings, self)
        self.jobs = JobManager(max_running=1)
        self.stack = QtWidgets.QStackedWidget()
        self.home = HomePage(self.settings)
        self.single = SingleDesignPage(self.doc, self.jobs)
        self.batch = BatchStudyPage(self.doc, self.jobs, self.settings)
        self.stack.addWidget(self.home)
        self.stack.addWidget(self.single)
        self.stack.addWidget(self.batch)
        self.explorer = ExplorerPage(self.doc)
        self.stack.addWidget(self.explorer)
        self.setCentralWidget(self.stack)
        self._menus()
        self._modes()
        self.statusBar()
        self.home.open_single.connect(self._open_single)
        self.home.open_batch.connect(self._open_batch)
        self.home.open_explore.connect(self._open_explore)
        self.batch.explore.connect(self._open_explore)
        self.batch.edit_base.connect(self._open_single)
        self.batch.base_replaced.connect(lambda: (self.stack.setCurrentWidget(self.single), self.statusBar().showMessage(
            "Base design replaced by the selected case. Save the project to keep it.", 8000)))
        self.stack.currentChanged.connect(self._page_changed)
        self.home.request_new.connect(self.new_project)
        self.home.request_open.connect(self.open_dialog)
        self.home.open_path.connect(self.open_project)
        self.doc.dirty_changed.connect(lambda _d: self._title())
        self.doc.changed.connect(self._doc_changed)
        self.doc.loaded.connect(self._title)
        self._title()
        self.resize(1440, 900)
        g = self.settings.geometry("main")
        if g is not None:
            self.restoreGeometry(g)

    # ---------------------------------------------------------------- menus
    def _menus(self):
        mb = self.menuBar()
        m = mb.addMenu("&File")
        self.act_home = m.addAction("Home", self.go_home)
        m.addSeparator()
        m.addAction("New project", self.new_project, QtGui.QKeySequence.New)
        m.addAction("Open…", self.open_dialog, QtGui.QKeySequence.Open)
        m.addAction("Save", self.save, QtGui.QKeySequence.Save)
        m.addAction("Save as…", self.save_as, QtGui.QKeySequence.SaveAs)
        m.addSeparator()
        m.addAction("Quit", self.close, QtGui.QKeySequence.Quit)
        e = mb.addMenu("&Edit")
        e.addAction("Settings…", self.edit_settings)
        h = mb.addMenu("&Help")
        h.addAction("User manual (English)", lambda: self.open_manual("en"), QtGui.QKeySequence.HelpContents)
        h.addAction("Manual de usuario (español)", lambda: self.open_manual("es"))
        h.addAction("Open README", lambda: QtGui.QDesktopServices.openUrl(
            QtCore.QUrl.fromLocalFile(str(app_dir() / "README.md"))))
        h.addAction("Open log folder", lambda: QtGui.QDesktopServices.openUrl(
            QtCore.QUrl.fromLocalFile(str(user_data_dir()))))
        h.addAction("About", self.about)

    def _modes(self):
        """Page switcher at the top: Home | Single design | Batch study."""
        tb = QtWidgets.QToolBar("Mode")
        tb.setMovable(False)
        tb.setObjectName("modebar")
        tb.setToolButtonStyle(QtCore.Qt.ToolButtonTextOnly)
        grp = QtGui.QActionGroup(self)
        self.mode_acts = {}
        for key, text, fn in (("home", "Home", self.go_home), ("single", "Single design", self._open_single),
                              ("batch", "Batch study", self._open_batch),
                              ("explore", "Explore", self._open_explore)):
            a = tb.addAction(text, fn)
            a.setCheckable(True)
            grp.addAction(a)
            self.mode_acts[key] = a
        self.addToolBar(QtCore.Qt.TopToolBarArea, tb)
        self._page_changed()

    def _page_changed(self, *_):
        w = self.stack.currentWidget()
        key = {self.single: "single", self.batch: "batch", self.explorer: "explore"}.get(w, "home")
        self.mode_acts[key].setChecked(True)

    def _title(self):
        star = "*" if self.doc.dirty else ""
        self.setWindowTitle(f"{self.doc.title}{star} — Multall Studio")

    # -------------------------------------------------------------- project
    def _maybe_save(self) -> bool:
        if not self.doc.dirty or self.stack.currentWidget() is self.home and self.doc.path is None:
            return True
        r = QtWidgets.QMessageBox.question(
            self, "Unsaved changes", f"Save the changes to {self.doc.title}?",
            QtWidgets.QMessageBox.Save | QtWidgets.QMessageBox.Discard | QtWidgets.QMessageBox.Cancel)
        if r == QtWidgets.QMessageBox.Cancel:
            return False
        if r == QtWidgets.QMessageBox.Save:
            return self.save()
        return True

    def _busy(self) -> bool:
        if self.single.run.running or self.batch.running:
            QtWidgets.QMessageBox.information(self, "A calculation is running",
                                              "Stop the running case or study before changing project.")
            return True
        return False

    def _open_single(self):
        if self.doc.path is None and not self.doc.dirty:
            self.doc.new_from_template()
        self.stack.setCurrentWidget(self.single)

    def _open_batch(self):
        if self.doc.path is None and not self.doc.dirty:
            self.doc.new_from_template()
        self.stack.setCurrentWidget(self.batch)

    def _open_explore(self, folder: str = ""):
        if self.doc.path is None and not self.doc.dirty:
            self.doc.new_from_template()
        if folder:
            self.explorer.open_study(folder)
        else:
            self.explorer.refresh_studies()
        self.stack.setCurrentWidget(self.explorer)

    def go_home(self):
        self.home.refresh()
        self.stack.setCurrentWidget(self.home)

    def new_project(self):
        if self._busy() or not self._maybe_save():
            return
        box = QtWidgets.QMessageBox(QtWidgets.QMessageBox.Question, "New project",
                                    "Which machine do you want to start from?", parent=self)
        box.setInformativeText("Turbine: the 3-stage LP turbine of the TFG.\n"
                               "Compressor: a 3-stage axial compressor (air at 1.013 bar, 288 K) with "
                               "Meangen's compressor defaults.\n\nEverything can be changed afterwards.")
        bt = box.addButton("Turbine (TFG)", QtWidgets.QMessageBox.AcceptRole)
        bc = box.addButton("Compressor", QtWidgets.QMessageBox.AcceptRole)
        box.addButton(QtWidgets.QMessageBox.Cancel)
        box.setDefaultButton(bt)
        box.exec()
        if box.clickedButton() not in (bt, bc):
            return
        kind = "C" if box.clickedButton() is bc else "T"
        self.doc.new_from_template(kind)
        if self.stack.currentWidget() not in (self.batch, self.explorer):
            self.stack.setCurrentWidget(self.single)
        what = "compressor example" if kind == "C" else "TFG template"
        self.statusBar().showMessage(f"New project from the {what} (3 stages). Save it to choose its folder.",
                                     8000)

    def _doc_changed(self, path: str):
        if path == "machine.turbo_type":
            QtCore.QTimer.singleShot(0, self._offer_template)

    def _offer_template(self):
        """Switching turbine ↔ compressor: the rest of the inputs are still those of the
        other machine (ψ, thickness, QO angles, inlet conditions), so offer the template."""
        kind = self.doc.project.machine.turbo_type
        what = "compressor" if kind == "C" else "turbine"
        r = QtWidgets.QMessageBox.question(
            self, f"Switch to {what}",
            f"The other inputs are still those of a {'turbine' if kind == 'C' else 'compressor'} "
            f"(loading coefficient, blade thickness, QO angles, inlet conditions…).\n\n"
            f"Load the typical {what} values ("
            + ("3-stage compressor: φ 0.55, ψ 0.35, R 0.6, 9000 rpm, r 0.30 m, air at 1.013 bar and 288 K, "
               "thickness 0.075, QO angles 88/92/92/88, deviation 5°" if kind == "C" else
               "the TFG turbine: φ 0.40, ψ 1.20, R 0.5, 5000 rpm, r 0.65 m, 3.553 bar and 1190.8 K")
            + ")? The case name, solver and tip-gap settings are kept.",
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No, QtWidgets.QMessageBox.Yes)
        if r == QtWidgets.QMessageBox.Yes:
            self.doc.apply_template(kind)
            self.statusBar().showMessage(f"Typical {what} values loaded.", 6000)

    def open_dialog(self):
        if self._busy() or not self._maybe_save():
            return
        start = str(self.doc.path.parent if self.doc.path else examples_dir())
        p, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Open project", start, FILTER)
        if p:
            self.open_project(p, ask=False)

    def open_project(self, path: str, ask: bool = True):
        if ask and (self._busy() or not self._maybe_save()):
            return
        try:
            self.doc.open(path)
        except Exception as e:  # noqa: BLE001
            QtWidgets.QMessageBox.critical(self, "Cannot open project", f"{path}\n\n{type(e).__name__}: {e}")
            return
        if self.stack.currentWidget() not in (self.batch, self.explorer):
            self.stack.setCurrentWidget(self.single)
        msg = f"Opened {path}"
        if self.doc.dirty:
            msg += f" — executables taken from {self.settings.exe_folder}"
        self.statusBar().showMessage(msg, 8000)

    def save(self) -> bool:
        if self.doc.path is None:
            return self.save_as()
        self.doc.save()
        self.statusBar().showMessage(f"Saved {self.doc.path}", 5000)
        return True

    def save_as(self) -> bool:
        if self.doc.path:
            folder = self.doc.path.parent
        elif getattr(sys, "frozen", False):          # installed: Documents\Multall Studio, not the program folder
            folder = documents_dir()
            folder.mkdir(parents=True, exist_ok=True)
        else:
            folder = app_dir()
        start = str(folder / f"{self.doc.project.name}.json")
        p, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Save project as", start, FILTER)
        if not p:
            return False
        if not p.lower().endswith(".json"):
            p += ".json"
        self.doc.save(p)
        self._title()
        self.single.run.show_existing()
        self.single.results.load()
        self.statusBar().showMessage(f"Saved {p}", 5000)
        return True

    def edit_settings(self):
        if SettingsDialog(self.settings, self).exec():
            if self.doc.ensure_executables():
                self.doc.touch()

    def open_manual(self, lang: str = "en"):
        f = manual_path(lang)
        if not f.exists():                    # fall back to the other language
            f = manual_path("es" if lang == "en" else "en")
        if not f.exists():
            QtWidgets.QMessageBox.information(self, "Manual", f"The manual is not installed:\n{f}")
            return
        QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(str(f)))

    def about(self):
        from . import __version__
        box = QtWidgets.QMessageBox(self)
        box.setWindowTitle("About Multall Studio")
        lp = Path(__file__).parent / "resources" / "logo.png"
        if lp.exists():
            box.setIconPixmap(QtGui.QPixmap(str(lp)).scaled(128, 128, QtCore.Qt.KeepAspectRatio,
                                                            QtCore.Qt.SmoothTransformation))
        box.setText(f"<b>Multall Studio {__version__}</b><br>Interface for Meangen 17.4, Stagen 18.1 and "
                    "Multall-open 20.9 (J. D. Denton).<br><br>Built on <i>multall_tool</i>, "
                    "developed from the TFG of Andrés Moya Rodríguez.")
        box.exec()

    def closeEvent(self, e):  # noqa: N802
        if self.single.run.running or self.batch.running:
            r = QtWidgets.QMessageBox.question(self, "A calculation is running",
                                               "Stop the running calculations and quit? Finished cases are "
                                               "kept; a stopped study can be continued later.")
            if r != QtWidgets.QMessageBox.Yes:
                e.ignore()
                return
            self.jobs.stop_all()
            for j in self.jobs.jobs():
                self.jobs.wait(j.id, 90)
        if not self._maybe_save():
            e.ignore()
            return
        self.settings.save_geometry("main", self.saveGeometry())
        e.accept()
