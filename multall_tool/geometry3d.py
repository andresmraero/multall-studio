"""3D blade geometry for viewing and CAD export.

Two sources:

- from_stage_file(stage_new.dat): the blade sections written by Stagen (for each row,
  3 sections from hub to tip with axial position, r·θ of one surface, tangential
  thickness and radius). Available as soon as Stagen has run, before Multall.
- from_grid(case_dir): the blade surfaces of Multall's grid (I = 1 and I = IM between
  the leading and trailing edges, as in threed_plot.m), optionally with a flow
  quantity on the surface (needs flow_out).

Coordinates: X axial, Y = r·cos θ, Z = r·sin θ (as in threed_plot.m).
One blade per row is stored; the full annulus is obtained by rotating it by
2π/N_blades (the viewer does this on the graphics card, the STL writer on the CPU).
"""
from __future__ import annotations

import math
import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

import numpy as np


@dataclass
class BladeGeom:
    row: int                    # 1-based
    kind: str                   # "stator" | "rotor"
    n_blades: int
    x: np.ndarray               # (nspan, nchord)
    r: np.ndarray               # (nspan, nchord)
    th_a: np.ndarray            # θ of one surface (nspan, nchord)
    th_b: np.ndarray            # θ of the other surface
    val_a: Optional[np.ndarray] = None   # optional scalar on each surface
    val_b: Optional[np.ndarray] = None

    @property
    def pitch(self) -> float:
        return 2 * math.pi / max(self.n_blades, 1)

    @property
    def label(self) -> str:
        return f"{self.kind.capitalize()} {(self.row + 1) // 2}"


@dataclass
class MachineGeom:
    source: str                         # "stagen" | "grid"
    blades: List[BladeGeom] = field(default_factory=list)
    hub: Optional[Tuple[np.ndarray, np.ndarray]] = None      # (x, r) along the machine
    casing: Optional[Tuple[np.ndarray, np.ndarray]] = None
    field_name: Optional[str] = None
    field_range: Optional[Tuple[float, float]] = None

    @property
    def bounds(self) -> Tuple[np.ndarray, np.ndarray]:
        xs = np.concatenate([b.x.ravel() for b in self.blades])
        rmax = max(float(b.r.max()) for b in self.blades)
        if self.casing is not None:
            rmax = max(rmax, float(self.casing[1].max()))
        return np.array([xs.min(), -rmax, -rmax]), np.array([xs.max(), rmax, rmax])


# ----------------------------------------------------------- stage_new.dat


def _floats(line: str) -> List[float]:
    out = []
    for t in line.replace("D", "E").split():
        try:
            out.append(float(t))
        except ValueError:
            break
    return out


def _read_section(lines: List[str], i: int, jm: int) -> Tuple[List[np.ndarray], int]:
    """From the line after 'ROW NUMBER … SECTION NUMBER …': skip the IF_DESIGN line,
    then 4 × (scale line + JM values): x, mean r·θ, tangential thickness, r."""
    i += 2                                   # header + IF_DESIGN line
    arrays = []
    for _ in range(4):
        scale = _floats(lines[i])
        i += 1
        vals: List[float] = []
        while len(vals) < jm:
            vals += _floats(lines[i])
            i += 1
        a = np.array(vals[:jm])
        f = scale[0] if scale else 1.0                  # scale factor
        s = scale[1] if len(scale) > 1 else 0.0         # offset (not given for the thickness)
        arrays.append(a * f + s)
    return arrays, i


