"""Edición segura de los ficheros de entrada de Stagen (stagen.dat) y Multall
(stage_new.dat, formato NEW_READIN).

Los ficheros se leen como líneas y se localizan los datos por la etiqueta que
escribe Stagen, de modo que las ediciones no dependen de números de línea.
Basado en el parser de generate_and_run_turbine_sweep_cases (1).py."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Sequence

_FLOAT = re.compile(r"[-+]?\d*\.?\d+(?:[EeDd][-+]?\d+)?")


def _floats(line: str) -> List[float]:
    return [float(m.group(0).replace("D", "E").replace("d", "e")) for m in _FLOAT.finditer(line)]


def _is_data(line: str) -> bool:
    s = line.strip()
    return bool(s) and all(c in "0123456789+-. EeDd" for c in s)


def _fmt_block(values: Sequence[float], fmt: str, per_line: int = 8) -> List[str]:
    return [" " + " ".join(fmt.format(v) for v in values[i:i + per_line]) + "\n"
            for i in range(0, len(values), per_line)]


class LabelError(ValueError):
    pass


# ============================================================== stagen.dat
class StagenFile:
    """stagen.dat escrito por Meangen. Permite activar huelgo de punta en rotores."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.lines = self.path.read_text(encoding="utf-8", errors="ignore").splitlines()

    def km(self) -> int:
        for l in self.lines:
            if "IM, KM" in l or "IM,KM" in l:
                return int(_floats(l)[1])
        raise LabelError("No se encuentra 'IM, KM' en stagen.dat")

    def row_types(self) -> List[str]:
        return [l.split("=")[1].strip() for l in self.lines if "BLADE ROW  TYPE" in l]

    def set_tip_gap(self, frac: float, n_cells: int = 4, rows: Optional[Sequence[int]] = None) -> List[int]:
        """Activa huelgo de punta (fracción del span) en las filas indicadas
        (1-based) o en todos los rotores. Devuelve las filas modificadas."""
        km = self.km()
        ktips = km - int(n_cells)
        if ktips < 2:
            raise ValueError("n_cells demasiado grande para KM")
        types = self.row_types()
        targets = set(rows) if rows else {i + 1 for i, t in enumerate(types) if t.upper().startswith("R")}
        row, done = 0, []
        for i, l in enumerate(self.lines):
            if "BLADE ROW NUMBER" in l:
                row = int(_floats(l)[-1])
            if "TIP GAPS, WALL ROTNS" in l and row in targets:
                t = l.split()
                vals = t[:8]
                vals[0], vals[1], vals[6] = str(ktips), str(km), f"{frac:.5f}"
                self.lines[i] = "  " + "  ".join(vals) + "    TIP GAPS, WALL ROTNS and RPMHUB"
                done.append(row)
        if not done:
            raise LabelError("No se encontró ninguna fila donde aplicar el huelgo")
        return done

    # Meangen's fixed table of relative axial spacing along the blade (fraction of chord → spacing)
    MEANGEN_SPACING = [(0.0, 0.5), (0.1, 0.7), (0.2, 1.0), (0.3, 1.4), (0.4, 2.0), (0.5, 3.0),
                       (0.6, 3.0), (0.7, 3.0), (0.8, 2.5), (0.9, 2.0), (1.0, 1.5)]

    def set_grid(self, g) -> bool:
        """Writes the grid of the project (config.Grid) over the one Meangen wrote. Lines whose
        values do not change are left untouched, so the default grid gives the same file."""
        def rewrite(i, new_vals, fmt, label, old_vals):
            if any(abs(a - b) > 1e-6 for a, b in zip(new_vals, old_vals)):
                self.lines[i] = fmt.format(*new_vals) + label
                return True
            return False
        im, km = int(round(g.im)), int(round(g.km))
        nrows = len(self.row_types())
        changed, row = False, 0
        table = [(x, (r ** g.edge_clustering) if g.edge_clustering != 1 else r) for x, r in self.MEANGEN_SPACING]
        ti = 0
        for i, l in enumerate(self.lines):
            v = _floats(l)
            if "IM, KM" in l:
                changed |= rewrite(i, (im, km), "{:10d}{:10d}", "     IM, KM ", v[:2])
            elif "FPRAT,  FPMAX" in l:
                changed |= rewrite(i, (g.fp_ratio, g.fp_max), "{:12.4f}{:12.4f}", "  FPRAT,  FPMAX", v[:2])
            elif "FRRAT,  FRMAX" in l:
                changed |= rewrite(i, (g.fr_ratio, g.fr_max), "{:12.4f}{:12.4f}", "  FRRAT,  FRMAX", v[:2])
            elif "BLADE ROW NUMBER" in l:
                row, ti = int(v[-1]), 0
            elif "NPOINTS_UP, NPOINTS_ON, NPOINTS_DWN" in l:
                up = int(g.n_up) + (int(g.n_extra) if row == 1 else 0)
                dn = int(g.n_down) + (int(g.n_extra) if row == nrows else 0)
                changed |= rewrite(i, (up, int(g.n_on), dn), "{:5d}{:5d}{:5d}",
                                   "      NPOINTS_UP, NPOINTS_ON, NPOINTS_DWN ", v[:3])
            elif "FRACTION AXIAL CHORD,  RELATIVE GRID SPACING" in l and ti < len(table):
                changed |= rewrite(i, table[ti], "{:15.4f}{:15.4f}",
                                   "     FRACTION AXIAL CHORD,  RELATIVE GRID SPACING", v[:2])
                ti += 1
            elif "XCUP, XCDWN, BETUP, BETDWN" in l:
                new = list(v[:4])
                if row == 1:
                    new[0] = g.inlet_length
                if row == nrows:
                    new[1] = g.outlet_length
                changed |= rewrite(i, new, "{:10.4f}{:10.4f}{:10.4f}{:10.4f}",
                                   "          XCUP, XCDWN, BETUP, BETDWN", v[:4])
        return changed

    def save(self, path: Optional[str | Path] = None) -> None:
        Path(path or self.path).write_text("\n".join(self.lines) + "\n", encoding="utf-8")


