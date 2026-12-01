"""A form generated from a list of fields.F, bound to the ProjectDocument.

- Every widget writes to the document as soon as the value changes.
- refresh() reloads the values (after opening a project or a structural change).
- set_issues() marks fields that have validation problems (red / amber border
  and the message as tooltip).
"""
from __future__ import annotations

from typing import Dict, List, Optional

from PySide6 import QtCore, QtWidgets

from multall_tool.preview import Issue

from .. import theme
from ..document import ProjectDocument
from ..fields import F


class _NoWheelMixin:
    """Spin boxes and combos ignore the mouse wheel unless focused, so scrolling the
    form does not change values by accident."""

    def wheelEvent(self, e):  # noqa: N802 (Qt naming)
        if self.hasFocus():
            super().wheelEvent(e)
        else:
            e.ignore()


class DSpin(_NoWheelMixin, QtWidgets.QDoubleSpinBox):
    pass


class ISpin(_NoWheelMixin, QtWidgets.QSpinBox):
    pass


class Combo(_NoWheelMixin, QtWidgets.QComboBox):
    pass


class ParamForm(QtWidgets.QWidget):
    edited = QtCore.Signal(str)

    def __init__(self, doc: ProjectDocument, fields: List[F], prefix: Optional[str] = None,
                 advanced_title: str = "Advanced", parent=None):
        super().__init__(parent)
        self.doc = doc
        self.fields = fields
        self.prefix = prefix
        self._w: Dict[str, QtWidgets.QWidget] = {}
        self._opt: Dict[str, QtWidgets.QCheckBox] = {}
        self._base_tips: Dict[str, str] = {}
        self._loading = False

        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        main = QtWidgets.QFormLayout()
        self._setup_form(main)
        outer.addLayout(main)
        adv_fields = [f for f in fields if f.advanced]
        adv = None
        if adv_fields:
            self.adv_toggle = QtWidgets.QToolButton(text=f"▸  {advanced_title}")
            self.adv_toggle.setCheckable(True)
            self.adv_toggle.setStyleSheet("QToolButton { border: none; color: %s; font-weight: 600; padding: 6px 0; }"
                                          % theme.MUTED)
            outer.addWidget(self.adv_toggle)
            adv_box = QtWidgets.QWidget()
            adv = QtWidgets.QFormLayout(adv_box)
            self._setup_form(adv)
            adv.setContentsMargins(0, 0, 0, 0)
            adv_box.setVisible(False)
            outer.addWidget(adv_box)

            def toggle(on):
                adv_box.setVisible(on)
                self.adv_toggle.setText(("▾  " if on else "▸  ") + advanced_title)
            self.adv_toggle.toggled.connect(toggle)
        for f in fields:
            self._add(adv if f.advanced else main, f)
        outer.addStretch(1)
        self.refresh()
        doc.changed.connect(self._external_change)

    def _external_change(self, path: str) -> None:
        """Values changed from elsewhere (another form, 'Set ψ', a sweep helper…)."""
        if not self._loading:
            self.refresh()

    @staticmethod
    def _setup_form(lay: QtWidgets.QFormLayout) -> None:
        lay.setLabelAlignment(QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter)
        lay.setFieldGrowthPolicy(QtWidgets.QFormLayout.ExpandingFieldsGrow)
        lay.setHorizontalSpacing(14)
        lay.setVerticalSpacing(7)

    def path(self, f: F) -> str:
        return f.path.replace("{stage}", self.prefix) if self.prefix else f.path

    # ------------------------------------------------------------- widgets
    def _add(self, lay: QtWidgets.QFormLayout, f: F) -> None:
        p = self.path(f)
        if f.kind == "float":
            w = DSpin()
            w.setRange(f.lo, f.hi)
            w.setDecimals(f.decimals)
            w.setSingleStep(f.step)
            w.setKeyboardTracking(False)
            w.valueChanged.connect(lambda v, p=p: self._write(p, float(v)))
        elif f.kind == "int":
            w = ISpin()
            w.setRange(int(f.lo), int(f.hi))
            w.setSingleStep(int(f.step) or 1)
            w.setKeyboardTracking(False)
            w.valueChanged.connect(lambda v, p=p: self._write(p, int(v)))
        elif f.kind == "choice":
            w = Combo()
            for val, text in f.choices:
                w.addItem(text, val)
            w.currentIndexChanged.connect(lambda i, p=p, w=w: self._write(p, w.itemData(i)))
        elif f.kind == "bool":
            w = QtWidgets.QCheckBox()
            w.toggled.connect(lambda v, p=p: self._write(p, bool(v)))
        else:
            w = QtWidgets.QLineEdit()
            w.editingFinished.connect(lambda p=p, w=w: self._write(p, w.text().strip()))
        if f.unit and f.kind in ("float", "int"):
            w.setSuffix(f"  {f.unit}")
        w.setMinimumWidth(120)
        tip = f.tip
        self._base_tips[p] = tip
        w.setToolTip(tip)
        self._w[p] = w
        label = QtWidgets.QLabel(f.label)
        label.setToolTip(tip)
        if f.optional:
            row = QtWidgets.QWidget()
            h = QtWidgets.QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            cb = QtWidgets.QCheckBox(f.optional)
            cb.toggled.connect(lambda on, p=p, f=f, w=w: self._toggle_optional(p, f, w, on))
            h.addWidget(w, 1)
            h.addWidget(cb)
            self._opt[p] = cb
            lay.addRow(label, row)
        else:
            lay.addRow(label, w)

    def _toggle_optional(self, p: str, f: F, w: QtWidgets.QWidget, use_default: bool) -> None:
        w.setEnabled(not use_default)
        if self._loading:
            return
        if use_default:
            self.doc.set(p, None)
        else:
            self._write(p, self._value(w, f))
        self.edited.emit(p)

    @staticmethod
    def _value(w, f: F):
        if f.kind == "float":
            return float(w.value())
        if f.kind == "int":
            return int(w.value())
        if f.kind == "choice":
            return w.currentData()
        return None

    def _write(self, p: str, v) -> None:
        if self._loading:
            return
        if p in self._opt and self._opt[p].isChecked():
            return
        self.doc.set(p, v)
        self.edited.emit(p)

    # --------------------------------------------------------------- state
    def refresh(self) -> None:
        self._loading = True
        try:
            for f in self.fields:
                p = self.path(f)
                w = self._w[p]
                try:
                    v = self.doc.get(p)
                except (AttributeError, IndexError, KeyError, TypeError):
                    w.setEnabled(False)
                    continue
                if p in self._opt:
                    self._opt[p].setChecked(v is None)
                    w.setEnabled(v is not None)
                    if v is None:
                        continue
                w.blockSignals(True)
                if f.kind in ("float", "int"):
                    w.setValue(v)
                elif f.kind == "choice":
                    i = w.findData(v)
                    w.setCurrentIndex(max(i, 0))
                elif f.kind == "bool":
                    w.setChecked(bool(v))
                else:
                    w.setText("" if v is None else str(v))
                w.blockSignals(False)
        finally:
            self._loading = False

    def set_issues(self, issues: List[Issue]) -> None:
        worst: Dict[str, Issue] = {}
        rank = {"error": 3, "warning": 2, "info": 1}
        for i in issues:
            if i.field in self._w:
                if i.field not in worst or rank[i.level] > rank[worst[i.field].level]:
                    worst[i.field] = i
        for p, w in self._w.items():
            iss = worst.get(p)
            level = iss.level if iss else ""
            if w.property("issue") != level:
                w.setProperty("issue", level)
                theme.repolish(w)
            base = self._base_tips.get(p, "")
            w.setToolTip(f"{iss.message}\n\n{base}".strip() if iss else base)

    def widget(self, path: str) -> Optional[QtWidgets.QWidget]:
        return self._w.get(path)
