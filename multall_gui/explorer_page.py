"""Explore page: results of a batch study — table, plots, statistics and sensitivity.

All the numbers and figures come from multall_tool.explore, so the same analysis can be
written from the command line (python -m multall_tool explore runs/<study>).
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from PySide6 import QtCore, QtGui, QtWidgets

from multall_tool import explore as X

from . import study as S
from . import theme
from .document import ProjectDocument
from .panels.results_panel import ResultsPanel
from .widgets.common import PlotWidget, Task, button, h2, muted, run_task
from .widgets.param_form import Combo, DSpin

STATUS_TEXT = [("converged", "Converged"), ("stable", "Stable"), ("not_converged", "Not converged"),
               ("stopped", "Stopped"), ("failed", "Failed")]


def _fmt(v) -> str:
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return ""
    if isinstance(v, (int, np.integer)):
        return str(v)
    if isinstance(v, (float, np.floating)):
        if v == 0:
            return "0"
        return f"{v:.5g}"
    return str(v)


class FrameModel(QtCore.QAbstractTableModel):
    """A pandas DataFrame in a QTableView (sortable through _Proxy)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.df = pd.DataFrame()
        self.headers: List[str] = []
        self.index_label = False

    def set_frame(self, df: pd.DataFrame, headers: Optional[List[str]] = None, index_label: bool = False):
        self.beginResetModel()
        self.df = df
        self.index_label = index_label
        self.headers = headers or [str(c) for c in df.columns]
        self.endResetModel()

    def rowCount(self, parent=QtCore.QModelIndex()):  # noqa: N802
        return 0 if parent.isValid() else len(self.df)

    def columnCount(self, parent=QtCore.QModelIndex()):  # noqa: N802
        return 0 if parent.isValid() else len(self.df.columns) + (1 if self.index_label else 0)

    def headerData(self, s, o, role=QtCore.Qt.DisplayRole):  # noqa: N802
        if o == QtCore.Qt.Horizontal and role == QtCore.Qt.DisplayRole:
            if self.index_label:
                return "" if s == 0 else self.headers[s - 1]
            return self.headers[s]
        if o == QtCore.Qt.Horizontal and role == QtCore.Qt.ToolTipRole:
            k = s - (1 if self.index_label else 0)
            if 0 <= k < len(self.df.columns):
                return str(self.df.columns[k])
        return None

    def _value(self, r, c):
        if self.index_label:
            if c == 0:
                return self.df.index[r]
            c -= 1
        return self.df.iat[r, c]

    def data(self, idx, role=QtCore.Qt.DisplayRole):
        if not idx.isValid():
            return None
        v = self._value(idx.row(), idx.column())
        if role == QtCore.Qt.DisplayRole:
            if self.index_label and idx.column() == 0:
                return X.label(str(v))
            return _fmt(v)
        if role == QtCore.Qt.UserRole:
            if isinstance(v, (float, np.floating)) and np.isnan(v):
                return -1e300
            return v.item() if hasattr(v, "item") else v
        if role == QtCore.Qt.TextAlignmentRole:
            return int((QtCore.Qt.AlignRight if isinstance(v, (int, float, np.number)) else QtCore.Qt.AlignLeft)
                       | QtCore.Qt.AlignVCenter)
        if role == QtCore.Qt.ForegroundRole:
            col = self.df.columns[idx.column() - (1 if self.index_label else 0)] \
                if not (self.index_label and idx.column() == 0) else None
            if col == "status":
                return QtGui.QColor(theme.STATUS_COLORS.get(str(v), theme.MUTED))
        if role == QtCore.Qt.ToolTipRole and isinstance(v, str) and len(v) > 30:
            return v
        return None


class _Proxy(QtCore.QSortFilterProxyModel):
    def lessThan(self, a, b):  # noqa: N802
        va, vb = a.data(QtCore.Qt.UserRole), b.data(QtCore.Qt.UserRole)
        try:
            return va < vb
        except TypeError:
            return str(va) < str(vb)


def _table() -> tuple[QtWidgets.QTableView, FrameModel, _Proxy]:
    view = QtWidgets.QTableView()
    model = FrameModel(view)
    proxy = _Proxy(view)
    proxy.setSourceModel(model)
    view.setModel(proxy)
    view.horizontalHeader().setSortIndicator(-1, QtCore.Qt.AscendingOrder)   # keep the original order
    view.setSortingEnabled(True)
    view.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
    view.setAlternatingRowColors(True)
    view.verticalHeader().hide()
    view.verticalHeader().setDefaultSectionSize(23)
    return view, model, proxy


