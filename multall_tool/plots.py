"""Figuras (matplotlib) equivalentes a los scripts de Matlab del TFG y las que
faltaban para los barridos. Todas devuelven una Figure, para poder guardarlas
o incrustarlas en la interfaz.

Caso:      convergence, spanwise_rows (pérdidas, Mach, ángulos), cp_surface,
           b2b_contour (Mach a midspan, P0 relativa a 5/95 % de span),
           meridional_view (con cotas), blade_sections.
Barridos:  sweep_lines (η frente a φ por rpm, Figs. 6.1–6.2), phi_psi_map
           (Figs. 6.3–6.4 con zona de potencia), offdesign_map (Fig. 7.1).
"""
from __future__ import annotations

from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import matplotlib
import numpy as np
from matplotlib.figure import Figure

from .flowfield import FlowField

STYLE = {"stator": "-o", "rotor": "-s", "ms": 3.5, "lw": 1.6}
LABELS = {"mach_abs": "Absolute Mach", "mach_rel": "Relative Mach", "alpha": r"$\alpha$ [deg]",
          "beta": r"$\beta$ [deg]", "loss": r"Entropy loss coefficient $\omega_s$", "p0_rel": r"$P_{0,rel}$ [Pa]",
          "p0_abs": r"$P_0$ [Pa]", "pstat": "p [Pa]"}


def _fig(w=11, h=5, **kw) -> Figure:
    return Figure(figsize=(w, h), layout="constrained", **kw)


# ======================================================================= caso
def convergence(hist: np.ndarray, title: str = "") -> Figure:
    f = _fig(9, 6)
    a1, a2 = f.subplots(2, 1, sharex=True)
    st = hist[:, 0]
    a1.semilogy(st, np.abs(hist[:, 2]), label="EAVG")
    a1.semilogy(st, np.abs(hist[:, 1]), alpha=.45, label="|EMAX|")
    a1.semilogy(st, np.abs(hist[:, 3]), label="|ECONT|")
    a1.set_ylabel("Residual"); a1.grid(alpha=.3); a1.legend()
    a2.plot(st, hist[:, 4]); a2.set_ylabel("Mass flow [kg/s]"); a2.set_xlabel("Time step"); a2.grid(alpha=.3)
    f.suptitle(f"Convergence {title}".strip())
    return f


def spanwise_rows(ff: FlowField, quantity: str, planes: Sequence[str] = ("inlet", "exit"),
                  mode: str = "mass", i: Optional[int] = None, loss_reference: str = "machine",
                  title: str = "") -> Tuple[Figure, List[Tuple[str, str, float]]]:
    """quantity: 'loss', 'mach' (abs en estátor / rel en rotor), 'angle' (α estátor / β rotor)
    o cualquier campo. Devuelve la figura y la lista de medias en el span."""
    f = _fig(12, 5.5)
    axs = f.subplots(1, 2, sharey=True)
    loss = ff.loss_coefficient(loss_reference) if quantity == "loss" else None
    means = []
    for ax, kind in zip(axs, ("Stator", "Rotor")):
        for row in [r for r in ff.rows if r.kind == kind]:
            for pl in planes:
                j = ff.inlet_plane(row) if pl == "inlet" else ff.exit_plane(row)
                sp = ff.span(j)
                if quantity == "loss":
                    v = loss[j]
                else:
                    name = {"mach": "mach_abs" if kind == "Stator" else "mach_rel",
                            "angle": "alpha" if kind == "Stator" else "beta"}.get(quantity, quantity)
                    v = ff.spanwise(name, j, mode, i)
                st = STYLE["stator" if kind == "Stator" else "rotor"]
                ax.plot(v, sp, st if pl == "inlet" else "--" + st[-1], ms=STYLE["ms"], lw=STYLE["lw"],
                        label=f"{row.label} {'inlet' if pl == 'inlet' else 'exit'}")
                means.append((row.label, pl, ff.span_average(v, sp)))
        ax.set_title("Stators" if kind == "Stator" else "Rotors")
        ax.grid(alpha=.3); ax.legend(fontsize=8)
        xl = {"loss": LABELS["loss"], "mach": "Mach (absolute in stators / relative in rotors)",
              "angle": r"Flow angle $\alpha$ / $\beta$ [deg]"}.get(quantity, LABELS.get(quantity, quantity))
        ax.set_xlabel(xl)
    axs[0].set_ylabel("Span fraction")
    how = {"mass": "pitchwise mass average", "area": "pitchwise area average",
           "point": f"I = {(ff.IM // 2 if i is None else i) + 1}"}[mode]
    extra = f" — reference: {'machine inlet (cumulative)' if loss_reference == 'machine' else 'row inlet'}" if quantity == "loss" else f" — {how}"
    f.suptitle(f"{title}{extra}".strip(" —"))
    return f, means


