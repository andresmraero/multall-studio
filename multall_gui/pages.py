"""Home screen and the Single design page."""
from __future__ import annotations

from pathlib import Path

from PySide6 import QtCore, QtWidgets

from multall_tool.jobs import JobManager

from . import theme
from .document import ProjectDocument
from .panels.preview_panel import PreviewPanel
from .panels.results_panel import ResultsPanel
from .panels.run_panel import RunPanel
from .panels.view3d_panel import View3DPanel
from .settings import AppSettings, app_dir, examples_dir
from .widgets.common import button, h2, muted
from .widgets.design_form import DesignForm


class ModeCard(QtWidgets.QFrame):
    clicked = QtCore.Signal()

    def __init__(self, title: str, text: str, action: str, enabled: bool = True, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        self.setCursor(QtCore.Qt.PointingHandCursor if enabled else QtCore.Qt.ArrowCursor)
        self.setMinimumSize(300, 190)
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 20)
        t = QtWidgets.QLabel(title)
        t.setObjectName("h2")
        lay.addWidget(t)
        d = muted(text)
        lay.addWidget(d, 1)
        self.btn = button(action, "primary" if enabled else "")
        self.btn.setEnabled(enabled)
        self.btn.clicked.connect(self.clicked)
        lay.addWidget(self.btn, 0, QtCore.Qt.AlignLeft)
        self._enabled = enabled

    def mouseReleaseEvent(self, e):  # noqa: N802
        if self._enabled and e.button() == QtCore.Qt.LeftButton:
            self.clicked.emit()


class HomePage(QtWidgets.QWidget):
    open_single = QtCore.Signal()
    open_batch = QtCore.Signal()
    open_explore = QtCore.Signal()
    request_new = QtCore.Signal()
    request_open = QtCore.Signal()
    open_path = QtCore.Signal(str)

    def __init__(self, settings: AppSettings, parent=None):
        super().__init__(parent)
        self.settings = settings
        outer = QtWidgets.QHBoxLayout(self)
        outer.addStretch(1)
        col = QtWidgets.QVBoxLayout()
        col.setSpacing(14)
        outer.addLayout(col, 6)
        outer.addStretch(1)
        col.addSpacing(30)
        head = QtWidgets.QHBoxLayout()
        head.setSpacing(18)
        logo = QtWidgets.QLabel()
        lp = Path(__file__).parent / "resources" / "logo.png"
        if lp.exists():
            from PySide6 import QtGui
            pm = QtGui.QPixmap(str(lp))
            dpr = self.devicePixelRatioF() or 1.0
            pm = pm.scaled(int(104 * dpr), int(104 * dpr), QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation)
            pm.setDevicePixelRatio(dpr)
            logo.setPixmap(pm)
        head.addWidget(logo, 0, QtCore.Qt.AlignVCenter)
        tcol = QtWidgets.QVBoxLayout()
        tcol.setSpacing(4)
        title = QtWidgets.QLabel("Multall Studio")
        title.setObjectName("h1")
        tcol.addStretch(1)
        tcol.addWidget(title)
        tcol.addWidget(muted("Axial turbomachine design with Meangen → Stagen → Multall-open 20.9 "
                             "(J. D. Denton)."))
        tcol.addStretch(1)
        head.addLayout(tcol, 1)
        col.addLayout(head)
        col.addSpacing(10)
        cards = QtWidgets.QHBoxLayout()
        cards.setSpacing(16)
        self.single = ModeCard("Single design",
                               "Design one machine: inputs with live 1D preview and checks, run the "
                               "3D solver with live convergence, and post-process the results.",
                               "Open single design")
        self.batch = ModeCard("Batch study",
                              "Many cases from one base design: sweeps and φ–ψ maps, random samples for "
                              "statistical studies and off-design maps, computed in parallel with a "
                              "live view of every case.",
                              "Open batch study")
        self.single.clicked.connect(self.open_single)
        self.batch.clicked.connect(self.open_batch)
        cards.addWidget(self.single)
        cards.addWidget(self.batch)
        self.explore = ModeCard("Explore results",
                                "Statistics of a batch study: filterable table, φ–ψ and off-design maps, "
                                "histograms, correlations and the sensitivity of η to every parameter.",
                                "Open explorer")
        self.explore.clicked.connect(self.open_explore)
        cards.addWidget(self.explore)
        col.addLayout(cards)
        col.addSpacing(10)

        row = QtWidgets.QHBoxLayout()
        b_new = button("New project")
        b_open = button("Open project…")
        b_ex = button("Open TFG example")
        b_new.clicked.connect(self.request_new)
        b_open.clicked.connect(self.request_open)
        b_ex.clicked.connect(lambda: self.open_path.emit(str(examples_dir() / "proyecto_tfg_3etapas.json")))
        for b in (b_new, b_open, b_ex):
            row.addWidget(b)
        row.addStretch(1)
        col.addLayout(row)
        col.addSpacing(6)
        col.addWidget(h2("Recent projects"))
        self.recent = QtWidgets.QListWidget()
        self.recent.setMaximumHeight(220)
        self.recent.itemActivated.connect(lambda it: self.open_path.emit(it.data(QtCore.Qt.UserRole)))
        col.addWidget(self.recent)
        col.addStretch(1)
        self.refresh()

    def refresh(self):
        self.recent.clear()
        items = self.settings.recent()
        if not items:
            it = QtWidgets.QListWidgetItem("No recent projects")
            it.setFlags(QtCore.Qt.NoItemFlags)
            self.recent.addItem(it)
        for p in items:
            it = QtWidgets.QListWidgetItem(f"{Path(p).name}    —    {Path(p).parent}")
            it.setData(QtCore.Qt.UserRole, p)
            it.setToolTip(p)
            self.recent.addItem(it)


