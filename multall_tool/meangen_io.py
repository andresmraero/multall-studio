"""Escritura de meangen.in (MEANGEN-17.4, FLO_TYP = AXI, entrada R-φ-ψ).

Sustituye a las 10+ plantillas de texto copiadas en los scripts antiguos:
el número de etapas, los parámetros por etapa y las secciones se generan
a partir de la configuración, y todos los parámetros se usan de verdad."""
from __future__ import annotations

from pathlib import Path
from typing import List

from .config import Project, StageDesign


def _f(x: float, w: int = 10, d: int = 4) -> str:
    return f"{x:{w}.{d}f}"


def _stage_block(s: StageDesign) -> List[str]:
    return [
        "A                        INTYPE: (R, PHI, PSI)",
        f"{_f(s.reaction)}{_f(s.flow_coeff)}{_f(s.loading_coeff)}    REACTION, FLOW COEFF., LOADING COEFF.",
        "A                        RADTYPE: DESIGN POINT RADIUS GIVEN",
        f"{_f(s.radius, 12, 5)}             DESIGN POINT RADIUS",
        f"{_f(s.axial_chord_1, 12, 5)}{_f(s.axial_chord_2, 12, 5)} BLADE AXIAL CHORDS [m]",
        f"{_f(s.row_gap)}{_f(s.stage_gap)}     ROW GAP AND STAGE GAP",
        f"{_f(s.blockage_le)}{_f(s.blockage_te)}     BLOCKAGE FACTORS LE, TE",
        f"{_f(s.eta_guess)}               GUESS OF STAGE ISENTROPIC EFFICIENCY",
        f"{_f(s.deviation_1)}{_f(s.deviation_2)}     DEVIATION ANGLES ROW 1, ROW 2",
        f"{_f(s.incidence_1)}{_f(s.incidence_2)}     INCIDENCE ANGLES ROW 1, ROW 2",
        f"{_f(s.frac_twist)}               FRAC_TWIST",
        "n                        BLADE ROTATION OPTION",
        f"{_f(s.qo_le_1, 10, 3)}{_f(s.qo_te_1, 10, 3)}     QO ANGLES LE, TE ROW 1",
        f"{_f(s.qo_le_2, 10, 3)}{_f(s.qo_te_2, 10, 3)}     QO ANGLES LE, TE ROW 2",
    ]


def build_meangen_in(project: Project) -> str:
    m, g, i = project.machine, project.gas, project.inlet
    stages = m.stage_list()
    lines = [
        f"{m.turbo_type}                        TURBO_TYP",
        "AXI                      FLO_TYP",
        f"{_f(g.rgas, 10, 3)}{_f(g.gamma, 10, 3)}     RGAS, GAMMA",
        f"{_f(i.p0_bar, 10, 4)}{_f(i.t0_k, 11, 3)}    POIN [bar], TOIN [K]",
        f"{m.n_stages:5d}                    NUMBER OF STAGES",
        f"{m.design_radius_at}                        DESIGN POINT RADIUS: H, M or T",
        f"{_f(m.rpm, 12, 3)}             ROTATION SPEED [rpm]",
        f"{_f(m.mass_flow, 12, 4)}             MASS FLOW RATE [kg/s]",
    ]
    lines += _stage_block(stages[0])
    for prev, s in zip(stages[:-1], stages[1:]):
        lines.append("n                        CHANGE THE ANGLES FOR THIS STAGE ?")
        if s == prev:
            lines.append("y                        IFSAME_ALL: REPEAT LAST STAGE")
            lines.append(f"{_f(s.blockage_le)}{_f(s.blockage_te)}     BLOCKAGE FACTORS LE, TE")
        else:
            lines.append("n                        IFSAME_ALL: NEW STAGE INPUT")
            lines += _stage_block(s)
    lines.append("n                        CHANGE THE ANGLES FOR THIS STAGE ?")
    lines.append("Y                        IS OUTPUT REQUESTED FOR ALL BLADE ROWS ?")
    lines.append("N                        STATOR 1: NEW BLADE SECTIONS")
    for k, (tmax, xmax) in enumerate(m.thickness, 1):
        lines.append(f"{_f(tmax)}{_f(xmax)}     MAX THICKNESS AND LOCATION, SECTION {k}")
    for _ in range(2 * m.n_stages - 1):
        lines.append("Y                        SAME BLADE SECTIONS AS LAST ROW")
    return "\n".join(lines) + "\n"


def write_meangen_in(project: Project, folder: Path) -> Path:
    path = Path(folder) / "meangen.in"
    path.write_text(build_meangen_in(project), encoding="ascii")
    return path
