"""3D tab: the blade rows of the design (from Stagen) or of the solved case (Multall
grid, optionally coloured by a flow quantity), full annulus or a sector, with STL export."""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Optional

import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets

from multall_tool.geometry3d import MachineGeom, from_grid, from_stage_file, machine_triangles, write_stl

from .. import theme
from ..document import ProjectDocument
from ..widgets.common import PlotWidget, Task, button, muted, run_task

FIELDS = [("", "Row type (stator / rotor)"), ("pstat", "Static pressure [Pa]"),
          ("mach_rel", "Relative Mach"), ("mach_abs", "Absolute Mach"), ("entropy", "Entropy [J/kg K]"),
          ("tstat", "Static temperature [K]")]


def _design_geometry(project, base_dir) -> MachineGeom:
    """Run only Meangen + Stagen in a temporary folder and read the sections."""
    from multall_tool.preview import exact_preview
    tmp = Path(tempfile.mkdtemp(prefix="mt_geom_"))
    try:
        pv = exact_preview(project, base_dir, workdir=tmp)
        if not (tmp / "stage_new.dat").exists():
            msg = "; ".join(str(i) for i in pv.issues if i.level == "error") or "Stagen did not run"
            raise RuntimeError(msg)
        return from_stage_file(tmp / "stage_new.dat")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _grid_geometry(case: str, field_name: str) -> MachineGeom:
    return from_grid(case, field_name=field_name or None)


