"""Batch study, right side: the cases (planned, running, finished), overall progress,
convergence of the selected case and a quick plot of the results."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets

from multall_tool.monitor import CaseMonitor, format_duration

from .. import diagrams, theme
from .. import study as S
from ..widgets.common import Metric, PlotWidget, button, muted
from ..widgets.param_form import Combo

STATUS_TEXT = {"planned": "planned", "queued": "queued", "running": "running", "converged": "converged",
               "stable": "stable", "not_converged": "not converged", "stopped": "stopped", "failed": "failed",
               "incomplete": "incomplete"}
FINAL = {"converged", "stable", "not_converged", "stopped", "failed"}
GOOD = {"converged", "stable"}

METRICS = [("eta_tt", "η tt"), ("eta_ts", "η ts"), ("eta_poly", "η poly"), ("power_kw", "Power [kW]"),
           ("pressure_ratio", "PR"), ("mass_flow", "ṁ [kg/s]"), ("t0_out", "T0 exit [K]"),
           ("steps", "Steps"), ("wall_time_s", "Time [s]")]


class CaseRow:
    __slots__ = ("idx", "name", "params", "check", "check_level", "check_tip", "power1d", "status",
                 "progress", "result", "folder", "_mtime")

    def __init__(self, idx: int, name: str, params: Dict, folder: Path):
        self.idx, self.name, self.params, self.folder = idx, name, params, folder
        self.check, self.check_level, self.check_tip = "", "", ""
        self.power1d: Optional[float] = None
        self.status = "planned"
        self.progress: Optional[float] = None
        self.result: Optional[Dict] = None
        self._mtime = None


class CasesModel(QtCore.QAbstractTableModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows: List[CaseRow] = []
        self.pkeys: List[str] = []
        self.show_1d = True

    def set_rows(self, rows: List[CaseRow], pkeys: List[str], show_1d: bool):
        self.beginResetModel()
        self.rows, self.pkeys, self.show_1d = rows, pkeys, show_1d
        self.endResetModel()

    def columns(self) -> List[str]:
        cols = ["#"] + [S.short_label(k) for k in self.pkeys]
        if self.show_1d:
            cols += ["P 1D [MW]"]
        return cols + ["Check", "Status", "η tt", "Power [MW]", "PR", "Steps", "Time", "Message"]

    def rowCount(self, parent=QtCore.QModelIndex()):  # noqa: N802
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QtCore.QModelIndex()):  # noqa: N802
        return 0 if parent.isValid() else len(self.columns())

    def headerData(self, s, o, role=QtCore.Qt.DisplayRole):  # noqa: N802
        if o == QtCore.Qt.Horizontal and role == QtCore.Qt.DisplayRole:
            return self.columns()[s]
        if o == QtCore.Qt.Horizontal and role == QtCore.Qt.ToolTipRole:
            k = s - 1
            if 0 <= k < len(self.pkeys):
                return self.pkeys[k]
        return None

    def _cell(self, r: CaseRow, c: int):
        """(display text, sort value)"""
        np_ = len(self.pkeys)
        if c == 0:
            return str(r.idx), r.idx
        if c <= np_:
            k = self.pkeys[c - 1]
            v = r.params.get(k)
            return S.fmt_param(k, v), (v if isinstance(v, (int, float)) else -1e300)
        c -= np_ + 1
        if not self.show_1d:
            c += 1
        res = r.result or {}
        if c == 0:
            return ("—" if r.power1d is None else f"{r.power1d / 1000:.3f}"), (r.power1d or -1e300)
        if c == 1:
            return r.check, {"error": 2, "warning": 1}.get(r.check_level, 0)
        if c == 2:
            txt = STATUS_TEXT.get(r.status, r.status)
            if r.status == "running" and r.progress is not None:
                txt += f" {100 * r.progress:.0f} %"
            return txt, r.status
        num = lambda k: res.get(k) if isinstance(res.get(k), (int, float)) else None
        if c == 3:
            v = num("eta_tt")
            return ("" if v is None else f"{v:.4f}"), (v if v is not None else -1e300)
        if c == 4:
            v = num("power_kw")
            return ("" if v is None else f"{v / 1000:.3f}"), (v if v is not None else -1e300)
        if c == 5:
            v = num("pressure_ratio")
            return ("" if v is None else f"{v:.3f}"), (v if v is not None else -1e300)
        if c == 6:
            v = num("steps")
            return ("" if v is None else str(int(v))), (v if v is not None else -1)
        if c == 7:
            v = num("wall_time_s")
            return ("" if v is None else format_duration(v)), (v if v is not None else -1)
        if c == 8:
            m = res.get("message", "")
            return m, m
        return "", ""

    def data(self, idx, role=QtCore.Qt.DisplayRole):
        if not idx.isValid():
            return None
        r = self.rows[idx.row()]
        c = idx.column()
        if role == QtCore.Qt.DisplayRole:
            return self._cell(r, c)[0]
        if role == QtCore.Qt.UserRole:
            return self._cell(r, c)[1]
        if role == QtCore.Qt.UserRole + 1:
            return r
        status_col = len(self.pkeys) + (3 if self.show_1d else 2)
        check_col = status_col - 1
        if role == QtCore.Qt.ForegroundRole:
            if c == status_col:
                return QtGui.QColor(theme.STATUS_COLORS.get(r.status, theme.MUTED))
            if c == check_col and r.check_level:
                return QtGui.QColor({"error": theme.ERR, "warning": theme.WARN}.get(r.check_level, theme.MUTED))
        if role == QtCore.Qt.FontRole and c == status_col:
            f = QtGui.QFont()
            f.setBold(r.status in FINAL or r.status == "running")
            return f
        if role == QtCore.Qt.ToolTipRole:
            if c == check_col:
                return r.check_tip or None
            if r.result and r.result.get("message"):
                return f"{r.name}\n{r.result['message']}"
            return r.name
        if role == QtCore.Qt.TextAlignmentRole and c != len(self.columns()) - 1:
            return int(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter) if c != status_col \
                else int(QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter)
        return None

    def refresh_rows(self, first: int = 0, last: Optional[int] = None):
        if not self.rows:
            return
        last = len(self.rows) - 1 if last is None else last
        self.dataChanged.emit(self.index(first, 0), self.index(last, self.columnCount() - 1))


class _Proxy(QtCore.QSortFilterProxyModel):
    def lessThan(self, a, b):  # noqa: N802
        va, vb = a.data(QtCore.Qt.UserRole), b.data(QtCore.Qt.UserRole)
        try:
            return va < vb
        except TypeError:
            return str(va) < str(vb)


class BatchRunPanel(QtWidgets.QWidget):
    run_clicked = QtCore.Signal()
    stop_clicked = QtCore.Signal()
    continue_clicked = QtCore.Signal(int)
    open_case = QtCore.Signal(str)          # show the results of a case
    explore = QtCore.Signal()               # open the study in the Explore page
    use_as_base = QtCore.Signal(str)        # case folder

    def __init__(self, parent=None):
        super().__init__(parent)
        self.folder: Optional[Path] = None
        self.kind = "grid"
        self._mon: Optional[CaseMonitor] = None
        self._mon_case: Optional[str] = None
        self._last_draw = 0.0
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(9)

        bar = QtWidgets.QHBoxLayout()
        self.btn_run = button("▶  Run study", "primary")
        self.btn_stop = button("■  Stop", "danger", "Clean stop of the running cases; the finished ones are kept")
        self.btn_cont = button("Continue unconverged",
                               tip="Run again the cases not finished yet; the not converged or stopped ones "
                                   "restart from their last solution for the given number of steps")
        self.cont_steps = QtWidgets.QSpinBox()
        self.cont_steps.setRange(100, 100000)
        self.cont_steps.setSingleStep(500)
        self.cont_steps.setValue(2000)
        self.cont_steps.setSuffix("  steps")
        self.btn_run.clicked.connect(self.run_clicked)
        self.btn_stop.clicked.connect(self.stop_clicked)
        self.btn_cont.clicked.connect(lambda: self.continue_clicked.emit(self.cont_steps.value()))
        for w in (self.btn_run, self.btn_stop):
            bar.addWidget(w)
        bar.addSpacing(16)
        bar.addWidget(self.btn_cont)
        bar.addWidget(self.cont_steps)
        bar.addStretch(1)
        self.btn_explore = button("Explore results", tip="Statistics, sensitivity, maps and filters of this "
                                                         "study (Explore page)")
        self.btn_explore.clicked.connect(self.explore)
        bar.addWidget(self.btn_explore)
        self.btn_dir = button("Open folder")
        self.btn_dir.clicked.connect(self._open_folder)
        bar.addWidget(self.btn_dir)
        lay.addLayout(bar)

        self.state = QtWidgets.QLabel("Idle")
        self.state.setObjectName("h2")
        lay.addWidget(self.state)
        self.progress = QtWidgets.QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setTextVisible(False)
        lay.addWidget(self.progress)
        grid = QtWidgets.QHBoxLayout()
        grid.setSpacing(8)
        self.m_cases = Metric("Cases finished")
        self.m_good = Metric("Converged / stable")
        self.m_bad = Metric("Not converged / stopped")
        self.m_fail = Metric("Failed")
        self.m_time = Metric("Elapsed")
        self.m_left = Metric("Time remaining")
        for m in (self.m_cases, self.m_good, self.m_bad, self.m_fail, self.m_time, self.m_left):
            grid.addWidget(m)
        lay.addLayout(grid)

        split = QtWidgets.QSplitter(QtCore.Qt.Vertical)
        top = QtWidgets.QWidget()
        tl = QtWidgets.QVBoxLayout(top)
        tl.setContentsMargins(0, 0, 0, 0)
        self.model = CasesModel(self)
        self.proxy = _Proxy(self)
        self.proxy.setSourceModel(self.model)
        self.table = QtWidgets.QTableView()
        self.table.setModel(self.proxy)
        self.table.setSortingEnabled(True)
        self.table.sortByColumn(0, QtCore.Qt.AscendingOrder)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(24)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setAlternatingRowColors(True)
        self.table.selectionModel().currentRowChanged.connect(lambda *_: self._select())
        self.table.doubleClicked.connect(lambda *_: self._open_selected())
        self.table.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._menu)
        tl.addWidget(self.table, 1)
        brow = QtWidgets.QHBoxLayout()
        self.btn_view = button("Case results…", tip="Figures, stage table and exports of the selected case")
        self.btn_base = button("Use as base design", tip="Copy the inputs of the selected case to the base "
                                                         "design (Single design page)")
        self.btn_csv = button("Export CSV…")
        self.btn_xlsx = button("Export Excel…")
        self.btn_view.clicked.connect(self._open_selected)
        self.btn_base.clicked.connect(lambda: self._sel() and self.use_as_base.emit(str(self._sel().folder)))
        self.btn_csv.clicked.connect(lambda: self.export("csv"))
        self.btn_xlsx.clicked.connect(lambda: self.export("xlsx"))
        for b in (self.btn_view, self.btn_base):
            brow.addWidget(b)
        brow.addStretch(1)
        self.count = muted("")
        brow.addWidget(self.count)
        brow.addSpacing(10)
        for b in (self.btn_csv, self.btn_xlsx):
            brow.addWidget(b)
        tl.addLayout(brow)
        split.addWidget(top)

        self.tabs = QtWidgets.QTabWidget()
        conv = QtWidgets.QWidget()
        cl = QtWidgets.QVBoxLayout(conv)
        cl.setContentsMargins(4, 4, 4, 4)
        self.conv_title = muted("Select a case to see its convergence.")
        cl.addWidget(self.conv_title)
        self.conv = PlotWidget()
        cl.addWidget(self.conv, 1)
        self.tabs.addTab(conv, "Case convergence")

        qp = QtWidgets.QWidget()
        ql = QtWidgets.QVBoxLayout(qp)
        ql.setContentsMargins(4, 4, 4, 4)
        qrow = QtWidgets.QHBoxLayout()
        self.qx, self.qy, self.qg = Combo(), Combo(), Combo()
        for lab, w in (("x", self.qx), ("y", self.qy), ("one line per", self.qg)):
            qrow.addWidget(QtWidgets.QLabel(lab))
            qrow.addWidget(w)
        qrow.addStretch(1)
        ql.addLayout(qrow)
        self.qplot = PlotWidget(toolbar=True)
        ql.addWidget(self.qplot, 1)
        ql.addWidget(muted("Filled markers: converged or stable. Hollow: not converged or stopped. "
                           "Failed cases are not drawn. Full statistics come in the results explorer."))
        for w in (self.qx, self.qy, self.qg):
            w.currentIndexChanged.connect(self.draw_quick)
        self.tabs.addTab(qp, "Quick plot")
        self.tabs.currentChanged.connect(lambda i: i == 1 and self.draw_quick())
        split.addWidget(self.tabs)
        split.setSizes([420, 330])
        lay.addWidget(split, 1)
        self.set_running(False)

    # ------------------------------------------------------------- cases
    def set_cases(self, rows: List[CaseRow], pkeys: List[str], kind: str, folder: Path):
        sel = self._sel().name if self._sel() else None
        self.kind, self.folder = kind, folder
        self.model.set_rows(rows, pkeys, show_1d=kind != "offdesign")
        self.table.resizeColumnsToContents()
        for c in range(self.model.columnCount()):
            self.table.setColumnWidth(c, min(self.table.columnWidth(c) + 10, 260))
        self._fill_quick_combos(pkeys)
        if sel:
            self.select_case(sel)
        self.update_status()

    def _fill_quick_combos(self, pkeys: List[str]):
        def fill(combo, items, keep):
            combo.blockSignals(True)
            cur = combo.currentData() or keep
            combo.clear()
            for k, lab in items:
                combo.addItem(lab, k)
            i = combo.findData(cur)
            combo.setCurrentIndex(i if i >= 0 else 0)
            combo.blockSignals(False)
        pitems = [("p:" + k, S.short_label(k)) for k in pkeys]
        mitems = [("m:" + k, lab) for k, lab in METRICS]
        fill(self.qx, pitems + mitems, pitems[0][0] if pitems else "m:power_kw")
        fill(self.qy, mitems, "m:eta_tt")
        fill(self.qg, [("", "—")] + pitems, pitems[1][0] if len(pitems) > 1 and self.kind != "sample" else "")

    def update_status(self, job_info=None):
        rows = self.model.rows
        fin = [r for r in rows if r.status in FINAL]
        good = sum(r.status in GOOD for r in rows)
        bad = sum(r.status in ("not_converged", "stopped") for r in rows)
        fail = sum(r.status == "failed" for r in rows)
        n = len(rows)
        self.m_cases.set(f"{len(fin)} / {n}")
        self.m_good.set(str(good), theme.OK if good else None)
        self.m_bad.set(str(bad), theme.WARN if bad else None)
        self.m_fail.set(str(fail), theme.ERR if fail else None)
        self.count.setText(f"{n} cases")
        if job_info is None:
            self.progress.setValue(int(1000 * len(fin) / n) if n else 0)
            self.m_time.set("—")
            self.m_left.set("—")

    # -------------------------------------------------------- running state
    def set_running(self, on: bool, can_run: bool = True):
        self.btn_run.setEnabled(not on and can_run)
        self.btn_cont.setEnabled(not on and can_run)
        self.cont_steps.setEnabled(not on)
        self.btn_stop.setEnabled(on)
        self.btn_base.setEnabled(self.kind != "offdesign")

    def show_job(self, info, running_names: Dict[str, float]):
        self.progress.setValue(int(1000 * info.progress))
        self.m_time.set(format_duration(info.elapsed_s) if info.elapsed_s else "—")
        self.m_left.set(format_duration(info.remaining_s) if info.remaining_s is not None
                        and info.status == "running" else "—")
        if info.status == "queued":
            self.state.setText("Queued: waiting for the running job to finish")
        elif info.status == "running":
            self.state.setText(f"Running — {len(running_names)} case(s) computing")

    # ------------------------------------------------------------ selection
    def _sel(self) -> Optional[CaseRow]:
        idx = self.table.currentIndex()
        if not idx.isValid():
            return None
        return self.proxy.data(idx, QtCore.Qt.UserRole + 1)

    def select_case(self, name: str):
        for i, r in enumerate(self.model.rows):
            if r.name == name:
                pidx = self.proxy.mapFromSource(self.model.index(i, 0))
                self.table.setCurrentIndex(pidx)
                self.table.scrollTo(pidx)
                return

    def _select(self):
        r = self._sel()
        has = r is not None and r.result is not None
        self.btn_view.setEnabled(r is not None and (r.folder / "result.json").exists())
        self.btn_base.setEnabled(r is not None and self.kind != "offdesign" and (r.folder / "project.json").exists())
        self._mon, self._mon_case = None, None
        self._last_draw = 0
        self.update_convergence(force=True)
        del has

    def update_convergence(self, force: bool = False):
        r = self._sel()
        if r is None or not (r.folder / "stage.log").exists():
            self.conv_title.setText("Select a case to see its convergence." if r is None
                                    else f"{r.name}: no time steps yet")
            if force:
                if r is None:                     # nothing selected: blank, not three squashed empty axes
                    self.conv.figure.clear()
                else:
                    diagrams.live_convergence(self.conv.figure, np.empty((0, 5)), np.empty((0, 3)), None, None)
                self.conv.draw()
            return
        if self._mon is None or self._mon_case != r.name:
            self._mon, self._mon_case = CaseMonitor(r.folder), r.name
        if not force and r.status != "running":
            return
        if not force and time.time() - self._last_draw < 2:
            return
        s = self._mon.poll()
        total = s.total_steps or s.nsteps_max
        self.conv_title.setText(f"{r.name}  —  step {s.step}" + (f" / {total}" if total else "")
                                + (f",  η_tt {s.eta_tt:.4f}" if s.eta_tt is not None else ""))
        diagrams.live_convergence(self.conv.figure, s.hist, s.eta, s.conlim, total)
        self.conv.draw()
        self._last_draw = time.time()

    def _menu(self, pos):
        r = self._sel()
        if r is None:
            return
        m = QtWidgets.QMenu(self)
        a = m.addAction("Case results…", self._open_selected)
        a.setEnabled((r.folder / "result.json").exists())
        b = m.addAction("Use as base design", lambda: self.use_as_base.emit(str(r.folder)))
        b.setEnabled(self.kind != "offdesign" and (r.folder / "project.json").exists())
        m.addAction("Open case folder", lambda: r.folder.exists() and QtGui.QDesktopServices.openUrl(
            QtCore.QUrl.fromLocalFile(str(r.folder))))
        m.addAction("Copy case name", lambda: QtWidgets.QApplication.clipboard().setText(r.name))
        m.exec(self.table.viewport().mapToGlobal(pos))

    def _open_selected(self):
        r = self._sel()
        if r is not None and (r.folder / "result.json").exists():
            self.open_case.emit(str(r.folder))

    def _open_folder(self):
        if self.folder is not None and self.folder.exists():
            QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(str(self.folder)))
        else:
            QtWidgets.QMessageBox.information(self, "No folder yet", "The study folder is created when it is run "
                                                                     "or saved.")

    # ---------------------------------------------------------- quick plot
    def draw_quick(self, *_):
        if self.tabs.currentIndex() != 1:
            return
        fig = self.qplot.figure
        fig.clear()
        ax = fig.subplots()
        xk, yk, gk = self.qx.currentData(), self.qy.currentData(), self.qg.currentData()
        rows = [r for r in self.model.rows if r.result and r.status in FINAL and r.status != "failed"]
        if not rows or not xk or not yk:
            ax.text(0.5, 0.5, "No finished cases yet", ha="center", va="center", transform=ax.transAxes,
                    color=theme.MUTED)
            ax.set_axis_off()
            self.qplot.draw()
            return

        def val(r, k):
            src, key = k.split(":", 1)
            v = r.params.get(key) if src == "p" else r.result.get(key)
            return float(v) if isinstance(v, (int, float)) else np.nan
        groups: Dict = {}
        for r in rows:
            g = r.params.get(gk[2:]) if gk else None
            groups.setdefault(g, []).append(r)
        for i, (g, rs) in enumerate(sorted(groups.items(), key=lambda t: (t[0] is None, t[0]))):
            rs = sorted(rs, key=lambda r: val(r, xk))
            x = np.array([val(r, xk) for r in rs])
            y = np.array([val(r, yk) for r in rs])
            ok = np.array([r.status in GOOD for r in rs])
            col = theme.SERIES[i % len(theme.SERIES)]
            lab = None if g is None else f"{S.short_label(gk[2:])} = {S.fmt_param(gk[2:], g)}"
            if gk and len(rs) > 1:
                ax.plot(x, y, "-", color=col, lw=1.2, alpha=.8)
            ax.plot(x[ok], y[ok], "o", color=col, ms=6, label=lab)
            if (~ok).any():
                ax.plot(x[~ok], y[~ok], "o", mfc="white", mec=col, ms=6, mew=1.5)
        ax.set_xlabel(self.qx.currentText())
        ax.set_ylabel(self.qy.currentText())
        ax.grid(True, alpha=.4)
        if gk and len(groups) > 1:
            ax.legend(fontsize=8.5)
        self.qplot.draw()

    # -------------------------------------------------------------- export
    def results(self) -> List[Dict]:
        out = []
        for r in self.model.rows:
            if r.result:
                d = dict(r.result)
                d["case"] = r.name
                d["params"] = dict(r.params)
                out.append(d)
        return out

    def export(self, fmt: str):
        res = self.results()
        if not res:
            QtWidgets.QMessageBox.information(self, "Nothing to export", "No case has results yet.")
            return
        start = str((self.folder or Path.home()) / f"results.{fmt}")
        filt = "CSV (*.csv)" if fmt == "csv" else "Excel workbook (*.xlsx)"
        p, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Export results", start, filt)
        if not p:
            return
        try:
            if fmt == "csv":
                from multall_tool.sweeps import write_csv
                write_csv(res, Path(p))
            else:
                write_xlsx(res, Path(p), self.model.pkeys, self.folder)
        except Exception as e:  # noqa: BLE001
            QtWidgets.QMessageBox.warning(self, "Export failed", f"{type(e).__name__}: {e}")
            return
        QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(str(Path(p).parent)))


def write_xlsx(results: List[Dict], path: Path, pkeys: List[str], folder: Optional[Path]) -> None:
    """Results sheet (filters, frozen header) and the study definition."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from multall_tool.sweeps import CSV_COLS
    wb = Workbook()
    ws = wb.active
    ws.title = "Results"
    head = ["case"] + pkeys + CSV_COLS[1:]
    ws.append(head)
    for c in ws[1]:
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor="EEF2F6")
    for r in sorted(results, key=lambda x: x["case"]):
        ws.append([r["case"]] + [r["params"].get(k) for k in pkeys] + [r.get(c) for c in CSV_COLS[1:]])
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = ws.dimensions
    for col in ws.columns:
        w = max(len(str(c.value)) if c.value is not None else 0 for c in col[:200])
        ws.column_dimensions[col[0].column_letter].width = min(max(9, w + 2), 48)
    if folder is not None and (folder / "sweep.json").exists():
        ws2 = wb.create_sheet("Study")
        d = json.loads((folder / "sweep.json").read_text(encoding="utf-8"))
        for k, v in d.items():
            ws2.append([k, json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v])
        ws2.column_dimensions["A"].width = 22
        ws2.column_dimensions["B"].width = 90
    wb.save(path)
