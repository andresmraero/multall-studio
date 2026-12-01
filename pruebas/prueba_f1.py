"""Prueba de la fase F1 (vista previa, monitor en vivo y gestor de trabajos).

    python pruebas/prueba_f1.py            (desde la carpeta multall_pipeline)

1. Vista previa analítica y exacta (Meangen + Stagen) del caso del TFG; comparación.
2. Validación: proyecto con errores a propósito.
3. Caso de 300 pasos en segundo plano seguido en vivo; comprueba que el monitor ve los
   pasos a medida que avanzan (logs sin búfer) y que estima el tiempo restante.
4. Parada limpia de un caso en marcha.
5. Comprobación de límites de malla (7 etapas no caben en el multall.exe de Windows).
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

from multall_tool.config import Project, set_param            # noqa: E402
from multall_tool.jobs import JobManager                       # noqa: E402
from multall_tool.monitor import format_duration               # noqa: E402
from multall_tool.preview import exact_preview, quick_preview  # noqa: E402

OK = True


def check(cond: bool, msg: str) -> None:
    global OK
    print(("  OK    " if cond else "  FALLO ") + msg, flush=True)
    OK &= bool(cond)


def main() -> int:
    proj_file = HERE / "ejemplos" / "proyecto_tfg_3etapas.json"
    base = proj_file.parent
    p = Project.load(proj_file)

    print("== 1. Vista previa")
    t = time.time(); q = quick_preview(p, base); tq = time.time() - t
    t = time.time(); e = exact_preview(p, base); te = time.time() - t
    print(e.summary())
    check(q.ok and e.ok, f"sin errores (analítica {1000 * tq:.1f} ms, exacta {te:.2f} s)")
    check(abs(q.power_kw - e.power_kw) / e.power_kw < 1e-3, f"potencia {q.power_kw:.0f} ≈ {e.power_kw:.0f} kW")
    check(max(abs(a.angle_out - b.angle_out) for a, b in zip(q.rows, e.rows)) < 0.01, "ángulos iguales")
    check(max(abs(a.mach_out - b.mach_out) for a, b in zip(q.rows, e.rows)) < 0.002, "Mach iguales")
    check(e.grid == (37, 646, 37), f"malla exacta {e.grid}")
    check([r.n_blades for r in e.rows] == [47, 58, 57, 58, 57, 58], "nº de álabes del TFG")

    print("== 2. Validación")
    bad = p.copy(); set_param(bad, "phi", -0.2); set_param(bad, "inlet.p0_bar", 355.3)
    v = quick_preview(bad, base)
    for i in v.issues:
        print("   ", i)
    check(not v.ok and any("flow_coeff" in i.field for i in v.issues), "detecta φ negativa")
    check(any(i.field == "inlet.p0_bar" for i in v.issues), "avisa de P0 en kPa")

    print("== 3. Caso en segundo plano seguido en vivo (300 pasos)")
    work = HERE / "runs" / "prueba_f1"
    p300 = p.copy(); p300.solver.nsteps_max = 300
    jm = JobManager(max_running=1)
    job = jm.submit_case(p300, base, work / "vivo", name="vivo")
    seen, rem_seen = [], False
    while job.status in ("queued", "running"):
        s = job.snapshot(); m = job.monitor().poll()
        seen.append(m.step)
        rem_seen |= s.remaining_s is not None and s.remaining_s > 0
        print(f"   {job.status:8s} paso {m.step:4d}  {100 * s.progress:5.1f} %  quedan {format_duration(s.remaining_s)}"
              f"  EAVG {m.eavg if m.eavg is not None else float('nan'):.3e}"
              f"  v {m.steps_per_s or 0:.1f} pasos/s", flush=True)
        time.sleep(3)
    r = job.result or {}
    m = job.monitor().poll()
    print(f"   resultado: {r.get('status')}  η_tt {r.get('eta_tt')}  {r.get('steps')} pasos  {r.get('wall_time_s')} s")
    distinct = sorted(set(x for x in seen if 0 < x < 300))
    check(len(distinct) >= 3, f"el monitor vio el avance paso a paso ({len(distinct)} lecturas intermedias)")
    check(rem_seen, "estima el tiempo restante")
    check(m.phase == "done" and m.step == 300 and len(m.eta) > 0, f"fase final '{m.phase}', paso {m.step}, "
                                                                   f"{len(m.eta)} valores de η")

    print("== 4. Parada limpia")
    p5k = p.copy(); p5k.solver.nsteps_max = 5000
    job = jm.submit_case(p5k, base, work / "parada", name="parada")
    while job.monitor().poll().step < 60 and job.status in ("queued", "running"):
        time.sleep(2)
    jm.stop(job.id); jm.wait(job.id, 180)
    r = job.result or {}
    print(f"   estado del trabajo: {job.status}; caso: {r.get('status')} en el paso {r.get('steps')}")
    check(job.status == "cancelled" and r.get("status") == "stopped", "parado y con resultados escritos")

    print("== 5. Límites de malla")
    p7 = p.copy(); set_param(p7, "n_stages", 7); p7.solver.nsteps_max = 20
    lim = p7.executables.grid_limits()
    if lim[1] < 1494:
        job = jm.submit_case(p7, base, work / "malla", name="malla"); jm.wait(job.id, 120)
        r = job.result or {}
        print(f"   límites {lim}; {r.get('message')}")
        check(r.get("status") == "failed" and "[grid]" in r.get("message", ""), "rechaza la malla de 7 etapas")
    else:
        check(True, "límites amplios en este ejecutable: no aplica")

    print("\nRESULTADO:", "TODO OK" if OK else "HAY FALLOS")
    return 0 if OK else 1


if __name__ == "__main__":
    sys.exit(main())
