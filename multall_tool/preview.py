"""Vista previa 1D del diseño y validación de entradas, antes de lanzar Multall.

Dos niveles:
- quick_preview(project): cálculo analítico instantáneo en el radio de diseño
  (triángulos de velocidad, Mach, alturas de álabe, potencia). Sirve para refrescar
  la interfaz mientras se escribe. Solo turbinas.
- exact_preview(project, base_dir): ejecuta solo Meangen y Stagen (< 1 s) y lee
  sus salidas: geometría real, nº de álabes y tamaño de malla (con la comprobación
  de límites del ejecutable).

Ambos devuelven un Preview con la lista de avisos (Issue) de validate() más los
que salen del propio cálculo.

Convención de ángulos (la de Meangen): positivos si la componente tangencial va en
el sentido de giro; en el estátor son absolutos y en el rotor relativos.
"""
from __future__ import annotations

import math
import re
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

from .config import Project, StageDesign

# --------------------------------------------------------------------- avisos


@dataclass
class Issue:
    level: str          # error | warning | info
    field: str          # ruta del parámetro ('machine.stage.flow_coeff') o '' si es global
    message: str

    def __str__(self) -> str:
        tag = {"error": "ERROR", "warning": "WARNING", "info": "note"}[self.level]
        return f"[{tag}] {self.field + ': ' if self.field else ''}{self.message}"


def _stage_path(project: Project, i: int, name: str) -> str:
    return f"machine.stages.{i}.{name}" if project.machine.stages else f"machine.stage.{name}"


