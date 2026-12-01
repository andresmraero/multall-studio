"""Postproceso de un caso: las figuras del TFG, las medias y las exportaciones.

Lo usan la línea de comandos (post) y la interfaz (pestaña Results), de modo que
las dos producen exactamente lo mismo.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Callable, Dict, Iterator, Optional, Tuple

from matplotlib.figure import Figure

# (clave, título para la interfaz)
FIGURES = [
    ("convergencia", "Convergence"),
    ("meridional", "Meridional view"),
    ("secciones", "Blade sections"),
    ("perdidas_acumuladas", "Loss (cumulative)"),
    ("perdidas_por_fila", "Loss (per row)"),
    ("mach_span", "Mach (spanwise)"),
    ("angulos_span", "Flow angles (spanwise)"),
    ("cp_superficie", "Surface Cp"),
    ("mach_rel_midspan", "Relative Mach, midspan"),
    ("mach_abs_midspan", "Absolute Mach, midspan"),
    ("p0rel_5span", "Relative P0, 5 % span"),
    ("p0rel_95span", "Relative P0, 95 % span"),
]


def iter_figures(case: str | Path, mode: str = "mass", i: Optional[int] = None,
                 report: Optional[Dict] = None) -> Iterator[Tuple[str, str, Figure]]:
    """Genera (clave, título, figura) una a una (para poder mostrar progreso).
    Si se pasa 'report', se rellena con las medias y las dimensiones."""
    from . import plots
    from .flowfield import FlowField
    from .results import parse_stage_log
    case = Path(case)
    titles = dict(FIGURES)
    if (case / "stage.log").exists():
        yield "convergencia", titles["convergencia"], plots.convergence(parse_stage_log(case / "stage.log"),
                                                                         f"— {case.name}")
    ff = FlowField(case)
    yield "meridional", titles["meridional"], plots.meridional_view(ff)
    yield "secciones", titles["secciones"], plots.blade_sections(ff)
    for q, planes, kw, key in (("loss", ("exit",), {"loss_reference": "machine"}, "perdidas_acumuladas"),
                               ("loss", ("exit",), {"loss_reference": "row"}, "perdidas_por_fila"),
                               ("mach", ("inlet", "exit"), {"mode": mode, "i": i}, "mach_span"),
                               ("angle", ("inlet", "exit"), {"mode": mode, "i": i}, "angulos_span")):
        f, means = plots.spanwise_rows(ff, q, planes, **kw)
        if report is not None:
            report[key] = {f"{r} {pl}": round(v, 5) for r, pl, v in means}
        yield key, titles[key], f
    for n, f in enumerate(plots.cp_surface(ff), 1):
        yield f"cp_superficie_{n}", f"{titles['cp_superficie']} ({n})", f
    yield "mach_rel_midspan", titles["mach_rel_midspan"], plots.b2b_contour(ff, "mach_rel", 0.5)
    yield "mach_abs_midspan", titles["mach_abs_midspan"], plots.b2b_contour(ff, "mach_abs", 0.5)
    for s in (0.05, 0.95):
        k = f"p0rel_{int(100 * s)}span"
        yield k, titles[k], plots.b2b_contour(ff, "p0_rel", s)
    if report is not None:
        report["dimensiones"] = ff.dimensions()


def postprocess(case: str | Path, figs: bool = True, vts: bool = False, mat: bool = False,
                mode: str = "mass", i: Optional[int] = None, dpi: int = 130,
                progress: Optional[Callable[[str], None]] = None) -> Dict[str, Path]:
    """Escribe figs/*.png, figs/medias.json, flow.vts y multall_export.mat.
    Devuelve {clave: ruta} de todo lo escrito."""
    case = Path(case)
    out: Dict[str, Path] = {}
    say = progress or (lambda s: None)
    if figs:
        from matplotlib import pyplot as _plt  # noqa: F401  (backend por defecto sin ventana)
        d = case / "figs"
        d.mkdir(exist_ok=True)
        report: Dict = {}
        for key, title, f in iter_figures(case, mode, i, report):
            say(title)
            p = d / f"{key}.png"
            f.savefig(p, dpi=dpi)
            out[key] = p
        (d / "medias.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        out["medias"] = d / "medias.json"
    if vts or mat:
        from .flowfield import FlowField
        ff = FlowField(case)
        if vts:
            say("ParaView (.vts)")
            out["vts"] = ff.export_vts(case / "flow.vts")
        if mat:
            say("Matlab (.mat)")
            out["mat"] = ff.export_mat(case / "multall_export.mat")
    return out
