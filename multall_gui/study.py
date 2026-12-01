"""Batch study definition (no Qt): parameters that can be swept, the study model
and its conversion to/from the sweep format of multall_tool.sweeps.

A study lives in <workdir>/<study name>/ next to the project's single cases:
sweep.json (the definition, same format as the command line), project.json (the
base design it was run with), one folder per case and results.csv.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

from multall_tool.config import Project, get_param

from .fields import GRID, INLET, MACHINE, STAGE, TIP_GAP, F


@dataclass
class SweepParam:
    key: str            # name used in sweep.json / CSV (alias or dotted path)
    label: str
    unit: str = ""
    decimals: int = 3
    lo: float = 0.0
    hi: float = 1e9
    integer: bool = False
    group: str = ""


def _from_field(f: F, key: str, group: str) -> SweepParam:
    return SweepParam(key, f.label, f.unit, f.decimals, f.lo, f.hi, f.kind == "int", group)


ALIASES = {"machine.stage.flow_coeff": "phi", "machine.stage.loading_coeff": "psi",
           "machine.stage.reaction": "reaction", "machine.stage.radius": "radius", "machine.rpm": "rpm",
           "machine.mass_flow": "mass_flow", "machine.n_stages": "n_stages", "inlet.p0_bar": "p0_bar",
           "inlet.t0_k": "t0_k"}


def _catalog() -> List[SweepParam]:
    out: List[SweepParam] = []
    for f in STAGE:
        path = f.path.replace("{stage}", "machine.stage")
        out.append(_from_field(f, ALIASES.get(path, path), "Stage (all stages)"))
    for f in MACHINE:
        if f.kind in ("float", "int"):
            out.append(_from_field(f, ALIASES.get(f.path, f.path), "Machine"))
    for f in INLET:
        out.append(_from_field(f, ALIASES.get(f.path, f.path), "Inlet and gas"))
    for f in TIP_GAP:
        if f.kind == "float":
            out.append(_from_field(f, f.path, "Tip gap"))
    for f in GRID:
        if f.kind in ("float", "int"):
            out.append(_from_field(f, f.path, "Grid"))
    out.append(SweepParam("solver.nsteps_max", "Maximum time steps", "", 0, 1, 200000, True, "Solver"))
    return out


PARAMS: List[SweepParam] = _catalog()
OFFDESIGN: List[SweepParam] = [
    SweepParam("rpm_scale", "Speed / design speed", "", 3, 0.05, 3.0),
    SweepParam("pdown_scale", "Exit static pressure / design", "", 3, 0.05, 5.0),
    SweepParam("pt_scale", "Inlet P0 / design (exit pressure scaled too)", "", 4, 0.05, 10.0),
    SweepParam("tt_scale", "Inlet T0 / design", "", 4, 0.2, 5.0),
]
_ALL = {p.key: p for p in PARAMS + OFFDESIGN}


def param_info(key: str) -> SweepParam:
    if key in _ALL:
        return _ALL[key]
    return SweepParam(key, key)


def short_label(key: str) -> str:
    """Compact column title: 'φ', 'ψ', 'rpm', 'Axial chord, row 1 [m]'…"""
    sym = {"phi": "φ", "psi": "ψ", "reaction": "R", "radius": "R design [m]", "rpm": "rpm",
           "mass_flow": "ṁ [kg/s]", "n_stages": "stages", "p0_bar": "P0 in [bar]", "t0_k": "T0 in [K]",
           "rpm_scale": "N/N_d", "pdown_scale": "p_exit/p_d", "pt_scale": "P0/P0_d", "tt_scale": "T0/T0_d",
           "grid.im": "IM", "grid.km": "KM", "grid.n_up": "Intervals upstream", "grid.n_on": "Intervals on blade",
           "grid.n_down": "Intervals downstream", "grid.n_extra": "Extra intervals in/out",
           "solver.nsteps_max": "Time steps"}
    if key in sym:
        return sym[key]
    p = param_info(key)
    return f"{p.label} [{p.unit}]" if p.unit else p.label


def current_value(project: Project, key: str) -> Optional[float]:
    """Value of a parameter in the base design (first stage for stage parameters)."""
    if key in ("rpm_scale", "pdown_scale", "pt_scale", "tt_scale"):
        return 1.0
    from multall_tool.config import PARAM_ALIASES
    path = PARAM_ALIASES.get(key, key)
    try:
        if path.startswith("machine.stage.") and project.machine.stages:
            return float(getattr(project.machine.stage_list()[0], path.split(".")[-1]))
        v = get_param(project, path)
        return None if v is None else float(v)
    except (AttributeError, KeyError, IndexError, TypeError, ValueError):
        return None


# ------------------------------------------------------------------ the study
TYPES = [("grid", "Grid — every combination"),
         ("pairs", "Pairs — values taken row by row"),
         ("sample", "Random sample (statistics)"),
         ("offdesign", "Off-design of a computed case")]


@dataclass
class Variable:
    key: str
    values: List[float] = field(default_factory=list)      # grid / pairs / offdesign
    lo: Optional[float] = None                             # sample
    hi: Optional[float] = None


@dataclass
class Study:
    name: str = "study"
    type: str = "grid"
    variables: List[Variable] = field(default_factory=list)
    n: int = 20                         # sample
    method: str = "lhs"                 # lhs | gaussian
    seed: int = 42
    psi_from_power_kw: Optional[float] = None
    base_stage_file: str = ""           # offdesign
    nsteps: Optional[int] = None        # overrides the base design's solver.nsteps_max
    jobs: int = 2

    def to_sweep(self) -> Dict:
        d: Dict = {"name": self.name, "type": self.type, "jobs": int(self.jobs)}
        if self.type == "sample":
            d.update(n=int(self.n), method=self.method, seed=int(self.seed),
                     ranges={v.key: [float(v.lo), float(v.hi)] for v in self.variables})
        elif self.type == "offdesign":
            d.update(base_stage_file=self.base_stage_file,
                     scales={v.key: [float(x) for x in v.values] for v in self.variables})
        else:
            d["params"] = {v.key: [_num(x, v.key) for x in v.values] for v in self.variables}
            if self.psi_from_power_kw:
                d["psi_from_power_kw"] = float(self.psi_from_power_kw)
        if self.nsteps:
            d["fixed"] = {"solver.nsteps_max": int(self.nsteps)}
        return d

    @classmethod
    def from_sweep(cls, d: Dict, name: Optional[str] = None) -> "Study":
        st = cls(name=name or d.get("name") or "study", type=d.get("type", "grid"),
                 jobs=int(d.get("jobs", 2)))
        if st.type == "sample":
            st.n, st.method, st.seed = int(d.get("n", 20)), d.get("method", "lhs"), int(d.get("seed", 0))
            st.variables = [Variable(k, lo=float(v[0]), hi=float(v[1])) for k, v in d.get("ranges", {}).items()]
        elif st.type == "offdesign":
            st.base_stage_file = d.get("base_stage_file", "")
            st.variables = [Variable(k, [float(x) for x in v]) for k, v in d.get("scales", {}).items()]
        else:
            st.variables = [Variable(k, [float(x) for x in v]) for k, v in d.get("params", {}).items()]
            st.psi_from_power_kw = d.get("psi_from_power_kw")
        fixed = d.get("fixed") or {}
        if "solver.nsteps_max" in fixed:
            st.nsteps = int(fixed["solver.nsteps_max"])
        return st

    def problems(self) -> List[str]:
        """Definition errors (before building the cases)."""
        out = []
        if not self.name.strip():
            out.append("the study needs a name")
        if not self.variables:
            out.append("add at least one variable")
        keys = [v.key for v in self.variables]
        if len(set(keys)) != len(keys):
            out.append("a parameter appears twice")
        if self.type == "sample":
            for v in self.variables:
                if v.lo is None or v.hi is None or not v.hi > v.lo:
                    out.append(f"{short_label(v.key)}: the maximum must be larger than the minimum")
            if self.n < 1:
                out.append("the sample needs at least one case")
        else:
            for v in self.variables:
                if not v.values:
                    out.append(f"{short_label(v.key)}: no values")
            if self.type == "pairs" and len({len(v.values) for v in self.variables}) > 1:
                out.append("in a 'pairs' study every variable needs the same number of values")
        if self.type == "offdesign" and not self.base_stage_file:
            out.append("choose the computed case to start from")
        if self.psi_from_power_kw and self.type in ("grid", "pairs") and "psi" in keys:
            out.append("ψ is computed from the target power: remove it from the variables")
        return out


def _num(x: float, key: str):
    p = param_info(key)
    return int(round(x)) if p.integer else float(x)


def linspace(lo: float, hi: float, n: int, integer: bool = False, decimals: int = 4) -> List[float]:
    if n <= 1:
        return [lo]
    vals = np.linspace(lo, hi, n)
    if integer:
        return sorted({int(round(v)) for v in vals})
    return [round(float(v), max(decimals, 4)) for v in vals]


def parse_values(text: str) -> List[float]:
    """'0.3, 0.35 0.4;0.45' → [0.3, 0.35, 0.4, 0.45]"""
    out = []
    for tok in text.replace(";", " ").replace(",", " ").split():
        out.append(float(tok))
    return out


def format_values(vals: List[float], decimals: int = 4) -> str:
    return ", ".join(f"{v:.{decimals}g}" if abs(v) < 1e5 else f"{v:.6g}" for v in vals)


# ------------------------------------------------------------- study folders
def study_dir(base_dir: Path, project: Project, name: str) -> Path:
    return (Path(base_dir) / project.workdir / safe_name(name)).resolve()


def safe_name(name: str) -> str:
    keep = "".join(c if c.isalnum() or c in "-_." else "_" for c in name.strip())
    return keep or "study"


def list_studies(base_dir: Path, project: Project) -> List[Path]:
    root = (Path(base_dir) / project.workdir).resolve()
    if not root.exists():
        return []
    return sorted((d for d in root.iterdir() if (d / "sweep.json").exists()),
                  key=lambda d: (d / "sweep.json").stat().st_mtime, reverse=True)


def load_study(folder: Path) -> Study:
    d = json.loads((Path(folder) / "sweep.json").read_text(encoding="utf-8"))
    return Study.from_sweep(d, name=Path(folder).name)


def save_study(study: Study, folder: Path) -> Path:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    f = folder / "sweep.json"
    f.write_text(json.dumps(study.to_sweep(), indent=2, ensure_ascii=False), encoding="utf-8")
    return f


def computed_cases(base_dir: Path, project: Project) -> List[Path]:
    """Single cases (and sweep cases) with a solution that can be the start of an
    off-design study: folders with stage_new.dat and result.json."""
    root = (Path(base_dir) / project.workdir).resolve()
    out = []
    if not root.exists():
        return out
    for d in sorted(root.iterdir()):
        if (d / "stage_new.dat").exists() and (d / "result.json").exists():
            out.append(d)
    return out


_DESIGN_KEYS = ("machine", "inlet", "gas", "tip_gap", "solver")


def base_changed(folder: Path, project: Project) -> bool:
    """True if the base design saved with the study differs from the current one
    (ignoring name, description, folders and executables)."""
    f = Path(folder) / "project.json"
    if not f.exists():
        return False
    try:
        old = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    new = project.to_dict()
    return any(json.dumps(old.get(k), sort_keys=True) != json.dumps(new.get(k), sort_keys=True)
               for k in _DESIGN_KEYS)


def measured_throughput(base_dir: Path, project: Project) -> Optional[float]:
    """cells·steps per second measured on this computer from finished single cases
    (median), so the time estimate fits the user's machine."""
    from multall_tool.stage_file import StageFile
    rates = []
    for d in computed_cases(base_dir, project)[:20]:
        try:
            r = json.loads((d / "result.json").read_text(encoding="utf-8"))
            steps, wall = r.get("steps"), r.get("wall_time_s")
            if not steps or not wall or wall < 20 or "[continued" in r.get("message", ""):
                continue
            im, jm, km = StageFile(d / "stage_new.dat").grid_dims()
            rates.append(im * jm * km * steps / wall)
        except Exception:  # noqa: BLE001
            continue
    return float(np.median(rates)) if rates else None