def from_stage_file(path: str | Path, nspan: int = 9) -> MachineGeom:
    """Blades from Stagen's sections, linearly interpolated between them in span."""
    from .stage_file import StageFile
    st = StageFile(path)
    lines = st.lines
    rows = st.rows()
    jms = []
    for k, l in enumerate(lines):
        if l.split()[:3] == ["JM", "JLE", "JTE"]:
            v = _floats(lines[k + 1])
            jms.append((int(v[0]), int(v[1]), int(v[2])))
    geom = MachineGeom(source="stagen")
    hub_x, hub_r, tip_x, tip_r = [], [], [], []
    for n, row in enumerate(rows, start=1):
        jm, jle, jte = jms[n - 1]
        secs = []
        for k in range(row.start, row.end):
            if "SECTION NUMBER" in lines[k] and "ROW NUMBER" in lines[k]:
                arrays, _ = _read_section(lines, k, jm)
                secs.append(arrays)
        if not secs:
            continue
        x, yc, tk, r = (np.array([s[q] for s in secs]) for q in range(4))   # (nsec, jm)
        a, b = jle - 1, jte                                                # LE..TE inclusive
        # annulus: blade zone of every row (the gaps are joined by straight lines),
        # plus the inlet duct of the first row and the exit duct of the last one
        lo = 0 if n == 1 else a
        hi = jm if n == len(rows) else b
        hub_x += list(x[0, lo:hi]); hub_r += list(r[0, lo:hi])
        tip_x += list(x[-1, lo:hi]); tip_r += list(r[-1, lo:hi])
        x, yc, tk, r = x[:, a:b], yc[:, a:b], tk[:, a:b], r[:, a:b]
        # linear interpolation in span between the given sections
        f_old = np.linspace(0, 1, len(secs))
        f_new = np.linspace(0, 1, max(nspan, len(secs)))
        interp = lambda arr: np.array([[np.interp(fn, f_old, arr[:, j]) for j in range(arr.shape[1])]
                                       for fn in f_new])
        x, yc, tk, r = interp(x), interp(yc), interp(tk), interp(r)
        # The second array is r·θ of one blade surface (Multall's I = 1 side) and the
        # other surface is that minus the tangential thickness (I = IM side, one pitch
        # earlier). Checked against grid_out: identical except at the TE cusp.
        th_a = yc / r
        th_b = (yc - tk) / r
        geom.blades.append(BladeGeom(n, "rotor" if row.is_rotor else "stator", row.n_blades,
                                     x, r, th_a, th_b))
    if hub_x:
        o = np.argsort(hub_x)
        geom.hub = (np.array(hub_x)[o], np.array(hub_r)[o])
        o = np.argsort(tip_x)
        geom.casing = (np.array(tip_x)[o], np.array(tip_r)[o])
    return geom


# -------------------------------------------------------------- grid_out


def from_grid(case_dir: str | Path, field_name: Optional[str] = None, k_step: int = 1,
              j_step: int = 1) -> MachineGeom:
    """Blade surfaces of the Multall grid. field_name (e.g. 'pstat', 'mach_rel') puts that
    flow quantity on the surfaces (requires flow_out)."""
    from .flowfield import FlowField, read_grid
    case_dir = Path(case_dir)
    ff = None
    if field_name:
        ff = FlowField(case_dir)
        g = ff.g
    else:
        g = read_grid(case_dir / "grid_out")
    x, r, rt = g["x"], g["r"], g["rtheta"]
    im = g["IM"]
    idx = np.where(g["ind"] == 1)[0]
    geom = MachineGeom(source="grid", field_name=field_name)
    vals = []
    ks = np.r_[np.arange(0, g["KM"] - 1, k_step), g["KM"] - 1]
    for n, (jle, jte) in enumerate(zip(idx[0::2], idx[1::2]), start=1):
        js = np.r_[np.arange(jle, jte, j_step), jte]
        jmid = (jle + jte) // 2
        rot = abs(g["w"][jmid]) > 1e-9
        nb = int(g["nblades"][jmid])
        xx, rr = x[js][:, ks].T, r[js][:, ks].T                       # (nspan, nchord)
        rs = np.where(rr == 0, 1e-30, rr)
        th_a = rt[0][js][:, ks].T / rs
        th_b = rt[im - 1][js][:, ks].T / rs - 2 * math.pi / nb     # other side of the same blade
        b = BladeGeom(n, "rotor" if rot else "stator", nb, xx, rr, th_a, th_b)
        if ff is not None:
            fld = ff.field(field_name)
            b.val_a = fld[0][js][:, ks].T
            b.val_b = fld[im - 1][js][:, ks].T
            vals += [b.val_a.ravel(), b.val_b.ravel()]
        geom.blades.append(b)
    geom.hub = (x[:, 0].copy(), r[:, 0].copy())
    geom.casing = (x[:, -1].copy(), r[:, -1].copy())
    if ff is not None and vals:
        # 2–98 % percentiles: a few singular points at the edges (stagnation, TE) must not
        # stretch the scale and leave the whole blade in one colour
        allv = np.concatenate(vals)
        allv = allv[np.isfinite(allv)]
        lo, hi = (np.percentile(allv, [2, 98]) if allv.size else (0.0, 1.0))
        if hi <= lo:
            lo, hi = float(allv.min()), float(allv.max()) + 1e-12
        geom.field_range = (float(lo), float(hi))
    return geom