def validate(project: Project, base_dir: Optional[Path] = None, exes_required: bool = True) -> List[Issue]:
    """Comprueba las entradas sin calcular nada. Los 'error' impiden ejecutar.
    base_dir: si se da, comprueba también que existen los ejecutables (error si
    exes_required, aviso si no)."""
    out: List[Issue] = []
    E = lambda f, m: out.append(Issue("error", f, m))
    W = lambda f, m: out.append(Issue("warning", f, m))
    I = lambda f, m: out.append(Issue("info", f, m))
    m, g, inl, sol = project.machine, project.gas, project.inlet, project.solver

    if m.turbo_type not in ("T", "C"):
        E("machine.turbo_type", "must be 'T' (turbine) or 'C' (compressor)")
    if m.design_radius_at not in ("H", "M", "T"):
        E("machine.design_radius_at", "must be 'H', 'M' or 'T'")
    if m.n_stages < 1:
        E("machine.n_stages", "at least 1 stage")
    if m.stages and len(m.stages) != m.n_stages:
        E("machine.stages", f"{len(m.stages)} stages defined but n_stages = {m.n_stages}")
    for name, v in (("machine.rpm", m.rpm), ("machine.mass_flow", m.mass_flow),
                    ("inlet.p0_bar", inl.p0_bar), ("inlet.t0_k", inl.t0_k),
                    ("gas.rgas", g.rgas)):
        if not v > 0:
            E(name, "must be positive")
    if not 1.0 < g.gamma < 1.7:
        E("gas.gamma", "outside the physical range (1 < γ < 1.7)")
    if inl.p0_bar > 100:
        W("inlet.p0_bar", f"{inl.p0_bar} bar: is it in kPa or Pa? Meangen expects bar")
    if len(m.thickness) < 3:
        E("machine.thickness", "3 thickness sections (hub, mid, tip) are needed")

    try:
        stages = m.stage_list()
    except ValueError:
        stages = []
    if not m.stages:
        stages = stages[:1]                    # todas iguales: un solo aviso
    psi_lo, psi_hi = (0.8, 3.0) if m.turbo_type == "T" else (0.2, 0.6)
    for i, s in enumerate(stages):
        P = lambda n: _stage_path(project, i, n)
        tag = f"stage {i + 1}: " if m.stages else ""
        if not s.flow_coeff > 0:
            E(P("flow_coeff"), tag + "φ must be positive")
        elif not 0.3 <= s.flow_coeff <= 1.2:
            I(P("flow_coeff"), tag + f"φ = {s.flow_coeff:g} outside the usual range 0.3–1.2")
        if not s.loading_coeff > 0:
            E(P("loading_coeff"), tag + "ψ must be positive")
        elif not psi_lo <= s.loading_coeff <= psi_hi:
            I(P("loading_coeff"), tag + f"ψ = {s.loading_coeff:g} outside the usual range "
                                        f"{psi_lo:g}–{psi_hi:g}")
        if not 0.0 <= s.reaction <= 1.0:
            W(P("reaction"), tag + f"reaction {s.reaction:g} outside [0, 1]")
        for n in ("radius", "axial_chord_1", "axial_chord_2"):
            if not getattr(s, n) > 0:
                E(P(n), tag + "must be positive")
        for n in ("row_gap", "stage_gap"):
            v = getattr(s, n)
            if not v > 0:
                E(P(n), tag + "must be positive")
            elif v > 1.5:
                I(P(n), tag + f"gap of {v:g} chords is very large")
        for n in ("blockage_le", "blockage_te"):
            if not 0 <= getattr(s, n) < 0.2:
                W(P(n), tag + "blockage outside [0, 0.2)")
        if not 0.5 < s.eta_guess <= 1.0:
            E(P("eta_guess"), tag + "efficiency guess outside (0.5, 1]")
        for n in ("deviation_1", "deviation_2"):
            if getattr(s, n) < 0:
                E(P(n), tag + "Meangen requires positive deviation angles")
        if not 0 <= s.frac_twist <= 1:
            W(P("frac_twist"), tag + "FRAC_TWIST is normally between 0 and 1")

    if m.turbo_type == "C" and len(m.thickness) >= 3:
        tmax = max(t[0] for t in m.thickness[:3])
        if tmax > 0.15:
            I("machine.thickness.1.0", f"max thickness {tmax:g} × chord is a turbine value; Meangen's "
                                       "defaults for compressors are 0.075 (rotor) – 0.10 (stator)")
        s0 = stages[0] if stages else None
        if s0 is not None and s0.qo_le_1 > 90 and s0.qo_te_1 < 90:
            I(_stage_path(project, 0, "qo_le_1"), "QO angles 92/88/88/92 are Meangen's turbine defaults; "
                                                  "for compressors it uses 88/92/92/88")
    if m.stages and len(stages) > 1 and stages[0].flow_coeff > 0:
        # Meangen (axial, MIXTYP A) fixes the meridional velocity with stage 1 (VM_REF) and keeps it
        # in every stage: φ of later stages only changes their blade angles, not the flow.
        s1 = stages[0]
        for i, s in enumerate(stages[1:], 1):
            if s.radius <= 0:
                continue
            eff = s1.flow_coeff * s1.radius / s.radius
            if abs(s.flow_coeff - eff) > 0.005:
                W(_stage_path(project, i, "flow_coeff"),
                  f"stage {i + 1}: Meangen keeps the axial velocity of stage 1 in every stage, so this stage "
                  f"runs at φ ≈ {eff:.3f}, not {s.flow_coeff:g}; its blade angles would be drawn for "
                  f"{s.flow_coeff:g} and it would work off its design incidence. Use φ = {eff:.3f} here "
                  "(change φ of stage 1 to change the axial velocity, or the radius of this stage)")
    if sol.nsteps_max < 1:
        E("solver.nsteps_max", "must be ≥ 1")
    elif sol.nsteps_max < 3000:
        I("solver.nsteps_max", f"{sol.nsteps_max} steps: on the TFG case η_tt only settles "
                               "after ~5000 steps")
    if not sol.conlim > 0:
        E("solver.conlim", "must be positive")
    elif sol.conlim > 0.01:
        W("solver.conlim", f"CONLIM = {sol.conlim:g} is very loose")
    if sol.cfl is not None and not 0 < sol.cfl <= 0.8:
        W("solver.cfl", "CFL outside (0, 0.8]")
    if sol.ilos is not None and sol.ilos not in (10, 100, 200):
        W("solver.ilos", "usual ILOS values: 10, 100 or 200")

    tg = project.tip_gap
    if tg.enabled:
        for n in ("frac_le", "frac_te"):
            v = getattr(tg, n)
            if not 0 < v <= 0.1:
                W(f"tip_gap.{n}", f"clearance {v:g} of span outside (0, 0.1]")
        if not 1 <= tg.n_cells <= 12:
            W("tip_gap.n_cells", "grid points in the gap outside 1–12")
        if tg.rows:
            first = 1 if m.turbo_type == "C" else 2          # compressor: row 1 is the rotor
            rotors = list(range(first, 2 * m.n_stages + 1, 2))
            for r in tg.rows:
                if r not in rotors:
                    E("tip_gap.rows", f"row {r} is not a rotor (rotors: {', '.join(map(str, rotors))})")

    g = project.grid
    lim = project.executables.grid_limits()
    for n, v, lo, hi in (("im", g.im, 5, lim[0]), ("km", g.km, 5, lim[2])):
        if not lo <= v <= hi:
            E(f"grid.{n}", f"{n.upper()} = {v} outside {lo}–{hi} (limit of the Multall executable)")
        elif (v - 1) % 9:
            I(f"grid.{n}", f"{n.upper()} = {v}: the multigrid blocks fit best with 19, 28, 37, 46, 55 or 64 points")
    for n in ("fp_ratio", "fr_ratio"):
        v = getattr(g, n)
        if v < 1.0:
            E(f"grid.{n}", "expansion ratio below 1")
        elif v > 1.3:
            W(f"grid.{n}", f"expansion ratio {v:g} > 1.3: Denton warns that it generates numerical errors")
    for n in ("fp_max", "fr_max"):
        if getattr(g, n) < 1.0:
            E(f"grid.{n}", "max / min spacing ratio below 1")
    for n, v, lo in (("n_up", g.n_up, 5), ("n_on", g.n_on, 20), ("n_down", g.n_down, 5), ("n_extra", g.n_extra, 0)):
        if v < lo:
            E(f"grid.{n}", f"at least {lo} axial intervals")
    if g.n_on < 40:
        W("grid.n_on", f"only {g.n_on} axial intervals on the blade: the leading and trailing edges are poorly resolved")
    if not 0 <= g.edge_clustering <= 3:
        W("grid.edge_clustering", "edge clustering outside 0–3")
    for n in ("inlet_length", "outlet_length"):
        if not 0.1 <= getattr(g, n) <= 1.5:
            W(f"grid.{n}", "inlet / outlet length outside 0.1–1.5 axial chords")
    if tg.enabled:
        j = tip_gap_jump(project)
        if j and (j[0] > 2.0 or j[0] < 0.5):
            k = suggest_km_for_tip_gap(project)
            hint = f"; with {k[0]} it would be {k[1]:.1f}×" if k else \
                "; use more spanwise points (KM), fewer cells in the gap or a gentler spanwise expansion"
            W("tip_gap.n_cells", f"at the edge of the tip gap the next cell is {j[0]:.1f}× the gap cells "
                                 f"(clearance {j[1]:g} of span, {tg.n_cells} cells, KM = {g.km}); a jump that "
                                 f"large degrades the leakage flow (keep it below ~1.5–2){hint}")

    if base_dir is not None:
        for k, p in project.executables.resolve(Path(base_dir)).items():
            if not p.is_file():
                (E if exes_required else W)(f"executables.{k}", f"not found: {p}")
    return _dedupe(out)


