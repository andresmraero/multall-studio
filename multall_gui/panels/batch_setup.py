"""Batch study, left side: what to compute (type, variables, ranges, options)."""
from __future__ import annotations

import os
from pathlib import Path
from typing import List, Optional

from PySide6 import QtCore, QtWidgets

from .. import study as S
from .. import theme
from ..document import ProjectDocument
from ..widgets.common import button, h2, muted
from ..widgets.param_form import Combo, DSpin, ISpin

TYPE_HELP = {
    "grid": "Every combination of the values of each variable (one variable = a simple sweep). "
            "Example: 5 values of φ × 5 of ψ = 25 cases, the φ–ψ maps of chapter 6.",
    "pairs": "Case i takes the i-th value of every variable, so all lists have the same length. "
             "Use it for a list of specific designs.",
    "sample": "Random designs inside the ranges, for statistical studies: Latin hypercube (even "
              "coverage) or Gaussian centred in the range (±3σ = range), as in Xu & Lou.",
    "offdesign": "Starts from the solution grid of a computed case (its stage_new.dat) and changes speed, "
                 "inlet conditions and exit pressure. Meangen and Stagen are not run again.",
}


class VariableRow(QtWidgets.QFrame):
    """One swept parameter: parameter, range (from / to / points) and the values."""
    changed = QtCore.Signal()
    remove = QtCore.Signal(object)

    def __init__(self, owner: "VariableList", key: str, values=None, lo=None, hi=None):
        super().__init__()
        self.owner = owner
        self.setObjectName("varrow")
        self.setStyleSheet(f"QFrame#varrow {{ background: {theme.PANEL}; border: 1px solid {theme.LINE}; "
                           f"border-radius: 6px; }}")
        g = QtWidgets.QGridLayout(self)
        g.setContentsMargins(8, 6, 6, 8)
        g.setHorizontalSpacing(6)
        g.setVerticalSpacing(5)
        self.combo = owner.make_combo()
        self.combo.setCurrentIndex(max(0, self.combo.findData(key)))
        self.rm = QtWidgets.QToolButton()
        self.rm.setText("✕")
        self.rm.setToolTip("Remove this variable")
        self.rm.setAutoRaise(True)
        self.a, self.b = DSpin(), DSpin()
        self.n = ISpin()
        for w in (self.a, self.b, self.n):
            w.setMinimumWidth(60)
        self.n.setRange(1, 200)
        self.lab_a, self.lab_b, self.lab_n = QtWidgets.QLabel("From"), QtWidgets.QLabel("to"), QtWidgets.QLabel("points")
        self.vals = QtWidgets.QLineEdit()
        self.vals.setToolTip("Values separated by commas or spaces. From / to / points rewrite them; you can "
                             "also type any list here.")
        self.base = QtWidgets.QLabel()
        self.base.setObjectName("muted")
        g.addWidget(self.combo, 0, 0, 1, 6)
        g.addWidget(self.rm, 0, 6)
        g.addWidget(self.lab_a, 1, 0)
        g.addWidget(self.a, 1, 1)
        g.addWidget(self.lab_b, 1, 2)
        g.addWidget(self.b, 1, 3)
        g.addWidget(self.lab_n, 1, 4)
        g.addWidget(self.n, 1, 5)
        g.addWidget(self.vals, 2, 0, 1, 6)
        g.addWidget(self.base, 3, 0, 1, 7)
        g.setColumnStretch(1, 1)
        g.setColumnStretch(3, 1)
        self._loading = True
        self.setup(values, lo, hi)
        self._loading = False
        self.combo.currentIndexChanged.connect(self._param_changed)
        for w in (self.a, self.b, self.n):
            w.valueChanged.connect(self._range_changed)
        self.vals.editingFinished.connect(self._values_edited)
        self.rm.clicked.connect(lambda: self.remove.emit(self))

    @property
    def key(self) -> str:
        return self.combo.currentData()

    def set_mode(self, mode: str):
        sample = mode == "sample"
        self.lab_a.setText("Min" if sample else "From")
        self.lab_b.setText("max" if sample else "to")
        for w in (self.lab_n, self.n, self.vals):
            w.setVisible(not sample)
        if not sample and getattr(self, "_mode", None) == "sample":
            self.regen()              # the range may have changed while sampling
        self._mode = mode

    def setup(self, values=None, lo=None, hi=None):
        key = self.key
        info = S.param_info(key)
        dec = 0 if info.integer else max(2, min(info.decimals, 5))
        step = 1 if info.integer else 10 ** -max(1, dec - 1)
        for w in (self.a, self.b):
            w.blockSignals(True)
            w.setDecimals(dec)
            w.setRange(info.lo, info.hi)
            w.setSingleStep(step)
            w.blockSignals(False)
        proj = self.owner.project
        cur = S.current_value(proj, key) if proj is not None else None
        if values:
            lo_, hi_, cnt = min(values), max(values), len(values)
        elif lo is not None and hi is not None:
            lo_, hi_, cnt = lo, hi, 5
        elif self.owner.mode == "offdesign":
            lo_, hi_, cnt = 0.8, 1.2, 5
        elif info.integer:
            c0 = int(cur or 1)
            lo_, hi_, cnt = c0, c0 + 1, 2
        else:
            c0 = cur if cur not in (None, 0) else (info.lo + min(info.hi, info.lo + 1)) / 2
            lo_, hi_, cnt = c0 * 0.9, c0 * 1.1, 3
        for w, v in ((self.a, lo_), (self.b, hi_), (self.n, cnt)):
            w.blockSignals(True)
            w.setValue(v)
            w.blockSignals(False)
        self.refresh_base()
        if values:
            self._set_text(values)
        else:
            self.regen()

    def refresh_base(self):
        """'Base design: …' under the variable, from the current base design."""
        key, proj = self.key, self.owner.project
        info = S.param_info(key)
        cur = S.current_value(proj, key) if proj is not None else None
        unit = f" {info.unit}" if info.unit and info.unit != "× chord" else ""
        if self.owner.mode == "offdesign":
            self.base.setText("1 = design point")
        else:
            self.base.setText(f"Base design: {S.fmt_param(key, cur)}{unit}" if cur is not None else "")

    def _set_text(self, values):
        self.vals.setText(S.format_values(values))
        self.vals.setStyleSheet("")

    def regen(self):
        if self.owner.mode == "sample":
            return
        info = S.param_info(self.key)
        self._set_text(S.linspace(self.a.value(), self.b.value(), self.n.value(), info.integer, info.decimals))

    def _param_changed(self, *_):
        if not self._loading:
            self.setup()
            self.changed.emit()

    def _range_changed(self, *_):
        if not self._loading:
            self.regen()
            self.changed.emit()

    def _values_edited(self):
        try:
            vals = S.parse_values(self.vals.text())
            self.vals.setStyleSheet("")
            self.vals.setToolTip(f"{len(vals)} values")
            if vals:                  # keep from / to / points in step with a typed list
                for w, v in ((self.a, min(vals)), (self.b, max(vals)), (self.n, len(vals))):
                    w.blockSignals(True)
                    w.setValue(v)
                    w.blockSignals(False)
        except ValueError:
            self.vals.setStyleSheet(f"border: 1.5px solid {theme.ERR}; background: #fff5f5;")
            self.vals.setToolTip("Not a list of numbers")
        self.changed.emit()

    def variable(self) -> S.Variable:
        if self.owner.mode == "sample":
            return S.Variable(self.key, lo=self.a.value(), hi=self.b.value())
        try:
            vals = S.parse_values(self.vals.text())
        except ValueError:
            vals = []
        return S.Variable(self.key, vals)