def cp_surface(ff: FlowField, k: Optional[int] = None, title: str = "") -> List[Figure]:
    """Cp superficial por fila (máx. 4 subgráficas por figura)."""
    figs = []
    rows = ff.rows
    for n0 in range(0, len(rows), 4):
        chunk = rows[n0:n0 + 4]
        f = _fig(11, 3.3 * int(np.ceil(len(chunk) / 2)))
        axs = np.atleast_1d(f.subplots(int(np.ceil(len(chunk) / 2)), 2)).ravel()
        for ax, row in zip(axs, chunk):
            sm, ss, ps = ff.cp_surface(row, k)
            ax.plot(sm, ss, "-o", ms=3, label="Suction side")
            ax.plot(sm, ps, "-s", ms=3, label="Pressure side")
            ax.set_title(row.label); ax.grid(alpha=.3); ax.legend(fontsize=8)
            ax.set_xlabel("Meridional fraction"); ax.set_ylabel("$C_p$")
        for ax in axs[len(chunk):]:
            ax.set_visible(False)
        kk = ff.KM // 2 if k is None else k
        f.suptitle(f"{title} Surface Cp (K = {kk + 1}, {len(ff.rows) // 2} stages)".strip())
        figs.append(f)
    return figs


def b2b_contour(ff: FlowField, name: str, span_frac: float = 0.5, n_pitch: int = 1,
                levels: int = 60, cmap: str = "turbo", vmin=None, vmax=None,
                title: str = "") -> Figure:
    """Contorno álabe a álabe en la superficie K más cercana a span_frac
    (Mach a midspan: Figs. 6.13–6.14; P0 relativa a 5 % y 95 %: Figs. 7.4–7.5)."""
    k = int(round(span_frac * (ff.KM - 1)))
    fld = ff.field(name)[:, :, k]
    sm = ff.sm[:, k]
    rt = ff.rtheta[:, :, k]
    f = _fig(13, 5.5)
    ax = f.subplots()
    vmin = np.nanpercentile(fld, 1) if vmin is None else vmin
    vmax = np.nanpercentile(fld, 99) if vmax is None else vmax
    # bloques de J con el mismo nº de álabes (cada fila con su paso)
    edges = np.flatnonzero(np.diff(ff.nblades)) + 1
    blocks = np.split(np.arange(ff.JM), edges)
    pcm = None
    for jj in blocks:
        pitch = 2 * np.pi * ff.r[jj, k] / ff.nblades[jj]
        for n in range(-n_pitch, n_pitch + 1):
            Xb = np.broadcast_to(sm[jj][None], rt[:, jj].shape)
            pcm = ax.pcolormesh(Xb, rt[:, jj] + n * pitch[None], fld[:, jj], cmap=cmap,
                                vmin=vmin, vmax=vmax, shading="gouraud", rasterized=True)
    for row in ff.rows:
        jj = np.arange(row.jle, row.jte + 1)
        pitch = 2 * np.pi * ff.r[jj, k] / row.n_blades
        for n in range(-n_pitch, n_pitch + 2):
            col = "k" if (row.kind == "Rotor") == ("rel" in name) else "0.45"
            ax.plot(sm[jj], rt[0, jj] + n * pitch, color=col, lw=1)
            ax.plot(sm[jj], rt[-1, jj] + (n - 1) * pitch, color=col, lw=1)
    ax.set_aspect("equal"); ax.set_xlabel("Meridional coordinate [m]"); ax.set_ylabel(r"$r\theta$ [m]")
    f.colorbar(pcm, ax=ax, label=LABELS.get(name, name), shrink=0.8)
    f.suptitle(f"{title} {LABELS.get(name, name)} at {100 * span_frac:.0f} % span (K = {k + 1})".strip())
    return f