class CheckList(QtWidgets.QListWidget):
    """A list of checkable columns (shown with their readable labels)."""
    changed = QtCore.Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.itemChanged.connect(lambda *_: self.changed.emit())

    def set_items(self, keys: List[str], checked: List[str]):
        self.blockSignals(True)
        self.clear()
        for k in keys:
            it = QtWidgets.QListWidgetItem(X.label(k))
            it.setData(QtCore.Qt.UserRole, k)
            it.setToolTip(k)
            it.setFlags(it.flags() | QtCore.Qt.ItemIsUserCheckable)
            it.setCheckState(QtCore.Qt.Checked if k in checked else QtCore.Qt.Unchecked)
            self.addItem(it)
        self.blockSignals(False)

    def checked(self) -> List[str]:
        return [self.item(i).data(QtCore.Qt.UserRole) for i in range(self.count())
                if self.item(i).checkState() == QtCore.Qt.Checked]

    def keys(self) -> List[str]:
        return [self.item(i).data(QtCore.Qt.UserRole) for i in range(self.count())]


def _fill(combo: QtWidgets.QComboBox, keys: List[str], keep: Optional[str], none: Optional[str] = None,
          force: bool = False):
    """Fill with column keys; keep the current choice unless 'force' (then 'keep' wins)."""
    combo.blockSignals(True)
    cur = combo.currentData() if combo.count() and not force else None
    combo.clear()
    if none is not None:
        combo.addItem(none, "")
    for k in keys:
        combo.addItem(X.label(k), k)
        combo.setItemData(combo.count() - 1, k, QtCore.Qt.ToolTipRole)
    for want in (cur, keep):
        i = combo.findData(want) if want is not None else -1
        if i >= 0:
            combo.setCurrentIndex(i)
            break
    combo.blockSignals(False)