def fmt_param(key: str, v) -> str:
    if v is None or v == "":
        return ""
    p = param_info(key)
    if p.integer or (isinstance(v, float) and v.is_integer() and abs(v) >= 100):
        return f"{int(round(v))}"
    if isinstance(v, (int, float)):
        return f"{v:.{max(3, min(p.decimals, 5))}g}" if abs(v) < 1 else f"{v:.5g}"
    return str(v)


GRID_STUDY_KEYS = ("grid.im", "grid.km", "grid.n_up", "grid.n_on", "grid.n_down", "grid.n_extra")


def grid_independence_study(project: Project, name: str, jobs: int = 2, ratio: float = 1.3) -> Study:
    """'Pairs' study with a coarser, the base and a finer grid (≈ ratio per direction).
    The time steps grow with the axial refinement, because the steps a disturbance needs
    to cross the machine grow with the number of axial cells."""
    from multall_tool.config import grid_refinement_levels
    levels = grid_refinement_levels(project.grid, 2 * project.machine.n_stages,
                                    project.executables.grid_limits(), ratio)
    st = Study(name=name, type="pairs", jobs=jobs)
    for k in GRID_STUDY_KEYS:
        st.variables.append(Variable(k, [float(lv[k.split(".")[1]]) for _, lv in levels]))
    n0 = int(project.solver.nsteps_max)
    on0 = max(1, int(project.grid.n_on))
    st.variables.append(Variable("solver.nsteps_max",
                                 [float(max(500, int(round(n0 * lv["n_on"] / on0 / 100.0)) * 100))
                                  for _, lv in levels]))
    return st


def is_grid_study(keys) -> bool:
    return any(str(k).startswith("grid.") for k in keys)