def meridional_view(ff: FlowField, title: str = "") -> Figure:
    """Vista meridional con cubo, carcasa, filas y cotas (Figs. 6.29–6.30)."""
    f = _fig(11, 4.5)
    ax = f.subplots()
    ax.plot(ff.x[:, 0], ff.r[:, 0], "k", lw=1.2)
    ax.plot(ff.x[:, -1], ff.r[:, -1], "k", lw=1.2)
    for row in ff.rows:
        jj = slice(row.jle, row.jte + 1)
        col = "tab:orange" if row.kind == "Stator" else "tab:blue"
        poly_x = np.r_[ff.x[jj, 0], ff.x[row.jte, :], ff.x[jj, -1][::-1], ff.x[row.jle, ::-1]]
        poly_r = np.r_[ff.r[jj, 0], ff.r[row.jte, :], ff.r[jj, -1][::-1], ff.r[row.jle, ::-1]]
        ax.fill(poly_x, poly_r, color=col, alpha=.8)
        ax.text(ff.x[row.jle:row.jte + 1].mean(), ff.r[row.jte, -1] + 0.004, row.label,
                ha="center", fontsize=8)
    d = ff.dimensions()
    r0, rN = ff.rows[0], ff.rows[-1]
    y = ff.r[:, 0].min() - 0.008
    ax.annotate("", (ff.x[r0.jle].min(), y), (ff.x[rN.jte].max(), y), arrowprops=dict(arrowstyle="<->"))
    ax.text(0.5 * (ff.x[r0.jle].min() + ff.x[rN.jte].max()), y - 0.002,
            f"L = {d['machine_length_m']:.3f} m", ha="center", va="top")
    ax.set_ylim(y - 0.012, ff.r[:, -1].max() + 0.02)
    ax.text(ff.x[r0.jle].min(), ff.r[r0.jle, -1] + 0.012, f"h = {d['span_first_row_le_m']:.3f} m", fontsize=9)
    ax.text(ff.x[rN.jte].max(), ff.r[rN.jte, -1] + 0.012, f"h = {d['span_last_row_te_m']:.3f} m", fontsize=9, ha="right")
    ax.set_aspect("equal"); ax.set_xlabel("x [m]"); ax.set_ylabel("r [m]"); ax.grid(alpha=.3)
    f.suptitle(f"{title} Meridional view".strip())
    return f


def blade_sections(ff: FlowField, span_fracs: Sequence[float] = (0.05, 0.5, 0.95), title: str = "") -> Figure:
    """Secciones de álabe cerca del cubo, a midspan y cerca de la punta (Fig. 7.2)."""
    f = _fig(12, 4.5)
    axs = f.subplots(1, len(ff.rows), sharey=False)
    cols = ["tab:blue", "tab:green", "tab:red"]
    for ax, row in zip(np.atleast_1d(axs), ff.rows):
        jj = np.arange(row.jle, row.jte + 1)
        for c, sfr in zip(cols, span_fracs):
            k = int(round(sfr * (ff.KM - 1)))
            xx = ff.x[jj, k] - ff.x[row.jle, k]
            pitch = 2 * np.pi * ff.r[jj, k] / row.n_blades
            y1 = ff.rtheta[0, jj, k] - ff.rtheta[0, row.jle, k]
            y2 = ff.rtheta[-1, jj, k] - pitch - ff.rtheta[0, row.jle, k]
            ax.plot(np.r_[xx, xx[::-1]], np.r_[y1, y2[::-1]], color=c, lw=1.3, label=f"{100 * sfr:.0f} %")
        ax.set_aspect("equal"); ax.set_title(row.label); ax.grid(alpha=.3)
        ax.set_xlabel("x − x$_{LE}$ [m]")
    np.atleast_1d(axs)[0].set_ylabel(r"$r\theta$ [m]")
    np.atleast_1d(axs)[0].legend(fontsize=8, title="span")
    f.suptitle(f"{title} Blade sections".strip())
    return f


# ==================================================================== barridos