def _dedupe(issues: List[Issue]) -> List[Issue]:
    seen, out = set(), []
    for i in issues:
        key = (i.level, i.field, i.message)
        if key not in seen:
            seen.add(key)
            out.append(i)
    return out


# ------------------------------------------------------------ resultados 1D


@dataclass
class RowPreview:
    stage: int
    row: int
    kind: str                       # stator | rotor
    angle_in: float                 # grados (abs. en estátor, rel. en rotor)
    angle_out: float
    mach_in: float
    mach_out: float
    vx: float
    r_hub: float                    # radios medios de la fila
    r_tip: float
    span_le: float
    span_te: float
    chord: float
    aspect: float                   # span / cuerda axial
    p_out_bar: Optional[float] = None
    t_out: Optional[float] = None
    n_blades: Optional[int] = None


@dataclass
class StagePreview:
    stage: int
    u: float                        # velocidad de arrastre en el radio de diseño [m/s]
    vx: float
    phi: float
    psi: float
    reaction: float
    dh0_kj: float                   # trabajo específico [kJ/kg]
    work_kw: float
    t0_in: float
    t0_out: float
    p0_in_bar: float
    p0_out_bar: float
    rows: List[RowPreview] = field(default_factory=list)


@dataclass
class Preview:
    source: str                     # analytic | meangen
    stages: List[StagePreview] = field(default_factory=list)
    power_kw: Optional[float] = None
    t0_out: Optional[float] = None
    p0_out_bar: Optional[float] = None
    pr_tt: Optional[float] = None
    grid: Optional[tuple] = None    # (IM, JM, KM) — exacto o estimado
    grid_estimated: bool = True
    grid_limits: Optional[tuple] = None
    issues: List[Issue] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not any(i.level == "error" for i in self.issues)

    @property
    def rows(self) -> List[RowPreview]:
        return [r for s in self.stages for r in s.rows]

    def summary(self) -> str:
        L = [f"Preview ({'Meangen + Stagen' if self.source == 'meangen' else 'instant 1D'})"]
        if self.power_kw is not None:
            pr = f"{self.pr_tt:.3f}" if self.pr_tt else "—"
            L.append(f"  Power ≈ {self.power_kw / 1000:.3f} MW   PR_tt ≈ {pr}   "
                     f"T0 exit ≈ {self.t0_out:.1f} K")
        if self.grid:
            lim = f" (limit {self.grid_limits[0]}×{self.grid_limits[1]}×{self.grid_limits[2]})" \
                if self.grid_limits else ""
            L.append(f"  Grid {'≈ ' if self.grid_estimated else ''}{self.grid[0]}×{self.grid[1]}×{self.grid[2]}{lim}")
        L.append("  stage row   type     ang_in  ang_out  M_in   M_out  span_le  span_te  h/c   blades")
        for r in self.rows:
            nb = f"{r.n_blades:5d}" if r.n_blades else "    —"
            L.append(f"  {r.stage:4d} {r.row:4d}  {r.kind:7s} {r.angle_in:7.2f} {r.angle_out:8.2f} "
                     f"{r.mach_in:6.3f} {r.mach_out:6.3f}  {1000 * r.span_le:6.1f}mm {1000 * r.span_te:6.1f}mm "
                     f"{r.aspect:5.2f} {nb}")
        for i in self.issues:
            L.append("  " + str(i))
        return "\n".join(L)


def spanwise_spacing(km: int, ratio: float, fmax: float) -> List[float]:
    """Relative spanwise cell sizes (sum 1) as Stagen generates them: geometric growth from
    hub and casing, capped at fmax × the wall cell."""
    n = int(km) - 1
    f1 = [ratio ** k for k in range(n)]
    fr = [min(f1[k], f1[n - 1 - k], fmax) for k in range(n)]
    s = sum(fr)
    return [x / s for x in fr]


