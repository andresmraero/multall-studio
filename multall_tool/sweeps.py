"""Barridos: malla, parejas, muestreo aleatorio y off-design, con ejecución en
paralelo, reanudación (no repite casos ya terminados) y CSV con todas las
métricas y el estado de convergencia.

Un barrido se describe con un dict/JSON, por ejemplo:

    {"type": "grid", "params": {"phi": [0.35, 0.40], "psi": [1.07, 1.2]}, "jobs": 2}
    {"type": "pairs", "params": {"phi": [0.4, 0.35], "psi": [1.2, 0.9], "rpm": [5000, 7000],
                                 "n_stages": [3, 2]}}
    {"type": "grid", "params": {"rpm": [5000, 5500], "phi": [0.3, 0.4]}, "psi_from_power_kw": 5600}
    {"type": "sample", "n": 50, "method": "lhs", "seed": 42,
     "ranges": {"phi": [0.35, 0.45], "psi": [0.9, 1.25], "radius": [0.6, 0.7]}}
    {"type": "offdesign", "base_stage_file": "runs/diseno/stage_new.dat",
     "scales": {"rpm_scale": [0.8, 1.0, 1.2], "pt_scale": [1.0, 2.29]}}

Claves comunes opcionales: "fixed": {"solver.nsteps_max": 1500} asigna valores a todos
los casos sin añadirlos a las columnas del CSV; "jobs": nº de procesos; "name".
"""
from __future__ import annotations

import csv
import itertools
import json
import math
import multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict
from pathlib import Path
from typing import Callable, Dict, List, Optional

import numpy as np

from .config import Project, get_param, psi_for_power, set_param
from .results import CaseResult, collect_results
from .runner import CaseSpec, continue_case, run_case

DONE = {"converged", "stable"}


class FileFlag:
    """Bandera de cancelación compartible entre procesos: existe el fichero → parar."""

    def __init__(self, path: Path):
        self.path = Path(path)

    def is_set(self) -> bool:
        return self.path.exists()

    def set(self) -> None:
        self.path.write_text("stop\n", encoding="utf-8")

    def clear(self) -> None:
        self.path.unlink(missing_ok=True)


def _fmt_name(params: Dict[str, float]) -> str:
    parts = []
    gk = [k for k in params if k.startswith("grid.") and k[5:] in ("im", "km", "n_on")]
    if gk:      # grid counts in one short token: grid_IMxKMxNON
        parts.append("grid_" + "x".join(f"{params[k]:.4g}" for k in gk))
        params = {k: v for k, v in params.items() if not k.startswith("grid.")}
    for k, v in params.items():
        k = k.split(".")[-1]
        parts.append(f"{k}_{v:.4g}" if isinstance(v, (int, float)) else f"{k}_{v}")
    return "__".join(parts).replace("/", "-")


def build_cases(project: Project, sweep: Dict, base_dir: str | Path = ".") -> List[CaseSpec]:
    """base_dir: carpeta respecto a la que se resuelven rutas relativas (base_stage_file)."""
    kind = sweep.get("type", "grid")
    fixed = dict(sweep.get("fixed") or {})
    if fixed:
        project = project.copy()
        for k, v in fixed.items():
            set_param(project, k, v)
    combos: List[Dict[str, float]] = []
    if kind == "grid":
        names = list(sweep["params"])
        for vals in itertools.product(*[sweep["params"][n] for n in names]):
            combos.append(dict(zip(names, vals)))
    elif kind == "pairs":
        names = list(sweep["params"])
        lens = {len(v) for v in sweep["params"].values()}
        if len(lens) != 1:
            raise ValueError("En 'pairs' todas las listas deben tener la misma longitud")
        for vals in zip(*[sweep["params"][n] for n in names]):
            combos.append(dict(zip(names, vals)))
    elif kind == "sample":
        names = list(sweep["ranges"])
        lo = np.array([sweep["ranges"][n][0] for n in names], float)
        hi = np.array([sweep["ranges"][n][1] for n in names], float)
        n, seed = int(sweep["n"]), sweep.get("seed", 0)
        if sweep.get("method", "lhs") == "lhs":
            from scipy.stats import qmc
            u = qmc.LatinHypercube(d=len(names), seed=seed).random(n)
            x = lo + u * (hi - lo)
        else:                                    # gaussiana recortada (3σ = semirrango), como Xu & Lou
            rng = np.random.default_rng(seed)
            mu, sig = (lo + hi) / 2, (hi - lo) / 6
            x = np.clip(rng.normal(mu, sig, size=(n, len(names))), lo, hi)
        combos = [dict(zip(names, map(float, row))) for row in x]
    elif kind == "offdesign":
        sc = sweep["scales"]
        keys = ["rpm_scale", "pdown_scale", "pt_scale", "tt_scale"]
        lists = [sc.get(k, [1.0]) for k in keys]
        specs = []
        for i, vals in enumerate(itertools.product(*lists), 1):
            od = dict(zip(keys, vals))
            od["partition"] = sweep.get("partition", "logpr")
            params = {k: v for k, v in od.items() if k != "partition"}
            specs.append(CaseSpec(f"od_{i:03d}__" + _fmt_name(params), project.copy(), params,
                                  base_stage_file=str((Path(base_dir) / sweep["base_stage_file"]).resolve()),
                                  offdesign=od))
        return specs
    else:
        raise ValueError(f"Tipo de barrido desconocido: {kind}")

    specs = []
    for i, params in enumerate(combos, 1):
        p = project.copy()
        for k, v in params.items():
            set_param(p, k, v)
        params = dict(params)
        if sweep.get("psi_from_power_kw"):
            psi = psi_for_power(sweep["psi_from_power_kw"] * 1e3, p.machine.mass_flow, p.machine.rpm,
                                get_param(p, "radius"), p.machine.n_stages)
            set_param(p, "psi", psi)
            params["psi"] = round(psi, 5)
        specs.append(CaseSpec(f"c{i:03d}__" + _fmt_name(params), p, params))
    return specs