# ----------------------------------------------------------- triangulation


def cart(x, r, th):
    return np.stack([x, r * np.cos(th), r * np.sin(th)], axis=-1)


def _grid_tris(P: np.ndarray, flip: bool = False) -> np.ndarray:
    """Quads of a (ns, nc, 3) point grid as triangles (ntri, 3, 3)."""
    a, b = P[:-1, :-1], P[:-1, 1:]
    c, d = P[1:, 1:], P[1:, :-1]
    t1 = np.stack([a, b, c], axis=-2) if not flip else np.stack([a, c, b], axis=-2)
    t2 = np.stack([a, c, d], axis=-2) if not flip else np.stack([a, d, c], axis=-2)
    return np.concatenate([t1.reshape(-1, 3, 3), t2.reshape(-1, 3, 3)])


def _grid_vals(V: Optional[np.ndarray]) -> Optional[np.ndarray]:
    if V is None:
        return None
    a, b, c, d = V[:-1, :-1], V[:-1, 1:], V[1:, 1:], V[1:, :-1]
    t1 = np.stack([a, b, c], axis=-1).reshape(-1, 3)
    t2 = np.stack([a, c, d], axis=-1).reshape(-1, 3)
    return np.concatenate([t1, t2])


def blade_triangles(b: BladeGeom) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """One closed blade: both surfaces plus hub and tip caps.
    Returns (tris (n,3,3), values (n,3) or None)."""
    A = cart(b.x, b.r, b.th_a)
    B = cart(b.x, b.r, b.th_b)
    tris = [_grid_tris(A), _grid_tris(B, flip=True)]
    vals = [_grid_vals(b.val_a), _grid_vals(b.val_b)]
    for k, flip in ((0, True), (-1, False)):                # caps (strip between the surfaces)
        cap = np.stack([A[k], B[k]], axis=0)
        tris.append(_grid_tris(cap, flip))
        if b.val_a is not None:
            vals.append(_grid_vals(np.stack([b.val_a[k], b.val_b[k]], axis=0)))
    t = np.concatenate(tris)
    v = np.concatenate(vals) if b.val_a is not None else None
    return t, v


def revolve_triangles(x: np.ndarray, r: np.ndarray, n_theta: int = 96, inward: bool = False) -> np.ndarray:
    """Surface of revolution (hub or casing) from an x–r line."""
    th = np.linspace(0, 2 * math.pi, n_theta + 1)
    X = np.broadcast_to(x[None, :], (n_theta + 1, len(x)))
    R = np.broadcast_to(r[None, :], (n_theta + 1, len(x)))
    P = cart(X, R, np.broadcast_to(th[:, None], X.shape))
    return _grid_tris(P, flip=inward)


def rotate_x(t: np.ndarray, angle: float) -> np.ndarray:
    c, s = math.cos(angle), math.sin(angle)
    out = t.copy()
    y, z = t[..., 1], t[..., 2]
    out[..., 1] = c * y - s * z
    out[..., 2] = s * y + c * z
    return out


def normals(t: np.ndarray) -> np.ndarray:
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    return n / np.where(ln == 0, 1, ln)


# ------------------------------------------------------------------ export


def machine_triangles(geom: MachineGeom, rows: Optional[Sequence[int]] = None,
                      blades_per_row: Optional[int] = None, hub: bool = True,
                      casing: bool = False) -> np.ndarray:
    """All triangles of the machine (full annulus unless blades_per_row is given)."""
    out = []
    for b in geom.blades:
        if rows and b.row not in rows:
            continue
        t, _ = blade_triangles(b)
        n = b.n_blades if blades_per_row is None else min(blades_per_row, b.n_blades)
        for i in range(n):
            out.append(rotate_x(t, i * b.pitch))
    if hub and geom.hub is not None:
        out.append(revolve_triangles(*geom.hub, inward=True))
    if casing and geom.casing is not None:
        out.append(revolve_triangles(*geom.casing))
    return np.concatenate(out) if out else np.empty((0, 3, 3))