def tip_gap_jump(project: Project, km: Optional[int] = None, n_cells: Optional[int] = None):
    """Size of the cell just below the tip gap divided by the size of the gap cells, as Multall
    builds the grid (it meshes the gap with n_cells equal cells and rescales the rest of the
    span). Returns (worst ratio, clearance) for the LE and TE clearance, or None."""
    tg, g = project.tip_gap, project.grid
    km = int(km or g.km)
    n = int(n_cells or tg.n_cells)
    ktips = km - n                                    # K of the first point of the gap (1-based)
    if ktips < 2:
        return None
    fr = spanwise_spacing(km, g.fr_ratio, g.fr_max)
    sum_gap = sum(fr[ktips - 1:km - 1])
    worst = None
    for f in (tg.frac_le, tg.frac_te):
        if not 0 < f < 1 or sum_gap >= 1:
            continue
        below = fr[ktips - 2] * (1 - f) / (1 - sum_gap)
        ratio = below / (f / n)
        key = max(ratio, 1 / ratio)
        if worst is None or key > max(worst[0], 1 / worst[0]):
            worst = (ratio, f)
    return worst


def suggest_km_for_tip_gap(project: Project, target: float = 1.6):
    """Smallest change that keeps the tip-gap jump below target with the same gap cells:
    the smallest multigrid-friendly KM within the executable limit and, if none is enough,
    also a gentler spanwise expansion. Returns (text, ratio) or None."""
    import dataclasses
    lim = project.executables.grid_limits()[2]
    kms = sorted(set([k for k in range(19, lim + 1, 9)] + [lim]))
    n0 = project.tip_gap.n_cells
    for n in [n0] + [c for c in (3, 2) if c < n0]:          # Denton: 3–5 cells in the gap
        for ratio in (project.grid.fr_ratio, 1.2, 1.15, 1.1):
            if ratio > project.grid.fr_ratio:
                continue
            q = project.copy()
            q.grid = dataclasses.replace(q.grid, fr_ratio=ratio)
            for km in kms:
                j = tip_gap_jump(q, km=km, n_cells=n)
                if j and 1 / target <= j[0] <= target:
                    parts = [f"KM = {km}"]
                    if ratio != project.grid.fr_ratio:
                        parts.append(f"spanwise expansion {ratio:g}")
                    if n != n0:
                        parts.append(f"{n} cells in the gap")
                    return ", ".join(parts), j[0]
    return None


def _estimate_grid(project: Project) -> tuple:
    """(IM, JM, KM) that Stagen will generate with the project's grid settings (exact for the
    axial points: Σ rows (up + on + down + 1) + inlet and outlet extras)."""
    g = project.machine and project.grid
    return int(g.im), g.jm(2 * project.machine.n_stages), int(g.km)


DE_HALLER_MIN = 0.72


def de_haller(r: "RowPreview") -> float:
    """Velocity ratio across the row (relative in a rotor, absolute in a stator) with the
    axial velocity constant along the row, as Meangen designs it: cos(in) / cos(out)."""
    return math.cos(math.radians(r.angle_in)) / math.cos(math.radians(r.angle_out))


def _derived_checks(pv: Preview, project: Project) -> None:
    out = pv.issues
    comp = project.machine.turbo_type == "C"
    for r in pv.rows:
        where = f"stage {r.stage}, {r.kind}"
        for a, lab in ((r.angle_in, "inlet"), (r.angle_out, "exit")):
            if abs(a) > 76:
                out.append(Issue("warning", "", f"{where}: {lab} angle {a:.1f}° is very high (large losses "
                                                "and deviation)"))
        if comp:
            dh = de_haller(r)
            repeat = not project.machine.stages and r.stage > 1     # same angles in every stage
            if dh < DE_HALLER_MIN and not repeat:
                where_dh = r.kind if not project.machine.stages else where
                out.append(Issue("warning", "machine.stage.loading_coeff" if not project.machine.stages else "",
                                 f"{where_dh}: de Haller {'W2/W1' if r.kind == 'rotor' else 'V3/V2'} = {dh:.2f} "
                                 f"< {DE_HALLER_MIN}: too much diffusion, the flow is likely to separate "
                                 "(lower ψ or raise φ)"))
            if r.mach_in > 1.0:
                out.append(Issue("warning", "", f"{where}: inlet Mach {r.mach_in:.2f} > 1 (shock losses; "
                                                "Meangen generates subsonic profiles)"))
            elif r.mach_in > 0.85:
                out.append(Issue("info", "", f"{where}: inlet Mach {r.mach_in:.2f}, transonic"))
            continue
        if r.mach_out > 1.0:
            out.append(Issue("warning", "", f"{where}: exit Mach {r.mach_out:.2f} > 1. Meangen generates "
                                            "subsonic profiles"))
        elif r.mach_out > 0.9:
            out.append(Issue("info", "", f"{where}: exit Mach {r.mach_out:.2f}, transonic"))
        if r.r_hub <= 0:
            out.append(Issue("error", "", f"{where}: hub radius ≤ 0 (blade taller than the radius)"))
        elif r.r_hub / r.r_tip < 0.5:
            out.append(Issue("warning", "", f"{where}: hub-to-tip ratio {r.r_hub / r.r_tip:.2f} < 0.5"))
        if r.aspect < 0.3:
            out.append(Issue("warning", "", f"{where}: aspect ratio {r.aspect:.2f}: very short blade, "
                                            "secondary losses dominate"))
    if pv.grid and pv.grid_limits:
        over = [f"{n}={d} > {m}" for n, d, m in zip(("IM", "JM", "KM"), pv.grid, pv.grid_limits) if d > m]
        if over:
            out.append(Issue("error", "", (("estimated " if pv.grid_estimated else "") + "grid exceeds the "
                                           "limits of the Multall executable: " + ", ".join(over))))