class ExplorerPage(QtWidgets.QWidget):
    def __init__(self, doc: ProjectDocument, parent=None):
        super().__init__(parent)
        self.doc = doc
        self.df_all = pd.DataFrame()
        self.df = pd.DataFrame()
        self.folder: Optional[Path] = None
        self._dialogs: List[QtWidgets.QDialog] = []
        self._task: Optional[Task] = None

        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(8)

        # ---------------------------------------------------- study + filter
        top = QtWidgets.QHBoxLayout()
        top.addWidget(h2("Study"))
        self.study = Combo()
        self.study.setMinimumWidth(260)
        self.study.setToolTip("Batch studies of this project (results folder)")
        b_browse = button("Browse…", tip="Open any study folder (one with sweep.json and case folders)")
        b_reload = button("Reload", tip="Read the results again (for a study that is still running)")
        b_browse.clicked.connect(self._browse)
        b_reload.clicked.connect(lambda: self.load(self.folder))
        top.addWidget(self.study)
        top.addWidget(b_browse)
        top.addWidget(b_reload)
        top.addSpacing(18)
        self.info = muted("")
        top.addWidget(self.info, 1)
        self.b_report = button("Export report…", "primary",
                               "Excel workbook with the data, descriptive statistics, correlations and "
                               "sensitivity, plus the figures as PNG")
        self.b_report.clicked.connect(self._report)
        top.addWidget(self.b_report)
        lay.addLayout(top)

        flt = QtWidgets.QHBoxLayout()
        flt.addWidget(QtWidgets.QLabel("Cases:"))
        self.status_boxes: Dict[str, QtWidgets.QCheckBox] = {}
        for k, lab in STATUS_TEXT:
            cb = QtWidgets.QCheckBox(lab)
            cb.setChecked(k in X.GOOD)
            cb.toggled.connect(self.apply_filter)
            self.status_boxes[k] = cb
            flt.addWidget(cb)
        flt.addSpacing(14)
        flt.addWidget(QtWidgets.QLabel("Filter"))
        self.query = QtWidgets.QLineEdit()
        self.query.setPlaceholderText("e.g.  phi > 0.38 and rpm == 5000   ·   eta_tt > 0.93   ·   `solver.ilos` == 100")
        self.query.setToolTip("Python / pandas expression on the column names (hover a table header to see "
                              "them). Parameters with dots go between backquotes.")
        self.query.returnPressed.connect(self.apply_filter)
        self.query.editingFinished.connect(self.apply_filter)
        flt.addWidget(self.query, 1)
        self.count = QtWidgets.QLabel()
        self.count.setStyleSheet("font-weight: 600;")
        flt.addWidget(self.count)
        lay.addLayout(flt)

        self._debounce = QtCore.QTimer(self, singleShot=True, interval=120)
        self._debounce.timeout.connect(self.refresh_tab)
        self.hint = QtWidgets.QLabel()
        self.hint.setWordWrap(True)
        self.hint.setStyleSheet(f"color: {theme.WARN}; font-weight: 600; padding: 2px 4px;")
        self.hint.hide()
        lay.addWidget(self.hint)
        self.tabs = QtWidgets.QTabWidget()
        lay.addWidget(self.tabs, 1)
        self._build_data()
        self._build_plots()
        self._build_stats()
        self._build_sens()
        self.tabs.currentChanged.connect(lambda *_: self.refresh_tab())

        self.study.currentIndexChanged.connect(self._study_chosen)
        doc.loaded.connect(self.refresh_studies)
        self.refresh_studies()

    # ================================================================ tabs
    def _build_data(self):
        w = QtWidgets.QWidget()
        l = QtWidgets.QVBoxLayout(w)
        l.setContentsMargins(6, 6, 6, 6)
        self.data_view, self.data_model, self.data_proxy = _table()
        self.data_view.doubleClicked.connect(lambda *_: self._open_case())
        l.addWidget(self.data_view, 1)
        row = QtWidgets.QHBoxLayout()
        b_case = button("Case results…", tip="Figures and exports of the selected case")
        b_case.clicked.connect(self._open_case)
        row.addWidget(b_case)
        self.diag_cols = QtWidgets.QCheckBox("Show solver diagnostics and per-stage columns")
        self.diag_cols.toggled.connect(self._fill_data)
        row.addWidget(self.diag_cols)
        row.addStretch(1)
        for fmt, text in (("csv", "Export CSV…"), ("xlsx", "Export Excel…")):
            b = button(text, tip="The selected cases (status and filter), all columns")
            b.clicked.connect(lambda _=False, f=fmt: self._export(f))
            row.addWidget(b)
        l.addLayout(row)
        self.tabs.addTab(w, "Data")

    def _build_plots(self):
        w = QtWidgets.QWidget()
        l = QtWidgets.QHBoxLayout(w)
        l.setContentsMargins(6, 6, 6, 6)
        side = QtWidgets.QWidget()
        side.setMaximumWidth(330)
        sv = QtWidgets.QVBoxLayout(side)
        sv.setContentsMargins(0, 0, 0, 0)
        f = QtWidgets.QFormLayout()
        f.setContentsMargins(0, 0, 0, 0)
        sv.addLayout(f)
        self.p_type = Combo()
        for k, lab in (("xy", "x–y (lines or points)"), ("contour", "Contour map"),
                       ("hist", "Histogram"), ("offdesign", "Off-design map"),
                       ("gridconv", "Grid convergence")):
            self.p_type.addItem(lab, k)
        self.p_x, self.p_y, self.p_z = Combo(), Combo(), Combo()
        self.p_group, self.p_color = Combo(), Combo()
        self.p_band = QtWidgets.QCheckBox("Band of")
        self.p_band_col = Combo()
        self.p_lo, self.p_hi = DSpin(), DSpin()
        for s in (self.p_lo, self.p_hi):
            s.setRange(-1e12, 1e12)
            s.setDecimals(4)
        self.p_annot = QtWidgets.QCheckBox("Label points with the y value")
        for c in (self.p_type, self.p_x, self.p_y, self.p_z, self.p_group, self.p_color, self.p_band_col):
            # long names (e.g. «Power output (negative: absorbed)») must not squeeze the labels
            c.setSizeAdjustPolicy(QtWidgets.QComboBox.AdjustToMinimumContentsLengthWithIcon)
            c.setMinimumContentsLength(14)
        f.addRow("Plot", self.p_type)
        f.addRow("x", self.p_x)
        f.addRow("y", self.p_y)
        f.addRow("Colour / z", self.p_z)
        f.addRow("One line per", self.p_group)
        f.addRow("Colour by", self.p_color)
        f.addRow(self.p_band, self.p_band_col)
        br = QtWidgets.QHBoxLayout()
        br.addWidget(self.p_lo)
        self.p_to = QtWidgets.QLabel("to")
        br.addWidget(self.p_to)
        br.addWidget(self.p_hi)
        f.addRow("", br)
        f.addRow("", self.p_annot)
        self.p_help = muted("")              # outside the form: a wrapped label in a form row gets clipped
        sv.addWidget(self.p_help)
        b_save = button("Save image…")
        b_save.clicked.connect(lambda: self._save_fig(self.p_plot))
        sv.addWidget(b_save)
        sv.addStretch(1)
        self._plot_rows = {w_: f.labelForField(w_) for w_ in (self.p_x, self.p_y, self.p_z, self.p_group,
                                                                self.p_color)}
        l.addWidget(side)
        self.p_plot = PlotWidget(toolbar=True)
        l.addWidget(self.p_plot, 1)
        self.p_type.currentIndexChanged.connect(self._type_changed)
        for c in (self.p_type, self.p_x, self.p_y, self.p_z, self.p_group, self.p_color, self.p_band_col):
            c.currentIndexChanged.connect(self._plot_changed)
        for s in (self.p_lo, self.p_hi):
            s.valueChanged.connect(self._plot_changed)
        self.p_band.toggled.connect(self._plot_changed)
        self.p_annot.toggled.connect(self._plot_changed)
        self.p_band_col.currentIndexChanged.connect(self._band_defaults)
        self.tabs.addTab(w, "Plots")

    def _build_stats(self):
        w = QtWidgets.QWidget()
        l = QtWidgets.QHBoxLayout(w)
        l.setContentsMargins(6, 6, 6, 6)
        side = QtWidgets.QWidget()
        side.setMaximumWidth(280)
        sl = QtWidgets.QVBoxLayout(side)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.addWidget(QtWidgets.QLabel("Variables"))
        self.s_vars = CheckList()
        self.s_vars.changed.connect(self._debounce.start)
        sl.addWidget(self.s_vars, 1)
        mf = QtWidgets.QFormLayout()
        self.s_method = Combo()
        self.s_method.addItem("Spearman (rank, monotonic)", "spearman")
        self.s_method.addItem("Pearson (linear)", "pearson")
        self.s_method.currentIndexChanged.connect(self._debounce.start)
        mf.addRow("Correlation", self.s_method)
        self.s_color = Combo()
        self.s_color.currentIndexChanged.connect(self._debounce.start)
        mf.addRow("Scatter colour", self.s_color)
        sl.addLayout(mf)
        l.addWidget(side)
        split = QtWidgets.QSplitter(QtCore.Qt.Vertical)
        self.s_view, self.s_model, _ = _table()
        split.addWidget(self.s_view)
        self.s_tabs = QtWidgets.QTabWidget()
        self.s_hist, self.s_corr, self.s_matrix = (PlotWidget(toolbar=True) for _ in range(3))
        self.s_tabs.addTab(self.s_hist, "Histograms")
        self.s_tabs.addTab(self.s_corr, "Correlation matrix")
        self.s_tabs.addTab(self.s_matrix, "Scatter matrix")
        self.s_tabs.currentChanged.connect(lambda *_: self._debounce.start())
        split.addWidget(self.s_tabs)
        split.setSizes([210, 520])
        l.addWidget(split, 1)
        self.tabs.addTab(w, "Statistics")

    def _build_sens(self):
        w = QtWidgets.QWidget()
        l = QtWidgets.QHBoxLayout(w)
        l.setContentsMargins(6, 6, 6, 6)
        side = QtWidgets.QWidget()
        side.setMaximumWidth(300)
        sl = QtWidgets.QVBoxLayout(side)
        sl.setContentsMargins(0, 0, 0, 0)
        ff = QtWidgets.QFormLayout()
        self.z_out = Combo()
        self.z_measure = Combo()
        for k, lab in X.MEASURES.items():
            self.z_measure.addItem(lab, k)
        for c in (self.z_out, self.z_measure):
            c.setSizeAdjustPolicy(QtWidgets.QComboBox.AdjustToMinimumContentsLengthWithIcon)
            c.setMinimumContentsLength(14)
        ff.addRow("Output", self.z_out)
        ff.addRow("Measure", self.z_measure)
        sl.addLayout(ff)
        sl.addWidget(QtWidgets.QLabel("Inputs"))
        self.z_ins = CheckList()
        sl.addWidget(self.z_ins, 1)
        self.z_note = muted("")
        sl.addWidget(self.z_note)
        help_ = muted("SRC: change of the output, in standard deviations, per standard deviation of the input, "
                      "with the other inputs fixed (valid when R² is high). PRCC: the same idea on ranks "
                      "(any monotonic effect). Elasticity: % change of the output per 1 % change of the input. "
                      "Main effect (grid studies): spread of the mean output between the levels of the input. "
                      "Bold p-values < 0.05.")
        help_.setStyleSheet(f"color: {theme.MUTED}; font-size: 8.5pt;")
        sl.addWidget(help_)
        l.addWidget(side)
        split = QtWidgets.QSplitter(QtCore.Qt.Vertical)
        self.z_view, self.z_model, _ = _table()
        split.addWidget(self.z_view)
        self.z_tabs = QtWidgets.QTabWidget()
        self.z_tornado, self.z_effects = PlotWidget(toolbar=True), PlotWidget(toolbar=True)
        self.z_tabs.addTab(self.z_tornado, "Ranking")
        self.z_tabs.addTab(self.z_effects, "Main effects")
        self.z_tabs.currentChanged.connect(lambda *_: self._debounce.start())
        split.addWidget(self.z_tabs)
        split.setSizes([200, 520])
        l.addWidget(split, 1)
        for c in (self.z_out, self.z_measure):
            c.currentIndexChanged.connect(self._debounce.start)
        self.z_ins.changed.connect(self._debounce.start)
        self.tabs.addTab(w, "Sensitivity")

    # ============================================================== studies
    def refresh_studies(self, select: Optional[str] = None):
        cur = select or self.study.currentData()
        self.study.blockSignals(True)
        self.study.clear()
        for d in S.list_studies(self.doc.base_dir, self.doc.project):
            n = sum(1 for c in d.iterdir() if (c / "result.json").exists())
            self.study.addItem(f"{d.name}   ({n} cases)", str(d))
        if cur and self.study.findData(cur) < 0 and Path(cur).exists():
            self.study.addItem(f"{Path(cur).name}   ({Path(cur).parent})", cur)
        if not self.study.count():
            self.study.addItem("No studies in this project yet", "")
        i = self.study.findData(cur) if cur else -1
        self.study.setCurrentIndex(max(0, i))
        self.study.blockSignals(False)
        self._study_chosen()

    def open_study(self, folder: str):
        self.refresh_studies(select=str(Path(folder).resolve()))

    def _study_chosen(self, *_):
        f = self.study.currentData()
        self.load(Path(f) if f else None)

    def _browse(self):
        start = str(self.folder or (self.doc.base_dir / self.doc.project.workdir))
        d = QtWidgets.QFileDialog.getExistingDirectory(self, "Study folder", start)
        if d:
            self.open_study(d)

    def load(self, folder: Optional[Path]):
        new = folder != self.folder
        self.folder = folder
        try:
            self.df_all = X.load_study(folder) if folder and folder.exists() else pd.DataFrame()
        except Exception as e:  # noqa: BLE001
            QtWidgets.QMessageBox.warning(self, "Cannot read the study", f"{folder}\n\n{type(e).__name__}: {e}")
            self.df_all = pd.DataFrame()
        if not self.df_all.empty:
            kind = self.df_all.attrs.get("kind", "grid")
            ps = X.params(self.df_all)
            st = self.df_all["status"].value_counts()
            parts = [f"{n} {k.replace('_', ' ')}" for k, n in st.items()]
            self.info.setText(f"{kind} study · {len(self.df_all)} cases ({', '.join(parts)}) · "
                              f"parameters: {', '.join(X.label(p) for p in ps) or '—'}")
        else:
            self.info.setText("No computed cases in this study yet." if folder else
                              "Run a batch study first, or open a study folder with Browse.")
        self._setup_controls(force=new)
        self.apply_filter()

    # ------------------------------------------------------------- controls
    def _cols(self):
        d = self.df_all
        if d.empty:
            return [], [], []
        ins = X.params(d)
        outs = X.outputs(d)
        diag = [k for k in X.METRICS if k in X.DIAGNOSTICS and k in d and d[k].notna().any()]
        return ins, outs, diag

    def _setup_controls(self, force: bool = True):
        ins, outs, diag = self._cols()
        allc = ins + outs + diag
        kind = self.df_all.attrs.get("kind", "grid") if not self.df_all.empty else "grid"
        vary = X.varying(self.df_all, ins) if not self.df_all.empty else []
        x0 = vary[0] if vary else (ins[0] if ins else None)
        y0 = vary[1] if len(vary) > 1 else None
        contour = kind == "grid" and len(vary) >= 2
        _fill(self.p_x, allc, x0, force=force)
        _fill(self.p_y, allc, y0 if contour else "eta_tt", force=force)
        _fill(self.p_z, outs + ins, "eta_tt", force=force)
        _fill(self.p_group, vary, vary[1] if len(vary) > 1 and kind in ("grid", "pairs") else None, none="—",
              force=force)
        _fill(self.p_color, allc, vary[1] if len(vary) > 1 and kind == "sample" else None, none="—",
              force=force)
        _fill(self.p_band_col, outs, "power_kw")
        # default plot: φ–ψ type map for 2-parameter grids, off-design map, else x–y
        self.p_type.blockSignals(True)
        i = self.p_type.findData("offdesign")
        self.p_type.model().item(i).setEnabled(kind == "offdesign")
        gstudy = X.is_grid_study(self.df_all)
        ig = self.p_type.findData("gridconv")
        self.p_type.model().item(ig).setEnabled(gstudy)
        cur = self.p_type.currentData()
        if not force and not (cur == "offdesign" and kind != "offdesign") and not (cur == "gridconv" and not gstudy):
            pass
        elif kind == "offdesign":
            self.p_type.setCurrentIndex(i)
        elif gstudy:
            self.p_type.setCurrentIndex(ig)
        elif contour:
            self.p_type.setCurrentIndex(self.p_type.findData("contour"))
        else:
            self.p_type.setCurrentIndex(self.p_type.findData("xy"))
        self.p_type.blockSignals(False)
        self._band_defaults()
        self.s_vars.set_items(vary + outs + diag, vary + [o for o in X.MAIN_OUTPUTS if o in outs])
        _fill(self.s_color, vary + outs, None, none="—")
        _fill(self.z_out, outs, "eta_tt", force=force)
        self.z_ins.set_items(vary, vary)
        if not self.df_all.empty and kind != "sample":
            self.z_measure.setCurrentIndex(self.z_measure.findData("main_effect" if kind == "grid" else "src"))
        else:
            self.z_measure.setCurrentIndex(self.z_measure.findData("src"))
        self._plot_controls()

    def _band_defaults(self, *_):
        k = self.p_band_col.currentData()
        if not k or self.df_all.empty or k not in self.df_all:
            return
        v = self.df_all[k].dropna()
        if v.empty:
            return
        m, s = float(v.mean()), float(v.std() or abs(v.mean()) * 0.05)
        for w, val in ((self.p_lo, m - 0.5 * s), (self.p_hi, m + 0.5 * s)):
            w.blockSignals(True)
            w.setValue(round(val, 4))
            w.blockSignals(False)

    def _plot_controls(self):
        t = self.p_type.currentData()
        show = {"xy": (1, 1, 0, 1, 1), "contour": (1, 1, 1, 0, 0), "hist": (1, 0, 0, 0, 0),
                "offdesign": (0, 0, 0, 0, 0), "gridconv": (0, 1, 0, 0, 0)}[t]
        for w, on in zip((self.p_x, self.p_y, self.p_z, self.p_group, self.p_color), show):
            w.setVisible(bool(on))
            lab = self._plot_rows.get(w)
            if lab is not None:
                lab.setVisible(bool(on))
        for w in (self.p_band, self.p_band_col, self.p_lo, self.p_hi, self.p_to):
            w.setVisible(t == "contour")
        self.p_annot.setVisible(t == "xy")
        self.p_help.setText({
            "xy": "Filled markers: converged or stable; hollow: not converged or stopped; ×: failed "
                  "(tick their boxes above to include them). 'One line per' joins the cases with the same "
                  "value, like η vs φ for several rpm (Figs. 6.1–6.2).",
            "contour": "Isolines of the chosen quantity between the selected cases, like the φ–ψ maps of "
                       "Figs. 6.3–6.4. The hatched band marks where another result (e.g. power) is in range.",
            "hist": "Distribution of one quantity over the selected cases.",
            "offdesign": "Corrected work against relative corrected speed with η isolines (Fig. 7.1).",
            "gridconv": "The chosen result against the grid spacing, using the selected cases (better converged "
                        "ones; unconverged cases you tick are drawn hollow). With three grids, Richardson "
                        "extrapolation gives the value on an infinitely fine grid, the observed order of "
                        "convergence and the grid convergence index (GCI, Celik et al. 2008): the estimated "
                        "error band of the finest grid. A GCI of a few tenths of a per cent in η means the grid "
                        "is fine enough.",
        }[t])

    def _type_changed(self, *_):
        """Sensible axes for the new plot type: an output on y for x–y, two inputs for a map."""
        t = self.p_type.currentData()
        ps = X.params(self.df_all) if not self.df_all.empty else []
        vary = X.varying(self.df_all, ps) if not self.df_all.empty else []
        y = self.p_y.currentData()
        want = None
        if t in ("xy", "hist", "gridconv") and y in ps:
            want = "eta_tt"
        elif t == "contour" and y not in ps and len(vary) >= 2:
            want = vary[1] if self.p_x.currentData() != vary[1] else vary[0]
        if want is not None and self.p_y.findData(want) >= 0:
            self.p_y.blockSignals(True)
            self.p_y.setCurrentIndex(self.p_y.findData(want))
            self.p_y.blockSignals(False)

    def _plot_changed(self, *_):
        self._plot_controls()
        if self.tabs.currentIndex() == 1:
            self._debounce.start()

    # ------------------------------------------------------------- filter
    def statuses(self) -> List[str]:
        return [k for k, cb in self.status_boxes.items() if cb.isChecked()]

    def apply_filter(self, *_):
        if self.df_all.empty:
            self.df = self.df_all
            self.count.setText("")
            self._fill_data()
            self.refresh_tab()
            return
        try:
            self.df = X.select(self.df_all, self.statuses(), self.query.text())
            self.query.setStyleSheet("")
            self.query.setToolTip("")
        except Exception as e:  # noqa: BLE001 - bad expression
            self.query.setStyleSheet(f"border: 1.5px solid {theme.ERR}; background: #fff5f5;")
            self.query.setToolTip(f"{type(e).__name__}: {e}")
            self.df = X.select(self.df_all, self.statuses(), "")
        self.count.setText(f"{len(self.df)} of {len(self.df_all)} cases")
        hidden = self.df_all[~self.df_all["status"].isin(self.statuses())] if "status" in self.df_all else None
        if len(self.df) == 0 and hidden is not None and len(hidden):
            parts = ", ".join(f"{n} {k.replace('_', ' ')}" for k, n in hidden["status"].value_counts().items())
            self.hint.setText(f"No case is shown: the study has {parts}. Tick those statuses under «Cases» to "
                              "include them (with caution: their results are not settled), or continue the "
                              "unconverged cases in Batch study.")
            self.hint.show()
        else:
            self.hint.hide()
        self._fill_data()
        self.refresh_tab()

    # ------------------------------------------------------------- drawing
    def refresh_tab(self):
        i = self.tabs.currentIndex()
        try:
            if i == 1:
                self._draw_plot()
            elif i == 2:
                self._draw_stats()
            elif i == 3:
                self._draw_sens()
        except Exception as e:  # noqa: BLE001 - keep the page alive and say why
            fig = Figure(figsize=(6, 4))
            ax = fig.subplots()
            ax.text(0.5, 0.5, f"Cannot draw this: {type(e).__name__}: {e}", ha="center", va="center",
                    wrap=True, transform=ax.transAxes, color=theme.ERR)
            ax.set_axis_off()
            target = {1: self.p_plot, 2: self.s_hist, 3: self.z_tornado}.get(i)
            if target is not None:
                target.set_figure(fig)

    def _fill_data(self, *_):
        d = self.df
        if d.empty:
            self.data_model.set_frame(pd.DataFrame())
            return
        ins, outs, diag = self._cols()
        main = [o for o in outs if not o.startswith("stage")]
        cols = ["case", "status"] + ins + main
        if self.diag_cols.isChecked():
            cols += [o for o in outs if o.startswith("stage")] + diag
        cols += ["message"]
        cols = [c for c in cols if c in d]
        heads = [c if c in ("case", "status", "message") else X.label(c) for c in cols]
        self.data_model.set_frame(d[cols].reset_index(drop=True), heads)
        self.data_view.resizeColumnsToContents()
        for c in range(len(cols)):
            self.data_view.setColumnWidth(c, min(self.data_view.columnWidth(c) + 8, 240))

    def _draw_plot(self):
        t = self.p_type.currentData()
        d = self.df
        if d.empty:
            self.p_plot.set_figure(X._empty(Figure(figsize=(6, 4)), "No cases selected"))
            return
        x, y, z = self.p_x.currentData(), self.p_y.currentData(), self.p_z.currentData()
        if t == "xy":
            fig = X.fig_xy(d, x, y, group=self.p_group.currentData() or None,
                           color=self.p_color.currentData() or None, annotate=self.p_annot.isChecked())
        elif t == "contour":
            band = (self.p_band_col.currentData(), self.p_lo.value(), self.p_hi.value()) \
                if self.p_band.isChecked() else None
            fig = X.fig_contour(d, x, y, z, band=band, use_all=True)
        elif t == "hist":
            fig = X.fig_histograms(d, [x])
        elif t == "gridconv":
            fig = X.fig_grid_convergence(d, y)
        else:
            fig = X.offdesign(d)
        self.p_plot.set_figure(fig)

    def _draw_stats(self):
        cols = self.s_vars.checked()
        d = self.df
        desc = X.describe(d, cols) if len(d) and cols else pd.DataFrame()
        if not desc.empty:
            show = desc.drop(columns=["label"])
            self.s_model.set_frame(show, ["n", "mean", "σ", "CV [%]", "min", "P5", "P25", "median", "P75",
                                          "P95", "max", "skewness"], index_label=True)
            self.s_view.resizeColumnsToContents()
        else:
            self.s_model.set_frame(pd.DataFrame())
        k = self.s_tabs.currentIndex()
        if len(d) < 2 or not cols:
            self.s_tabs.currentWidget().set_figure(X._empty(Figure(figsize=(6, 4)), "Select cases and variables"))
            return
        if k == 0:
            outs = [c for c in cols if c not in X.params(d)] or cols
            self.s_hist.set_figure(X.fig_histograms(d, outs))
        elif k == 1:
            r, p = X.correlation(d, cols, self.s_method.currentData())
            self.s_corr.set_figure(X.fig_correlation(r, p, self.s_method.currentData()))
        else:
            self.s_matrix.set_figure(X.fig_scatter_matrix(d, cols, self.s_color.currentData() or None))

    def _draw_sens(self):
        out = self.z_out.currentData()
        ins = self.z_ins.checked()
        d = self.df
        if not out or not ins or len(d) < 3:
            self.z_model.set_frame(pd.DataFrame())
            self.z_note.setText("Needs at least 3 selected cases and one varying input.")
            self.z_tabs.currentWidget().set_figure(X._empty(Figure(figsize=(6, 4)), "Not enough cases"))
            return
        sens = X.sensitivity(d, out, ins)
        show = sens[["src", "prcc", "spearman", "spearman_p", "pearson", "pearson_p", "slope", "elasticity",
                     "main_effect"]]
        self.z_model.set_frame(show, ["SRC", "PRCC", "Spearman ρ", "p", "Pearson r", "p",
                                      f"slope [{X.METRICS.get(out, ('', ''))[1] or '-'}/unit]",
                                      "elasticity", "main effect"], index_label=True)
        self.z_view.resizeColumnsToContents()
        r2, n = sens.attrs.get("r2"), sens.attrs.get("n")
        txt = f"{n} cases, {len(ins)} inputs."
        if r2 is not None and not np.isnan(r2):
            txt += f" Linear model R² = {r2:.2f}"
            if r2 < 0.5:
                txt += " — low: the effects are not linear (or depend on each other); prefer PRCC / Spearman " \
                       "and look at the main-effects plot."
        elif n <= len(ins) + 1:
            txt += f" SRC and PRCC need more cases than inputs + 1 ({len(ins) + 2})."
        self.z_note.setText(txt)
        measure = self.z_measure.currentData()
        if self.z_tabs.currentIndex() == 0:
            self.z_tornado.set_figure(X.fig_tornado(sens, measure))
        else:
            self.z_effects.set_figure(X.fig_main_effects(d, ins, out))

    # ------------------------------------------------------------- actions
    def _selected_case(self) -> Optional[str]:
        idx = self.data_view.currentIndex()
        if not idx.isValid():
            return None
        r = self.data_proxy.mapToSource(idx).row()
        return str(self.data_model.df.iloc[r]["case"])

    def _open_case(self):
        name = self._selected_case()
        if not name or self.folder is None:
            return
        folder = self.folder / name
        if not (folder / "result.json").exists():
            return
        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle(f"{name} — case results")
        dlg.setAttribute(QtCore.Qt.WA_DeleteOnClose)
        lay = QtWidgets.QVBoxLayout(dlg)
        lay.setContentsMargins(0, 0, 0, 0)
        panel = ResultsPanel(self.doc, follow_doc=False)
        panel.load(str(folder))
        lay.addWidget(panel)
        dlg.resize(1250, 820)
        self._dialogs.append(dlg)
        dlg.destroyed.connect(lambda *_, d=dlg: self._dialogs.remove(d) if d in self._dialogs else None)
        dlg.show()
        if panel.btn_figs.isEnabled():
            panel.generate()

    def _export(self, fmt: str):
        if self.df.empty:
            return
        start = str((self.folder or Path.home()) / f"selected_cases.{fmt}")
        p, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Export cases", start,
                                                     "CSV (*.csv)" if fmt == "csv" else "Excel (*.xlsx)")
        if not p:
            return
        try:
            if fmt == "csv":
                self.df.to_csv(p, index=False)
            else:
                self.df.to_excel(p, index=False)
        except Exception as e:  # noqa: BLE001
            QtWidgets.QMessageBox.warning(self, "Export failed", f"{type(e).__name__}: {e}")
            return
        QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(str(Path(p).parent)))

    def _save_fig(self, pw: PlotWidget):
        start = str((self.folder or Path.home()) / "figure.png")
        p, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Save image", start, "PNG (*.png);;PDF (*.pdf);;SVG (*.svg)")
        if p:
            pw.figure.savefig(p, dpi=150)

    def _report(self):
        if self.folder is None or self.df_all.empty:
            QtWidgets.QMessageBox.information(self, "No results", "Choose a study with computed cases first.")
            return
        out = self.z_out.currentData() or "eta_tt"
        self.b_report.setEnabled(False)
        self.b_report.setText("Writing report…")
        self._task = run_task(Task(X.write_report, str(self.folder), out, self.query.text(), self.statuses()))

        def done(path):
            self.b_report.setEnabled(True)
            self.b_report.setText("Export report…")
            win = self.window()
            if hasattr(win, "statusBar"):
                win.statusBar().showMessage(f"Report written to {path} (analysis.xlsx and figures)", 15000)
            QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(str(path)))

        def failed(msg):
            self.b_report.setEnabled(True)
            self.b_report.setText("Export report…")
            QtWidgets.QMessageBox.warning(self, "Report failed", msg)
        self._task.signals.done.connect(done)
        self._task.signals.failed.connect(failed)
