"""Comprobaciones de la malla (pestaña Grid, huelgo de punta y estudio de independencia de malla).

    python pruebas/prueba_malla.py [--bin <carpeta con meangen, stagen y multall>]

Sin --bin solo se comprueban las partes que no ejecutan los programas de Denton.
Cada comprobación imprime OK o FALLO; el código de salida es 0 si todas pasan.
"""
from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

from multall_tool.config import GRID_LEVELS, Grid, Project, grid_refinement_levels  # noqa: E402
from multall_tool.explore import grid_convergence                                  # noqa: E402
from multall_tool.preview import _estimate_grid, suggest_km_for_tip_gap, tip_gap_jump, validate  # noqa: E402
from multall_tool.sweeps import _fmt_name, build_cases                              # noqa: E402

FAILS = 0


def check(cond, msg):
    global FAILS
    print(("OK     " if cond else "FALLO  ") + msg)
    FAILS += 0 if cond else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin")
    a = ap.parse_args()
    base = HERE / "ejemplos"
    p = Project.load(base / "proyecto_tfg_3etapas.json")
    p.executables.max_grid = [48, 1200, 64]           # límites del Multall de Windows
    if a.bin:
        p.executables.folder = str(Path(a.bin).resolve())
        if not (Path(a.bin) / "multall.exe").exists():
            p.executables.multall = "multall.x"

    # 1. tamaño de la malla
    check(_estimate_grid(p) == (37, 646, 37) and Grid().points(6) == 37 * 646 * 37,
          "malla estándar de 3 etapas: 37 × 646 × 37")
    g = Grid(**GRID_LEVELS["fine"])
    check(g.jm(6) == 962 and g.points(6) == 46 * 962 * 55, f"malla fina: JM = {g.jm(6)}")

    # 2. salto de celda en el huelgo de punta
    p.tip_gap.enabled = True
    p.tip_gap.frac_le = p.tip_gap.frac_te = 0.01
    j37 = tip_gap_jump(p)
    j55 = tip_gap_jump(p, km=55)
    check(j37 and abs(j37[0] - 2.946) < 0.01 and j55 and abs(j55[0] - 1.405) < 0.01,
          f"salto bajo el huelgo del 1 %: KM 37 → {j37[0]:.3f}, KM 55 → {j55[0]:.3f}")
    s = suggest_km_for_tip_gap(p)
    check(s is not None and "55" in s[0] and s[1] < 1.6, f"sugerencia: {s}")
    iss = validate(p, base)
    check(any(i.field == "tip_gap.n_cells" and i.level == "warning" for i in iss), "aviso del salto en tip_gap.n_cells")
    p.grid.km = 55
    check(not any(i.field == "tip_gap.n_cells" for i in validate(p, base)), "con KM = 55 desaparece el aviso")
    p.grid.km = 37
    p.tip_gap.enabled = False

    # 3. validación
    q = p.copy()
    q.grid.im = 50
    check(any(i.field == "grid.im" and i.level == "error" for i in validate(q, base)), "IM = 50 > 48: error")
    q = p.copy()
    q.grid.fr_ratio = 1.4
    check(any(i.field == "grid.fr_ratio" and i.level == "warning" for i in validate(q, base)),
          "razón de expansión 1,4 > 1,3: aviso")

    # 4. niveles del estudio de independencia de malla
    lv = dict(grid_refinement_levels(p.grid, 6, (48, 1200, 64)))
    check(list(lv) == ["coarse", "base", "fine"] and lv["coarse"]["im"] == 28 and lv["fine"]["km"] == 46
          and lv["base"]["n_on"] == 70, f"niveles: {lv}")
    lv12 = grid_refinement_levels(p.grid, 10, (48, 1200, 64))       # 5 etapas: la fina no cabe entera
    check(len(lv12) == 3 and all(10 * (v["n_up"] + v["n_on"] + v["n_down"] + 1) + 2 * v["n_extra"] <= 1200 for _, v in lv12),
          f"niveles con 5 etapas dentro de JM ≤ 1200: {[v['n_on'] for _, v in lv12]}")
    sweep = {"type": "pairs", "params": {f"grid.{k}": [v[k] for _, v in grid_refinement_levels(p.grid, 6)]
                                         for k in ("im", "km", "n_up", "n_on", "n_down", "n_extra")}}
    cases = build_cases(p, sweep, base)
    check(len(cases) == 3 and cases[2].project.grid.km == 46 and isinstance(cases[2].project.grid.km, int)
          and cases[0].name.startswith("c001__grid_28x28x"), f"casos: {[c.name for c in cases]}")
    check(_fmt_name({"phi": 0.5}) == "phi_0.5", "nombres de casos sin malla sin cambios")

    # 5. Richardson / GCI (ejemplo de Celik et al. 2008: φ_ext = 6,1685, GCI = 2,17 %)
    r = grid_convergence([18000, 8000, 4500], [6.063, 5.972, 5.863])
    check(abs(r["phi_ext"] - 6.1685) < 1e-3 and abs(r["gci_fine"] - 0.0217) < 2e-4,
          f"GCI de Celik: φ_ext = {r['phi_ext']:.4f}, GCI = {r['gci_fine']:.4%}")
    r2 = grid_convergence([1e6, 4e5], [0.93, 0.92])
    check(r2["p"] is None and abs(r2["e_a21"] - 0.01 / 0.93) < 1e-9, "dos mallas: solo la diferencia")

    if not a.bin:
        print("\n(sin --bin: no se comprueba stagen.dat ni la malla generada)")
    else:
        from multall_tool.meangen_io import write_meangen_in
        from multall_tool.runner import generate_grid, run_program
        from multall_tool.stage_file import StageFile, StagenFile
        tmp = Path(tempfile.mkdtemp(prefix="mt_malla_"))
        try:
            # 6. la malla por defecto deja stagen.dat idéntico
            write_meangen_in(p, tmp)
            run_program(p.executables.resolve(base)["meangen"], tmp, b"F\n", tmp / "meangen.log",
                        p.executables.pty_enabled(), timeout=60)
            orig = (tmp / "stagen.dat").read_text()
            sf = StagenFile(tmp / "stagen.dat")
            changed = sf.set_grid(Grid())
            sf.save()
            check(not changed and (tmp / "stagen.dat").read_text().split() == orig.split(),
                  "malla por defecto: stagen.dat idéntico al de Meangen")
            # 7. malla generada con la malla fina y el huelgo
            q = p.copy()
            for k, v in GRID_LEVELS["fine"].items():
                setattr(q.grid, k, v)
            q.tip_gap.enabled = True
            folder = generate_grid(q, base, tmp / "fina")
            dims = StageFile(folder / "stage_new.dat").grid_dims()
            check(dims == (46, 962, 55) and (folder / "grid_out").stat().st_size > 1e6,
                  f"malla fina generada por Stagen/Multall: {dims}")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    print("\n" + ("TODO OK" if FAILS == 0 else f"{FAILS} FALLOS"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
