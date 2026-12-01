"""Figures drawn by the interface itself (not part of the TFG post-processing):
velocity triangles, meridional sketch and the live convergence plots."""
from __future__ import annotations

import math
from typing import Optional

import numpy as np
from matplotlib.figure import Figure

from multall_tool.config import Project
from multall_tool.preview import Preview, StagePreview

from . import theme


def velocity_triangles(fig: Figure, st: Optional[StagePreview], turbo_type: str = "T") -> None:
    """Classical triangles at the design radius, axial direction downwards.
    Left: stator exit / rotor inlet (V2, W2, U). Right: rotor exit (V3, W3, U)."""
    fig.clear()
    if st is None or not st.rows:
        ax = fig.add_subplot(111)
        ax.text(0.5, 0.5, "No preview available", ha="center", va="center", color=theme.MUTED)
        ax.set_axis_off()
        return
    vx, u = st.vx, st.u
    r1, r2 = st.rows[0], st.rows[1]
    if turbo_type == "T":
        a_in, a_out = r1.angle_out, r2.angle_out        # α2 (abs) and β3 (rel)
        vt2 = vx * math.tan(math.radians(a_in))
        wt3 = vx * math.tan(math.radians(a_out))
        tri = [("Rotor inlet", vt2, vt2 - u, "2"), ("Rotor exit", wt3 + u, wt3, "3")]
    else:
        # compressor: row 1 is the rotor (relative angles), row 2 the stator
        b1, b2 = r1.angle_in, r1.angle_out
        wt1 = vx * math.tan(math.radians(b1))
        wt2 = vx * math.tan(math.radians(b2))
        tri = [("Rotor inlet", wt1 + u, wt1, "1"), ("Rotor exit", wt2 + u, wt2, "2")]
    axs = fig.subplots(1, 2)
    for ax, (title, vt, wt, k) in zip(axs, tri):
        ax.set_title(title)
        xs = [0.0, vt, wt]
        lo, hi = min(xs), max(xs)
        pad = 0.12 * (hi - lo + vx)
        for (dx, col, name) in ((vt, theme.SERIES[0], f"V{k}"), (wt, theme.SERIES[1], f"W{k}")):
            ax.annotate("", xy=(dx, -vx), xytext=(0, 0), annotation_clip=False,
                        arrowprops=dict(arrowstyle="-|>", color=col, lw=2, shrinkA=0, shrinkB=0))
            ang = math.degrees(math.atan2(dx, vx))
            right = dx >= (vt + wt) / 2
            ax.text(dx * 0.5 + (0.03 if right else -0.03) * (hi - lo + vx), -vx * 0.5,
                    f"{name}  {ang:+.1f}°\n{math.hypot(dx, vx):.0f} m/s", color=col,
                    ha="left" if right else "right", va="center", fontsize=8.5)
        ax.annotate("", xy=(vt, -vx), xytext=(wt, -vx), annotation_clip=False,
                    arrowprops=dict(arrowstyle="-|>", color=theme.SERIES[2], lw=2, shrinkA=0, shrinkB=0))
        ax.text((vt + wt) / 2, -vx * 1.08, f"U = {u:.0f} m/s", color=theme.SERIES[2], ha="center",
                va="top", fontsize=8.5)
        ax.axvline(0, color=theme.LINE, lw=1, zorder=0)
        ax.set_xlim(lo - pad, hi + pad)
        ax.set_ylim(-vx * 1.32, vx * 0.12)
        ax.set_aspect("equal", adjustable="box")
        ax.set_xlabel("tangential velocity [m/s]")
        ax.set_ylabel("axial velocity [m/s]")
    fig.suptitle(f"Stage {st.stage} — φ = {st.phi:.3f}, ψ = {st.psi:.3f}, R = {st.reaction:.2f},"
                 f" Vx = {vx:.0f} m/s", fontsize=9.5)


