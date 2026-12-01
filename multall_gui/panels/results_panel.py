"""Results tab: convergence verdict, performance, per-stage table, figure gallery, exports."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional

from matplotlib.figure import Figure
from PySide6 import QtCore, QtGui, QtWidgets

from .. import theme
from ..document import ProjectDocument
from ..widgets.common import Banner, Metric, PlotWidget, Task, button, muted, run_task

STATUS_TITLE = {"converged": "Converged", "stable": "Stable (step limit reached, solution settled)",
                "not_converged": "Not converged", "stopped": "Stopped before converging", "failed": "Failed"}


def _make_figures(case: str, progress=None) -> List:
    from multall_tool.post import iter_figures
    out = []
    for key, title, fig in iter_figures(case):
        out.append((key, title, fig))
        if progress:
            progress(title)
    return out


def _export(case: str, what: str) -> str:
    from multall_tool.post import postprocess
    res = postprocess(case, figs=what == "png", vts=what == "vts", mat=what == "mat")
    if what == "png":
        return str(Path(case) / "figs")
    return str(res[what])


class ResultsPanel(QtWidgets.QWidget):
    def __init__(self, doc: ProjectDocument, parent=None, follow_doc: bool = True):
        """follow_doc: show the case of the open project and follow its changes (Single
        design); False for a fixed case (the case-results window of a batch study)."""
        super().__init__(parent)
        self.doc = doc
        self.case: Optional[Path] = None
        self.figs: Dict[str, Figure] = {}
        self._task: Optional[Task] = None

        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(10)
        self.banner = Banner()
        lay.addWidget(self.banner)
        self.empty = muted("No results yet for this case. Run it from the Run tab.")
        lay.addWidget(self.empty)

        self.body = QtWidgets.QWidget()
        bl = QtWidgets.QVBoxLayout(self.body)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(10)
        grid = QtWidgets.QGridLayout()
        grid.setSpacing(8)
        self.metrics = {k: Metric(lab) for k, lab in (
            ("eta_tt", "η total-to-total"), ("eta_ts", "η total-to-static"), ("eta_poly", "η polytropic"),
            ("pressure_ratio", "Total pressure ratio"), ("power_kw", "Power"), ("mass_flow", "Mass flow"),
            ("t0_out", "Exit total temperature"), ("steps", "Time steps"))}
        for k, m in enumerate(self.metrics.values()):
            grid.addWidget(m, k // 4, k % 4)
        bl.addLayout(grid)

        split = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        left = QtWidgets.QWidget()
        ll = QtWidgets.QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        self.stage_table = QtWidgets.QTableWidget()
        self.stage_table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.stage_table.verticalHeader().hide()
        self.stage_table.setMaximumHeight(150)
        ll.addWidget(QtWidgets.QLabel("Stages"))
        ll.addWidget(self.stage_table)
        ll.addWidget(QtWidgets.QLabel("Figures"))
        self.fig_list = QtWidgets.QListWidget()
        self.fig_list.currentRowChanged.connect(self._show_fig)
        ll.addWidget(self.fig_list, 1)
        self.btn_figs = button("Generate figures", "primary")
        self.btn_figs.clicked.connect(self.generate)
        ll.addWidget(self.btn_figs)
        exp = QtWidgets.QGridLayout()
        self.btn_png = button("Save PNGs", tip="All figures to <case>/figs, plus medias.json")
        self.btn_vts = button("ParaView .vts", tip="3D flow field for ParaView")
        self.btn_mat = button("Matlab .mat", tip="Export compatible with the TFG Matlab scripts")
        self.btn_dir = button("Open folder")
        for k, (b, w) in enumerate(((self.btn_png, "png"), (self.btn_vts, "vts"), (self.btn_mat, "mat"))):
            b.clicked.connect(lambda _=False, w=w: self.export(w))
            exp.addWidget(b, k // 2, k % 2)
        self.btn_dir.clicked.connect(self.open_folder)
        exp.addWidget(self.btn_dir, 1, 1)
        ll.addLayout(exp)
        left.setMinimumWidth(240)
        split.addWidget(left)
        self.plot = PlotWidget(toolbar=True)
        split.addWidget(self.plot)
        split.setStretchFactor(1, 1)
        split.setSizes([280, 800])
        bl.addWidget(split, 1)
        self.status = muted("")
        bl.addWidget(self.status)
        lay.addWidget(self.body, 1)

        if follow_doc:
            doc.loaded.connect(self.load)
            doc.changed.connect(lambda p: p == "name" and self.load())
            self.load()

    # ---------------------------------------------------------------- data
    def load(self, case: Optional[str] = None):
        self.case = Path(case) if case else self.doc.case_dir
        self.figs.clear()
        self.fig_list.clear()
        self.plot.figure.clear()
        self.plot.draw()
        rj = self.case / "result.json"
        if not rj.exists():
            self.banner.hide()
            self.empty.show()
            self.body.hide()
            return
        r = json.loads(rj.read_text(encoding="utf-8"))
        r = self._reassess(r)
        self.empty.hide()
        self.body.show()
        st = r.get("status", "failed")
        self.banner.show_message(STATUS_TITLE.get(st, st), r.get("message", ""),
                                 theme.STATUS_COLORS.get(st, theme.MUTED))
        f = lambda k, fmt: (fmt.format(r[k]) if r.get(k) is not None else "—")
        self.metrics["eta_tt"].set(f("eta_tt", "{:.4f}"))
        self.metrics["eta_ts"].set(f("eta_ts", "{:.4f}"))
        self.metrics["eta_poly"].set(f("eta_poly", "{:.4f}"))
        self.metrics["pressure_ratio"].set(f("pressure_ratio", "{:.3f}"))
        pw = r.get("power_kw")
        absorbed = pw is not None and pw < 0          # Multall: negative output = compressor
        self.metrics["power_kw"].label.setText("Power absorbed" if absorbed else "Power")
        self.metrics["power_kw"].set(f"{abs(pw) / 1000:.3f} MW" if pw is not None else "—",
                                     tip="Multall's OVERALL POWER OUTPUT is negative in a compressor"
                                     if absorbed else "")
        design = None
        try:
            design = json.loads((self.case / "project.json").read_text(encoding="utf-8"))["machine"]["mass_flow"]
        except Exception:  # noqa: BLE001 - old cases without project.json
            pass
        mf = r.get("mass_flow")
        off = mf is not None and design and abs(mf / design - 1) > 0.05
        self.metrics["mass_flow"].label.setText(f"Mass flow (design {design:g} kg/s)" if off else "Mass flow")
        self.metrics["mass_flow"].set(f("mass_flow", "{:.3f} kg/s"), theme.WARN if off else None,
                                      "Multall sets the mass flow from the exit static pressure that Stagen writes "
                                      "for the design point. A difference of more than 5 % means the machine is "
                                      "not running at its design point (e.g. diffusion too high in a compressor, "
                                      "see the de Haller numbers in Preview)." if off else "")
        self.metrics["t0_out"].set(f("t0_out", "{:.1f} K"))
        self.metrics["steps"].set(f"{r.get('steps', '—')} / {r.get('nsteps_max', '—')}")
        n = len(r.get("stage_eta_tt") or [])
        sign = -1 if (r.get("power_kw") or 0) < 0 else 1          # compressor: show the work absorbed
        cols = ["Stage", "η tt", "Work in [kW]" if sign < 0 else "Work [kW]", "Reaction"]
        self.stage_table.setColumnCount(len(cols))
        self.stage_table.setHorizontalHeaderLabels(cols)
        self.stage_table.setRowCount(n)
        for i in range(n):
            wk = r["stage_work_kw"][i]
            vals = [i + 1, r["stage_eta_tt"][i], None if wk is None else sign * wk, r["stage_reaction"][i]]
            for c, v in enumerate(vals):
                txt = str(v) if c == 0 else ("—" if v is None else f"{v:.4f}" if c != 2 else f"{v:.1f}")
                it = QtWidgets.QTableWidgetItem(txt)
                it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.stage_table.setItem(i, c, it)
        self.stage_table.resizeColumnsToContents()
        has_flow = (self.case / "flow_out").exists() and (self.case / "grid_out").exists()
        for b in (self.btn_figs, self.btn_png, self.btn_vts, self.btn_mat):
            b.setEnabled(has_flow)
        self.status.setText(str(self.case))

    def _reassess(self, r: dict) -> dict:
        """Re-read the logs with the current convergence criteria (and message
        language), keeping the stored case name, parameters and wall time."""
        if r.get("status") == "failed" or not (self.case / "multall.log").exists():
            return r
        try:
            from dataclasses import asdict
            from multall_tool.results import collect_results
            fresh = asdict(collect_results(self.case, self.doc.project.solver))
        except Exception:  # noqa: BLE001 - keep what was stored
            return r
        for k in ("case", "params", "wall_time_s"):
            fresh[k] = r.get(k, fresh.get(k))
        tail = r.get("message", "")
        if "[continued" in tail:
            fresh["message"] += tail[tail.index(" [continued"):]
        return fresh

    # ------------------------------------------------------------- figures
    def generate(self):
        if self.case is None:
            return
        self.btn_figs.setEnabled(False)
        self.btn_figs.setText("Generating…")
        self.fig_list.clear()
        self.figs.clear()
        self._task = run_task(Task(_make_figures, str(self.case), with_progress=True))
        self._task.signals.progress.connect(lambda t: self.status.setText(f"Generating: {t}…"))
        self._task.signals.done.connect(self._figs_done)
        self._task.signals.failed.connect(self._failed)

    def _figs_done(self, items):
        self.btn_figs.setEnabled(True)
        self.btn_figs.setText("Regenerate figures")
        for key, title, fig in items:
            self.figs[key] = fig
            it = QtWidgets.QListWidgetItem(title)
            it.setData(QtCore.Qt.UserRole, key)
            self.fig_list.addItem(it)
        self.status.setText(f"{len(items)} figures — {self.case}")
        if items:
            self.fig_list.setCurrentRow(0)

    def _show_fig(self, row: int):
        if row < 0:
            return
        key = self.fig_list.item(row).data(QtCore.Qt.UserRole)
        fig = self.figs.get(key)
        if fig is not None:
            self.plot.set_figure(fig)

    def _failed(self, msg: str):
        self.btn_figs.setEnabled(True)
        self.btn_figs.setText("Generate figures")
        for b in (self.btn_png, self.btn_vts, self.btn_mat):
            b.setEnabled(True)
        self.status.setText("Failed")
        QtWidgets.QMessageBox.warning(self, "Post-processing failed", msg)

    # -------------------------------------------------------------- export
    def export(self, what: str):
        if self.case is None:
            return
        btn = {"png": self.btn_png, "vts": self.btn_vts, "mat": self.btn_mat}[what]
        btn.setEnabled(False)
        self.status.setText(f"Exporting {what}…")
        self._task = run_task(Task(_export, str(self.case), what))

        def done(path, btn=btn):
            btn.setEnabled(True)
            self.status.setText(f"Written: {path}")
        self._task.signals.done.connect(done)
        self._task.signals.failed.connect(self._failed)

    def open_folder(self):
        if self.case is not None and self.case.exists():
            QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(str(self.case)))