def write_stl(path: str | Path, tris: np.ndarray, name: str = "multall", scale: float = 1.0) -> Path:
    """Binary STL. scale = 1000 writes millimetres (usual in CAD)."""
    path = Path(path)
    t = (tris * scale).astype(np.float32)
    n = normals(tris).astype(np.float32)
    rec = np.zeros(len(t), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"], rec["v"] = n, t
    with open(path, "wb") as f:
        f.write(name.encode()[:80].ljust(80, b" "))
        f.write(struct.pack("<I", len(t)))
        f.write(rec.tobytes())
    return path


def export_stl(source: str | Path, path: str | Path, from_grid_out: bool = False,
               full_annulus: bool = True, hub: bool = True, mm: bool = True) -> Path:
    """Convenience: STL of a case folder (or a stage_new.dat)."""
    source = Path(source)
    if from_grid_out:
        geom = from_grid(source)
    else:
        f = source if source.is_file() else source / "stage_new.dat"
        geom = from_stage_file(f)
    tris = machine_triangles(geom, blades_per_row=None if full_annulus else 1, hub=hub)
    return write_stl(path, tris, scale=1000.0 if mm else 1.0)


# ------------------------------------------------------ mesh for rendering


def _grid_normals(P: np.ndarray) -> np.ndarray:
    """Smooth per-point normals of a (ns, nc, 3) surface grid."""
    ds = np.gradient(P, axis=0) if P.shape[0] > 1 else np.zeros_like(P)
    dc = np.gradient(P, axis=1)
    n = np.cross(ds, dc)
    ln = np.linalg.norm(n, axis=-1, keepdims=True)
    return n / np.where(ln == 0, 1, ln)


def _grid_vertex_tris(Q: np.ndarray) -> np.ndarray:
    """Per-vertex data of a (ns, nc, m) grid laid out as triangles (ntri, 3, m)."""
    a, b, c, d = Q[:-1, :-1], Q[:-1, 1:], Q[1:, 1:], Q[1:, :-1]
    t1 = np.stack([a, b, c], axis=-2).reshape(-1, 3, Q.shape[-1])
    t2 = np.stack([a, c, d], axis=-2).reshape(-1, 3, Q.shape[-1])
    return np.concatenate([t1, t2])


def blade_mesh(b: BladeGeom) -> Tuple[np.ndarray, np.ndarray, Optional[np.ndarray]]:
    """Render mesh of one blade: (pos (n,3,3), normals (n,3,3), values (n,3) or None).
    Surfaces get smooth normals; hub/tip caps flat ones. The viewer lights both faces,
    so the normal orientation does not matter."""
    A = cart(b.x, b.r, b.th_a)
    B = cart(b.x, b.r, b.th_b)
    pos = [_grid_vertex_tris(A), _grid_vertex_tris(B)]
    nor = [_grid_vertex_tris(_grid_normals(A)), _grid_vertex_tris(_grid_normals(B))]
    has_v = b.val_a is not None
    val = [_grid_vertex_tris(b.val_a[..., None])[..., 0], _grid_vertex_tris(b.val_b[..., None])[..., 0]] \
        if has_v else []
    for k in (0, -1):
        cap = np.stack([A[k], B[k]], axis=0)
        t = _grid_vertex_tris(cap)
        pos.append(t)
        nor.append(np.repeat(normals(t)[:, None, :], 3, axis=1))
        if has_v:
            val.append(_grid_vertex_tris(np.stack([b.val_a[k], b.val_b[k]], axis=0)[..., None])[..., 0])
    return (np.concatenate(pos), np.concatenate(nor), np.concatenate(val) if has_v else None)


def revolve_mesh(x: np.ndarray, r: np.ndarray, n_theta: int = 120) -> Tuple[np.ndarray, np.ndarray]:
    th = np.linspace(0, 2 * math.pi, n_theta + 1)
    X = np.broadcast_to(x[None, :], (n_theta + 1, len(x)))
    R = np.broadcast_to(r[None, :], (n_theta + 1, len(x)))
    P = cart(X, R, np.broadcast_to(th[:, None], X.shape))
    return _grid_vertex_tris(P), _grid_vertex_tris(_grid_normals(P))