def grid_view(ff: FlowField, row: int = 0, span_frac: float = 0.5,
              tip: Optional[Tuple[int, int]] = None, title: str = "") -> Figure:
    """The computational grid: blade-to-blade passage of one row at a span fraction, the
    meridional grid of the whole machine and the spanwise cell sizes at the leading edge of
    that row (with the tip-gap cells, tip = (KTIPS, KTIPE) of the row, if any)."""
    f = _fig(13, 8.4)
    gs = f.add_gridspec(2, 2, height_ratios=[1.35, 1], width_ratios=[1.25, 1])
    a_b2b, a_sp, a_mer = f.add_subplot(gs[0, 0]), f.add_subplot(gs[0, 1]), f.add_subplot(gs[1, :])
    rw = ff.rows[min(max(row, 0), len(ff.rows) - 1)]
    k = int(round(span_frac * (ff.KM - 1)))
    n = rw.jte - rw.jle
    j0, j1 = max(rw.jle - n // 4, 0), min(rw.jte + n // 4 + 1, ff.JM)
    x, rt = ff.x[j0:j1, k], ff.rtheta[:, j0:j1, k]
    c = "#1f4e79"
    for i in range(ff.IM):
        a_b2b.plot(x, rt[i], lw=.35, c=c)
    for j in range(j1 - j0):
        a_b2b.plot([x[j]] * ff.IM, rt[:, j], lw=.35, c=c)
    jb = slice(rw.jle - j0, rw.jte - j0 + 1)
    a_b2b.plot(x[jb], rt[0, jb], c="#c0392b", lw=1.6)
    a_b2b.plot(x[jb], rt[-1, jb], c="#c0392b", lw=1.6)
    a_b2b.set_aspect("equal")
    a_b2b.set_title(f"{rw.label} passage at {span_frac:.0%} span (blade surfaces in red)", fontsize=10)
    a_b2b.set_xlabel("x [m]"); a_b2b.set_ylabel(r"r$\theta$ [m]")
    # spanwise cell sizes at the leading edge
    ds = np.hypot(np.diff(ff.x[rw.jle]), np.diff(ff.r[rw.jle]))
    pct = 100 * ds / ds.sum()
    kk = np.arange(1, ff.KM)
    colors = ["#e67e22" if tip and tip[0] <= kc < tip[1] else c for kc in kk]
    a_sp.barh(kk, pct, color=colors, height=.8)
    a_sp.set_xlabel("cell height [% of span]"); a_sp.set_ylabel("K cell (hub → casing)")
    ttl = f"Spanwise cells at the {rw.label} leading edge"
    if tip and tip[0] > 1:
        gap = pct[tip[0] - 1:tip[1] - 1]
        below = pct[tip[0] - 2]
        ttl += f"\ntip gap in orange: {gap.sum():.2f} % of span; next cell {below / gap.mean():.1f}× a gap cell"
    a_sp.set_title(ttl, fontsize=10); a_sp.grid(axis="x", alpha=.3)
    # meridional
    for kq in range(ff.KM):
        a_mer.plot(ff.x[:, kq], ff.r[:, kq], lw=.3, c=c)
    for j in range(ff.JM):
        a_mer.plot(ff.x[j], ff.r[j], lw=.25, c=c)
    for q in ff.rows:
        a_mer.axvspan(ff.x[q.jle, 0], ff.x[q.jte, 0], lw=0, alpha=.35 if q is rw else .15,
                      color="#f39c12" if q.kind.lower().startswith("s") else "#3498db")
    a_mer.axhline(np.nan)
    a_mer.set_title(f"Meridional grid: {ff.IM} × {ff.JM} × {ff.KM} = {ff.IM * ff.JM * ff.KM / 1e6:.2f} M points "
                    "(stators orange, rotors blue)", fontsize=10)
    a_mer.set_xlabel("x [m]"); a_mer.set_ylabel("r [m]")
    if title:
        f.suptitle(title)
    return f


def _smooth_contour(ax, f, x, y, z, levels=12, cmap="viridis", label="", fmt="%.3f"):
    """Contorno relleno interpolado (cúbico si hay puntos suficientes) dentro de la envolvente
    de los datos, con isolíneas etiquetadas. Devuelve la rejilla para reutilizarla."""
    from scipy.interpolate import griddata
    x, y, z = map(np.asarray, (x, y, z))
    xs = (x - x.min()) / (np.ptp(x) or 1); ys = (y - y.min()) / (np.ptp(y) or 1)
    gx, gy = np.meshgrid(np.linspace(0, 1, 120), np.linspace(0, 1, 120))
    method = "cubic" if len(x) >= 6 else "linear"
    gz = griddata((xs, ys), z, (gx, gy), method=method)
    X, Y = x.min() + gx * np.ptp(x), y.min() + gy * np.ptp(y)
    cf = ax.contourf(X, Y, gz, levels=levels, cmap=cmap)
    cs = ax.contour(X, Y, gz, levels=cf.levels, colors="k", linewidths=.5)
    ax.clabel(cs, fmt=fmt, fontsize=7)
    f.colorbar(cf, ax=ax, label=label)
    px, py = 0.04 * (np.ptp(x) or 1), 0.04 * (np.ptp(y) or 1)
    ax.set_xlim(x.min() - px, x.max() + px); ax.set_ylim(y.min() - py, y.max() + py)
    return (xs, ys, x, y), (gx, gy, X, Y)

def _ok(df):
    return df[df["status"].isin(["converged", "stable"])]


def sweep_lines(df, x: str = "phi", y: str = "eta_tt", group: Optional[str] = "rpm",
                title: str = "") -> Figure:
    """η (u otra magnitud) frente a un parámetro, una curva por grupo (Figs. 6.1–6.2)."""
    f = _fig(8, 5)
    ax = f.subplots()
    d = _ok(df)
    groups = [(None, d)] if not group or group not in d else d.groupby(group)
    for g, sub in groups:
        sub = sub.sort_values(x)
        lab = None if g is None else f"{group} = {g:g}" + (f", ψ = {sub['psi'].iloc[0]:.3f}" if "psi" in sub and group != "psi" else "")
        ax.plot(sub[x], sub[y], "-o", label=lab)
    bad = df[~df.index.isin(d.index)]
    if len(bad):
        ax.plot(bad[x], bad[y], "x", color="0.5", label="not converged")
    ax.set_xlabel(x); ax.set_ylabel({"eta_tt": r"$\eta_{tt}$"}.get(y, y)); ax.grid(alpha=.3)
    if ax.get_legend_handles_labels()[0]:
        ax.legend()
    f.suptitle(title)
    return f


def phi_psi_map(df, z: str = "eta_tt", power_band_kw: Optional[Tuple[float, float]] = None,
                levels: int = 12, title: str = "") -> Figure:
    """Mapa tipo Smith φ–ψ con isolíneas de η y zona que cumple la potencia (Figs. 6.3–6.4)."""
    d = _ok(df).dropna(subset=["phi", "psi", z])
    f = _fig(8, 6)
    ax = f.subplots()
    if len(d) >= 3:
        (xs, ys, _, _), (gx, gy, X, Y) = _smooth_contour(ax, f, d["phi"], d["psi"], d[z], levels, label=z)
        if power_band_kw is not None and "power_kw" in d:
            from scipy.interpolate import griddata
            lo, hi = power_band_kw
            gp = griddata((xs, ys), d["power_kw"].values, (gx, gy), method="cubic" if len(d) >= 6 else "linear")
            with matplotlib.rc_context({"hatch.color": "0.35", "hatch.linewidth": 0.4}):
                ax.contourf(X, Y, gp, levels=[lo, hi], colors="none", hatches=["//"])
            ax.contour(X, Y, gp, levels=[lo, hi], colors="red", linewidths=1.5)
    sc = ax.scatter(d["phi"], d["psi"], c="k", s=10, zorder=3)
    bad = df[~df.index.isin(d.index)]
    if len(bad):
        ax.scatter(bad["phi"], bad["psi"], marker="x", c="0.5", label="not converged")
        ax.legend()
    ax.set_xlabel(r"$\phi$"); ax.set_ylabel(r"$\psi$"); ax.grid(alpha=.3)
    band = f"hatched: {power_band_kw[0] / 1e3:.1f}–{power_band_kw[1] / 1e3:.1f} MW" if power_band_kw else ""
    f.suptitle(" — ".join(t for t in (title or "φ–ψ map", band) if t))
    return f


def offdesign_map(df, design: Optional[Dict[str, float]] = None, title: str = "") -> Figure:
    """Mapa off-design: trabajo corregido Δh0/T01 frente a velocidad corregida relativa,
    con isolíneas de η_tt (Fig. 7.1). 'design' = {'rpm':..., 't0_in':...} del punto de diseño."""
    d = _ok(df).copy()
    rpm = d["rpm_scale"] * (design["rpm"] if design else 1.0)
    t0d = design["t0_in"] if design else d["t0_in"].iloc[0]
    nd = (design["rpm"] if design else 1.0) / np.sqrt(t0d)
    d["n_corr_rel"] = rpm / np.sqrt(d["t0_in"]) / nd
    d["dh_corr"] = d["cp"] * (d["t0_in"] - d["t0_out"]) / d["t0_in"]
    f = _fig(8, 6)
    ax = f.subplots()
    if len(d) >= 3:
        _smooth_contour(ax, f, d["n_corr_rel"], d["dh_corr"], d["eta_tt"], 12, label=r"$\eta_{tt}$")
    ax.scatter(d["n_corr_rel"], d["dh_corr"], c="k", s=14, zorder=3)
    for _, r in d.iterrows():
        ax.annotate(f"{r['eta_tt']:.4f}", (r["n_corr_rel"], r["dh_corr"]), textcoords="offset points",
                    xytext=(4, 4), fontsize=7)
    if design:
        ax.plot([1.0], [design.get("dh_corr", np.nan)], "r*", ms=14, label="Design point")
        ax.legend()
    ax.set_xlabel(r"Relative corrected speed $N/\sqrt{T_{01}}$ / design")
    ax.set_ylabel(r"$\Delta h_0 / T_{01}$ [J/(kg K)]"); ax.grid(alpha=.3)
    f.suptitle(f"{title} Off-design map".strip())
    return f