# ============================================================ stage_new.dat
@dataclass
class Row:
    number: int
    start: int
    end: int
    rpm_idx: int
    rpm: float
    rpm_hub: float
    p_idx: int
    p_up: float
    p_le: float
    p_te: float
    p_dn: float
    ktips: int
    ktipe: int
    n_blades: int

    @property
    def is_rotor(self) -> bool:
        return abs(self.rpm) > 1e-9 or abs(self.rpm_hub) > 1e-9


class StageFile:
    """stage_new.dat (NEW_READIN)."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.lines = self.path.read_text(encoding="utf-8", errors="ignore").splitlines(True)

    # --------------------------------------------------------- utilidades
    def _find(self, label: str, start: int = 0, end: Optional[int] = None) -> int:
        end = len(self.lines) if end is None else end
        for i in range(start, end):
            if label in self.lines[i]:
                return i
        raise LabelError(f"No se encuentra '{label}' en {self.path.name}")

    def _data_after(self, idx: int) -> int:
        j = idx + 1
        while j < len(self.lines) and not _is_data(self.lines[j]):
            j += 1
        return j

    def _values(self, label: str) -> tuple[int, List[float]]:
        j = self._data_after(self._find(label))
        return j, _floats(self.lines[j])

    def _block(self, label: str, n: int) -> tuple[int, int, List[float]]:
        i = self._find(label) + 1
        vals, s = [], None
        while i < len(self.lines) and len(vals) < n:
            if _is_data(self.lines[i]):
                s = i if s is None else s
                vals += _floats(self.lines[i])
            elif s is not None:
                break
            i += 1
        if len(vals) < n:
            raise LabelError(f"Bloque incompleto tras '{label}'")
        return s, i - 1, vals[:n]

    def _set_line(self, idx: int, values: Sequence[float], fmts: Sequence[str]) -> None:
        self.lines[idx] = " " + " ".join(f.format(v) for f, v in zip(fmts, values)) + "\n"

    # ------------------------------------------------------- controles
    @property
    def nsteps_conlim(self) -> tuple[int, float]:
        _, v = self._values("NSTEPS_MAX, CONLIM")
        return int(v[0]), v[1]

    def set_controls(self, nsteps: Optional[int] = None, conlim: Optional[float] = None,
                     cfl: Optional[float] = None, ilos: Optional[int] = None) -> None:
        if nsteps is not None or conlim is not None:
            j, v = self._values("NSTEPS_MAX, CONLIM")
            n = int(nsteps if nsteps is not None else v[0])
            c = conlim if conlim is not None else v[1]
            self.lines[j] = f"  {n:8d}  {c:.6f}\n"
        if cfl is not None:
            j, v = self._values("CFL,")
            v[0] = cfl
            self.lines[j] = " " + " ".join(f"{x:9.6f}" for x in v) + "\n"
        if ilos is not None:
            self.set_loss_model(int(ilos))

    # Valores por defecto de Stagen 18.1 para cada modelo de pérdidas
    MIXLEN_10 = (0.05, 0.05, 0.05, 0.05, 0.05, 0.03)    # FRACPB ×4, FRACPW, FRACPUP
    MIXLEN_100 = (0.02, 0.03, 0.03, 0.04, 1.0, 0.5)     # FRACPIN, LE, TE, DWN, FSTURB, TURBVIS_DAMP
    SA_FACTORS = (0.0, 1.0, 1.0, 1.0, 1.0, 2.0, 0.0, 0.0)  # FAC_STMIX, ST0-ST3, SFVIS, VORT, PGRAD
    SA_HEADER = " FAC_STMIX,FAC_ST0,FAC_ST1,FAC_ST2,FAC_ST3,FAC_SFVIS, FAC_VORT, FAC_PGRAD\n"

    @property
    def ilos(self) -> int:
        return int(self._values("ILOS")[1][0])

    def set_loss_model(self, ilos: int) -> None:
        """Cambia el modelo viscoso (10 longitud de mezcla, 100 nuevo modelo, 200
        Spalart-Allmaras) y, como haría Stagen, los bloques que dependen de él:
        - la línea de factores de Spalart-Allmaras tras la de REYNO (solo ILOS ≥ 200);
        - los límites de longitud de mezcla de cada fila, cuyo significado cambia entre
          ILOS = 10 (6 límites) e ILOS ≥ 100 (4 límites, FSTURB y TURBVIS_DAMP).
        Stagen escribe siempre el fichero para ILOS = 10; cambiar solo el número hacía
        que Multall leyera unos valores como otros (100) o abortara al leer (200)."""
        old = self.ilos
        j, v = self._values("ILOS")
        v[0] = ilos
        self.lines[j] = " " + " ".join(f"{int(x):9d}" for x in v) + "\n"
        if old == 0 or ilos == 0:
            if (old == 0) != (ilos == 0):
                raise ValueError("cambiar entre flujo no viscoso (ILOS = 0) y viscoso requiere regenerar "
                                 "el fichero con Stagen")
            return
        # factores S-A: cabecera + valores justo después de los valores de REYNO
        r = self._data_after(self._find("REYNO"))
        has_sa = r + 1 < len(self.lines) and "FAC_STMIX" in self.lines[r + 1]
        if ilos >= 200 and not has_sa:
            self.lines[r + 1:r + 1] = [self.SA_HEADER,
                                       "".join(f"{x:10.6f}" for x in self.SA_FACTORS) + "\n"]
        elif ilos < 200 and has_sa:
            del self.lines[r + 1:r + 3]
        # límites de longitud de mezcla: solo si cambia la familia (10 ↔ 100/200), para
        # no perder valores puestos a mano
        if (old >= 100) != (ilos >= 100):
            vals = self.MIXLEN_100 if ilos >= 100 else self.MIXLEN_10
            i = self._find("MIXING LENGTH LIMITS ON ALL BLADE ROWS") + 1
            for n in range(self.nrows):
                if not _is_data(self.lines[i + n]):
                    raise LabelError("límites de longitud de mezcla incompletos")
                self.lines[i + n] = "".join(f"{x:10.6f}" for x in vals) + "\n"

    def set_restart(self, on: bool = True) -> None:
        """IF_RESTART = 1: Multall arranca desde flow_out en lugar de la estimación inicial."""
        j, v = self._values("IF_RESTART")
        rest = [int(x) for x in v[1:]]
        self.lines[j] = " " + " ".join(f"{x:9d}" for x in [1 if on else 0] + rest) + "\n"

    @property
    def nrows(self) -> int:
        return int(self._values("NUMBER OF BLADE ROWS")[1][0])

    @property
    def im_km(self) -> tuple[int, int]:
        v = self._values("IM        KM")[1] if any("IM        KM" in l for l in self.lines) else None
        if v is None:
            raise LabelError("No se encuentra IM, KM")
        return int(v[0]), int(v[1])

    def grid_dims(self) -> tuple[int, int, int]:
        """(IM, JM total, KM). JM total = suma de los JM de cada fila."""
        im, km = self.im_km
        jm = 0
        for i, l in enumerate(self.lines):
            if re.search(r"^\s*JM\s+JLE\s+JTE", l):
                jm += int(_floats(self.lines[self._data_after(i)])[0])
        return im, jm, km

    # ------------------------------------------------------------ filas
    def rows(self) -> List[Row]:
        starts = [i for i, l in enumerate(self.lines) if "BLADE ROW NUMBER" in l]
        if len(starts) < self.nrows:
            raise LabelError(f"Se detectaron {len(starts)} filas y NROWS = {self.nrows}")
        try:
            tail = self._find("STARTING INLET BOUNDARY CONDITION DATA")
        except LabelError:
            tail = len(self.lines)
        out = []
        for n, s in enumerate(starts[:self.nrows]):
            e = (starts[n + 1] if n + 1 < self.nrows else tail) - 1
            ri = self._data_after(self._find("RPMROW", s, e))
            pi = self._data_after(self._find("PUPROW", s, e))
            ki = self._data_after(self._find("KTIPSTART", s, e))
            bi = self._data_after(self._find("NUMBER OF BLADES", s, e))
            r, p, k = _floats(self.lines[ri]), _floats(self.lines[pi]), _floats(self.lines[ki])
            out.append(Row(n + 1, s, e, ri, r[0], r[1], pi, *p[:4], int(k[0]), int(k[1]),
                           int(_floats(self.lines[bi])[0])))
        return out

    # ------------------------------------------------- contorno de entrada/salida
    def _kin(self) -> int:
        return int(self._values("NUMBER OF POINTS FOR INLET BOUNDARY CONDITIONS")[1][0])

    @property
    def inlet_p0(self) -> List[float]:
        return self._block("INLET STAGNATION PRESSURES", self._kin())[2]

    @property
    def inlet_t0(self) -> List[float]:
        return self._block("INLET STAGNATION TEMPERATURES", self._kin())[2]

    @property
    def pdown(self) -> tuple[float, float]:
        v = self._values("PDOWN_HUB")[1]
        return v[0], v[1]

    def set_inlet(self, p0: Optional[Sequence[float]] = None, t0: Optional[Sequence[float]] = None) -> None:
        for label, vals, fmt in (("INLET STAGNATION PRESSURES", p0, "{:9.1f}"),
                                 ("INLET STAGNATION TEMPERATURES", t0, "{:9.4f}")):
            if vals is None:
                continue
            s, e, old = self._block(label, self._kin())
            if len(vals) != len(old):
                raise ValueError(f"{label}: se esperaban {len(old)} valores")
            self.lines[s:e + 1] = _fmt_block(list(vals), fmt)

    def set_pdown(self, hub: float, tip: float) -> None:
        self._set_line(self._values("PDOWN_HUB")[0], (hub, tip), ("{:10.1f}", "{:10.1f}"))

    # ------------------------------------------------------- off-design
    def apply_offdesign(self, rpm_scale: float = 1.0, pdown_scale: float = 1.0,
                        pt_scale: float = 1.0, tt_scale: float = 1.0,
                        partition: str = "logpr") -> dict:
        """Escala rpm de rotores, P0/T0 de entrada y presión de salida, y
        reparte de nuevo las presiones iniciales por fila conservando el reparto
        del caso base (por log(PR) o por Δp). La presión de salida se escala con
        pdown_scale·pt_scale para mantener la relación de presiones base."""
        base = self.rows()
        self.set_inlet(p0=[p * pt_scale for p in self.inlet_p0],
                       t0=[t * tt_scale for t in self.inlet_t0])
        for r in self.rows():
            if r.is_rotor:
                self._set_line(r.rpm_idx, (r.rpm * rpm_scale, r.rpm_hub * rpm_scale), ("{:10.1f}", "{:10.1f}"))
        ph, pt = self.pdown
        ph, pt = ph * pdown_scale * pt_scale, pt * pdown_scale * pt_scale
        self.set_pdown(ph, pt)
        new = _repartition(base, base[0].p_up * pt_scale, 0.5 * (ph + pt), partition)
        for r, vals in zip(self.rows(), new):
            self._set_line(r.p_idx, vals, ["{:10.1f}"] * 4)
        return {"rpm_scale": rpm_scale, "pdown_scale": pdown_scale, "pt_scale": pt_scale,
                "tt_scale": tt_scale, "pdown_hub": ph, "pdown_tip": pt}

    def save(self, path: Optional[str | Path] = None) -> None:
        Path(path or self.path).write_text("".join(self.lines), encoding="utf-8")


def _repartition(rows: List[Row], p_in: float, p_out: float, method: str):
    if method == "dp":
        drops = [r.p_up - r.p_dn for r in rows]
        tot = sum(drops)
        frac = [d / tot for d in drops]
    elif method == "logpr":
        logs = [math.log(r.p_up / r.p_dn) for r in rows]
        tot = sum(logs)
        frac = [g / tot for g in logs]
    else:
        raise ValueError("partition debe ser 'dp' o 'logpr'")
    if p_in <= p_out:
        raise ValueError("La presión de salida es mayor que la de entrada")
    out, pu = [], p_in
    for n, r in enumerate(rows):
        if method == "dp":
            pd = pu - frac[n] * (p_in - p_out)
        else:
            pd = pu / math.exp(frac[n] * math.log(p_in / p_out))
        if n == len(rows) - 1:
            pd = p_out
        den = r.p_up - r.p_dn
        a_le = (r.p_up - r.p_le) / den if abs(den) > 1e-12 else 0.0
        a_te = (r.p_up - r.p_te) / den if abs(den) > 1e-12 else 0.0
        out.append((pu, pu - a_le * (pu - pd), pu - a_te * (pu - pd), pd))
        pu = pd
    return out