def meridional_sketch(fig: Figure, pv: Optional[Preview], project: Project) -> None:
    """Annulus and blade rows in the x–r plane from the 1D preview (approximate:
    chords and gaps from the inputs, heights from continuity or Meangen)."""
    fig.clear()
    ax = fig.add_subplot(111)
    if pv is None or not pv.rows:
        ax.text(0.5, 0.5, "No preview available", ha="center", va="center", color=theme.MUTED)
        ax.set_axis_off()
        return
    stages = project.machine.stage_list()
    x = 0.0
    hub_x, hub_r, tip_r = [], [], []
    for st, sd in zip(pv.stages, stages):
        for k, row in enumerate(st.rows):
            c = sd.axial_chord_1 if k == 0 else sd.axial_chord_2
            rm = 0.5 * (row.r_hub + row.r_tip)
            le_h, le_t = rm - row.span_le / 2, rm + row.span_le / 2
            te_h, te_t = rm - row.span_te / 2, rm + row.span_te / 2
            rotor = row.kind == "rotor"
            col = theme.SERIES[1] if rotor else theme.SERIES[0]
            ax.fill([x, x + c, x + c, x], [le_h, te_h, te_t, le_t], color=col, alpha=0.25, lw=0)
            ax.plot([x, x + c, x + c, x, x], [le_h, te_h, te_t, le_t, le_h], color=col, lw=1.2)
            ax.text(x + c / 2, (le_h + te_t) / 2, ("R" if rotor else "S") + str(st.stage),
                    ha="center", va="center", fontsize=8, color=col, fontweight="bold")
            hub_x += [x, x + c]
            hub_r += [le_h, te_h]
            tip_r += [le_t, te_t]
            gap = (sd.row_gap if k == 0 else sd.stage_gap) * c
            x += c + gap
    ax.plot(hub_x, hub_r, color=theme.INK, lw=1.4)
    ax.plot(hub_x, tip_r, color=theme.INK, lw=1.4)
    r_all = np.r_[hub_r, tip_r]
    pad = 0.15 * (r_all.max() - r_all.min() + 1e-3)
    ax.set_ylim(r_all.min() - pad, r_all.max() + pad)
    ax.set_xlabel("x [m]")
    ax.set_ylabel("r [m]")
    ax.set_title("Meridional sketch (S = stator, R = rotor; radial scale exaggerated)")


def live_convergence(fig: Figure, hist: np.ndarray, eta: np.ndarray, conlim: Optional[float],
                     total: Optional[int]) -> None:
    """Three stacked panels: residuals (log), mass flow, η_tt."""
    fig.clear()
    a1, a2, a3 = fig.subplots(3, 1, sharex=True, height_ratios=[1.3, 1, 1])
    if len(hist):
        st = hist[:, 0]
        a1.semilogy(st, np.abs(hist[:, 2]), label="EAVG", color=theme.SERIES[0], lw=1.3)
        a1.semilogy(st, np.abs(hist[:, 3]), label="|ECONT|", color=theme.SERIES[3], lw=1, alpha=.8)
        a1.semilogy(st, np.abs(hist[:, 1]), label="|EMAX|", color=theme.MUTED, lw=.7, alpha=.5)
        if conlim:
            a1.axhline(conlim, color=theme.OK, ls="--", lw=1, label="CONLIM")
        a1.legend(ncol=4, loc="upper right")
        a2.plot(st, hist[:, 4], color=theme.SERIES[2], lw=1.3)
    if len(eta):
        a3.plot(eta[:, 0], eta[:, 1], "-o", ms=3, color=theme.SERIES[1], lw=1.3)
    else:
        a3.text(0.5, 0.5, "η is printed every ~200 steps", transform=a3.transAxes, ha="center",
                va="center", color=theme.MUTED, fontsize=8.5)
    a1.set_ylabel("residual")
    a2.set_ylabel("mass flow [kg/s]")
    a3.set_ylabel(r"$\eta_{tt}$")
    a3.set_xlabel("time step")
    if total:
        a3.set_xlim(0, total)
