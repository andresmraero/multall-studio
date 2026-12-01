"""Left side of the Single design page: every input of the project in tabs."""
from __future__ import annotations

import dataclasses
import math
from typing import List

from PySide6 import QtCore, QtWidgets

from multall_tool.config import psi_for_power
from multall_tool.preview import Issue

from .. import fields as FD
from .. import theme
from ..document import ProjectDocument
from .common import button, muted
from .grid_tab import GridTab
from .param_form import DSpin, ParamForm


def _scroll(w: QtWidgets.QWidget) -> QtWidgets.QScrollArea:
    sa = QtWidgets.QScrollArea()
    sa.setWidgetResizable(True)
    sa.setFrameShape(QtWidgets.QFrame.NoFrame)
    sa.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
    inner = QtWidgets.QWidget()
    lay = QtWidgets.QVBoxLayout(inner)
    lay.setContentsMargins(14, 12, 14, 12)
    lay.addWidget(w)
    sa.setWidget(inner)
    return sa


class StagesTab(QtWidgets.QWidget):
    """Identical stages (one form) or one form per stage."""

    def __init__(self, doc: ProjectDocument, parent=None):
        super().__init__(parent)
        self.doc = doc
        self.forms: List[ParamForm] = []
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        top = QtWidgets.QHBoxLayout()
        self.same = QtWidgets.QCheckBox("All stages identical (repeating stage)")
        self.same.setToolTip("Unchecked: each stage gets its own R, φ, ψ, radius, chords…")
        self.same.toggled.connect(self._mode_changed)
        top.addWidget(self.same)
        top.addStretch(1)
        lay.addLayout(top)

        # power helper
        box = QtWidgets.QGroupBox("ψ from a target power")
        h = QtWidgets.QHBoxLayout(box)
        self.p_target = DSpin()
        self.p_target.setRange(1, 1e7)
        self.p_target.setDecimals(1)
        self.p_target.setSuffix("  kW")
        self.p_target.setValue(6300)
        b = button("Set ψ", tip="ψ = P / (ṁ U² N) at the design radius (TFG eq. 6.1). Identical stages: the same ψ "
                   "for all; stage by stage: every ψ is scaled by the same factor")
        b.clicked.connect(self._apply_power)
        h.addWidget(QtWidgets.QLabel("Power"))
        h.addWidget(self.p_target, 1)
        h.addWidget(b)
        lay.addWidget(box)

        self.holder = QtWidgets.QStackedWidget()
        lay.addWidget(self.holder, 1)
        doc.changed.connect(self._on_changed)
        doc.loaded.connect(self.rebuild)
        doc.loaded.connect(self._power_from_design)
        self.rebuild()
        self._power_from_design()

    def _power_from_design(self):
        """Start the target power at the power of the loaded design (ψ ṁ U² N), so that
        pressing «Set ψ» right away changes nothing, for turbines and compressors alike."""
        m = self.doc.project.machine
        try:
            st = m.stage_list()
            u = m.rpm * 2 * math.pi / 60
            p = sum(s.loading_coeff * (u * s.radius) ** 2 for s in st) * m.mass_flow / 1000
        except Exception:  # noqa: BLE001
            return
        if p > 0:
            self.p_target.setValue(round(p, 1))

    def _apply_power(self):
        m = self.doc.project.machine
        if m.stages:
            # stage by stage: scale every ψ by the same factor, keeping the user's split of the work
            u = m.rpm * 2 * math.pi / 60
            now = sum(s.loading_coeff * (u * s.radius) ** 2 for s in m.stages) * m.mass_flow
            if now > 0:
                k = self.p_target.value() * 1000 / now
                for i, s in enumerate(m.stages):
                    self.doc.set(f"machine.stages.{i}.loading_coeff", round(s.loading_coeff * k, 4))
        else:
            st = m.stage_list()[0]
            psi = psi_for_power(self.p_target.value() * 1000, m.mass_flow, m.rpm, st.radius, m.n_stages)
            self.doc.set("psi", round(psi, 4))
        self.refresh()

    def _mode_changed(self, same: bool):
        m = self.doc.project.machine
        if same and m.stages:
            m.stage = dataclasses.replace(m.stages[0])
            m.stages = None
            self.doc.touch()
        elif not same and not m.stages:
            m.stages = [dataclasses.replace(m.stage) for _ in range(m.n_stages)]
            self.doc.touch()
        self.rebuild()

    def _on_changed(self, path: str):
        if path == "machine.n_stages":
            m = self.doc.project.machine
            if m.stages:
                n = m.n_stages
                if len(m.stages) < n:
                    m.stages += [dataclasses.replace(m.stages[-1]) for _ in range(n - len(m.stages))]
                else:
                    m.stages = m.stages[:n]
                self.rebuild()

    def rebuild(self):
        m = self.doc.project.machine
        self.same.blockSignals(True)
        self.same.setChecked(not m.stages)
        self.same.blockSignals(False)
        while self.holder.count():
            w = self.holder.widget(0)
            self.holder.removeWidget(w)
            w.deleteLater()
        self.forms = []
        if not m.stages:
            f = ParamForm(self.doc, FD.STAGE, prefix=FD.stage_prefix(None))
            self.forms.append(f)
            self.holder.addWidget(_scroll(f))
        else:
            tabs = QtWidgets.QTabWidget()
            tabs.setDocumentMode(True)
            for i in range(len(m.stages)):
                f = ParamForm(self.doc, FD.STAGE, prefix=FD.stage_prefix(i))
                self.forms.append(f)
                tabs.addTab(_scroll(f), f"Stage {i + 1}")
            self.holder.addWidget(tabs)

    def refresh(self):
        for f in self.forms:
            f.refresh()

    def set_issues(self, issues: List[Issue]):
        for f in self.forms:
            f.set_issues(issues)


