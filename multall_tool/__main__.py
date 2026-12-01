"""Línea de comandos.

  python -m multall_tool check proyecto.json               comprueba ejecutables con un caso de 20 pasos
  python -m multall_tool new proyecto.json [--compressor]  crea un proyecto de ejemplo (TFG o compresor, 3 etapas)
  python -m multall_tool preview proyecto.json [--exact]    vista previa 1D y validación (exacta = Meangen + Stagen)
  python -m multall_tool run proyecto.json [--out runs/caso]
  python -m multall_tool watch runs/caso                   sigue un caso en marcha (residuos, η, tiempo restante)
  python -m multall_tool sweep proyecto.json barrido.json [--out runs/barrido] [--jobs 2]
  python -m multall_tool stop runs/barrido|runs/caso       para limpiamente un barrido o un caso en marcha
  python -m multall_tool post runs/caso [--figs] [--vts] [--mat] [--mode mass|point|area]
  python -m multall_tool plot-sweep runs/barrido [--power 5500 6300] [--design-rpm 5000]
  python -m multall_tool explore runs/barrido [--output eta_tt] [--query "rpm == 5000"] [--all]
                                                           estadística, sensibilidad y mapas en runs/barrido/analysis
  python -m multall_tool stl runs/caso salida.stl [--grid] [--sector] [--no-hub]   geometría 3D (mm)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .config import Project


def _print_result(r: dict) -> None:
    keys = ["status", "eta_tt", "eta_ts", "eta_poly", "pressure_ratio", "power_kw", "mass_flow",
            "t0_out", "steps", "wall_time_s"]
    for k in keys:
        if r.get(k) is not None:
            v = r[k]
            print(f"  {k:15s} {v:.5g}" if isinstance(v, float) else f"  {k:15s} {v}")
    print(f"  {'mensaje':15s} {r.get('message', '')}")


def _program_bin() -> Path:
    """bin/ of the program: next to multall_tool.exe when packaged, next to the package otherwise."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "bin"
    return Path(__file__).resolve().parent.parent / "bin"


def _load(path: str) -> Project:
    """Load a project; if its executables are not found, use the program's own bin/ (as the GUI does)."""
    p = Project.load(path)
    base = Path(path).resolve().parent
    if not all(x.is_file() for x in p.executables.resolve(base).values()):
        cand = Project.load(path)
        cand.executables.folder = str(_program_bin())
        if all(x.is_file() for x in cand.executables.resolve(base).values()):
            p.executables.folder = str(_program_bin())
            print(f"  (executables taken from {_program_bin()})")
    return p


def cmd_new(a):
    ex = _program_bin().parent / "ejemplos" / ("proyecto_compresor_3etapas.json" if a.compressor
                                               else "proyecto_tfg_3etapas.json")
    if ex.exists():
        p = Project.load(ex)
    else:
        p = Project(name="LPT 3 etapas TFG",
                    description="Turbina de baja presión de 3 etapas del TFG (φ=0,40, ψ=1,20, 5000 rpm). "
                                "P0 = 3,553 bar reproduce los resultados del TFG (la memoria dice 353,3 kPa).")
    p.executables.folder = str(_program_bin())        # absolute: the project can live anywhere
    p.workdir = "runs"                                 # results next to the project file
    p.save(a.project)
    print(f"Proyecto de ejemplo ({'compresor' if a.compressor else 'turbina del TFG'}) escrito en {a.project}")


def cmd_check(a):
    """Comprueba ejecutables y entorno con un caso de 20 pasos."""
    import tempfile
    from .runner import CaseSpec, run_case
    p = _load(a.project) if a.project else Project()
    base = Path(a.project).resolve().parent if a.project else Path.cwd()
    exes = p.executables.resolve(base)
    ok = True
    for k, v in exes.items():
        print(f"  {k:8s} {v}  {'OK' if v.is_file() else 'NO ENCONTRADO'}")
        ok &= v.is_file()
    print(f"  pseudo-terminal: {'sí' if p.executables.pty_enabled() else 'no'}")
    if not ok:
        return 1
    p.solver.nsteps_max = 20
    with tempfile.TemporaryDirectory() as td:
        r = run_case(CaseSpec("check", p), Path(td) / "check", base, on_step=lambda s: print(f"  -> {s}"))
        good = r.eta_tt is not None
        print("  Cadena completa OK" if good else f"  FALLO: {r.message}")
        if not good:
            for log in ("meangen.log", "stagen.log", "multall.log"):
                f = Path(td) / "check" / log
                if f.exists():
                    print(f"--- {log} (final) ---\n" + "\n".join(f.read_text(errors='ignore', encoding="utf-8").splitlines()[-8:]))
    return 0 if good else 1