def quick_preview(project: Project, base_dir: Optional[Path] = None) -> Preview:
    """Cálculo 1D analítico en el radio de diseño, con el mismo modelo que Meangen
    (Vx constante, etapa repetida, entropía repartida a partes iguales entre filas)."""
    pv = Preview(source="analytic", issues=validate(project, base_dir, exes_required=False))
    if not pv.ok:
        return pv
    m, g = project.machine, project.gas
    comp = m.turbo_type == "C"
    R, gam = g.rgas, g.gamma
    cp = gam * R / (gam - 1)
    ex = gam / (gam - 1)
    omega = m.rpm * 2 * math.pi / 60
    t01, p01 = project.inlet.t0_k, project.inlet.p0_bar * 1e5
    stages = m.stage_list()
    total_w = 0.0
    nrow = 0

    def static(t0, p0, v):
        t = t0 - v * v / (2 * cp)
        if t <= 0:
            return t, float("nan"), float("nan"), float("nan")
        p = p0 * (t / t0) ** ex
        return t, p, p / (R * t), math.sqrt(gam * R * t)

    def span(rho, vx, r, block):
        a = m.mass_flow / (rho * vx * (1 - block))
        if m.design_radius_at == "M":
            return a / (2 * math.pi * r), r
        # radio de diseño en el cubo o la punta: resolver el anillo
        if m.design_radius_at == "H":
            h = -r + math.sqrt(r * r + a / math.pi)
            return h, r + h / 2
        h = r - math.sqrt(max(r * r - a / math.pi, 0.0))
        return h, r - h / 2

    for i, s in enumerate(stages):
        if comp:
            res = _compressor_stage(i, s, project, omega, cp, ex, R, t01, p01, static, span)
            if isinstance(res, Issue):
                pv.issues.append(res)
                return pv
            st, t01, p01 = res
            nrow += 2
            pv.stages.append(st)
            total_w += st.dh0_kj * 1000
            continue
        u = omega * s.radius
        vx = s.flow_coeff * u
        dh0 = s.loading_coeff * u * u
        vt2 = (1 - s.reaction + s.loading_coeff / 2) * u          # salida estátor (abs.)
        vt3 = (1 - s.reaction - s.loading_coeff / 2) * u          # salida rotor (abs.) = entrada estátor
        a1 = math.degrees(math.atan2(vt3, vx))
        a2 = math.degrees(math.atan2(vt2, vx))
        b2 = math.degrees(math.atan2(vt2 - u, vx))
        b3 = math.degrees(math.atan2(vt3 - u, vx))
        t03 = t01 - dh0 / cp
        if t03 <= 0:
            pv.issues.append(Issue("error", _stage_path(project, i, "loading_coeff"),
                                   f"stage {i + 1}: the requested work exceeds the available enthalpy"))
            return pv
        t03s = t01 - dh0 / (s.eta_guess * cp)
        if t03s <= 0:
            pv.issues.append(Issue("error", _stage_path(project, i, "loading_coeff"),
                                   f"stage {i + 1}: impossible expansion with η = {s.eta_guess}"))
            return pv
        p03 = p01 * (t03s / t01) ** ex
        ds = cp * math.log(t03 / t03s)                         # aumento de entropía de la etapa
        p02 = p01 * math.exp(-0.5 * ds / R)                    # mitad en el estátor
        v1 = math.hypot(vx, vt3)
        v2 = math.hypot(vx, vt2)
        w2 = math.hypot(vx, vt2 - u)
        w3 = math.hypot(vx, vt3 - u)
        v3 = v1
        T1, P1, rho1, c1 = static(t01, p01, v1)
        T2, P2, rho2, c2 = static(t01, p02, v2)
        T3, P3, rho3, c3 = static(t03, p03, v3)
        if any(math.isnan(x) for x in (P1, P2, P3)):
            pv.issues.append(Issue("error", _stage_path(project, i, "flow_coeff"),
                                   f"stage {i + 1}: velocities too high (static T ≤ 0)"))
            return pv
        h1, rm1 = span(rho1, vx, s.radius, s.blockage_le)
        h2, rm2 = span(rho2, vx, s.radius, s.blockage_te)
        h3, rm3 = span(rho3, vx, s.radius, s.blockage_te)
        st = StagePreview(stage=i + 1, u=u, vx=vx, phi=s.flow_coeff, psi=s.loading_coeff,
                          reaction=s.reaction, dh0_kj=dh0 / 1000, work_kw=m.mass_flow * dh0 / 1000,
                          t0_in=t01, t0_out=t03, p0_in_bar=p01 / 1e5, p0_out_bar=p03 / 1e5)
        nrow += 1
        hs = (h1 + h2) / 2
        st.rows.append(RowPreview(i + 1, nrow, "stator", a1, a2, v1 / c1, v2 / c2, vx,
                                  (rm1 + rm2) / 2 - hs / 2, (rm1 + rm2) / 2 + hs / 2, h1, h2,
                                  s.axial_chord_1, hs / s.axial_chord_1, P2 / 1e5, T2))
        nrow += 1
        hr = (h2 + h3) / 2
        st.rows.append(RowPreview(i + 1, nrow, "rotor", b2, b3, w2 / c2, w3 / c3, vx,
                                  (rm2 + rm3) / 2 - hr / 2, (rm2 + rm3) / 2 + hr / 2, h2, h3,
                                  s.axial_chord_2, hr / s.axial_chord_2, P3 / 1e5, T3))
        pv.stages.append(st)
        total_w += dh0
        t01, p01 = t03, p03
    pv.power_kw = m.mass_flow * total_w / 1000
    pv.t0_out, pv.p0_out_bar = t01, p01 / 1e5
    pv.pr_tt = project.inlet.p0_bar * 1e5 / p01 if not comp else p01 / (project.inlet.p0_bar * 1e5)
    pv.grid, pv.grid_estimated = _estimate_grid(project), True
    pv.grid_limits = project.executables.grid_limits()
    _derived_checks(pv, project)
    pv.issues = _dedupe(pv.issues)
    return pv


