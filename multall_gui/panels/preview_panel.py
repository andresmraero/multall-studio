"""Preview tab: instant 1D analysis while editing, and the exact check with Meangen."""
from __future__ import annotations

from typing import Optional

from PySide6 import QtCore, QtGui, QtWidgets

from multall_tool.preview import DE_HALLER_MIN, Preview, de_haller, exact_preview, quick_preview

from .. import diagrams, theme
from ..document import ProjectDocument
from ..widgets.common import Metric, PlotWidget, Task, button, muted, run_task

LEVEL_ICON = {"error": "✖", "warning": "▲", "info": "ℹ"}
LEVEL_COLOR = {"error": theme.ERR, "warning": theme.WARN, "info": theme.INFO}


class PreviewPanel(QtWidgets.QWidget):
    issues_changed = QtCore.Signal(list)       # list[Issue] for the form highlighting
    preview_ready = QtCore.Signal(object)      # Preview

    def __init__(self, doc: ProjectDocument, parent=None):
        super().__init__(parent)
        self.doc = doc
        self.pv: Optional[Preview] = None
        self.exact: Optional[Preview] = None
        self._task: Optional[Task] = None

        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(10)

        top = QtWidgets.QHBoxLayout()
        self.source = QtWidgets.QLabel()
        self.source.setObjectName("muted")
        self.btn_exact = button("Check with Meangen + Stagen",
                                tip="Runs only Meangen and Stagen (about 1 s): real geometry, number of "
                                    "blades and exact grid size.")
        self.btn_exact.clicked.connect(self.run_exact)
        top.addWidget(self.source, 1)
        top.addWidget(self.btn_exact)
        lay.addLayout(top)

        grid = QtWidgets.QGridLayout()
        grid.setSpacing(8)
        self.m_power = Metric("Shaft power")
        self.m_pr = Metric("Total-to-total pressure ratio")
        self.m_t0 = Metric("Exit total temperature")
        self.m_u = Metric("Blade speed U (stage 1)")
        self.m_mach = Metric("Max exit Mach")
        self.m_grid = Metric("Grid IM × JM × KM")
        for k, m in enumerate((self.m_power, self.m_pr, self.m_t0, self.m_u, self.m_mach, self.m_grid)):
            grid.addWidget(m, k // 3, k % 3)
        lay.addLayout(grid)

        self.issues = QtWidgets.QListWidget()
        self.issues.setWordWrap(True)                 # long warnings wrap instead of scrolling sideways
        self.issues.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.issues.setResizeMode(QtWidgets.QListView.Adjust)
        self.issues.setTextElideMode(QtCore.Qt.ElideNone)
        self.issues.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
        self.issues.setToolTip("Double-click a message to go to the parameter.")
        lay.addWidget(self.issues)

        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setDocumentMode(True)
        # velocity triangles with stage selector
        tri = QtWidgets.QWidget()
        tl = QtWidgets.QVBoxLayout(tri)
        tl.setContentsMargins(0, 6, 0, 0)
        sel = QtWidgets.QHBoxLayout()
        sel.addWidget(QtWidgets.QLabel("Stage"))
        self.stage_sel = QtWidgets.QSpinBox()
        self.stage_sel.setMinimum(1)
        self.stage_sel.valueChanged.connect(self._draw_triangles)
        sel.addWidget(self.stage_sel)
        sel.addStretch(1)
        tl.addLayout(sel)
        self.tri_plot = PlotWidget()
        tl.addWidget(self.tri_plot, 1)
        self.tabs.addTab(tri, "Velocity triangles")
        self.mer_plot = PlotWidget()
        self.tabs.addTab(self.mer_plot, "Meridional sketch")
        self.table = QtWidgets.QTableWidget()
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().hide()
        self.tabs.addTab(self.table, "Blade rows")
        lay.addWidget(self.tabs, 1)

        self._timer = QtCore.QTimer(self, singleShot=True, interval=250)
        self._timer.timeout.connect(self.update_quick)
        doc.changed.connect(lambda _p: self._timer.start())
        doc.loaded.connect(self.update_quick)

    # ------------------------------------------------------------- compute
    def update_quick(self):
        self.exact = None
        try:
            pv = quick_preview(self.doc.project, self.doc.base_dir)
        except Exception as e:  # noqa: BLE001
            self.source.setText(f"Preview failed: {e}")
            return
        self.show_preview(pv)

    def run_exact(self):
        self.btn_exact.setEnabled(False)
        self.btn_exact.setText("Running Meangen + Stagen…")
        proj = self.doc.project.copy()
        self._task = run_task(Task(exact_preview, proj, self.doc.base_dir))
        self._task.signals.done.connect(self._exact_done)
        self._task.signals.failed.connect(self._exact_failed)

    def _exact_done(self, pv: Preview):
        self.btn_exact.setEnabled(True)
        self.btn_exact.setText("Check with Meangen + Stagen")
        self.exact = pv
        self.show_preview(pv)

    def _exact_failed(self, msg: str):
        self.btn_exact.setEnabled(True)
        self.btn_exact.setText("Check with Meangen + Stagen")
        QtWidgets.QMessageBox.warning(self, "Meangen check failed", msg)

    # ---------------------------------------------------------------- view
    def show_preview(self, pv: Preview):
        self.pv = pv
        exact = pv.source == "meangen"
        self.source.setText("Exact: Meangen + Stagen output (until the next change)" if exact else
                            "Instant 1D estimate at the design radius (same model as Meangen)")
        fmt = lambda v, f: (f.format(v) if v is not None else "—")
        self.m_power.label.setText("Shaft power (absorbed)" if self.doc.project.machine.turbo_type == "C"
                                   else "Shaft power")
        self.m_power.set(fmt(pv.power_kw and pv.power_kw / 1000, "{:.3f} MW"))
        self.m_pr.set(fmt(pv.pr_tt, "{:.3f}"))
        self.m_t0.set(fmt(pv.t0_out, "{:.1f} K"))
        self.m_u.set(fmt(pv.stages[0].u if pv.stages else None, "{:.1f} m/s"))
        comp = self.doc.project.machine.turbo_type == "C"
        # turbine: the exit Mach limits the design; compressor: the (relative) inlet Mach
        mach = max(((r.mach_in if comp else r.mach_out) for r in pv.rows), default=None)
        self.m_mach.label.setText("Max inlet Mach (rotor rel.)" if comp else "Max exit Mach")
        self.m_mach.set(fmt(mach, "{:.3f}"), theme.ERR if mach and mach > 1 else None)
        if pv.grid:
            over = pv.grid_limits and any(d > m for d, m in zip(pv.grid, pv.grid_limits))
            self.m_grid.set(f"{'≈ ' if pv.grid_estimated else ''}{pv.grid[0]}×{pv.grid[1]}×{pv.grid[2]}",
                            theme.ERR if over else None,
                            f"Executable limits: {pv.grid_limits}" if pv.grid_limits else "")
        else:
            self.m_grid.set("—")
        self._fill_issues(pv)
        self._fill_table(pv)
        self.stage_sel.setMaximum(max(1, len(pv.stages)))
        self._draw_triangles()
        diagrams.meridional_sketch(self.mer_plot.figure, pv, self.doc.project)
        self.mer_plot.draw()
        self.issues_changed.emit(pv.issues)
        self.preview_ready.emit(pv)

    def _fill_issues(self, pv: Preview):
        self.issues.clear()
        if not pv.issues:
            it = QtWidgets.QListWidgetItem("✔  No problems found")
            it.setForeground(QtGui.QColor(theme.OK))
            self.issues.addItem(it)
            self._fit_issues()
            return
        order = {"error": 0, "warning": 1, "info": 2}
        for i in sorted(pv.issues, key=lambda i: order[i.level]):
            where = f"{i.field}: " if i.field else ""
            it = QtWidgets.QListWidgetItem(f"{LEVEL_ICON[i.level]}  {where}{i.message}")
            it.setForeground(QtGui.QColor(LEVEL_COLOR[i.level]))
            it.setData(QtCore.Qt.UserRole, i.field)
            self.issues.addItem(it)
        self._fit_issues()

    def _fit_issues(self):
        """Height for the wrapped messages (up to ~6 lines, then it scrolls)."""
        self.issues.doItemsLayout()
        h = sum(self.issues.visualItemRect(self.issues.item(k)).height() for k in range(self.issues.count()))
        self.issues.setFixedHeight(max(34, min(h, 150)) + 8)

    def resizeEvent(self, e):  # noqa: N802 - the wrapping changes with the width
        super().resizeEvent(e)
        QtCore.QTimer.singleShot(0, self._fit_issues)

    def _fill_table(self, pv: Preview):
        comp = self.doc.project.machine.turbo_type == "C"
        cols = ["Stage", "Row", "Type", "Angle in [°]", "Angle out [°]", "Mach in", "Mach out",
                "Span LE [mm]", "Span TE [mm]", "Aspect h/c", "r hub [m]", "r tip [m]", "Blades"]
        if comp:
            cols.append("de Haller")
        self.table.setColumnCount(len(cols))
        self.table.setHorizontalHeaderLabels(cols)
        self.table.setRowCount(len(pv.rows))
        for k, r in enumerate(pv.rows):
            vals = [r.stage, r.row, r.kind, f"{r.angle_in:.2f}", f"{r.angle_out:.2f}", f"{r.mach_in:.3f}",
                    f"{r.mach_out:.3f}", f"{1000 * r.span_le:.1f}", f"{1000 * r.span_te:.1f}",
                    f"{r.aspect:.2f}", f"{r.r_hub:.4f}", f"{r.r_tip:.4f}", r.n_blades or "—"]
            if comp:
                vals.append(f"{de_haller(r):.3f}")
            for c, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(str(v))
                it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter if c > 2 else
                                    QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter)
                if (c == 6 and r.mach_out > 1 and not comp) or (c == 5 and r.mach_in > 1 and comp) \
                        or (c == 13 and de_haller(r) < DE_HALLER_MIN):
                    it.setForeground(QtGui.QColor(theme.ERR))
                self.table.setItem(k, c, it)
        self.table.resizeColumnsToContents()

    def _draw_triangles(self):
        pv = self.pv
        st = pv.stages[self.stage_sel.value() - 1] if pv and pv.stages and \
            self.stage_sel.value() <= len(pv.stages) else None
        diagrams.velocity_triangles(self.tri_plot.figure, st, self.doc.project.machine.turbo_type)
        self.tri_plot.draw()
