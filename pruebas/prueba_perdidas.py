"""Caso de diseño del TFG con los tres modelos de pérdidas de Multall (10, 100, 200),
5000 pasos y los tres a la vez. Escribe pruebas/diag_out/perdidas.log y
pruebas/diag_out/perdidas/results.csv.

    python pruebas/prueba_perdidas.py      (o _prueba_perdidas.bat)
"""
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
OUT = HERE / "pruebas" / "diag_out"
LOG = OUT / "perdidas.log"


def log(msg):
    print(msg, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(msg + "\n")


def main():
    from multall_tool.config import Project
    from multall_tool.sweeps import run_sweep
    p = Project.load(HERE / "ejemplos" / "proyecto_tfg_3etapas.json")
    sweep = {"type": "grid", "params": {"solver.ilos": [10, 100, 200]}, "jobs": 3}
    t0 = time.time()

    def prog(done, tot, r):
        log(f"{done}/{tot} {r['case']}: {r['status']} eta_tt={r.get('eta_tt')} P={r.get('power_kw')} kW "
            f"pasos={r.get('steps')} t={r.get('wall_time_s')} s | {r.get('message', '')}")
    res = run_sweep(p, sweep, OUT / "perdidas", HERE / "ejemplos", resume=False, progress=prog)
    for r in sorted(res, key=lambda r: r["params"]["solver.ilos"]):
        log(f"ILOS {r['params']['solver.ilos']:>3}: {r['status']:<13} eta_tt {r.get('eta_tt')}  "
            f"eta_ts {r.get('eta_ts')}  P {r.get('power_kw')} kW  m {r.get('mass_flow')} kg/s")
    ok = all(r["status"] != "failed" for r in res)
    log(f"tiempo total {time.time() - t0:.0f} s")
    log("PERDIDAS_OK" if ok else "PERDIDAS_FALLOS")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    LOG.unlink(missing_ok=True)
    try:
        main()
    except Exception:
        log(traceback.format_exc() + "\nPERDIDAS_FAIL")