def cmd_run(a):
    from dataclasses import asdict
    from .runner import CaseSpec, run_case
    p = _load(a.project)
    base = Path(a.project).resolve().parent
    out = Path(a.out or (base / p.workdir / p.name.replace(" ", "_")))
    print(f"Ejecutando en {out}")
    r = run_case(CaseSpec(out.name, p), out, base, on_step=lambda s: print(f"  -> {s}", flush=True))
    _print_result(asdict(r))
    return 0 if r.status in ("converged", "stable") else 1


def cmd_sweep(a):
    from .sweeps import run_sweep
    p = _load(a.project)
    sweep = json.loads(Path(a.sweep).read_text(encoding="utf-8"))
    base = Path(a.project).resolve().parent
    out = Path(a.out or (base / p.workdir / Path(a.sweep).stem))

    def prog(i, n, r):
        eta = f"{r['eta_tt']:.4f}" if r.get("eta_tt") else "  -   "
        pw = f"{r['power_kw']:.0f} kW" if r.get("power_kw") else ""
        print(f"[{i}/{n}] {r['status']:13s} η={eta} {pw:10s} {r['case']}", flush=True)
    run_sweep(p, sweep, out, base, jobs=a.jobs, resume=not a.no_resume, progress=prog,
              continue_steps=a.continue_steps)
    print(f"Resultados: {out / 'results.csv'}")


def cmd_stop(a):
    from .sweeps import FileFlag
    folder = Path(a.folder)
    if (folder / "stage_new.dat").exists() and (folder / "stopit").exists():
        (folder / "stopit").write_text("1\n", encoding="utf-8")            # caso individual: parada limpia de Multall
    else:
        FileFlag(folder / "STOP").set()
    print("Señal de parada enviada; los casos en marcha terminan escribiendo resultados.")


def cmd_preview(a):
    from .preview import exact_preview, quick_preview
    p = _load(a.project)
    base = Path(a.project).resolve().parent
    pv = exact_preview(p, base) if a.exact else quick_preview(p, base)
    print(pv.summary())
    return 0 if pv.ok else 1


def cmd_watch(a):
    import time
    from .monitor import CaseMonitor, format_duration
    if not Path(a.case).exists():
        print(f"No existe {a.case}")
        return 1
    mon = CaseMonitor(a.case)
    last = None
    try:
        return _watch_loop(a, mon, last, format_duration, time)
    except KeyboardInterrupt:
        print("\nSeguimiento terminado (el cálculo sigue en marcha).")
        return 0


def _watch_loop(a, mon, last, format_duration, time):
    while True:
        s = mon.poll()
        line = (f"{s.phase:8s} paso {s.step:6d}/{s.total_steps or '?'}  {100 * s.progress:5.1f} %  "
                f"EAVG {s.eavg if s.eavg is not None else float('nan'):.3e}  "
                f"gasto {s.flow if s.flow is not None else float('nan'):.3f}  "
                f"η_tt {s.eta_tt if s.eta_tt is not None else float('nan'):.4f}  "
                f"quedan {format_duration(s.remaining_s)}")
        if line != last:
            print(line, flush=True)
            last = line
        if s.phase == "done" or a.once:
            if s.status:
                print(f"Terminado: {s.status}. {s.message}")
            return 0
        time.sleep(a.interval)


def cmd_post(a):
    from .post import postprocess
    case = Path(a.case)
    out = postprocess(case, figs=a.figs, vts=a.vts, mat=a.mat, mode=a.mode, i=a.i)
    if a.figs:
        print(f"Figuras y medias en {case / 'figs'}")
    for k in ("vts", "mat"):
        if k in out:
            print(f"{k.upper()}: {out[k]}")


def cmd_stl(a):
    from .geometry3d import export_stl
    p = export_stl(a.source, a.out, from_grid_out=a.grid, full_annulus=not a.sector, hub=not a.no_hub)
    print(f"STL: {p} ({p.stat().st_size // 1024} KB)")


def cmd_plot_sweep(a):
    import pandas as pd
    from . import plots
    folder = Path(a.folder)
    df = pd.read_csv(folder / "results.csv")
    sweep = json.loads((folder / "sweep.json").read_text(encoding="utf-8"))
    out = folder / "figs"
    out.mkdir(exist_ok=True)
    if sweep.get("type") == "offdesign":
        proj = json.loads((folder / "project.json").read_text(encoding="utf-8"))
        design = None
        base = df[(df.get("rpm_scale", 1) == 1) & (df.get("pdown_scale", 1) == 1)
                  & (df.get("pt_scale", 1) == 1) & (df.get("tt_scale", 1) == 1)]
        if len(base):
            b = base.iloc[0]
            design = {"rpm": a.design_rpm or proj["machine"]["rpm"], "t0_in": b["t0_in"],
                      "dh_corr": b["cp"] * (b["t0_in"] - b["t0_out"]) / b["t0_in"]}
        plots.offdesign_map(df, design).savefig(out / "mapa_offdesign.png", dpi=130)
    else:
        if {"phi", "psi"} <= set(df.columns) and df["psi"].nunique() > 1 and df["phi"].nunique() > 1:
            band = tuple(a.power) if a.power else None
            plots.phi_psi_map(df, power_band_kw=band).savefig(out / "mapa_phi_psi.png", dpi=130)
        x = a.x or ("phi" if "phi" in df else df.columns[1])
        group = a.group or next((g for g in ("rpm", "psi", "n_stages") if g in df and g != x
                                 and df[g].nunique() > 1), None)
        plots.sweep_lines(df, x, "eta_tt", group).savefig(out / f"eta_vs_{x}.png", dpi=130)
    print(f"Figuras en {out}")