def _compressor_stage(i, s, project, omega, cp, ex, R, t01, p01, static, span):
    """Repeating compressor stage at the design radius, as Meangen: row 1 is the rotor.
    Absolute swirl at rotor inlet (= stator exit) Vt1 = U(1 − R − ψ/2), at rotor exit
    Vt2 = U(1 − R + ψ/2); half of the stage entropy rise in each row."""
    u = omega * s.radius
    vx = s.flow_coeff * u
    dh0 = s.loading_coeff * u * u
    vt1 = (1 - s.reaction - s.loading_coeff / 2) * u
    vt2 = (1 - s.reaction + s.loading_coeff / 2) * u
    a1 = math.degrees(math.atan2(vt1, vx))                  # stator exit / rotor inlet (abs.)
    a2 = math.degrees(math.atan2(vt2, vx))                  # rotor exit / stator inlet (abs.)
    b1 = math.degrees(math.atan2(vt1 - u, vx))
    b2 = math.degrees(math.atan2(vt2 - u, vx))
    t03 = t01 + dh0 / cp
    t03s = t01 + s.eta_guess * dh0 / cp
    p03 = p01 * (t03s / t01) ** ex
    ds = cp * math.log(t03 / t03s)
    p02 = p03 * math.exp(0.5 * ds / R)                     # the stator loses the other half
    v1, v2 = math.hypot(vx, vt1), math.hypot(vx, vt2)
    w1, w2 = math.hypot(vx, vt1 - u), math.hypot(vx, vt2 - u)
    T1, P1, rho1, c1 = static(t01, p01, v1)
    T2, P2, rho2, c2 = static(t03, p02, v2)
    T3, P3, rho3, c3 = static(t03, p03, v1)
    if any(math.isnan(x) for x in (P1, P2, P3)):
        return Issue("error", _stage_path(project, i, "flow_coeff"),
                     f"stage {i + 1}: velocities too high (static T ≤ 0)")
    h1, rm1 = span(rho1, vx, s.radius, s.blockage_le)
    h2, rm2 = span(rho2, vx, s.radius, s.blockage_te)
    h3, rm3 = span(rho3, vx, s.radius, s.blockage_te)
    st = StagePreview(stage=i + 1, u=u, vx=vx, phi=s.flow_coeff, psi=s.loading_coeff,
                      reaction=s.reaction, dh0_kj=dh0 / 1000, work_kw=project.machine.mass_flow * dh0 / 1000,
                      t0_in=t01, t0_out=t03, p0_in_bar=p01 / 1e5, p0_out_bar=p03 / 1e5)
    hr, hs = (h1 + h2) / 2, (h2 + h3) / 2
    st.rows.append(RowPreview(i + 1, 2 * i + 1, "rotor", b1, b2, w1 / c1, w2 / c2, vx,
                              (rm1 + rm2) / 2 - hr / 2, (rm1 + rm2) / 2 + hr / 2, h1, h2,
                              s.axial_chord_1, hr / s.axial_chord_1, P2 / 1e5, T2))
    st.rows.append(RowPreview(i + 1, 2 * i + 2, "stator", a2, a1, v2 / c2, v1 / c3, vx,
                              (rm2 + rm3) / 2 - hs / 2, (rm2 + rm3) / 2 + hs / 2, h2, h3,
                              s.axial_chord_2, hs / s.axial_chord_2, P3 / 1e5, T3))
    return st, t03, p03


