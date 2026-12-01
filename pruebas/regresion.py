"""Regresión del paquete contra los resultados del TFG.

    python pruebas/regresion.py --ref <carpeta_caso_diseño> [--stagen <stagen.dat del TFG>]

--ref: caso de diseño ya calculado (3 etapas, φ 0,40, ψ 1,20) con grid_out, flow_out,
       multall.log, stage.log y stage_new.dat.
--stagen: stagen.dat generado por los scripts originales del TFG (opcional); se comprueba
       que meangen_io produce exactamente el mismo.
--bin: carpeta con meangen/stagen (para la generación y la vista previa exacta).

Cada comprobación imprime OK o FALLO; el código de salida es 0 si todas pasan.
"""
from __future__ import annotations

import argparse
import math
import random
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

from multall_tool.config import Project                      # noqa: E402
from multall_tool.flowfield import FlowField                 # noqa: E402
from multall_tool import plots                               # noqa: E402
from multall_tool.monitor import CaseMonitor                 # noqa: E402
from multall_tool.preview import exact_preview, quick_preview  # noqa: E402
from multall_tool.results import collect_results, parse_eta_history, parse_stage_log  # noqa: E402
from multall_tool.stage_file import StageFile                # noqa: E402

FAILS = 0


def check(cond, msg):
    global FAILS
    print(("OK     " if cond else "FALLO  ") + msg, flush=True)
    FAILS += 0 if cond else 1