class TipGapTab(QtWidgets.QWidget):
    def __init__(self, doc: ProjectDocument, parent=None):
        super().__init__(parent)
        self.doc = doc
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.form = ParamForm(doc, FD.TIP_GAP)
        lay.addWidget(self.form)
        row = QtWidgets.QFormLayout()
        self.rows = QtWidgets.QLineEdit()
        self.rows.setPlaceholderText("all rotors")
        self.rows.setToolTip("Blade rows (1-based) with clearance. Rotors are rows 2, 4, 6… in a turbine and "
                             "1, 3, 5… in a compressor. Empty = all rotors.")
        self.rows.editingFinished.connect(self._write_rows)
        row.addRow("Rows with clearance", self.rows)
        lay.insertLayout(1, row)
        lay.addWidget(muted("The clearance is modelled with Multall's pinched-tip model: Stagen "
                            "writes KTIPS/KTIPE and FRACTIP for the selected rotor rows."))
        lay.addStretch(1)
        self.refresh()

    def _write_rows(self):
        t = self.rows.text().replace(";", ",").strip()
        try:
            v = [int(x) for x in t.split(",") if x.strip()] or None
        except ValueError:
            self.rows.setProperty("issue", "error")
            theme.repolish(self.rows)
            return
        self.rows.setProperty("issue", "")
        theme.repolish(self.rows)
        self.doc.set("tip_gap.rows", v)

    def refresh(self):
        self.form.refresh()
        r = self.doc.project.tip_gap.rows
        self.rows.setText(", ".join(map(str, r)) if r else "")

    def set_issues(self, issues):
        self.form.set_issues(issues)
        bad = next((i for i in issues if i.field == "tip_gap.rows"), None)
        self.rows.setProperty("issue", bad.level if bad else "")
        self.rows.setToolTip(bad.message if bad else "Blade rows (1-based) with clearance. Rotors are rows 2, 4, 6… "
                                                     "in a turbine and 1, 3, 5… in a compressor. Empty = all rotors.")
        theme.repolish(self.rows)


class DesignForm(QtWidgets.QTabWidget):
    def __init__(self, doc: ProjectDocument, parent=None):
        super().__init__(parent)
        self.doc = doc
        self.machine = ParamForm(doc, FD.MACHINE)
        self.stages = StagesTab(doc)
        inlet_box = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(inlet_box)
        v.setContentsMargins(0, 0, 0, 0)
        self.inlet = ParamForm(doc, FD.INLET)
        v.addWidget(self.inlet)
        g = QtWidgets.QGroupBox("Blade thickness (row 1 sections, reused by all rows)")
        gl = QtWidgets.QVBoxLayout(g)
        self.thick = ParamForm(doc, FD.THICKNESS)
        gl.addWidget(self.thick)
        v.addWidget(g)
        self.solver = ParamForm(doc, FD.SOLVER, advanced_title="Convergence assessment")
        self.tip = TipGapTab(doc)
        self.grid = GridTab(doc)
        self.addTab(_scroll(self.machine), "Machine")
        self.addTab(self.stages, "Stages")
        self.addTab(_scroll(inlet_box), "Inlet && gas")
        self.addTab(_scroll(self.solver), "Solver")
        self.addTab(_scroll(self.tip), "Tip gap")
        self.addTab(_scroll(self.grid), "Grid")
        self.setMinimumWidth(470)
        doc.loaded.connect(self.refresh)

    def refresh(self):
        for f in (self.machine, self.inlet, self.thick, self.solver):
            f.refresh()
        self.stages.rebuild()
        self.tip.refresh()
        self.grid.refresh()

    def set_issues(self, issues: List[Issue]):
        for f in (self.machine, self.inlet, self.thick, self.solver):
            f.set_issues(issues)
        self.stages.set_issues(issues)
        self.tip.set_issues(issues)
        self.grid.set_issues(issues)
        # mark tabs that contain errors / warnings
        groups = [("Machine", ("machine.turbo_type", "machine.n_stages", "machine.rpm", "machine.mass_flow",
                               "machine.design_radius_at", "machine.stages", "name")),
                  ("Stages", ("machine.stage.", "machine.stages.")),
                  ("Inlet && gas", ("inlet.", "gas.", "machine.thickness", "machine.thickness.")),
                  ("Solver", ("solver.",)),
                  ("Tip gap", ("tip_gap.",))]
        for idx, (name, prefixes) in enumerate(groups):
            lv = {i.level for i in issues if i.field and any(
                i.field.startswith(px) if px.endswith(".") else i.field == px for px in prefixes)}
            mark = " ●" if "error" in lv else (" ◐" if "warning" in lv else "")
            self.setTabText(idx, name + mark)
            self.tabBar().setTabTextColor(idx, QtCore.Qt.red if "error" in lv else
                                          (QtCore.Qt.darkYellow if "warning" in lv else self.palette().text().color()))