def _worker(args):
    spec, case_dir, base_dir, flag_path, cont = args
    if cont:
        return asdict(continue_case(spec.project, Path(case_dir), Path(base_dir), cont,
                                    cancel=FileFlag(flag_path), name=spec.name, params=spec.params))
    return asdict(run_case(spec, Path(case_dir), Path(base_dir), cancel=FileFlag(flag_path)))


CSV_COLS = ["case", "status", "eta_tt", "eta_ts", "eta_poly", "pressure_ratio", "power_kw",
            "mass_flow", "t0_in", "t0_out", "p0_in", "p0_out", "p_out", "cp", "steps", "nsteps_max",
            "eavg", "econt", "flow_variation", "eta_drift", "wall_time_s", "message"]


def write_csv(results: List[Dict], path: Path) -> None:
    pnames: List[str] = []
    for r in results:
        for k in r.get("params", {}):
            if k not in pnames:
                pnames.append(k)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["case"] + pnames + CSV_COLS[1:])
        for r in sorted(results, key=lambda x: x["case"]):
            w.writerow([r["case"]] + [r["params"].get(k, "") for k in pnames]
                       + ["" if r.get(c) is None else r.get(c) for c in CSV_COLS[1:]])


def run_sweep(project: Project, sweep: Dict, out_dir: str | Path, base_dir: str | Path = ".",
              jobs: Optional[int] = None, resume: bool = True,
              progress: Optional[Callable[[int, int, Dict], None]] = None,
              continue_steps: Optional[int] = None) -> List[Dict]:
    """Ejecuta todos los casos del barrido en out_dir/<caso>/ y escribe out_dir/results.csv.
    resume: no repite los casos ya terminados (converged/stable).
    continue_steps: los casos no convergidos o parados que tengan flow_out se continúan
    ese nº de pasos desde su solución en lugar de repetirse desde cero."""
    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    base_dir = Path(base_dir).resolve()
    specs = build_cases(project, sweep, base_dir)
    (out_dir / "sweep.json").write_text(json.dumps(sweep, indent=2, ensure_ascii=False), encoding="utf-8")
    project.save(out_dir / "project.json")
    flag = FileFlag(out_dir / "STOP")
    flag.clear()
    results, todo, cont = [], [], {}
    for s in specs:
        rj = out_dir / s.name / "result.json"
        if resume and rj.exists():
            r = json.loads(rj.read_text(encoding="utf-8"))
            if (out_dir / s.name / "multall.log").exists() and r.get("status") != "failed":
                # reevaluar con los criterios actuales (pueden haber cambiado las tolerancias)
                fresh = collect_results(out_dir / s.name, s.project.solver)
                fresh.case, fresh.params, fresh.wall_time_s = r["case"], r.get("params", {}), r.get("wall_time_s")
                fresh.message += " [re-assessed]" if fresh.status != r.get("status") else ""
                r = asdict(fresh)
                rj.write_text(json.dumps(r, indent=2), encoding="utf-8")
            if r.get("status") in DONE:
                results.append(r)
                continue
            if continue_steps and r.get("status") in ("not_converged", "stopped") \
                    and (out_dir / s.name / "flow_out").exists():
                cont[s.name] = int(continue_steps)
        todo.append(s)
    total = len(specs)
    if progress:
        for r in results:
            progress(len(results), total, r)
    jobs = jobs or int(sweep.get("jobs", 1))
    args = [(s, str(out_dir / s.name), str(base_dir), str(flag.path), cont.get(s.name)) for s in todo]
    if jobs <= 1:
        it = (_worker(a) for a in args)
        for r in it:
            results.append(r)
            write_csv(results, out_dir / "results.csv")
            if progress:
                progress(len(results), total, r)
            if flag.is_set():
                break
    else:
        # 'spawn' en todas las plataformas: igual que en Windows y seguro aunque el
        # proceso que llama tenga hilos (la interfaz gráfica)
        with ProcessPoolExecutor(max_workers=jobs, mp_context=mp.get_context("spawn")) as ex:
            futs = [ex.submit(_worker, a) for a in args]
            for fu in as_completed(futs):
                r = fu.result()
                results.append(r)
                write_csv(results, out_dir / "results.csv")
                if progress:
                    progress(len(results), total, r)
                if flag.is_set():
                    ex.shutdown(wait=True, cancel_futures=True)
                    # los casos que estaban en marcha terminan escribiendo resultados: recogerlos
                    for other in futs:
                        if other is not fu and other.done() and not other.cancelled() \
                                and other.exception() is None and other.result() not in results:
                            results.append(other.result())
                            if progress:
                                progress(len(results), total, other.result())
                    break
    write_csv(results, out_dir / "results.csv")
    return results