class SingleDesignPage(QtWidgets.QWidget):
    def __init__(self, doc: ProjectDocument, jobs: JobManager, parent=None):
        super().__init__(parent)
        self.doc = doc
        lay = QtWidgets.QHBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        split = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        self.form = DesignForm(doc)
        self.right = QtWidgets.QTabWidget()
        self.preview = PreviewPanel(doc)
        self.run = RunPanel(doc, jobs)
        self.results = ResultsPanel(doc)
        self.view3d = View3DPanel(doc)
        self.right.addTab(self.preview, "Preview")
        self.right.addTab(self.view3d, "3D")
        self.right.addTab(self.run, "Run")
        self.right.addTab(self.results, "Results")
        split.addWidget(self.form)
        split.addWidget(self.right)
        split.setStretchFactor(1, 1)
        split.setSizes([480, 1000])          # six input tabs fit without scroll arrows
        lay.addWidget(split)

        self.preview.issues_changed.connect(self.form.set_issues)
        self.preview.issues.itemDoubleClicked.connect(self._goto_issue)
        self.run.finished.connect(self._run_finished)
        self.run.running_changed.connect(lambda on: self.form.setEnabled(not on))

    def _run_finished(self, case: str):
        self.view3d.refresh_after_run()
        self.results.load(case)
        if self.results.btn_figs.isEnabled():
            self.results.generate()
        self.right.setCurrentWidget(self.results)

    def _goto_issue(self, item):
        path = item.data(QtCore.Qt.UserRole)
        if not path:
            return
        tabs = [("name", 0), ("machine.turbo_type", 0), ("machine.n_stages", 0), ("machine.rpm", 0),
                ("machine.mass_flow", 0), ("machine.design_radius_at", 0), ("machine.stage", 1),
                ("inlet.", 2), ("gas.", 2), ("machine.thickness", 2), ("solver.", 3), ("tip_gap.", 4),
                ("executables.", -1)]
        for prefix, idx in tabs:
            if path.startswith(prefix):
                if idx < 0:
                    QtWidgets.QMessageBox.information(self, "Executables",
                                                      "Set the folder with Meangen, Stagen and Multall in "
                                                      "Edit → Settings.")
                    return
                self.form.setCurrentIndex(idx)
                break
        for f in (self.form.machine, self.form.inlet, self.form.thick, self.form.solver, self.form.tip.form,
                  *self.form.stages.forms):
            w = f.widget(path)
            if w is not None:
                w.setFocus()
                return
