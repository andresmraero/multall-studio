"""Lector único de grid_out + flow_out y magnitudes derivadas.

Sustituye a multall_to_vtk_definitive.py, multall_to_matlab_with_losses.py y
al lector de dimensions.py:
- autodetecta enteros/reales de 4 u 8 bytes;
- detecta filas por IND (como plotall) y clasifica estátor/rotor por W(J);
- promedio másico pitchwise (SUB23 de plotall) vectorizado;
- coeficiente de pérdidas de entropía acumulado (como el TFG) o por fila;
- distribuciones a lo largo del span por promedio másico, por área o en un I fijo;
- exporta .mat (opcional) y .vts para ParaView/PyVista sin depender de PyVista.

Índices J/K son 0-based en Python.
"""
from __future__ import annotations

import base64
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
from scipy.io import FortranFile


# ------------------------------------------------------------------ lectura
def _try_grid(path: Path, it: str, rt: str):
    try:
        with FortranFile(path, "r") as f:
            nstep = int(f.read_ints(it)[0])
            ijk = f.read_ints(it)
            IM, JM, KM = map(int, ijk[:3])
            cp, ga = f.read_reals(rt)[:2]
            ind = f.read_ints(it)
            w = f.read_reals(rt)
            nb = f.read_ints(it)
            if not (ind.size == w.size == nb.size == JM):
                return None
            X = np.empty((JM, KM)); R = np.empty((JM, KM)); RT = np.empty((IM, JM, KM))
            for j in range(JM):
                for k in range(KM):
                    rec = f.read_reals(rt)
                    if rec.size != IM + 2:
                        return None
                    X[j, k], R[j, k] = rec[0], rec[1]
                    RT[:, j, k] = rec[2:]
        return dict(nstep=nstep, IM=IM, JM=JM, KM=KM, cp=float(cp), gamma=float(ga),
                    ind=ind.astype(int), w=w.astype(float), nblades=nb.astype(int),
                    x=X, r=R, rtheta=RT, int_t=it, real_t=rt)
    except Exception:
        return None


def read_grid(path: str | Path) -> Dict:
    for it, rt in (("i4", "f4"), ("i4", "f8"), ("i8", "f8"), ("i8", "f4")):
        g = _try_grid(Path(path), it, rt)
        if g:
            return g
    raise IOError(f"No se pudo interpretar {path} como grid_out de Multall")


def read_flow(path: str | Path, g: Dict) -> Dict[str, np.ndarray]:
    names = ["ro", "rovx", "rovr", "rovt", "roe", "dum", "q", "qq"]
    shape = (g["IM"], g["JM"], g["KM"])
    for rt in (g["real_t"], "f8" if g["real_t"] == "f4" else "f4"):
        try:
            out = {}
            with FortranFile(path, "r") as f:
                out["nstep"] = int(f.read_ints(g["int_t"])[0])
                for n in names:
                    a = f.read_reals(rt)
                    if a.size != np.prod(shape):
                        raise ValueError
                    out[n] = a.reshape(shape, order="F").astype(np.float64)
            return out
        except Exception:
            continue
    raise IOError(f"No se pudo leer {path}")


# ------------------------------------------------------------------ modelo
@dataclass
class BladeRow:
    index: int          # 0-based
    kind: str           # "Stator" | "Rotor"
    number: int         # nº de estátor o rotor (1-based)
    jle: int
    jte: int
    n_blades: int

    @property
    def label(self) -> str:
        return f"{self.kind} {self.number}"


