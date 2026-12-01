"""Interactive 3D view of the blade rows (OpenGL through Qt, no extra libraries).

One blade per row is uploaded to the graphics card; the annulus is drawn by
repeating it with a rotation about the machine axis (uniform in the shader), so the
full TFG turbine (≈ 340 blades) stays fluid.

Mouse: left drag = rotate, right/middle drag = pan, wheel = zoom, double click = fit.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Optional

import numpy as np
from PySide6 import QtCore, QtGui
from PySide6.QtOpenGL import QOpenGLBuffer, QOpenGLShader, QOpenGLShaderProgram
from PySide6.QtOpenGLWidgets import QOpenGLWidget

from multall_tool.geometry3d import MachineGeom, blade_mesh, revolve_mesh

GL_FLOAT, GL_TRIANGLES = 0x1406, 0x0004
GL_DEPTH_TEST, GL_BLEND, GL_CULL_FACE = 0x0B71, 0x0BE2, 0x0B44
GL_COLOR_BUFFER_BIT, GL_DEPTH_BUFFER_BIT = 0x4000, 0x0100
GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA = 0x0302, 0x0303
GL_MULTISAMPLE = 0x809D

STATOR_RGB = (1.00, 0.55, 0.00)     # as in threed_plot.m
ROTOR_RGB = (0.25, 0.45, 0.95)
HUB_RGB = (0.62, 0.64, 0.67)
CASING_RGB = (0.75, 0.80, 0.86)
BG_TOP, BG_BOTTOM = (0.97, 0.98, 0.99), (0.86, 0.89, 0.93)

VERT = """
#version 120
attribute vec3 a_pos;
attribute vec3 a_nor;
attribute vec3 a_col;
uniform mat4 u_mvp;
uniform mat4 u_view;
uniform float u_rot;
varying vec3 v_nor;
varying vec3 v_col;
varying vec3 v_pos;
void main() {
    float c = cos(u_rot), s = sin(u_rot);
    vec3 p = vec3(a_pos.x, c * a_pos.y - s * a_pos.z, s * a_pos.y + c * a_pos.z);
    vec3 n = vec3(a_nor.x, c * a_nor.y - s * a_nor.z, s * a_nor.y + c * a_nor.z);
    v_nor = (u_view * vec4(n, 0.0)).xyz;
    v_pos = (u_view * vec4(p, 1.0)).xyz;
    v_col = a_col;
    gl_Position = u_mvp * vec4(p, 1.0);
}
"""

FRAG = """
#version 120
varying vec3 v_nor;
varying vec3 v_col;
varying vec3 v_pos;
uniform float u_alpha;
void main() {
    vec3 n = normalize(v_nor);
    vec3 v = normalize(-v_pos);
    if (dot(n, v) < 0.0) n = -n;                       // light both faces
    vec3 l1 = normalize(vec3(0.3, 0.6, 1.0));
    vec3 l2 = normalize(vec3(-0.6, -0.2, 0.5));
    float d = 0.62 * max(dot(n, l1), 0.0) + 0.25 * max(dot(n, l2), 0.0);
    vec3 h = normalize(l1 + v);
    float sp = 0.18 * pow(max(dot(n, h), 0.0), 40.0);
    gl_FragColor = vec4(v_col * (0.30 + d) + vec3(sp), u_alpha);
}
"""

BG_VERT = """
#version 120
attribute vec2 a_xy;
varying float v_t;
void main() { v_t = 0.5 * (a_xy.y + 1.0); gl_Position = vec4(a_xy, 0.999, 1.0); }
"""
BG_FRAG = """
#version 120
varying float v_t;
uniform vec3 u_top;
uniform vec3 u_bottom;
void main() { gl_FragColor = vec4(mix(u_bottom, u_top, v_t), 1.0); }
"""


@dataclass
class _Mesh:
    buf: QOpenGLBuffer
    count: int
    pitch: float = 0.0
    copies: int = 1
    alpha: float = 1.0
    row: int = 0


def colormap(vals: np.ndarray, lo: float, hi: float, name: str = "viridis") -> np.ndarray:
    from matplotlib import colormaps
    t = np.clip((vals - lo) / ((hi - lo) or 1.0), 0, 1)
    return colormaps[name](t)[..., :3]


class BladeViewer(QOpenGLWidget):
    gl_failed = QtCore.Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        fmt = QtGui.QSurfaceFormat()
        fmt.setDepthBufferSize(24)
        fmt.setSamples(4)
        self.setFormat(fmt)
        self.setMinimumSize(320, 240)
        self.setFocusPolicy(QtCore.Qt.StrongFocus)
        self.geom: Optional[MachineGeom] = None
        self.copies: Optional[int] = None        # blades per row (None = full annulus)
        self.show_hub = True
        self.show_casing = False
        self.color_by_field = False
        self.cmap = "viridis"
        self._meshes: List[_Mesh] = []
        self._dirty = True
        self._prog: Optional[QOpenGLShaderProgram] = None
        self._bg: Optional[QOpenGLShaderProgram] = None
        self._bg_buf: Optional[QOpenGLBuffer] = None
        self.ok = False
        # camera
        self.yaw, self.pitch_deg, self.dist = 35.0, 22.0, 1.0
        self.target = QtGui.QVector3D(0, 0, 0)
        self._radius = 1.0
        self._last = None

    # ------------------------------------------------------------ public
    def set_geometry(self, geom: Optional[MachineGeom], fit: bool = True) -> None:
        self.geom = geom
        self._dirty = True
        if fit:
            self.fit()
        self.update()

    def set_options(self, copies=None, hub=None, casing=None, color_by_field=None) -> None:
        if copies is not None:
            self.copies = None if copies <= 0 else copies
        if hub is not None:
            self.show_hub = hub
        if casing is not None:
            self.show_casing = casing
        if color_by_field is not None:
            self.color_by_field = color_by_field
        self._dirty = True
        self.update()

    def fit(self) -> None:
        if self.geom is None or not self.geom.blades:
            return
        lo, hi = self.geom.bounds
        c = 0.5 * (lo + hi)
        self.target = QtGui.QVector3D(float(c[0]), 0.0, 0.0)
        self._radius = float(np.linalg.norm(hi - lo)) * 0.5
        # whole bounding sphere inside the 30° field of view, with a small margin
        self.dist = self._radius / math.tan(math.radians(15.0)) * 0.8
        self.update()

    def set_view(self, which: str) -> None:
        # eye direction (cos p·sin yaw, sin p, cos p·cos yaw); the machine axis is X
        self.yaw, self.pitch_deg = {"iso": (35.0, 22.0), "side": (0.0, 0.0), "axial": (90.0, 0.0),
                                    "top": (0.0, 89.0)}[which]
        self.fit()

    def zoom_to_blades(self) -> None:
        """Close-up of the first blades (useful with the full annulus)."""
        if self.geom is None or not self.geom.blades:
            return
        b = self.geom.blades[0]
        rmax = float(b.r.max())
        lo, hi = self.geom.bounds
        self.target = QtGui.QVector3D(float(0.5 * (lo[0] + hi[0])), rmax, 0.0)   # first blades are at θ ≈ 0 (+Y)
        self.dist = float(hi[0] - lo[0]) * 1.4
        self.yaw, self.pitch_deg = 25.0, 55.0
        self.update()

    def snapshot(self) -> QtGui.QImage:
        return self.grabFramebuffer()

    # ---------------------------------------------------------------- GL
    def initializeGL(self):
        try:
            self._prog = QOpenGLShaderProgram(self)
            ok = self._prog.addShaderFromSourceCode(QOpenGLShader.Vertex, VERT)
            ok &= self._prog.addShaderFromSourceCode(QOpenGLShader.Fragment, FRAG)
            for i, n in enumerate(("a_pos", "a_nor", "a_col")):
                self._prog.bindAttributeLocation(n, i)
            ok &= self._prog.link()
            self._bg = QOpenGLShaderProgram(self)
            ok &= self._bg.addShaderFromSourceCode(QOpenGLShader.Vertex, BG_VERT)
            ok &= self._bg.addShaderFromSourceCode(QOpenGLShader.Fragment, BG_FRAG)
            self._bg.bindAttributeLocation("a_xy", 0)
            ok &= self._bg.link()
            if not ok:
                raise RuntimeError(self._prog.log() + self._bg.log())
            quad = np.array([-1, -1, 1, -1, 1, 1, -1, -1, 1, 1, -1, 1], dtype=np.float32)
            self._bg_buf = QOpenGLBuffer(QOpenGLBuffer.VertexBuffer)
            self._bg_buf.create()
            self._bg_buf.bind()
            self._bg_buf.allocate(quad.tobytes(), quad.nbytes)
            self._bg_buf.release()
            self.ok = True
        except Exception as e:  # noqa: BLE001
            self.ok = False
            self.gl_failed.emit(str(e))

    def _upload(self, pos: np.ndarray, nor: np.ndarray, col: np.ndarray) -> QOpenGLBuffer:
        data = np.concatenate([pos.reshape(-1, 3), nor.reshape(-1, 3), col.reshape(-1, 3)], axis=1)
        data = np.ascontiguousarray(data, dtype=np.float32)
        buf = QOpenGLBuffer(QOpenGLBuffer.VertexBuffer)
        buf.create()
        buf.bind()
        buf.allocate(data.tobytes(), data.nbytes)
        buf.release()
        return buf

    def _rebuild(self):
        for m in self._meshes:
            m.buf.destroy()
        self._meshes = []
        g = self.geom
        if g is None:
            return
        use_field = self.color_by_field and g.field_range is not None
        for b in g.blades:
            pos, nor, val = blade_mesh(b)
            if use_field and val is not None:
                col = colormap(val, *g.field_range, self.cmap)
            else:
                rgb = ROTOR_RGB if b.kind == "rotor" else STATOR_RGB
                col = np.broadcast_to(np.array(rgb, dtype=np.float32), pos.shape)
            n = b.n_blades if self.copies is None else min(self.copies, b.n_blades)
            self._meshes.append(_Mesh(self._upload(pos, nor, col), pos.shape[0] * 3, b.pitch, n, 1.0, b.row))
        for show, line, rgb, alpha in ((self.show_hub, g.hub, HUB_RGB, 1.0),
                                       (self.show_casing, g.casing, CASING_RGB, 0.22)):
            if show and line is not None:
                x, r = line
                # hub slightly inside / casing slightly outside the blade ends, so the
                # blade root and tip faces do not flicker against the wall (z-fighting)
                r = r * (0.998 if rgb is HUB_RGB else 1.002)
                step = max(1, len(x) // 300)
                pos, nor = revolve_mesh(x[::step], r[::step])
                col = np.broadcast_to(np.array(rgb, dtype=np.float32), pos.shape)
                self._meshes.append(_Mesh(self._upload(pos, nor, col), pos.shape[0] * 3, 0.0, 1, alpha))
        self._dirty = False

    def _matrices(self):
        w, h = max(self.width(), 1), max(self.height(), 1)
        proj = QtGui.QMatrix4x4()
        proj.perspective(30.0, w / h, self._radius * 0.01, self._radius * 50 + self.dist * 4)
        yaw, pit = math.radians(self.yaw), math.radians(self.pitch_deg)
        # orbit around the target; machine axis is X
        eye_dir = QtGui.QVector3D(math.cos(pit) * math.sin(yaw), math.sin(pit), math.cos(pit) * math.cos(yaw))
        eye = self.target + eye_dir * self.dist
        view = QtGui.QMatrix4x4()
        view.lookAt(eye, self.target, QtGui.QVector3D(0, 1, 0))
        return proj, view

    def paintGL(self):
        if not self.ok:
            return
        f = self.context().functions()
        f.glClearColor(*BG_BOTTOM, 1.0)
        f.glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        # background gradient
        f.glDisable(GL_DEPTH_TEST)
        self._bg.bind()
        self._bg_buf.bind()
        self._bg.enableAttributeArray(0)
        self._bg.setAttributeBuffer(0, GL_FLOAT, 0, 2, 8)
        self._bg.setUniformValue(self._bg.uniformLocation("u_top"), QtGui.QVector3D(*BG_TOP))
        self._bg.setUniformValue(self._bg.uniformLocation("u_bottom"), QtGui.QVector3D(*BG_BOTTOM))
        f.glDrawArrays(GL_TRIANGLES, 0, 6)
        self._bg.disableAttributeArray(0)
        self._bg_buf.release()
        self._bg.release()
        if self.geom is None:
            return
        if self._dirty:
            self._rebuild()
        f.glEnable(GL_DEPTH_TEST)
        f.glEnable(GL_MULTISAMPLE)
        proj, view = self._matrices()
        p = self._prog
        p.bind()
        p.setUniformValue(p.uniformLocation("u_mvp"), proj * view)
        p.setUniformValue(p.uniformLocation("u_view"), view)
        loc_rot, loc_alpha = p.uniformLocation("u_rot"), p.uniformLocation("u_alpha")
        for transparent in (False, True):
            if transparent:
                f.glEnable(GL_BLEND)
                f.glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
                f.glDepthMask(False)
            for m in self._meshes:
                if (m.alpha < 1.0) != transparent:
                    continue
                m.buf.bind()
                for i in range(3):
                    p.enableAttributeArray(i)
                    p.setAttributeBuffer(i, GL_FLOAT, 12 * i, 3, 36)
                p.setUniformValue1f(loc_alpha, m.alpha)
                for k in range(m.copies):
                    p.setUniformValue1f(loc_rot, k * m.pitch)
                    f.glDrawArrays(GL_TRIANGLES, 0, m.count)
                m.buf.release()
            if transparent:
                f.glDepthMask(True)
                f.glDisable(GL_BLEND)
        for i in range(3):
            p.disableAttributeArray(i)
        p.release()

    # ------------------------------------------------------------- mouse
    def mousePressEvent(self, e):  # noqa: N802
        self._last = e.position()

    def mouseMoveEvent(self, e):  # noqa: N802
        if self._last is None:
            return
        d = e.position() - self._last
        self._last = e.position()
        if e.buttons() & QtCore.Qt.LeftButton:
            self.yaw -= d.x() * 0.4
            self.pitch_deg = max(-89.0, min(89.0, self.pitch_deg + d.y() * 0.4))
        elif e.buttons() & (QtCore.Qt.RightButton | QtCore.Qt.MiddleButton):
            proj, view = self._matrices()
            inv, _ = view.inverted()
            right = inv.mapVector(QtGui.QVector3D(1, 0, 0))
            up = inv.mapVector(QtGui.QVector3D(0, 1, 0))
            s = self.dist * 0.0015
            self.target = self.target - right * (d.x() * s) + up * (d.y() * s)
        self.update()

    def mouseReleaseEvent(self, e):  # noqa: N802
        self._last = None

    def mouseDoubleClickEvent(self, e):  # noqa: N802
        self.fit()

    def wheelEvent(self, e):  # noqa: N802
        steps = e.angleDelta().y() / 120.0
        self.dist = max(self._radius * 0.02, self.dist * (0.88 ** steps))
        self.update()