def cmd_explore(a):
    from .explore import GOOD, STATUSES, load_study, select, sensitivity, varying, write_report
    statuses = STATUSES if a.all else GOOD
    out = write_report(a.folder, a.output, a.query or "", statuses)
    df = select(load_study(a.folder), statuses, a.query or "")
    sens = sensitivity(df, a.output, varying(df))
    print(f"{len(df)} casos seleccionados. Sensibilidad de {a.output} (R² lineal {sens.attrs.get('r2', float('nan')):.2f}):")
    print(sens[["src", "prcc", "spearman", "elasticity", "main_effect"]].round(4).to_string())
    print(f"Informe en {out}")


def _utf8_output() -> None:
    """Salida redirigida a un fichero o tubería en Windows: UTF-8 en lugar de cp1252, que no
    tiene φ, ψ ni η (en una consola Python ya escribe Unicode)."""
    for st in (sys.stdout, sys.stderr):
        try:
            if st is not None and not st.isatty() and (st.encoding or "").lower().replace("-", "") != "utf8":
                st.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass


def main(argv=None):
    _utf8_output()
    ap = argparse.ArgumentParser(prog="multall_tool", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("new"); s.add_argument("project")
    s.add_argument("--compressor", action="store_true", help="compresor de 3 etapas en vez de la turbina del TFG")
    s.set_defaults(fn=cmd_new)
    s = sub.add_parser("check"); s.add_argument("project", nargs="?"); s.set_defaults(fn=cmd_check)
    s = sub.add_parser("run"); s.add_argument("project"); s.add_argument("--out"); s.set_defaults(fn=cmd_run)
    s = sub.add_parser("preview"); s.add_argument("project"); s.add_argument("--exact", action="store_true")
    s.set_defaults(fn=cmd_preview)
    s = sub.add_parser("watch"); s.add_argument("case"); s.add_argument("--interval", type=float, default=5)
    s.add_argument("--once", action="store_true"); s.set_defaults(fn=cmd_watch)
    s = sub.add_parser("sweep"); s.add_argument("project"); s.add_argument("sweep"); s.add_argument("--out")
    s.add_argument("--jobs", type=int); s.add_argument("--no-resume", action="store_true")
    s.add_argument("--continue-steps", type=int, help="continúa desde flow_out los casos no convergidos")
    s.set_defaults(fn=cmd_sweep)
    s = sub.add_parser("stop"); s.add_argument("folder"); s.set_defaults(fn=cmd_stop)
    s = sub.add_parser("post"); s.add_argument("case"); s.add_argument("--figs", action="store_true")
    s.add_argument("--vts", action="store_true"); s.add_argument("--mat", action="store_true")
    s.add_argument("--mode", default="mass", choices=["mass", "point", "area"])
    s.add_argument("--i", type=int, default=None, help="I (0-based) para --mode point")
    s.set_defaults(fn=cmd_post)
    s = sub.add_parser("explore"); s.add_argument("folder"); s.add_argument("--output", default="eta_tt")
    s.add_argument("--query"); s.add_argument("--all", action="store_true", help="incluir casos no convergidos")
    s.set_defaults(fn=cmd_explore)
    s = sub.add_parser("plot-sweep"); s.add_argument("folder")
    s.add_argument("--power", type=float, nargs=2, metavar=("MIN_KW", "MAX_KW"))
    s.add_argument("--x"); s.add_argument("--group"); s.add_argument("--design-rpm", type=float)
    s.set_defaults(fn=cmd_plot_sweep)
    s = sub.add_parser("stl"); s.add_argument("source", help="carpeta de caso o stage_new.dat")
    s.add_argument("out"); s.add_argument("--grid", action="store_true", help="usar la malla de Multall (grid_out)")
    s.add_argument("--sector", action="store_true", help="un álabe por fila en lugar del anillo completo")
    s.add_argument("--no-hub", action="store_true"); s.set_defaults(fn=cmd_stl)
    a = ap.parse_args(argv)
    try:
        return a.fn(a) or 0
    except FileNotFoundError as e:                # a mistyped path: a clear message, not a traceback
        print(f"Error: no existe {e.filename or e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