# ------------------------------------------------------- vista exacta (Meangen)

_N = r"([-+]?\d*\.?\d+(?:[EeDd][-+]?\d+)?)"


def _num(rx: str, text: str, n: int = 1):
    m = re.search(rx + r"\s*" + r"\s+".join([_N] * n), text)
    if not m:
        return None
    v = [float(x.replace("D", "E").replace("d", "e")) for x in m.groups()]
    if not all(math.isfinite(x) for x in v):
        return None
    return v[0] if n == 1 else v


def parse_meangen_log(text: str) -> List[dict]:
    """Un dict por etapa con lo que imprime Meangen 17.4 (turbina o compresor)."""
    out = []
    marks = [mm.start() for mm in re.finditer(r"STAGE NUMBER\s+\d+\s*\n\s*\n?\s*MASS FLOW RATE", text)]
    for k, a in enumerate(marks):
        b = marks[k + 1] if k + 1 < len(marks) else len(text)
        t = text[a:b]
        st = {
            "stage": int(re.search(r"STAGE NUMBER\s+(\d+)", t).group(1)),
            "vx": _num(r"THE AXIAL VELOCITY\s*=", t),
            "u": _num(r"DESIGN POINT ROTATIONAL SPEED\s*=", t),
            "radius": _num(r"DESIGN POINT\s+RADIUS\s*=", t),
            "phi": _num(r"THE FLOW COEFFICIENT, Vx/U\s*=", t),
            "psi": _num(r"THE STAGE LOADING COEFFICIENT DH/U\*\*2\s*=", t),
            "reaction": _num(r"THE STAGE REACTION BASED ON ENTHALPY\s*=", t),
            "dh_actual": _num(r"STAGE ACTUAL ENTHALPY CHANGE\s*=", t),
            "blades": [int(x) for x in re.findall(r"STAGE No, ROW No, No\. BLADES\s+\d+\s+\d+\s+(\d+)", t)],
            "radii": _num(r"ROW 1 HUB RADIUS", t),
        }
        rr = re.search(r"ROW 1 HUB RADIUS\s+" + _N + r"\s+ROW 1 TIP RADIUS\s+" + _N
                       + r"\s+ROW 2 HUB RADIUS\s+" + _N + r"\s+ROW 2 TIP RADIUS\s+" + _N, t)
        st["radii"] = [float(x) for x in rr.groups()] if rr else None
        for pre, key in (("FIRST", "row1"), ("SECOND", "row2")):
            st[key] = {
                "angles": _num(pre + r" BLADE INLET AND EXIT ANGLES", t, 2),
                "mach_in": _num(pre + r" BLADE INLET MACH NUMBER", t),
                "mach_out": _num(pre + r" BLADE EXIT MACH NUMBER", t),
                "p_out": _num(pre + r" BLADE (?:ROW )?EXIT PRESSURE", t),
                "t_out": _num(pre + r" BLADE (?:EXIT )?TEMPERATURE", t),
                "t0_out": _num(pre + r" BLADE (?:EXIT STAGN TEMP|STAGN EXIT TEMP\.)", t),
                "p0_out": _num(pre + r" BLADE (?:EXIT STAGN PRESS|ROW EXIT STAG PRES)", t),
                "chord": _num(pre + r" BLADE AXIAL CHORD\s*=", t),
                "span": _num(pre + r" BLADE (?:INLET|EXIT) SPAN\s*=", t),
            }
        # tabla XHUB XTIP RHUB RTIP QLEN ...: 9 estaciones (LE est., TE est./LE rot., TE rot.)
        kinds = re.findall(r"THIS IS A (?:TURBINE|COMPRESSOR)\s+(STATOR|ROTOR)", t)
        st["kinds"] = [k.lower() for k in kinds[:2]] if len(kinds) >= 2 else ["stator", "rotor"]
        tab = re.search(r"XHUB\s+XTIP\s+RHUB\s+RTIP\s+QLEN.*?\n((?:\s*[-\d.]+(?:\s+[-\d.]+){7}\s*\n)+)", t)
        if tab:
            st["qo"] = [[float(x) for x in ln.split()] for ln in tab.group(1).strip().splitlines()]
        out.append(st)
    return out