class VariableList(QtWidgets.QWidget):
    """The swept parameters, one VariableRow each."""
    changed = QtCore.Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.lay = QtWidgets.QVBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(6)
        self.rows: List[VariableRow] = []
        self.mode = "grid"
        self.project = None

    def catalog(self) -> List[S.SweepParam]:
        return S.OFFDESIGN if self.mode == "offdesign" else S.PARAMS

    def make_combo(self) -> QtWidgets.QComboBox:
        c = Combo()
        group = None
        for p in self.catalog():
            if p.group and p.group != group:
                if group is not None:
                    c.insertSeparator(c.count())
                group = p.group
            c.addItem(p.label + (f" [{p.unit}]" if p.unit else ""), p.key)
            c.setItemData(c.count() - 1, f"{p.group}: {p.key}" if p.group else p.key, QtCore.Qt.ToolTipRole)
        c.setMaxVisibleItems(25)
        return c

    def rowCount(self) -> int:  # noqa: N802 (same name as the old table)
        return len(self.rows)

    def set_mode(self, mode: str) -> None:
        was_od = self.mode == "offdesign"
        self.mode = mode
        if was_od != (mode == "offdesign"):
            self.clear()                 # different parameter catalogue
        for r in self.rows:
            r.set_mode(mode)

    def clear(self):
        for r in self.rows:
            r.setParent(None)
            r.deleteLater()
        self.rows = []

    def add_row(self, key: Optional[str] = None, values=None, lo=None, hi=None) -> None:
        used = {r.key for r in self.rows}
        if key is None:
            key = next((p.key for p in self.catalog() if p.key not in used), self.catalog()[0].key)
        row = VariableRow(self, key, values, lo, hi)
        row.set_mode(self.mode)
        if values:
            row._set_text(values)
        row.changed.connect(self.changed)
        row.remove.connect(self._remove)
        self.rows.append(row)
        self.lay.addWidget(row)
        self.changed.emit()

    def _remove(self, row):
        if row in self.rows:
            self.rows.remove(row)
            row.setParent(None)
            row.deleteLater()
            self.changed.emit()

    def variables(self) -> List[S.Variable]:
        return [r.variable() for r in self.rows]

    def set_variables(self, vars_: List[S.Variable]) -> None:
        self.clear()
        for v in vars_:
            self.add_row(v.key, v.values or None, v.lo, v.hi)