class FlowField:
    def __init__(self, case_dir: str | Path, grid: str = "grid_out", flow: str = "flow_out"):
        case_dir = Path(case_dir)
        g = read_grid(case_dir / grid)
        self.g = g
        self.IM, self.JM, self.KM = g["IM"], g["JM"], g["KM"]
        self.cp, self.gamma = g["cp"], g["gamma"]
        self.cv = self.cp / self.gamma
        self.rgas = self.cp - self.cv
        self.x, self.r, self.rtheta = g["x"], g["r"], g["rtheta"]
        self.theta = self.rtheta / np.where(self.r == 0, 1e-30, self.r)[None]
        self.w = g["w"]
        self.nblades = g["nblades"]
        f = read_flow(case_dir / flow, g)
        self.nstep = f["nstep"]
        self._derive(f)
        self.sm = np.vstack([np.zeros((1, self.KM)),
                             np.cumsum(np.hypot(np.diff(self.x, axis=0), np.diff(self.r, axis=0)), axis=0)])
        self.rows = self._detect_rows()
        self._avg_cache: Dict[str, np.ndarray] = {}

    # --------------------------------------------------------- derivadas
    def _derive(self, f):
        ro = f["ro"]
        self.ro = ro
        self.vx, self.vr, self.vt = f["rovx"] / ro, f["rovr"] / ro, f["rovt"] / ro
        U = self.w[None, :, None] * self.r[None]
        self.u = np.broadcast_to(U, ro.shape)
        self.wt = self.vt - U
        vm2 = self.vx ** 2 + self.vr ** 2
        self.vm = np.sqrt(vm2)
        eke = vm2 + self.vt ** 2
        self.tstat = (f["roe"] / ro - 0.5 * eke) / self.cv
        self.pstat = self.rgas * self.tstat * ro
        a2 = self.gamma * self.rgas * self.tstat
        self.mach_abs = np.sqrt(np.maximum(eke / a2, 0))
        self.mach_rel = np.sqrt(np.maximum((vm2 + self.wt ** 2) / a2, 0))
        g, gm1 = self.gamma, self.gamma - 1
        fm = 1 + 0.5 * gm1 * self.mach_rel ** 2
        self.t0_rel = self.tstat * fm
        self.p0_rel = self.pstat * fm ** (g / gm1)
        self.t0_abs = self.t0_rel + (U * self.wt + 0.5 * U * U) / self.cp
        self.p0_abs = self.pstat * (fm * self.t0_abs / self.t0_rel) ** (g / gm1)
        self.alpha = np.degrees(np.arctan2(self.vt, self.vm))     # absoluto
        self.beta = np.degrees(np.arctan2(self.wt, self.vm))      # relativo
        im, km = (self.IM - 1) // 2, (self.KM - 1) // 2
        pref, roref = self.pstat[im, 0, km], ro[im, 0, km]
        # misma función de entropía que plotall: s = cv ln(p/pref) - cp ln(ρ/ρref)
        self.entropy = self.cv * np.log(self.pstat / pref) - self.cp * np.log(ro / roref)

    def field(self, name: str) -> np.ndarray:
        alias = {"mach": "mach_abs", "p": "pstat", "t": "tstat", "s": "entropy"}
        return getattr(self, alias.get(name, name))

    # -------------------------------------------------------------- filas
    def _detect_rows(self) -> List[BladeRow]:
        idx = np.where(self.g["ind"] == 1)[0]
        les, tes = idx[0::2], idx[1::2]
        rows, ns, nr = [], 0, 0
        for n, (a, b) in enumerate(zip(les, tes)):
            rot = abs(self.w[(a + b) // 2]) > 1e-9
            if rot:
                nr += 1
            else:
                ns += 1
            rows.append(BladeRow(n, "Rotor" if rot else "Stator", nr if rot else ns,
                                 int(a), int(b), int(self.nblades[(a + b) // 2])))
        return rows

    def inlet_plane(self, row: BladeRow, dj: int = 1) -> int:
        return max(row.jle - dj, 0)

    def exit_plane(self, row: BladeRow, dj: int = 1) -> int:
        return min(row.jte + dj, self.JM - 1)

    # ------------------------------------------------ promedio másico (SUB23)
    def pitch_mass_average(self, fld: np.ndarray) -> np.ndarray:
        """Promedio pitchwise ponderado por gasto en cada (J, K), como SUB23 de plotall.
        Devuelve (JM, KM)."""
        X, R, TH = self.x, self.r, self.theta
        x1 = (X[:, 1:] - X[:, :-1])[None]                 # (1, JM, KM-1)
        r1 = (R[:, 1:] - R[:, :-1])[None]
        Rk1, Rk = R[None, :, 1:], R[None, :, :-1]
        t1 = Rk1 * (TH[1:, :, 1:] - TH[:-1, :, :-1])
        t2 = Rk1 * (TH[:-1, :, 1:] - TH[:-1, :, :-1]) - Rk * (TH[1:, :, :-1] - TH[:-1, :, :-1])
        aqx = 0.5 * r1 * (t1 - t2)
        aqr = 0.5 * x1 * (t2 - t1)
        c4 = lambda a: a[:-1, :, :-1] + a[:-1, :, 1:] + a[1:, :, :-1] + a[1:, :, 1:]
        dflow = aqx * c4(self.ro * self.vx) + aqr * c4(self.ro * self.vr)
        sflow = dflow.sum(0)
        self._sflow = sflow                       # gasto por celda K en cada J (JM, KM-1)
        avg = (dflow * c4(fld) * 0.25).sum(0) / np.where(np.abs(sflow) < 1e-30, np.nan, sflow)
        self._last_cell_avg = avg
        out = np.empty((self.JM, self.KM))
        out[:, 1:-1] = 0.5 * (avg[:, 1:] + avg[:, :-1])
        out[:, 0] = 1.5 * avg[:, 0] - 0.5 * avg[:, 1]
        out[:, -1] = 1.5 * avg[:, -1] - 0.5 * avg[:, -2]
        return out

    def averaged(self, name: str) -> np.ndarray:
        if name not in self._avg_cache:
            self._avg_cache[name] = self.pitch_mass_average(self.field(name))
            self._avg_cache["_cell_" + name] = self._last_cell_avg
        return self._avg_cache[name]

    def plane_average(self, name: str, j: int) -> float:
        """Promedio másico de todo el plano J (pitch y span)."""
        self.averaged(name)
        cell, w = self._avg_cache["_cell_" + name][j], self._sflow[j]
        return float(np.nansum(cell * w) / np.nansum(w))

    # ------------------------------------------------- distribuciones radiales
    def span(self, j: int) -> np.ndarray:
        r = self.r[j]
        return (r - r[0]) / (r[-1] - r[0])

    def spanwise(self, name: str, j: int, mode: str = "mass", i: Optional[int] = None) -> np.ndarray:
        """Valor a lo largo del span en el plano J.
        mode='mass' promedio másico pitchwise · 'area' media aritmética en I ·
        'point' valor en el I indicado (por defecto, la mitad del canal)."""
        if name in ("loss", "loss_row"):
            raise ValueError("Usa loss_coefficient() para las pérdidas")
        if mode == "mass":
            return self.averaged(name)[j]
        f = self.field(name)
        if mode == "area":
            return f[:, j, :].mean(0)
        return f[(self.IM // 2) if i is None else i, j, :]

    def loss_coefficient(self, reference: str = "machine", dj: int = 1) -> np.ndarray:
        """Coeficiente de pérdidas de entropía (JM, KM):
            ω = (s̄(J) − s̄(Jref)) / (½ M_rel² γ R)̄
        reference='machine': Jref = primer plano (acumulado, como en el TFG).
        reference='row': Jref = entrada de la fila a la que pertenece J (pérdida de cada fila);
        como el fluido migra radialmente dentro de la fila, la referencia es la
        entropía media másica de todo el plano de entrada, no la del mismo radio."""
        s = self.averaged("entropy")
        if "_lossden" not in self._avg_cache:
            self._avg_cache["_lossden"] = self.pitch_mass_average(0.5 * self.mach_rel ** 2 * self.rgas * self.gamma)
        den = self._avg_cache["_lossden"]
        if reference == "machine":
            ref = np.broadcast_to(s[0], s.shape)
        else:
            ref = np.empty_like(s)
            bounds = [self.inlet_plane(r, dj) for r in self.rows]
            for n, j0 in enumerate(bounds):
                j1 = bounds[n + 1] if n + 1 < len(bounds) else self.JM
                ref[(0 if n == 0 else j0):j1] = self.plane_average("entropy", j0)
        return (s - ref) / np.where(np.abs(den) < 1e-30, np.nan, den)

    @staticmethod
    def span_average(values: np.ndarray, span: np.ndarray) -> float:
        return float(np.trapezoid(values, span) / (span[-1] - span[0]))

    # ---------------------------------------------------------------- Cp
    def cp_surface(self, row: BladeRow, k: Optional[int] = None, dj: int = 1,
                   mode: str = "auto") -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Cp en las dos caras del álabe a lo largo de la coordenada meridional,
        con referencia a la entrada de la fila (como Cp_plot.m).
        Devuelve (s_m normalizada, Cp cara de succión, Cp cara de presión)."""
        k = self.KM // 2 if k is None else k
        jr = self.inlet_plane(row, dj)
        p_ref = self.averaged("pstat")[jr, k]
        use_rel = row.kind == "Rotor" if mode == "auto" else mode == "rel"
        pt_ref = self.averaged("p0_rel" if use_rel else "p0_abs")[jr, k]
        jj = slice(row.jle, row.jte + 1)
        sm = self.sm[jj, k]
        sm = (sm - sm[0]) / (sm[-1] - sm[0])
        c1 = (self.pstat[0, jj, k] - p_ref) / (pt_ref - p_ref)
        c2 = (self.pstat[-1, jj, k] - p_ref) / (pt_ref - p_ref)
        return (sm, c1, c2) if c1.mean() < c2.mean() else (sm, c2, c1)

    # ---------------------------------------------------------- geometría
    def dimensions(self) -> Dict[str, float]:
        r0, rN = self.rows[0], self.rows[-1]
        return {
            "machine_length_m": float(self.x[rN.jte].max() - self.x[r0.jle].min()),
            "grid_length_m": float(self.x.max() - self.x.min()),
            "span_first_row_le_m": float(self.r[r0.jle, -1] - self.r[r0.jle, 0]),
            "span_first_row_max_m": float((self.r[r0.jle:r0.jte + 1, -1] - self.r[r0.jle:r0.jte + 1, 0]).max()),
            "span_last_row_te_m": float(self.r[rN.jte, -1] - self.r[rN.jte, 0]),
            "span_last_row_max_m": float((self.r[rN.jle:rN.jte + 1, -1] - self.r[rN.jle:rN.jte + 1, 0]).max()),
            "hub_radius_in_m": float(self.r[r0.jle, 0]),
            "tip_radius_out_m": float(self.r[rN.jte, -1]),
        }

    def xyz(self) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        X = np.broadcast_to(self.x[None], self.theta.shape)
        return X, self.r[None] * np.sin(self.theta), self.r[None] * np.cos(self.theta)

    # ---------------------------------------------------------- exportar
    EXPORT_FIELDS = ("ro", "vx", "vr", "vt", "wt", "pstat", "tstat", "p0_abs", "p0_rel", "t0_abs",
                     "t0_rel", "mach_abs", "mach_rel", "alpha", "beta", "entropy")

    def export_vts(self, path: str | Path, fields: Sequence[str] = EXPORT_FIELDS) -> Path:
        """StructuredGrid VTK XML (.vts), legible por ParaView y PyVista."""
        X, Y, Z = self.xyz()
        to_vtk = lambda a: np.ascontiguousarray(np.transpose(a, (2, 1, 0))).astype("<f4")   # i más rápido
        pts = np.stack([to_vtk(X), to_vtk(Y), to_vtk(Z)], axis=-1).reshape(-1, 3)

        def b64(a):
            raw = a.tobytes()
            return base64.b64encode(np.uint32(len(raw)).tobytes() + raw).decode("ascii")
        ext = f"0 {self.IM - 1} 0 {self.JM - 1} 0 {self.KM - 1}"
        parts = ['<?xml version="1.0"?>',
                 '<VTKFile type="StructuredGrid" version="0.1" byte_order="LittleEndian" header_type="UInt32">',
                 f'<StructuredGrid WholeExtent="{ext}">', f'<Piece Extent="{ext}">', "<PointData>"]
        for n in fields:
            parts.append(f'<DataArray type="Float32" Name="{n}" format="binary">{b64(to_vtk(self.field(n)).ravel())}</DataArray>')
        parts += ["</PointData>", "<Points>",
                  f'<DataArray type="Float32" NumberOfComponents="3" format="binary">{b64(pts.ravel())}</DataArray>',
                  "</Points>", "</Piece>", "</StructuredGrid>", "</VTKFile>"]
        Path(path).write_text("\n".join(parts), encoding="utf-8")
        return Path(path)

    def export_mat(self, path: str | Path, include_3d: bool = True) -> Path:
        """Exporta al .mat con los mismos nombres que multall_to_matlab_with_losses.py,
        para seguir usando los scripts de Matlab si se quiere."""
        from scipy.io import savemat
        X, Y, Z = self.xyz()
        d = {"IM": self.IM, "JM": self.JM, "KM": self.KM, "CP": self.cp, "GA": self.gamma,
             "RGAS": self.rgas, "CV": self.cv, "IND": self.g["ind"], "W": self.w, "NBLADES": self.nblades,
             "x_jk": self.x, "r_jk": self.r, "sm_jk": self.sm, "pitch_j": 2 * np.pi / self.nblades,
             "JLEE": np.array([r.jle for r in self.rows]), "JTEE": np.array([r.jte for r in self.rows]),
             "NROWS": len(self.rows)}
        if include_3d:
            loss = np.broadcast_to(self.loss_coefficient("machine")[None], self.ro.shape)
            d.update({"rtheta_ijk": self.rtheta, "theta_ijk": self.theta, "x_ijk": X, "y_ijk": Y, "z_ijk": Z,
                      "vx": self.vx, "vr": self.vr, "vt_abs": self.vt, "vt_rel": self.wt,
                      "tstat": self.tstat, "pstat": self.pstat, "mach_rel": self.mach_rel,
                      "mach_abs": self.mach_abs, "t0_rel": self.t0_rel, "p0_rel": self.p0_rel,
                      "t0_abs": self.t0_abs, "p0_abs": self.p0_abs, "entropy_loss_coeff": loss})
        savemat(path, d, do_compression=True)
        return Path(path)