def exact_preview(project: Project, base_dir: Path | str = ".", workdir: Optional[Path] = None,
                  with_stagen: bool = True) -> Preview:
    """Ejecuta Meangen (y Stagen) en una carpeta temporal y resume sus resultados."""
    from .meangen_io import write_meangen_in
    from .runner import run_program
    from .stage_file import StageFile, StagenFile

    base_dir = Path(base_dir)
    pv = Preview(source="meangen", issues=validate(project, base_dir))
    if not pv.ok:
        return pv
    exes = project.executables.resolve(base_dir)
    tmp = Path(tempfile.mkdtemp(prefix="mt_preview_")) if workdir is None else Path(workdir)
    tmp.mkdir(parents=True, exist_ok=True)
    try:
        write_meangen_in(project, tmp)
        rc = run_program(exes["meangen"], tmp, b"F\n", tmp / "meangen.log",
                         project.executables.pty_enabled(), timeout=60)
        log = (tmp / "meangen.log").read_text(errors="ignore", encoding="utf-8")
        if (tmp / "meangen.tty.log").exists():
            log += (tmp / "meangen.tty.log").read_text(errors="ignore", encoding="utf-8")
        if rc != 0 or not (tmp / "stagen.dat").exists():
            tail = "\n".join(log.strip().splitlines()[-6:])
            pv.issues.append(Issue("error", "", f"Meangen failed (rc={rc}). Last lines:\n{tail}"))
            return pv
        data = parse_meangen_log(log)
        if len(data) < project.machine.n_stages:
            pv.issues.append(Issue("error", "", f"Meangen only completed {len(data)} of "
                                                f"{project.machine.n_stages} stages"))
            return pv
        need = ("angles", "mach_in", "mach_out", "chord")
        bad = [d["stage"] for d in data
               if d["vx"] is None or d["dh_actual"] is None
               or any(d[r][k] is None for r in ("row1", "row2") for k in need)]
        if bad:
            pv.issues.append(Issue("error", "", "Meangen could not compute stage(s) "
                                   + ", ".join(map(str, bad)) + " (values out of range: "
                                   "check φ, ψ and the radius)"))
            return pv
        g = project.gas
        cp = g.gamma * g.rgas / (g.gamma - 1)
        t0, p0 = project.inlet.t0_k, project.inlet.p0_bar
        total_kj = 0.0
        nrow = 0
        for d in data:
            dh = abs(d["dh_actual"] or 0.0)
            r1, r2 = d["row1"], d["row2"]
            t0_out = r2["t0_out"] if r2["t0_out"] else t0 - 1000 * dh / cp
            st = StagePreview(stage=d["stage"], u=d["u"], vx=d["vx"], phi=d["phi"], psi=d["psi"],
                              reaction=d["reaction"], dh0_kj=dh, work_kw=project.machine.mass_flow * dh,
                              t0_in=t0, t0_out=t0_out, p0_in_bar=p0,
                              p0_out_bar=r2["p0_out"] if r2["p0_out"] else float("nan"))
            qo = d.get("qo")
            radii = d["radii"] or [float("nan")] * 4
            for k, (r, kind) in enumerate(((r1, d["kinds"][0]), (r2, d["kinds"][1]))):
                nrow += 1
                if qo and len(qo) >= 9:
                    le, te = (qo[2], qo[3]) if k == 0 else (qo[5], qo[6])
                    s_le, s_te = le[3] - le[2], te[3] - te[2]
                else:
                    s_le = s_te = r["span"] or float("nan")
                h = 0.5 * (s_le + s_te)
                st.rows.append(RowPreview(
                    st.stage, nrow, kind, r["angles"][0], r["angles"][1], r["mach_in"], r["mach_out"],
                    d["vx"], radii[2 * k], radii[2 * k + 1], s_le, s_te, r["chord"],
                    h / r["chord"] if r["chord"] else float("nan"), r["p_out"], r["t_out"],
                    d["blades"][k] if len(d["blades"]) > k else None))
            pv.stages.append(st)
            total_kj += dh
            t0, p0 = st.t0_out, st.p0_out_bar
        pv.power_kw = project.machine.mass_flow * total_kj
        pv.t0_out, pv.p0_out_bar = t0, p0
        if p0 and math.isfinite(p0):
            pv.pr_tt = project.inlet.p0_bar / p0 if project.machine.turbo_type == "T" \
                else p0 / project.inlet.p0_bar
        pv.grid_limits = project.executables.grid_limits()
        if with_stagen:
            sf = StagenFile(tmp / "stagen.dat")
            sf.set_grid(project.grid)                    # before the tip gap, which depends on KM
            if project.tip_gap.enabled:
                sf.set_tip_gap(project.tip_gap.frac_le, project.tip_gap.n_cells, project.tip_gap.rows)
            sf.save()
            rc = run_program(exes["stagen"], tmp, (tmp / "stagen.dat").read_bytes(), tmp / "stagen.log",
                             use_pty=False, timeout=60)
            if rc != 0 or not (tmp / "stage_new.dat").exists():
                pv.issues.append(Issue("error", "", f"Stagen failed (rc={rc}); check the geometry"))
            else:
                sfile = StageFile(tmp / "stage_new.dat")
                pv.grid, pv.grid_estimated = sfile.grid_dims(), False
                for r, row in zip(pv.rows, sfile.rows()):
                    r.n_blades = row.n_blades
        else:
            pv.grid, pv.grid_estimated = _estimate_grid(project), True
        _derived_checks(pv, project)
        pv.issues = _dedupe(pv.issues)
        return pv
    finally:
        if workdir is None:
            shutil.rmtree(tmp, ignore_errors=True)