class ColorBar(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(34)
        self.lo = self.hi = None
        self.label = ""

    def set_range(self, lo, hi, label):
        self.lo, self.hi, self.label = lo, hi, label
        self.setVisible(lo is not None)
        self.update()

    def paintEvent(self, e):  # noqa: N802
        if self.lo is None:
            return
        from matplotlib import colormaps
        p = QtGui.QPainter(self)
        w = self.width() - 20
        grad = QtGui.QLinearGradient(10, 0, 10 + w, 0)
        cm = colormaps["viridis"]
        for t in np.linspace(0, 1, 9):
            r, g, b, _ = cm(t)
            grad.setColorAt(t, QtGui.QColor.fromRgbF(r, g, b))
        p.fillRect(10, 2, w, 12, grad)
        p.setPen(QtGui.QColor(theme.MUTED))
        fmt = (lambda v: f"{v:.4g}")
        p.drawText(QtCore.QRect(10, 15, w, 18), QtCore.Qt.AlignLeft, fmt(self.lo))
        p.drawText(QtCore.QRect(10, 15, w, 18), QtCore.Qt.AlignHCenter, self.label)
        p.drawText(QtCore.QRect(10, 15, w, 18), QtCore.Qt.AlignRight, fmt(self.hi))


class View3DPanel(QtWidgets.QWidget):
    def __init__(self, doc: ProjectDocument, parent=None):
        super().__init__(parent)
        self.doc = doc
        self.geom: Optional[MachineGeom] = None
        self._task: Optional[Task] = None
        self._design_stale = True

        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)

        bar = QtWidgets.QHBoxLayout()
        self.source = QtWidgets.QComboBox()
        self.source.addItem("Design geometry (Meangen + Stagen)", "design")
        self.source.addItem("Solver grid (Multall results)", "grid")
        self.source.setToolTip("Design: the blades as Stagen generates them (no need to run Multall).\n"
                               "Solver grid: the blade surfaces of Multall's grid, with the flow on them.")
        self.btn_load = button("Show", "primary")
        self.btn_load.clicked.connect(self.load)
        bar.addWidget(QtWidgets.QLabel("Source"))
        bar.addWidget(self.source, 1)
        bar.addWidget(QtWidgets.QLabel("Colour"))
        self.field = QtWidgets.QComboBox()
        for k, t in FIELDS:
            self.field.addItem(t, k)
        bar.addWidget(self.field, 1)
        bar.addWidget(self.btn_load)
        lay.addLayout(bar)

        opts = QtWidgets.QHBoxLayout()
        self.full = QtWidgets.QRadioButton("Full annulus")
        self.sector = QtWidgets.QRadioButton("Sector:")
        self.full.setChecked(True)
        self.nblades = QtWidgets.QSpinBox()
        self.nblades.setRange(1, 200)
        self.nblades.setValue(3)
        self.nblades.setSuffix(" blades / row")
        self.hub = QtWidgets.QCheckBox("Hub")
        self.hub.setChecked(True)
        self.casing = QtWidgets.QCheckBox("Casing (transparent)")
        for w in (self.full, self.sector, self.nblades, self.hub, self.casing):
            opts.addWidget(w)
        opts.addStretch(1)
        for name, key in (("Iso", "iso"), ("Side", "side"), ("Axial", "axial")):
            b = button(name)
            b.clicked.connect(lambda _=False, k=key: self._view(k))
            opts.addWidget(b)
        b = button("Close-up", tip="Zoom on the first blades")
        b.clicked.connect(lambda: self.viewer and self.viewer.zoom_to_blades())
        opts.addWidget(b)
        lay.addLayout(opts)
        for w in (self.full, self.sector, self.hub, self.casing):
            w.toggled.connect(self._apply_options)
        self.nblades.valueChanged.connect(self._apply_options)

        self.stack = QtWidgets.QStackedWidget()
        self.viewer = None
        try:
            from ..widgets.viewer3d import BladeViewer
            self.viewer = BladeViewer()
            self.viewer.gl_failed.connect(self._gl_failed)
            self.stack.addWidget(self.viewer)
        except Exception as e:  # noqa: BLE001 - no OpenGL module
            self._gl_failed(str(e))
        self.fallback = PlotWidget(toolbar=True)
        self.stack.addWidget(self.fallback)
        lay.addWidget(self.stack, 1)
        self.colorbar = ColorBar()
        self.colorbar.hide()
        lay.addWidget(self.colorbar)

        bottom = QtWidgets.QHBoxLayout()
        self.info = muted("Press Show to build the 3D geometry.")
        bottom.addWidget(self.info, 1)
        self.btn_png = button("Save image…")
        self.btn_stl = button("Export STL…", tip="Triangulated surface for CAD / 3D printing, in millimetres. "
                                                "Exports what is shown (full annulus or sector).")
        self.btn_png.clicked.connect(self.save_png)
        self.btn_stl.clicked.connect(self.export_stl)
        bottom.addWidget(self.btn_png)
        bottom.addWidget(self.btn_stl)
        lay.addLayout(bottom)
        lay.addWidget(muted("Mouse: left drag rotates, right drag pans, wheel zooms, double click fits."))

        self.source.currentIndexChanged.connect(self._source_changed)
        doc.changed.connect(self._design_changed)
        doc.loaded.connect(self._project_loaded)
        self._project_loaded()

    # -------------------------------------------------------------- state
    def _has_grid(self) -> bool:
        return (self.doc.case_dir / "grid_out").exists()

    def _project_loaded(self):
        self.geom = None
        self._design_stale = True
        self.source.model().item(1).setEnabled(self._has_grid())
        self.source.setCurrentIndex(1 if self._has_grid() else 0)
        self._source_changed()
        if self.viewer is not None:
            self.viewer.set_geometry(None)
        self.colorbar.hide()
        self.info.setText("Press Show to build the 3D geometry.")

    def refresh_after_run(self):
        self.source.model().item(1).setEnabled(self._has_grid())

    def _design_changed(self, _path: str):
        self._design_stale = True
        if self.source.currentData() == "design" and self.geom is not None and self.geom.source == "stagen":
            self.info.setText("The design has changed: press Show to rebuild the geometry.")

    def _source_changed(self):
        grid = self.source.currentData() == "grid"
        has_flow = grid and (self.doc.case_dir / "flow_out").exists()
        self.field.setEnabled(has_flow)
        if not has_flow:
            self.field.setCurrentIndex(0)

    def _gl_failed(self, msg: str):
        self.viewer = None
        if hasattr(self, "stack"):
            self.stack.setCurrentWidget(self.fallback)
        self._gl_msg = msg

    # --------------------------------------------------------------- load
    def load(self):
        self.btn_load.setEnabled(False)
        src = self.source.currentData()
        if src == "design":
            self.info.setText("Running Meangen + Stagen…")
            self._task = run_task(Task(_design_geometry, self.doc.project.copy(), self.doc.base_dir))
        else:
            fld = self.field.currentData()
            self.info.setText("Reading the Multall grid" + (" and flow…" if fld else "…"))
            self._task = run_task(Task(_grid_geometry, str(self.doc.case_dir), fld))
        self._task.signals.done.connect(self._loaded)
        self._task.signals.failed.connect(self._failed)

    def _failed(self, msg: str):
        self.btn_load.setEnabled(True)
        self.info.setText("Could not build the geometry.")
        QtWidgets.QMessageBox.warning(self, "3D geometry", msg)

    def _loaded(self, geom: MachineGeom):
        self.btn_load.setEnabled(True)
        self.geom = geom
        n_bl = sum(b.n_blades for b in geom.blades)
        src = "Stagen sections" if geom.source == "stagen" else "Multall grid"
        self.info.setText(f"{len(geom.blades)} rows, {n_bl} blades — {src}"
                          + (f" — colour: {self.field.currentText()}" if geom.field_name else ""))
        if geom.field_range is not None:
            self.colorbar.set_range(*geom.field_range, self.field.currentText())
        else:
            self.colorbar.set_range(None, None, "")
        if self.viewer is not None and not (self.viewer.isValid() and self.viewer.ok):
            self._gl_failed("no OpenGL context")          # e.g. remote desktop without GPU
        if self.viewer is not None:
            self._apply_options(redraw=False)
            self.viewer.set_geometry(geom)
            self.stack.setCurrentWidget(self.viewer)
        else:
            self._draw_fallback()

    def _apply_options(self, *_a, redraw: bool = True):
        copies = 0 if self.full.isChecked() else self.nblades.value()
        self.nblades.setEnabled(self.sector.isChecked())
        if self.viewer is not None:
            self.viewer.set_options(copies=copies, hub=self.hub.isChecked(), casing=self.casing.isChecked(),
                                    color_by_field=bool(self.geom and self.geom.field_name))
        elif redraw and self.geom is not None:
            self._draw_fallback()

    def _view(self, key: str):
        if self.viewer is not None:
            self.viewer.set_view(key)

    # ------------------------------------------------------ no-OpenGL path
    def _draw_fallback(self):
        """matplotlib rendering (sector only) when OpenGL is not available."""
        from mpl_toolkits.mplot3d.art3d import Poly3DCollection
        from multall_tool.geometry3d import blade_triangles, rotate_x
        from ..widgets.viewer3d import ROTOR_RGB, STATOR_RGB, colormap
        g = self.geom
        fig = self.fallback.figure
        fig.clear()
        ax = fig.add_subplot(111, projection="3d")
        n = 3 if self.full.isChecked() else min(self.nblades.value(), 6)
        allp = []
        import dataclasses
        for b in g.blades:
            # thin the surface grid (not the triangles, which would leave holes)
            ks = max(1, b.x.shape[0] // 10)
            js = max(1, b.x.shape[1] // 35)
            sl = (slice(None, None, ks), slice(None, None, js))
            keep = lambda a: None if a is None else np.ascontiguousarray(
                np.concatenate([a[sl], a[-1:, ::js]]) if (a.shape[0] - 1) % ks else a[sl])
            bb = dataclasses.replace(b, x=keep(b.x), r=keep(b.r), th_a=keep(b.th_a), th_b=keep(b.th_b),
                                     val_a=keep(b.val_a), val_b=keep(b.val_b))
            t, v = blade_triangles(bb)
            for i in range(n):
                tt = rotate_x(t, i * b.pitch)
                if v is not None and g.field_range:
                    col = colormap(v.mean(axis=1), *g.field_range)
                else:
                    col = ROTOR_RGB if b.kind == "rotor" else STATOR_RGB
                ax.add_collection3d(Poly3DCollection(tt, facecolors=col, edgecolor="none", shade=True))
                allp.append(tt.reshape(-1, 3))
        P = np.concatenate(allp)
        lo, hi = P.min(axis=0), P.max(axis=0)
        c, s = 0.5 * (lo + hi), 0.5 * (hi - lo).max()
        ax.set_xlim(c[0] - s, c[0] + s); ax.set_ylim(c[1] - s, c[1] + s); ax.set_zlim(c[2] - s, c[2] + s)
        ax.set_box_aspect((1, 1, 1))
        ax.set_xlabel("x [m]"); ax.set_ylabel("r cos θ [m]"); ax.set_zlabel("r sin θ [m]")
        ax.view_init(elev=25, azim=-60)
        ax.set_title(f"{n} blades per row (OpenGL not available: static preview)")
        self.fallback.draw()
        self.stack.setCurrentWidget(self.fallback)

    # ------------------------------------------------------------- export
    def save_png(self):
        if self.geom is None:
            return
        p, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Save image", str(self.doc.case_dir / "blades_3d.png"),
                                                     "PNG image (*.png)")
        if not p:
            return
        if self.viewer is not None and self.stack.currentWidget() is self.viewer:
            self.viewer.snapshot().save(p)
        else:
            self.fallback.figure.savefig(p, dpi=150)
        self.info.setText(f"Saved {p}")

    def export_stl(self):
        if self.geom is None:
            QtWidgets.QMessageBox.information(self, "Export STL", "Press Show first.")
            return
        name = "blades_full.stl" if self.full.isChecked() else "blades_sector.stl"
        p, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Export STL", str(self.doc.case_dir / name),
                                                     "STL (*.stl)")
        if not p:
            return
        copies = None if self.full.isChecked() else self.nblades.value()
        tris = machine_triangles(self.geom, blades_per_row=copies, hub=self.hub.isChecked(),
                                 casing=False)
        write_stl(p, tris, scale=1000.0)
        self.info.setText(f"STL written ({len(tris):,} triangles, mm): {p}")