class StudySetup(QtWidgets.QWidget):
    changed = QtCore.Signal()            # the definition changed (debounced by the page)
    edit_base = QtCore.Signal()
    open_study = QtCore.Signal(str)      # folder
    new_study = QtCore.Signal()
    new_grid_study = QtCore.Signal()     # predefined grid-independence study
    load_base = QtCore.Signal()          # load the base design stored with the study

    def __init__(self, doc: ProjectDocument, default_jobs: int, parent=None):
        super().__init__(parent)
        self.doc = doc
        self._loading = False
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(9)

        # -- name and existing studies
        lay.addWidget(h2("Study"))
        row = QtWidgets.QHBoxLayout()
        self.name = QtWidgets.QLineEdit()
        self.name.setPlaceholderText("study name (folder in the results folder)")
        self.name.setToolTip("Cases are written to <results folder>/<study name>/<case>/")
        self.btn_open = QtWidgets.QToolButton()
        self.btn_open.setText("Studies ▾")
        self.btn_open.setPopupMode(QtWidgets.QToolButton.InstantPopup)
        self.btn_open.setToolTip("Open a study of this project, or start a new one")
        self.menu = QtWidgets.QMenu(self)
        self.menu.aboutToShow.connect(self._fill_menu)
        self.btn_open.setMenu(self.menu)
        row.addWidget(self.name, 1)
        row.addWidget(self.btn_open)
        lay.addLayout(row)

        # -- base design
        self.base = QtWidgets.QLabel()
        self.base.setWordWrap(True)
        self.base.setObjectName("muted")
        b_edit = button("Edit base design", "link", "Change the design every case starts from (Single design page)")
        b_edit.clicked.connect(self.edit_base)
        lay.addWidget(self.base)
        self.stage_note = QtWidgets.QLabel()
        self.stage_note.setWordWrap(True)
        self.stage_note.setStyleSheet(f"color: {theme.WARN};")
        self.stage_note.hide()
        lay.addWidget(self.stage_note)
        lay.addWidget(b_edit, 0, QtCore.Qt.AlignLeft)
        self.base_warn = QtWidgets.QFrame()
        self.base_warn.setObjectName("banner")
        self.base_warn.setStyleSheet(f"QFrame#banner {{ background: #fff8e6; border: 1px solid {theme.WARN}; }}")
        bw = QtWidgets.QVBoxLayout(self.base_warn)
        bw.setContentsMargins(10, 6, 10, 6)
        t = QtWidgets.QLabel("The base design has changed since this study was run. Finished cases were "
                             "computed with the previous one: run with “Recompute all”, or go back to it.")
        t.setWordWrap(True)
        t.setStyleSheet(f"color: {theme.INK};")
        b_load = button("Load the study's base design", "link")
        b_load.clicked.connect(self.load_base)
        bw.addWidget(t)
        bw.addWidget(b_load, 0, QtCore.Qt.AlignLeft)
        self.base_warn.hide()
        lay.addWidget(self.base_warn)

        # -- type
        form = QtWidgets.QFormLayout()
        form.setLabelAlignment(QtCore.Qt.AlignLeft)
        self.type = Combo()
        for k, lab in S.TYPES:
            self.type.addItem(lab, k)
        form.addRow("Type", self.type)
        lay.addLayout(form)
        self.type_help = muted("")
        lay.addWidget(self.type_help)

        # -- off-design source
        self.od_box = QtWidgets.QWidget()
        ol = QtWidgets.QFormLayout(self.od_box)
        ol.setContentsMargins(0, 0, 0, 0)
        orow = QtWidgets.QHBoxLayout()
        self.od_case = Combo()
        self.od_case.setToolTip("Computed case whose solution grid (stage_new.dat) is the design point")
        b_br = button("Browse…")
        b_br.clicked.connect(self._browse_stage)
        orow.addWidget(self.od_case, 1)
        orow.addWidget(b_br)
        ol.addRow("Design point", orow)
        self.od_info = muted("")
        ol.addRow("", self.od_info)
        lay.addWidget(self.od_box)

        # -- variables
        lay.addWidget(QtWidgets.QLabel("Variables"))
        self.vars = VariableList()
        lay.addWidget(self.vars)
        self.btn_add = button("+ Add variable")
        self.btn_add.clicked.connect(lambda: self.vars.add_row())
        lay.addWidget(self.btn_add, 0, QtCore.Qt.AlignLeft)

        # -- sample options
        self.sample_box = QtWidgets.QWidget()
        sl = QtWidgets.QFormLayout(self.sample_box)
        sl.setContentsMargins(0, 0, 0, 0)
        self.n = ISpin()
        self.n.setRange(1, 5000)
        self.n.setValue(20)
        self.method = Combo()
        self.method.addItem("Latin hypercube", "lhs")
        self.method.addItem("Gaussian (±3σ = range)", "gaussian")
        self.seed = ISpin()
        self.seed.setRange(0, 999999)
        self.seed.setToolTip("Same seed = same sample: the study can be repeated or extended")
        sl.addRow("Number of cases", self.n)
        sl.addRow("Sampling", self.method)
        sl.addRow("Random seed", self.seed)
        lay.addWidget(self.sample_box)

        # -- ψ from power
        self.power_box = QtWidgets.QWidget()
        pl = QtWidgets.QHBoxLayout(self.power_box)
        pl.setContentsMargins(0, 0, 0, 0)
        self.power_on = QtWidgets.QCheckBox("Set ψ from a target power")
        self.power_on.setToolTip("ψ = P / (ṁ U² N) for every case (eq. 6.1 of the TFG), as in the φ–rpm sweeps")
        self.power = DSpin()
        self.power.setRange(1, 1e7)
        self.power.setDecimals(1)
        self.power.setSingleStep(100)
        self.power.setSuffix(" kW")
        self.power.setValue(5600)
        pl.addWidget(self.power_on)
        pl.addWidget(self.power)
        pl.addStretch(1)
        lay.addWidget(self.power_box)

        # -- run options
        lay.addWidget(h2("Run"))
        rf = QtWidgets.QFormLayout()
        srow = QtWidgets.QHBoxLayout()
        self.steps_on = QtWidgets.QCheckBox("Override")
        self.steps_on.setToolTip("Use a different step limit from the base design for every case "
                                 "(for example, a short trial study)")
        self.steps = ISpin()
        self.steps.setRange(100, 200000)
        self.steps.setSingleStep(500)
        srow.addWidget(self.steps)
        srow.addWidget(self.steps_on)
        srow.addStretch(1)
        rf.addRow("Time steps per case", srow)
        self.jobs = ISpin()
        self.jobs.setRange(1, max(1, os.cpu_count() or 1))
        self.jobs.setValue(min(default_jobs, self.jobs.maximum()))
        self.jobs.setToolTip(f"Cases computed at the same time ({os.cpu_count()} logical processors). Each "
                             "Multall uses one core and about 1 GB of memory.")
        self.jobs.setMaximumWidth(90)
        rf.addRow("Parallel processes", self.jobs)
        lay.addLayout(rf)

        self.summary = QtWidgets.QLabel()
        self.summary.setWordWrap(True)
        self.summary.setStyleSheet("font-weight: 600;")
        lay.addWidget(self.summary)
        self.problems = QtWidgets.QLabel()
        self.problems.setWordWrap(True)
        self.problems.setStyleSheet(f"color: {theme.ERR};")
        lay.addWidget(self.problems)
        lay.addStretch(1)

        # -- wiring
        self.type.currentIndexChanged.connect(self._type_changed)
        for sig in (self.name.textChanged, self.vars.changed, self.n.valueChanged, self.method.currentIndexChanged,
                    self.seed.valueChanged, self.power_on.toggled, self.power.valueChanged,
                    self.steps_on.toggled, self.steps.valueChanged, self.jobs.valueChanged,
                    self.od_case.currentIndexChanged):
            sig.connect(self._emit)
        self.steps_on.toggled.connect(self.steps.setEnabled)
        self.power_on.toggled.connect(self.power.setEnabled)
        self.od_case.currentIndexChanged.connect(self._od_info)
        self.refresh_base()
        self._type_changed()

    # ------------------------------------------------------------ helpers
    def _emit(self, *_):
        self._check_stage_note()
        if not self._loading:
            self.changed.emit()

    def _check_stage_note(self):
        """Base design with different stages and a stage parameter swept: the study sets the same
        value in every stage, replacing the stage-by-stage values. Say so."""
        if not all(hasattr(self, a) for a in ("type", "vars", "stage_note")):
            return
        p = self.doc.project
        keys = [r.key for r in self.vars.rows] if self.type.currentData() != "offdesign" else []
        stage_keys = [k for k in keys if S.param_info(k).group.startswith("Stage")
                      or k.startswith("machine.stage.")]
        if p.machine.stages and stage_keys:
            names = ", ".join(S.param_info(k).label for k in stage_keys)
            self.stage_note.setText(f"⚠ The base design has different stages, but {names} will take the same value "
                                    "in every stage of each case (the stage-by-stage values are replaced).")
            self.stage_note.show()
        else:
            self.stage_note.hide()

    def _type_changed(self, *_):
        t = self.type.currentData()
        self.vars.set_mode(t)
        self.type_help.setText(TYPE_HELP[t])
        self.sample_box.setVisible(t == "sample")
        self.power_box.setVisible(t in ("grid", "pairs"))
        self.od_box.setVisible(t == "offdesign")
        if t == "offdesign":
            self.fill_od_cases()
        if self.vars.rowCount() == 0 and not self._loading:
            self.vars.add_row("rpm_scale" if t == "offdesign" else "phi")
        self._emit()

    def _fill_menu(self):
        self.menu.clear()
        self.menu.addAction("New study", self.new_study)
        a = self.menu.addAction("New grid-independence study", self.new_grid_study)
        a.setToolTip("Coarser, current and finer grid of the base design, to check that the results "
                     "do not depend on the grid")
        self.menu.addSeparator()
        studies = S.list_studies(self.doc.base_dir, self.doc.project)
        if not studies:
            a = self.menu.addAction("No studies in this project yet")
            a.setEnabled(False)
        for d in studies:
            n = sum(1 for c in d.iterdir() if (c / "result.json").exists())
            self.menu.addAction(f"{d.name}    ({n} cases computed)", lambda d=d: self.open_study.emit(str(d)))

    def refresh_base(self):
        p = self.doc.project
        st = p.machine.stage_list()[0]
        kind = "turbine" if p.machine.turbo_type == "T" else "compressor"
        self.base.setText(f"Base design: <b>{self.doc.title}</b> — {kind}, {p.machine.n_stages} stages, "
                          f"φ {st.flow_coeff:.3g}, ψ {st.loading_coeff:.3g}, R {st.reaction:.3g}, "
                          f"{p.machine.rpm:.0f} rpm, {p.machine.mass_flow:.4g} kg/s, "
                          f"{p.solver.nsteps_max} steps. Every case starts from it and changes only the "
                          f"variables below.")
        if not self.steps_on.isChecked():
            self.steps.blockSignals(True)
            self.steps.setValue(p.solver.nsteps_max)
            self.steps.blockSignals(False)
        self.steps.setEnabled(self.steps_on.isChecked())
        self.vars.project = p
        for r in self.vars.rows:
            r.refresh_base()
        self._check_stage_note()
        if not self.power_on.isChecked():          # start the target power at the base design's
            try:
                import math
                u = p.machine.rpm * 2 * math.pi / 60
                pw = sum(s.loading_coeff * (u * s.radius) ** 2 for s in p.machine.stage_list()) \
                    * p.machine.mass_flow / 1000
                if pw > 0:
                    self.power.blockSignals(True)
                    self.power.setValue(round(pw, 1))
                    self.power.blockSignals(False)
            except Exception:  # noqa: BLE001
                pass

    def fill_od_cases(self, select: Optional[str] = None):
        cur = select or self.od_case.currentData()
        self.od_case.blockSignals(True)
        self.od_case.clear()
        root = (self.doc.base_dir / self.doc.project.workdir).resolve()
        for d in S.computed_cases(self.doc.base_dir, self.doc.project):
            self.od_case.addItem(d.name, str(d / "stage_new.dat"))
        if cur and self.od_case.findData(cur) < 0:
            p = Path(cur)
            lab = p.parent.name if p.parent.parent == root else str(p)
            self.od_case.addItem(lab, cur)
        if cur:
            self.od_case.setCurrentIndex(max(0, self.od_case.findData(cur)))
        elif self.od_case.count() and self.doc.case_dir.joinpath("stage_new.dat").exists():
            self.od_case.setCurrentIndex(max(0, self.od_case.findData(str(self.doc.case_dir / "stage_new.dat"))))
        self.od_case.blockSignals(False)
        self._od_info()

    def _od_info(self, *_):
        f = self.od_case.currentData()
        if not f:
            self.od_info.setText("No computed case yet: run the design point in Single design first.")
            return
        import json
        rj = Path(f).parent / "result.json"
        try:
            r = json.loads(rj.read_text(encoding="utf-8"))
            self.od_info.setText(f"{r.get('status', '?').replace('_', ' ')} · η_tt {r.get('eta_tt', 0):.4f} · "
                                 f"{(r.get('power_kw') or 0) / 1000:.3f} MW · {r.get('mass_flow') or 0:.3f} kg/s")
        except (OSError, ValueError, TypeError):
            self.od_info.setText(str(f))

    def _browse_stage(self):
        start = str(self.doc.base_dir / self.doc.project.workdir)
        p, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Solution of the design point", start,
                                                     "Stagen / Multall input (stage_new.dat);;All files (*)")
        if p:
            self.fill_od_cases(select=str(Path(p).resolve()))
            self._emit()

    # ---------------------------------------------------------------- data
    def study(self) -> S.Study:
        t = self.type.currentData()
        st = S.Study(name=self.name.text().strip(), type=t, variables=self.vars.variables(),
                     n=self.n.value(), method=self.method.currentData(), seed=self.seed.value(),
                     jobs=self.jobs.value())
        if t in ("grid", "pairs") and self.power_on.isChecked():
            st.psi_from_power_kw = self.power.value()
        if t == "offdesign":
            f = self.od_case.currentData() or ""
            if f:
                try:      # relative to the project folder when possible (the project can be moved)
                    f = os.path.relpath(f, self.doc.base_dir)
                except ValueError:    # another drive on Windows
                    pass
            st.base_stage_file = f.replace("\\", "/")
        if self.steps_on.isChecked():
            st.nsteps = self.steps.value()
        return st

    def set_study(self, st: S.Study) -> None:
        self._loading = True
        self.name.setText(st.name)
        self.type.setCurrentIndex(max(0, self.type.findData(st.type)))
        self._type_changed()
        self.vars.set_variables(st.variables)
        self.n.setValue(st.n)
        self.method.setCurrentIndex(max(0, self.method.findData(st.method)))
        self.seed.setValue(st.seed)
        self.power_on.setChecked(bool(st.psi_from_power_kw))
        if st.psi_from_power_kw:
            self.power.setValue(st.psi_from_power_kw)
        self.power.setEnabled(self.power_on.isChecked())
        self.steps_on.setChecked(st.nsteps is not None)
        self.refresh_base()
        if st.nsteps:
            self.steps.setValue(st.nsteps)
        self.jobs.setValue(min(st.jobs, self.jobs.maximum()))
        if st.type == "offdesign":
            f = st.base_stage_file
            if f and not Path(f).is_absolute():
                f = str((self.doc.base_dir / f).resolve())
            self.fill_od_cases(select=f or None)
        self._loading = False
        self.changed.emit()

    def show_summary(self, text: str, problems: List[str]) -> None:
        self.summary.setText(text)
        self.problems.setText("\n".join(f"• {p}" for p in problems))
        self.problems.setVisible(bool(problems))