def close(a, b, tol):
    return abs(a - b) <= tol


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", required=True)
    ap.add_argument("--stagen")
    ap.add_argument("--bin")
    a = ap.parse_args()
    ref = Path(a.ref)
    p = Project.load(HERE / "ejemplos" / "proyecto_tfg_3etapas.json")
    base = HERE / "ejemplos"
    if a.bin:
        p.executables.folder = str(Path(a.bin).resolve())
        if not (Path(a.bin) / "multall.exe").exists():
            p.executables.multall = "multall.x"

    # 1. meangen.in → stagen.dat idéntico al del TFG
    if a.stagen:
        from multall_tool.meangen_io import write_meangen_in
        from multall_tool.runner import run_program
        tmp = Path(tempfile.mkdtemp(prefix="reg_"))
        write_meangen_in(p, tmp)
        run_program(p.executables.resolve(base)["meangen"], tmp, b"F\n", tmp / "meangen.log",
                    p.executables.pty_enabled(), timeout=60)
        same = (tmp / "stagen.dat").exists() and \
            (tmp / "stagen.dat").read_text().split() == Path(a.stagen).read_text().split()
        check(same, "meangen.in → stagen.dat idéntico al del TFG")
        shutil.rmtree(tmp, ignore_errors=True)

    # 2. resultados del caso de diseño
    r = collect_results(ref, p.solver)
    check(r.status in ("stable", "converged") and close(r.eta_tt, 0.928155, 5e-5)
          and close(r.power_kw, 6308.7, 2.0),
          f"diseño: {r.status} η_tt={r.eta_tt:.6f} P={r.power_kw:.1f} kW (TFG 0,92815 / 6308,7)")

    # 3. pérdidas (Tabla 6.4), Mach (Tabla 6.3), dimensiones
    ff = FlowField(ref)
    _, cum = plots.spanwise_rows(ff, "loss", ("exit",), loss_reference="machine")
    rot = [v for (lab, _, v) in cum if lab.startswith("Rotor")]
    check(np.allclose(rot, [0.1514, 0.2992, 0.3745], atol=6e-4),
          f"pérdidas acumuladas rotores = Tabla 6.4 {np.round(rot, 4).tolist()}")
    _, per = plots.spanwise_rows(ff, "loss", ("exit",), loss_reference="row")
    check(all(v > 0 for (_, _, v) in per), "pérdidas por fila positivas "
          + str([round(v, 4) for (_, _, v) in per]))
    j = ff.exit_plane(ff.rows[0])
    mach = ff.span_average(ff.spanwise("mach_abs", j, mode="point", i=17), ff.span(j))
    check(close(mach, 0.6504, 2e-4), f"Mach salida estátor 1 (I=18) = Tabla 6.3: {mach:.4f}")
    check(close(ff.dimensions()["machine_length_m"], 0.411, 1e-3), "longitud de máquina 0,411 m")
    tmp = Path(tempfile.mkdtemp(prefix="reg_"))
    try:
        from scipy.io import loadmat
        ff.export_mat(tmp / "x.mat")
        m = loadmat(tmp / "x.mat")
        check(any(v.shape == (37, 646, 37) for v in m.values() if hasattr(v, "shape")),
              "export_mat con arrays 37×646×37")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # 4. límites de malla
    st = StageFile(ref / "stage_new.dat")
    check(st.grid_dims() == (37, 646, 37), f"grid_dims {st.grid_dims()}")

    # 4b. modelos de pérdidas: bloques dependientes de ILOS como los escribiría Stagen
    tmp = Path(tempfile.mkdtemp(prefix="reg_ilos_"))
    try:
        shutil.copy(ref / "stage_new.dat", tmp / "a.dat")
        sa = StageFile(tmp / "a.dat")
        sa.set_loss_model(200)
        txt = "".join(sa.lines)
        ok200 = sa.ilos == 200 and txt.count("FAC_STMIX") == 1 and "0.020000  0.030000  0.030000  0.040000  " \
            "1.000000  0.500000" in txt
        sa.set_loss_model(100)
        ok100 = "FAC_STMIX" not in "".join(sa.lines)
        sa.set_loss_model(10)
        same = "".join(sa.lines) == (ref / "stage_new.dat").read_text(encoding="utf-8", errors="ignore")
        check(ok200 and ok100 and same, "modelo de pérdidas 10 → 200 → 100 → 10: bloque S-A y límites de "
                                        "longitud de mezcla correctos, vuelta idéntica")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # 5. monitor incremental = parsers completos (log entregado a trozos aleatorios)
    tmp = Path(tempfile.mkdtemp(prefix="reg_mon_"))
    try:
        shutil.copy(ref / "stage_new.dat", tmp)
        ml, sl = (ref / "multall.log").read_bytes(), (ref / "stage.log").read_bytes()
        mon = CaseMonitor(tmp)
        rnd = random.Random(3)
        with open(tmp / "multall.log", "wb") as fm, open(tmp / "stage.log", "wb") as fs:
            im = js = 0
            while im < len(ml) or js < len(sl):
                a1, b1 = rnd.randint(1, 250000), rnd.randint(1, 8000)
                fm.write(ml[im:im + a1]); fm.flush(); im += a1
                fs.write(sl[js:js + b1]); fs.flush(); js += b1
                mon.poll()
        s = mon.poll()
        h, e = parse_stage_log(ref / "stage.log"), parse_eta_history(ref / "multall.log")
        check(s.hist.shape == h.shape and np.array_equal(s.hist, h)
              and s.eta.shape == e.shape and np.allclose(s.eta, e),
              f"monitor incremental = lectura completa ({len(h)} pasos, {len(e)} valores de η)")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # 6. geometría 3D: las secciones de Stagen reproducen las superficies de la malla de Multall
    from multall_tool.geometry3d import from_grid, from_stage_file, machine_triangles, write_stl
    S, G = from_stage_file(ref / "stage_new.dat", nspan=3), from_grid(ref)
    worst = 0.0
    for s, gb in zip(S.blades, G.blades):
        fr = (gb.r - gb.r[0]) / (gb.r[-1] - gb.r[0])
        f3 = np.linspace(0, 1, s.x.shape[0])
        at = lambda a: np.array([[np.interp(fr[k, j], f3, a[:, j]) for j in range(a.shape[1])]
                                 for k in range(fr.shape[0])])
        da, db = at(s.th_a * s.r) / gb.r - gb.th_a, at(s.th_b * s.r) / gb.r - gb.th_b
        off = np.mean(da[:, :-2])                       # giro de la fila (posición relativa)
        worst = max(worst, float((1000 * gb.r * np.maximum(np.abs(da - off), np.abs(db - off)))[:, :-2].max()))
    check(len(S.blades) == 6 and [b.n_blades for b in S.blades] == [47, 58, 57, 58, 57, 58] and worst < 1.0,
          f"geometría 3D de Stagen = superficies de la malla de Multall (dif. máx {worst:.2f} mm sin el TE)")
    tmp = Path(tempfile.mkdtemp(prefix="reg_stl_"))
    try:
        tris = machine_triangles(S, blades_per_row=1)
        f = write_stl(tmp / "x.stl", tris, scale=1000)
        check(f.stat().st_size == 84 + 50 * len(tris), f"STL binario válido ({len(tris)} triángulos)")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # 6b. explorador: un estudio sintético con η = 0,9 + 0,05·φ − 0,02·ψ exacto
    from multall_tool import explore as X
    import json as _json
    tmp = Path(tempfile.mkdtemp(prefix="reg_exp_"))
    try:
        rng = np.random.default_rng(0)
        (tmp / "sweep.json").write_text(_json.dumps({"type": "sample", "ranges": {"phi": [0.3, 0.5], "psi": [0.9, 1.3]}}))
        for i in range(30):
            phi, psi = rng.uniform(0.3, 0.5), rng.uniform(0.9, 1.3)
            (tmp / f"c{i:02d}").mkdir()
            (tmp / f"c{i:02d}" / "result.json").write_text(_json.dumps(
                {"case": f"c{i:02d}", "status": "failed" if i == 29 else "stable", "params": {"phi": phi, "psi": psi},
                 "eta_tt": 0.9 + 0.05 * phi - 0.02 * psi, "power_kw": 1000 * psi}))
        df = X.select(X.load_study(tmp))
        sn = X.sensitivity(df, "eta_tt")
        r, _ = X.correlation(df, ["psi", "power_kw"])
        check(len(df) == 29 and abs(sn.attrs["r2"] - 1) < 1e-9 and abs(sn.loc["phi", "slope"] - 0.05) < 1e-9
              and abs(sn.loc["psi", "slope"] + 0.02) < 1e-9 and abs(r.loc["psi", "power_kw"] - 1) < 1e-9
              and len(X.select(X.load_study(tmp), query="phi > 0.4")) < 29,
              "explorador: filtros, regresión (pendientes 0,05 y −0,02, R² = 1) y correlación exactas")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # 7. vista previa
    q = quick_preview(p)
    check(q.ok and close(q.power_kw, 6255, 2), f"vista previa analítica: {q.power_kw:.0f} kW, sin errores")
    if a.bin:
        e = exact_preview(p, base)
        check(e.ok and e.grid == (37, 646, 37)
              and max(abs(x.angle_out - y.angle_out) for x, y in zip(q.rows, e.rows)) < 0.01
              and max(abs(x.mach_out - y.mach_out) for x, y in zip(q.rows, e.rows)) < 0.002,
              "vista previa exacta = analítica (ángulos, Mach) y malla 37×646×37")

    # 8. compresor: vista previa 1D = Meangen, de Haller y lectura de la relación de presiones
    pc = Project.load(HERE / "ejemplos" / "proyecto_compresor_3etapas.json")
    qc = quick_preview(pc)
    check(qc.ok and close(qc.power_kw, 1259, 2) and [r.kind for r in qc.rows[:2]] == ["rotor", "stator"]
          and not any("de Haller" in i.message for i in qc.issues),
          f"compresor: vista previa analítica {qc.power_kw:.0f} kW, PR {qc.pr_tt:.3f}, rotor primero, de Haller OK")
    pc2 = Project.load(HERE / "ejemplos" / "proyecto_compresor_3etapas.json")
    pc2.machine.stage.loading_coeff = 0.45
    check(any("de Haller" in i.message for i in quick_preview(pc2).issues), "compresor: aviso de de Haller con ψ = 0,45")
    if a.bin:
        ec = exact_preview(pc, base)
        check(ec.ok and abs(ec.pr_tt - qc.pr_tt) < 0.005
              and max(abs(x.angle_in - y.angle_in) for x, y in zip(qc.rows, ec.rows)) < 0.01
              and max(abs(x.mach_in - y.mach_in) for x, y in zip(qc.rows, ec.rows)) < 0.002,
              f"compresor: vista previa exacta = analítica (PR {ec.pr_tt:.3f}, ángulos, Mach)")
    from multall_tool.results import _parse_block
    blk = _parse_block(" ***********THIS IS A COMPRESSOR ********** \n\n PRESSURE RATIO, POexit/POinlet"
                       "            =    2.42339993    \n")
    check(abs(blk.get("pressure_ratio", 0) - 2.4234) < 1e-4, "compresor: se lee la relación de presiones POexit/POinlet")

    # 9. turbina con etapas distintas: Meangen fija la velocidad axial con la etapa 1
    import dataclasses as _dc
    pt = Project.load(HERE / "ejemplos" / "proyecto_tfg_3etapas.json")
    m = pt.machine
    m.n_stages, m.rpm, m.mass_flow, pt.inlet.p0_bar, pt.inlet.t0_k = 2, 9000.0, 25.0, 10.0, 1400.0
    s1 = _dc.replace(m.stage, reaction=.45, flow_coeff=.5, loading_coeff=1.5, radius=.45,
                             axial_chord_1=.05, axial_chord_2=.045)
    m.stages = [s1, _dc.replace(s1, reaction=.5, flow_coeff=.55, loading_coeff=1.3)]
    warn = any("axial velocity of stage 1" in i.message for i in quick_preview(pt).issues)
    m.stages[1].flow_coeff = 0.5
    qt = quick_preview(pt)
    ok = warn and not any("axial velocity of stage 1" in i.message for i in qt.issues)
    if a.bin:
        et = exact_preview(pt, base)
        ok = ok and abs(et.pr_tt - qt.pr_tt) < 0.02 and max(abs(x.mach_out - y.mach_out) for x, y in zip(qt.rows, et.rows)) < 0.002
    check(ok, "etapas distintas: aviso de φ (Meangen mantiene Vx de la etapa 1); con φ coherente, 1D = Meangen")

    # 10. continuaciones encadenadas: pasos acumulados en stage.prev.log y eta.prev.csv
    from multall_tool.runner import _fold_previous_run
    from multall_tool.results import parse_stage_log as _psl
    tmp = Path(tempfile.mkdtemp(prefix="mt_chain_"))
    try:
        line = lambda st: f" EMAX,EAVG,ECONT-0.10000E+00 0.10000E-02 0.10000E-02 FLOW 0.24000E+02STEP{st:5d}AT 1 2 3"
        (tmp / "stage.prev.log").write_text("\n".join(line(k) for k in (5, 10, 1000)) + "\n", encoding="utf-8")
        (tmp / "stage.log").write_text("\n".join(line(k) for k in (5, 300)) + "\n", encoding="utf-8")
        _fold_previous_run(tmp)
        h = _psl(tmp / "stage.prev.log")
        check(list(h[:, 0]) == [5, 10, 1000, 1005, 1300] and (tmp / "eta.prev.csv").exists()
              and not (tmp / "stage.log").exists(), "continuaciones encadenadas: pasos acumulados (… 1000 → 1300)")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # 11. un caso nuevo (p. ej. off-design de un caso continuado) no arranca con IF_RESTART = 1
    src = (Path(a.ref) / "stage_new.dat").read_text(errors="ignore", encoding="utf-8")
    from multall_tool.stage_file import StageFile as _SF
    tmp = Path(tempfile.mkdtemp(prefix="mt_rst_"))
    try:
        (tmp / "stage_new.dat").write_text(src, encoding="utf-8")
        sf = _SF(tmp / "stage_new.dat"); sf.set_restart(True); sf.save()
        sf = _SF(tmp / "stage_new.dat"); sf.set_restart(False); sf.save()
        txt = (tmp / "stage_new.dat").read_text(encoding="utf-8").splitlines()
        k = next(i for i, l in enumerate(txt) if "IF_RESTART" in l)
        runner_src = (HERE / "multall_tool" / "runner.py").read_text(encoding="utf-8")
        check(txt[k + 1].split()[0] == "0" and "st.set_restart(False)" in runner_src,
              "IF_RESTART se pone a 0 en cada caso nuevo (off-design desde un caso continuado)")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("\n" + ("TODO OK" if FAILS == 0 else f"{FAILS} FALLOS"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
