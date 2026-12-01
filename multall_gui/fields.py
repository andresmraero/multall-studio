"""Definition of every editable parameter: label, unit, range and help text.

The forms are generated from these lists, so adding a parameter to the interface
is one line here. Paths are those of multall_tool.config (dotted). Stage fields use
'{stage}' which becomes 'machine.stage' (identical stages) or 'machine.stages.<i>'.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Sequence, Tuple


@dataclass
class F:
    path: str
    label: str
    unit: str = ""
    kind: str = "float"                 # float | int | choice | bool | text
    lo: float = 0.0
    hi: float = 1e9
    decimals: int = 3
    step: float = 0.01
    tip: str = ""
    choices: Sequence[Tuple[str, str]] = field(default_factory=tuple)   # (value, text)
    optional: str = ""                  # if set: None allowed, checkbox text for "use default"
    advanced: bool = False


MACHINE: List[F] = [
    F("name", "Case name", kind="text", tip="Results are written to <workdir>/<case name>."),
    F("description", "Description", kind="text"),
    F("machine.turbo_type", "Machine type", kind="choice", choices=(("T", "Turbine"), ("C", "Compressor"))),
    F("machine.n_stages", "Number of stages", kind="int", lo=1, hi=12, step=1),
    F("machine.design_radius_at", "Design radius at", kind="choice",
      choices=(("H", "Hub"), ("M", "Mean"), ("T", "Tip")),
      tip="Spanwise position where the velocity triangles (R, φ, ψ) are imposed."),
    F("machine.rpm", "Rotational speed", "rpm", lo=1, hi=1e6, decimals=1, step=100),
    F("machine.mass_flow", "Mass flow", "kg/s", lo=1e-3, hi=1e4, decimals=3, step=0.5),
]

STAGE: List[F] = [
    F("{stage}.reaction", "Reaction R", lo=-0.5, hi=1.5, step=0.05,
      tip="Stage reaction based on enthalpy."),
    F("{stage}.flow_coeff", "Flow coefficient φ", lo=0.0, hi=3.0, step=0.01, tip="φ = Vx / U at the design radius."),
    F("{stage}.loading_coeff", "Loading coefficient ψ", lo=0.0, hi=6.0, step=0.01,
      tip="ψ = Δh0 / U² at the design radius."),
    F("{stage}.radius", "Design radius", "m", lo=1e-3, hi=10, decimals=4, step=0.005),
    F("{stage}.axial_chord_1", "Axial chord, row 1", "m", lo=1e-4, hi=2, decimals=4, step=0.001,
      tip="Row 1 is the stator in a turbine and the rotor in a compressor."),
    F("{stage}.axial_chord_2", "Axial chord, row 2", "m", lo=1e-4, hi=2, decimals=4, step=0.001),
    F("{stage}.row_gap", "Row gap", "× chord", lo=0, hi=5, step=0.01),
    F("{stage}.stage_gap", "Stage gap", "× chord", lo=0, hi=5, step=0.01),
    F("{stage}.eta_guess", "Efficiency guess", lo=0.5, hi=1.0, step=0.01,
      tip="Stage isentropic efficiency used by Meangen to size the annulus."),
    F("{stage}.blockage_le", "Blockage at LE", lo=0, hi=0.3, decimals=3, step=0.005, advanced=True),
    F("{stage}.blockage_te", "Blockage at TE", lo=0, hi=0.3, decimals=3, step=0.005, advanced=True),
    F("{stage}.deviation_1", "Deviation, row 1", "deg", lo=0, hi=30, decimals=2, step=0.5, advanced=True),
    F("{stage}.deviation_2", "Deviation, row 2", "deg", lo=0, hi=30, decimals=2, step=0.5, advanced=True),
    F("{stage}.incidence_1", "Incidence, row 1", "deg", lo=-30, hi=30, decimals=2, step=0.5, advanced=True),
    F("{stage}.incidence_2", "Incidence, row 2", "deg", lo=-30, hi=30, decimals=2, step=0.5, advanced=True),
    F("{stage}.frac_twist", "Blade twist fraction", lo=0, hi=1, step=0.05, advanced=True,
      tip="0 = no twist (same angles at all spans), 1 = free vortex."),
    F("{stage}.qo_le_1", "QO angle LE, row 1", "deg", lo=45, hi=135, decimals=1, step=1, advanced=True),
    F("{stage}.qo_te_1", "QO angle TE, row 1", "deg", lo=45, hi=135, decimals=1, step=1, advanced=True),
    F("{stage}.qo_le_2", "QO angle LE, row 2", "deg", lo=45, hi=135, decimals=1, step=1, advanced=True),
    F("{stage}.qo_te_2", "QO angle TE, row 2", "deg", lo=45, hi=135, decimals=1, step=1, advanced=True),
]

INLET: List[F] = [
    F("inlet.p0_bar", "Inlet total pressure P0", "bar", lo=0.01, hi=500, decimals=4, step=0.05,
      tip="Meangen expects bar. The TFG results correspond to 3.553 bar."),
    F("inlet.t0_k", "Inlet total temperature T0", "K", lo=50, hi=3000, decimals=2, step=5),
    F("gas.rgas", "Gas constant R", "J/(kg·K)", lo=50, hi=5000, decimals=2, step=1),
    F("gas.gamma", "Ratio of specific heats γ", lo=1.0, hi=1.7, decimals=4, step=0.01),
]

THICKNESS: List[F] = [
    F(f"machine.thickness.{i}.{j}", f"{sec} — {what}", lo=0.01, hi=0.9, decimals=3, step=0.01)
    for i, sec in enumerate(("Hub section", "Mid section", "Tip section"))
    for j, what in enumerate(("max thickness / chord", "position / chord"))
]

SOLVER: List[F] = [
    F("solver.nsteps_max", "Maximum time steps", kind="int", lo=1, hi=200000, step=500,
      tip="On the TFG case η_tt settles after about 5000 steps."),
    F("solver.conlim", "Convergence limit (CONLIM)", lo=1e-6, hi=0.1, decimals=5, step=0.0005,
      tip="The run stops early when the average residual EAVG falls below this value."),
    F("solver.cfl", "CFL number", lo=0.05, hi=0.8, decimals=3, step=0.05, optional="default"),
    F("solver.ilos", "Loss model", kind="choice", optional="default",
      tip="Multall ILOS: 10 = mixing length, 100 = new loss model, 200 = Spalart-Allmaras.",
      choices=((10, "Mixing length"), (100, "New loss model"), (200, "Spalart-Allmaras"))),
    F("solver.timeout_s", "Time limit", "s", lo=10, hi=1e7, decimals=0, step=600, optional="none"),
    F("solver.flow_window_frac", "Stability window", "× history", lo=0.01, hi=0.5, step=0.01, advanced=True,
      tip="Final fraction of the history checked when NSTEPS_MAX is reached without CONLIM."),
    F("solver.flow_tolerance", "Mass-flow tolerance", lo=1e-5, hi=0.1, decimals=4, step=0.001, advanced=True),
    F("solver.econt_max", "Max continuity error", lo=1e-5, hi=0.5, decimals=4, step=0.001, advanced=True),
    F("solver.eta_window_steps", "η drift window", "steps", kind="int", lo=10, hi=100000, step=100, advanced=True),
    F("solver.eta_tolerance", "Max η drift", lo=1e-6, hi=0.05, decimals=5, step=0.0001, advanced=True),
]

TIP_GAP: List[F] = [
    F("tip_gap.enabled", "Model rotor tip clearance", kind="bool"),
    F("tip_gap.frac_le", "Clearance at LE", "× span", lo=0, hi=0.2, decimals=4, step=0.002),
    F("tip_gap.frac_te", "Clearance at TE", "× span", lo=0, hi=0.2, decimals=4, step=0.002),
    F("tip_gap.n_cells", "Grid points in the gap", kind="int", lo=1, hi=20, step=1),
]


GRID: List[F] = [
    F("grid.im", "Points across the pitch (IM)", kind="int", lo=5, hi=100, step=1,
      tip="Blade-to-blade points, the same in every row. Multigrid fits best with 19, 28, 37, 46…"),
    F("grid.km", "Points from hub to casing (KM)", kind="int", lo=5, hi=100, step=1,
      tip="Spanwise points. More points near the casing also make a small tip gap better resolved. "
          "Multigrid fits best with 19, 28, 37, 46, 55, 64."),
    F("grid.n_up", "Axial intervals upstream of each row", kind="int", lo=5, hi=300, step=1),
    F("grid.n_on", "Axial intervals on each blade", kind="int", lo=10, hi=400, step=5),
    F("grid.n_down", "Axial intervals downstream of each row", kind="int", lo=5, hi=300, step=1),
    F("grid.edge_clustering", "Clustering at LE and TE", lo=0.0, hi=3.0, decimals=2, step=0.25,
      tip="1 = Meangen's axial spacing on the blade (finer at the edges); 0 = uniform along the chord; "
          "above 1 = even finer at the leading and trailing edges."),
    F("grid.fp_ratio", "Pitchwise expansion ratio", lo=1.0, hi=2.0, decimals=3, step=0.05, advanced=True,
      tip="Growth of the cells away from the blade surfaces. Denton: not above 1.3."),
    F("grid.fp_max", "Pitchwise max / min spacing", lo=1.0, hi=100.0, decimals=1, step=1, advanced=True),
    F("grid.fr_ratio", "Spanwise expansion ratio", lo=1.0, hi=2.0, decimals=3, step=0.05, advanced=True,
      tip="Growth of the cells away from hub and casing. A smaller value gives finer cells near the walls."),
    F("grid.fr_max", "Spanwise max / min spacing", lo=1.0, hi=100.0, decimals=1, step=1, advanced=True),
    F("grid.n_extra", "Extra intervals at machine inlet and outlet", kind="int", lo=0, hi=50, step=1, advanced=True),
    F("grid.inlet_length", "Inlet length", "axial chords", lo=0.1, hi=2.0, decimals=2, step=0.1, advanced=True,
      tip="Grid upstream of the first row."),
    F("grid.outlet_length", "Outlet length", "axial chords", lo=0.1, hi=2.0, decimals=2, step=0.1, advanced=True,
      tip="Grid downstream of the last row."),
]


def stage_prefix(index: Optional[int]) -> str:
    return "machine.stage" if index is None else f"machine.stages.{index}"
