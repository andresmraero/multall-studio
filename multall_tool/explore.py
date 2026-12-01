"""Exploración y estadística de los resultados de un barrido (sin Qt).

- load_study(carpeta): un DataFrame con un caso por fila (parámetros, rendimientos,
  estado, magnitudes por etapa); df.attrs guarda los parámetros, el tipo de barrido y la carpeta.
- select(df, estados, consulta): filtro por estado y por una expresión ('phi > 0.4 and rpm == 5000').
- describe(): estadística descriptiva (media, σ, CV, percentiles, asimetría).
- correlation(): matriz de correlación de Pearson o Spearman con sus p-valores.
- sensitivity(): sensibilidad de una salida a cada parámetro: coeficientes de correlación,
  coeficientes de regresión estandarizados (SRC) y parciales de rango (PRCC), pendiente,
  elasticidad y efecto principal (rango de la media por nivel en estudios en rejilla).
- Figuras (matplotlib Figure): histogramas, mapa de correlación, matriz de dispersión,
  tornado, efectos principales, x–y con grupos y mapa de contorno con banda de potencia.
- write_report(): todo lo anterior a <carpeta>/analysis (Excel o CSV + PNG). CLI: explore.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
from matplotlib.figure import Figure

GOOD = ("converged", "stable")
STATUSES = ("converged", "stable", "not_converged", "stopped", "failed")

# salidas por caso: clave → (etiqueta, unidad)
METRICS: Dict[str, Tuple[str, str]] = {
    "eta_tt": ("η total-to-total", ""),
    "eta_ts": ("η total-to-static", ""),
    "eta_poly": ("η polytropic", ""),
    "power_kw": ("Power output (negative: absorbed)", "kW"),
    "pressure_ratio": ("Total pressure ratio (> 1)", ""),
    "mass_flow": ("Mass flow", "kg/s"),
    "t0_out": ("Exit total temperature", "K"),
    "p0_out": ("Exit total pressure", "Pa"),
    "p_out": ("Exit static pressure", "Pa"),
    "t0_in": ("Inlet total temperature", "K"),
    "p0_in": ("Inlet total pressure", "Pa"),
    "cp": ("Specific heat cp", "J/(kg·K)"),
    "steps": ("Time steps", ""),
    "eavg": ("Final EAVG", ""),
    "econt": ("Final ECONT", ""),
    "flow_variation": ("Mass-flow variation", ""),
    "eta_drift": ("η drift", ""),
    "wall_time_s": ("Wall time", "s"),
    "grid_points": ("Grid points (IM × JM × KM)", ""),
}
MAIN_OUTPUTS = ["eta_tt", "eta_ts", "power_kw", "pressure_ratio", "mass_flow"]
DIAGNOSTICS = {"cp", "steps", "eavg", "econt", "flow_variation", "eta_drift", "wall_time_s", "grid_points"}

SYMBOLS = {"phi": "φ", "psi": "ψ", "reaction": "R", "radius": "R design [m]", "rpm": "rpm",
           "mass_flow": "ṁ [kg/s]", "n_stages": "stages", "p0_bar": "P0 in [bar]", "t0_k": "T0 in [K]",
           "rpm_scale": "N/N_design", "pdown_scale": "p_exit/p_exit,design", "pt_scale": "P0/P0_design",
           "tt_scale": "T0/T0_design", "solver.ilos": "ILOS", "solver.nsteps_max": "max steps"}


def label(col: str) -> str:
    """Etiqueta legible de una columna (parámetro, salida o magnitud de etapa)."""
    if col in METRICS:
        lab, unit = METRICS[col]
        return f"{lab} [{unit}]" if unit else lab
    if col.startswith("stage") and "_" in col:
        n, q = col[5:].split("_", 1)
        q = {"eta_tt": "η tt", "work_kw": "work [kW]", "reaction": "reaction"}.get(q, q)
        return f"Stage {n} {q}"
    if col in SYMBOLS:
        return SYMBOLS[col]
    return col.split(".")[-1].replace("_", " ")


# ---------------------------------------------------------------------- datos
def load_study(folder: str | Path) -> pd.DataFrame:
    """Un caso por fila a partir de los result.json de las subcarpetas.
    Columnas: case, status, message, <parámetros>, <salidas>, stage<i>_eta_tt / _work_kw / _reaction.
    df.attrs: params (lista), kind (tipo de barrido), folder, sweep (dict)."""
    folder = Path(folder)
    rows, pkeys = [], []
    for d in sorted(p for p in folder.iterdir() if p.is_dir()):
        rj = d / "result.json"
        if not rj.exists():
            continue
        try:
            r = json.loads(rj.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        row = {"case": r.get("case") or d.name, "status": r.get("status", "failed"),
               "message": r.get("message", "")}
        for k, v in (r.get("params") or {}).items():
            row[k] = v
            if k not in pkeys:
                pkeys.append(k)
        for k in METRICS:
            row[k] = r.get(k)
        if row.get("grid_points") is None and (d / "stage_new.dat").exists():
            try:                                          # results written before grid_points existed
                from .stage_file import StageFile
                im, jm, km = StageFile(d / "stage_new.dat").grid_dims()
                row["grid_points"] = im * jm * km
            except Exception:  # noqa: BLE001
                pass
        for name, key in (("eta_tt", "stage_eta_tt"), ("work_kw", "stage_work_kw"), ("reaction", "stage_reaction")):
            for i, v in enumerate(r.get(key) or [], 1):
                row[f"stage{i}_{name}"] = v
        rows.append(row)
    df = pd.DataFrame(rows)
    for c in df.columns:
        if c not in ("case", "status", "message"):
            df[c] = pd.to_numeric(df[c], errors="coerce")
    sweep = {}
    if (folder / "sweep.json").exists():
        try:
            sweep = json.loads((folder / "sweep.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
    # orden de los parámetros: el del barrido
    order = list((sweep.get("params") or sweep.get("ranges") or sweep.get("scales") or {}).keys())
    pkeys = [k for k in order if k in pkeys] + [k for k in pkeys if k not in order]
    df.attrs.update(params=pkeys, kind=sweep.get("type", "grid"), folder=str(folder), sweep=sweep)
    return df


def params(df: pd.DataFrame) -> List[str]:
    return [p for p in df.attrs.get("params", []) if p in df.columns]


def varying(df: pd.DataFrame, cols: Optional[Sequence[str]] = None) -> List[str]:
    """Columnas numéricas que cambian entre casos (las constantes no aportan nada)."""
    cols = params(df) if cols is None else cols
    return [c for c in cols if c in df and pd.api.types.is_numeric_dtype(df[c]) and df[c].nunique(dropna=True) > 1]


def outputs(df: pd.DataFrame, diagnostics: bool = False) -> List[str]:
    out = [k for k in METRICS if k in df and df[k].notna().any() and (diagnostics or k not in DIAGNOSTICS)]
    out += sorted((c for c in df.columns if c.startswith("stage") and c[5:6].isdigit()),
                  key=lambda c: (c.split("_", 1)[1], int(c[5:].split("_")[0])))
    return out


def select(df: pd.DataFrame, statuses: Iterable[str] = GOOD, query: str = "") -> pd.DataFrame:
    """Casos con esos estados que cumplen la consulta (sintaxis de pandas: 'phi > 0.4 and rpm == 5000';
    los parámetros con puntos se escriben entre comillas invertidas: `solver.ilos` == 100)."""
    d = df[df["status"].isin(list(statuses))] if "status" in df else df
    if query.strip():
        d = d.query(query, engine="python")
    d = d.copy()
    d.attrs = dict(df.attrs)
    return d


# --------------------------------------------------------------- estadística
def describe(df: pd.DataFrame, cols: Sequence[str]) -> pd.DataFrame:
    """Estadística descriptiva por columna."""
    out = []
    for c in cols:
        x = pd.to_numeric(df[c], errors="coerce").dropna().to_numpy(float)
        if not len(x):
            continue
        mean = x.mean()
        std = x.std(ddof=1) if len(x) > 1 else 0.0
        q = np.percentile(x, [5, 25, 50, 75, 95])
        skew = float(pd.Series(x).skew()) if len(x) > 2 else np.nan
        out.append({"variable": c, "label": label(c), "n": len(x), "mean": mean, "std": std,
                    "cv_%": 100 * std / abs(mean) if mean else np.nan, "min": x.min(), "p5": q[0], "p25": q[1],
                    "median": q[2], "p75": q[3], "p95": q[4], "max": x.max(), "skewness": skew})
    return pd.DataFrame(out).set_index("variable") if out else pd.DataFrame()


def correlation(df: pd.DataFrame, cols: Sequence[str], method: str = "pearson") -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Matrices de correlación y de p-valores (pearson | spearman). Necesita ≥ 3 casos."""
    from scipy import stats
    cols = [c for c in cols if c in df and df[c].nunique(dropna=True) > 1]
    r = pd.DataFrame(np.nan, index=cols, columns=cols)
    p = r.copy()
    for i, a in enumerate(cols):
        for b in cols[i:]:
            d = df[[a, b]].dropna()
            if len(d) < 3:
                continue
            if a == b:
                rv, pv = 1.0, 0.0
            elif method == "spearman":
                rv, pv = stats.spearmanr(d[a], d[b])
            else:
                rv, pv = stats.pearsonr(d[a], d[b])
            r.loc[a, b] = r.loc[b, a] = rv
            p.loc[a, b] = p.loc[b, a] = pv
    return r, p


def _rank(a: np.ndarray) -> np.ndarray:
    from scipy.stats import rankdata
    return rankdata(a)


def sensitivity(df: pd.DataFrame, output: str = "eta_tt", inputs: Optional[Sequence[str]] = None) -> pd.DataFrame:
    """Sensibilidad de 'output' a cada parámetro de entrada.

    Columnas:
      pearson, pearson_p, spearman, spearman_p — correlación simple (y su p-valor);
      src   — coeficiente de regresión estandarizado (modelo lineal con todas las entradas):
              cuánto cambia la salida, en desviaciones típicas, por cada σ de la entrada;
      prcc  — coeficiente de correlación parcial de rangos (monótono, descontando las demás entradas);
      slope — pendiente de la regresión lineal múltiple en unidades de la salida por unidad de entrada;
      elasticity — % de cambio de la salida por 1 % de cambio de la entrada (en la media);
      main_effect — en estudios en rejilla: rango de la media de la salida entre los niveles
              de la entrada (max − min), en unidades de la salida.
    df.attrs de la tabla: r2 (del modelo lineal), r2_rank (del modelo de rangos), n, output."""
    inputs = varying(df, inputs)
    d = df[inputs + [output]].apply(pd.to_numeric, errors="coerce").dropna()
    n, k = len(d), len(inputs)
    res = pd.DataFrame(index=inputs, columns=["pearson", "pearson_p", "spearman", "spearman_p", "src", "prcc",
                                              "slope", "elasticity", "main_effect"], dtype=float)
    res.attrs.update(output=output, n=n, r2=np.nan, r2_rank=np.nan)
    if n < 3 or not k:
        return res
    from scipy import stats
    X = d[inputs].to_numpy(float)
    y = d[output].to_numpy(float)
    for j, c in enumerate(inputs):
        if np.ptp(X[:, j]) == 0:
            continue
        res.loc[c, ["pearson", "pearson_p"]] = stats.pearsonr(X[:, j], y)
        res.loc[c, ["spearman", "spearman_p"]] = stats.spearmanr(X[:, j], y)
        lv = d.groupby(c)[output].mean()
        if 1 < len(lv) <= max(12, n // 3):
            res.loc[c, "main_effect"] = lv.max() - lv.min()
    if np.ptp(y) == 0:
        return res
    # regresión lineal múltiple (estandarizada) si hay más casos que coeficientes
    if n > k + 1:
        mx, sx = X.mean(0), X.std(0, ddof=1)
        my, sy = y.mean(), y.std(ddof=1)
        Z = (X - mx) / sx
        zy = (y - my) / sy
        A = np.column_stack([np.ones(n), Z])
        beta, *_ = np.linalg.lstsq(A, zy, rcond=None)
        fit = A @ beta
        res["src"] = beta[1:]
        res["slope"] = beta[1:] * sy / sx
        res["elasticity"] = res["slope"] * mx / my if my else np.nan
        res.attrs["r2"] = 1 - np.sum((zy - fit) ** 2) / np.sum(zy ** 2)
        # PRCC
        R = np.column_stack([_rank(X[:, j]) for j in range(k)])
        ry = _rank(y)
        A = np.column_stack([np.ones(n), R])
        b, *_ = np.linalg.lstsq(A, ry, rcond=None)
        res.attrs["r2_rank"] = 1 - np.sum((ry - A @ b) ** 2) / np.sum((ry - ry.mean()) ** 2)
        for j, c in enumerate(inputs):
            others = np.column_stack([np.ones(n), np.delete(R, j, axis=1)])
            ex = R[:, j] - others @ np.linalg.lstsq(others, R[:, j], rcond=None)[0]
            ey = ry - others @ np.linalg.lstsq(others, ry, rcond=None)[0]
            den = math.sqrt(float(ex @ ex) * float(ey @ ey))
            res.loc[c, "prcc"] = float(ex @ ey) / den if den > 0 else np.nan
    elif k == 1:                       # una sola entrada: la regresión simple basta
        c = inputs[0]
        sl, ic, rv, *_ = stats.linregress(X[:, 0], y)
        res.loc[c, ["src", "slope", "prcc"]] = [rv, sl, res.loc[c, "spearman"]]
        res.loc[c, "elasticity"] = sl * X[:, 0].mean() / y.mean() if y.mean() else np.nan
        res.attrs["r2"] = rv ** 2
    return res


MEASURES = {"src": "Standardised regression coefficient (SRC)", "prcc": "Partial rank correlation (PRCC)",
            "spearman": "Spearman rank correlation", "pearson": "Pearson correlation",
            "elasticity": "Elasticity (% output per % input)", "main_effect": "Main effect (range of level means)"}


# -------------------------------------------------------------------- figuras
def _fig(w=8, h=5.5) -> Figure:
    return Figure(figsize=(w, h), layout="constrained")


def _empty(f: Figure, text: str) -> Figure:
    ax = f.subplots()
    ax.text(0.5, 0.5, text, ha="center", va="center", transform=ax.transAxes, color="0.45")
    ax.set_axis_off()
    return f


def fig_histograms(df: pd.DataFrame, cols: Sequence[str], bins: Optional[int] = None) -> Figure:
    cols = [c for c in cols if c in df and df[c].notna().sum() > 0]
    n = len(cols)
    if not n:
        return _empty(_fig(), "No data")
    nc = min(3, n)
    nr = math.ceil(n / nc)
    f = _fig(4.0 * nc, 3.0 * nr)
    axs = np.atleast_1d(f.subplots(nr, nc)).ravel()
    for ax, c in zip(axs, cols):
        x = df[c].dropna().to_numpy(float)
        b = bins or max(5, min(30, int(round(math.sqrt(len(x)) * 1.5))))
        ax.hist(x, bins=b, color="#1f6feb", alpha=.75, edgecolor="white")
        m, s = x.mean(), x.std(ddof=1) if len(x) > 1 else 0
        ax.axvline(m, color="#cf222e", lw=1.4, label=f"mean {m:.4g}")
        if s > 0:
            for k in (-1, 1):
                ax.axvline(m + k * s, color="#cf222e", lw=1, ls="--")
            xx = np.linspace(x.min() - s, x.max() + s, 200)
            w = (x.max() - x.min()) / b if x.max() > x.min() else 1
            ax.plot(xx, len(x) * w * np.exp(-0.5 * ((xx - m) / s) ** 2) / (s * math.sqrt(2 * math.pi)),
                    color="0.25", lw=1, label=f"normal, σ {s:.3g}")
        ax.set_xlabel(label(c))
        ax.set_ylabel("cases")
        ax.legend(fontsize=7.5)
        ax.grid(alpha=.3)
    for ax in axs[n:]:
        ax.set_axis_off()
    return f


def fig_correlation(r: pd.DataFrame, p: Optional[pd.DataFrame] = None, method: str = "pearson") -> Figure:
    n = len(r)
    if n < 2:
        return _empty(_fig(), "Need at least two varying columns")
    s = max(5.5, 0.55 * n + 2.5)
    f = _fig(s + 1, s)
    ax = f.subplots()
    im = ax.imshow(r.to_numpy(float), cmap="RdBu_r", vmin=-1, vmax=1)
    labs = [label(c) for c in r.index]
    ax.set_xticks(range(n), labs, rotation=45, ha="right", fontsize=8)
    ax.set_yticks(range(n), labs, fontsize=8)
    for i in range(n):
        for j in range(n):
            v = r.iat[i, j]
            if np.isnan(v):
                continue
            sig = p is not None and not np.isnan(p.iat[i, j]) and p.iat[i, j] < 0.05
            ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=7.5,
                    color="white" if abs(v) > 0.6 else "black", fontweight="bold" if sig else "normal")
    f.colorbar(im, ax=ax, shrink=0.8, label=f"{method.capitalize()} correlation")
    ax.set_title("Correlation matrix (bold: p < 0.05)", fontsize=10)
    return f


def fig_scatter_matrix(df: pd.DataFrame, cols: Sequence[str], color: Optional[str] = None) -> Figure:
    cols = [c for c in cols if c in df and df[c].nunique(dropna=True) > 1][:7]
    n = len(cols)
    if n < 2:
        return _empty(_fig(), "Need at least two varying columns")
    f = _fig(2.1 * n + 1, 2.0 * n)
    axs = f.subplots(n, n, squeeze=False)
    cv = df[color].to_numpy(float) if color and color in df else None
    for i, a in enumerate(cols):
        for j, b in enumerate(cols):
            ax = axs[i, j]
            if i == j:
                ax.hist(df[a].dropna(), bins=12, color="#1f6feb", alpha=.7, edgecolor="white")
            else:
                kw = {"c": cv, "cmap": "viridis"} if cv is not None else {"color": "#1f6feb"}
                sc = ax.scatter(df[b], df[a], s=10, alpha=.85, **kw)
            if i == n - 1:
                ax.set_xlabel(label(b), fontsize=8)
            else:
                ax.set_xticklabels([])
            if j == 0 and i != j:
                ax.set_ylabel(label(a), fontsize=8)
            elif j != 0:
                ax.set_yticklabels([])
            ax.tick_params(labelsize=7)
    if cv is not None:
        f.colorbar(sc, ax=axs, shrink=0.6, label=label(color))
    return f


def fig_tornado(sens: pd.DataFrame, measure: str = "src") -> Figure:
    s = sens[measure].dropna() if measure in sens else pd.Series(dtype=float)
    out = sens.attrs.get("output", "")
    f = _fig(8, max(3.2, 0.45 * len(s) + 1.6))
    if s.empty:
        return _empty(f, "Not enough cases for this measure")
    s = s.reindex(s.abs().sort_values().index)
    ax = f.subplots()
    cols = ["#1a7f37" if v > 0 else "#cf222e" for v in s]
    ax.barh([label(c) for c in s.index], s.values, color=cols)
    for y, v in enumerate(s.values):
        ax.text(v, y, f" {v:.3g} ", va="center", ha="left" if v >= 0 else "right", fontsize=8)
    ax.axvline(0, color="0.3", lw=.8)
    if measure in ("src", "prcc", "spearman", "pearson"):
        lim = max(1.0, s.abs().max() * 1.15)
        ax.set_xlim(-lim, lim)
    else:
        m = s.abs().max() * 1.3 or 1
        ax.set_xlim(min(0, s.min()) * 1.3 - 0.05 * m, max(0, s.max()) * 1.3 + 0.05 * m)
    r2 = sens.attrs.get("r2")
    extra = f" — linear model R² = {r2:.2f}" if r2 is not None and not np.isnan(r2) else ""
    ax.set_title(f"Sensitivity of {label(out)}: {MEASURES.get(measure, measure)}{extra}", fontsize=10)
    ax.grid(axis="x", alpha=.3)
    return f


def fig_main_effects(df: pd.DataFrame, inputs: Sequence[str], output: str) -> Figure:
    """Salida frente a cada entrada (todos los casos) con la media por nivel o una tendencia lineal."""
    inputs = varying(df, inputs)
    n = len(inputs)
    if not n or output not in df:
        return _empty(_fig(), "No varying inputs")
    nc = min(3, n)
    nr = math.ceil(n / nc)
    f = _fig(3.8 * nc, 3.0 * nr)
    axs = np.atleast_1d(f.subplots(nr, nc, sharey=True)).ravel()
    for ax, c in zip(axs, inputs):
        d = df[[c, output]].dropna()
        ax.scatter(d[c], d[output], s=12, color="#1f6feb", alpha=.6)
        lv = d.groupby(c)[output].mean()
        if 1 < len(lv) <= max(12, len(d) // 3):
            ax.plot(lv.index, lv.values, "-o", color="#cf222e", ms=4, lw=1.5, label="mean per level")
        elif len(d) > 2:
            k = np.polyfit(d[c], d[output], 1)
            xx = np.linspace(d[c].min(), d[c].max(), 50)
            ax.plot(xx, np.polyval(k, xx), color="#cf222e", lw=1.5, label="linear trend")
        ax.set_xlabel(label(c))
        ax.grid(alpha=.3)
        ax.legend(fontsize=7.5)
    axs[0].set_ylabel(label(output))
    if nr > 1:
        for r in range(nr):
            axs[r * nc].set_ylabel(label(output))
    for ax in axs[n:]:
        ax.set_axis_off()
    f.suptitle(f"Main effects on {label(output)}", fontsize=10)
    return f


def fig_xy(df_all: pd.DataFrame, x: str, y: str, group: Optional[str] = None, color: Optional[str] = None,
           annotate: bool = False) -> Figure:
    """y frente a x. Con 'group' une los puntos de cada valor del grupo; con 'color' colorea por
    una columna. Rellenos: converged/stable; huecos: no convergidos o parados; x: fallidos."""
    f = _fig()
    ax = f.subplots()
    d = df_all.dropna(subset=[x, y])
    if d.empty:
        return _empty(f, "No cases with these columns")
    good = d["status"].isin(GOOD) if "status" in d else pd.Series(True, index=d.index)
    failed = d["status"].eq("failed") if "status" in d else pd.Series(False, index=d.index)
    if color and color in d:
        sc = ax.scatter(d.loc[good, x], d.loc[good, y], c=d.loc[good, color], cmap="viridis", s=34, zorder=3)
        f.colorbar(sc, ax=ax, label=label(color))
        rest = d[~good & ~failed]
        ax.scatter(rest[x], rest[y], facecolors="none", edgecolors="0.4", s=34, zorder=3,
                   label="not converged" if len(rest) else None)
    else:
        groups = [(None, d)] if not group or group not in d else list(d.groupby(group))
        for i, (g, sub) in enumerate(groups):
            col = f"C{i % 10}"
            sub = sub.sort_values(x)
            ok = sub["status"].isin(GOOD) if "status" in sub else pd.Series(True, index=sub.index)
            if group and len(sub) > 1:
                ax.plot(sub.loc[ok, x], sub.loc[ok, y], "-", color=col, lw=1.3, alpha=.8)
            lab = None if g is None else f"{label(group)} = {g:.4g}"
            ax.plot(sub.loc[ok, x], sub.loc[ok, y], "o", color=col, ms=6, label=lab)
            bad = sub[~ok & ~sub["status"].eq("failed")] if "status" in sub else sub.iloc[0:0]
            if len(bad):
                ax.plot(bad[x], bad[y], "o", mfc="white", mec=col, ms=6, mew=1.5)
    if failed.any():
        ax.plot(d.loc[failed, x], d.loc[failed, y], "x", color="0.5", ms=7, label="failed")
    if annotate:
        for _, r in d.iterrows():
            ax.annotate(f"{r[y]:.4g}", (r[x], r[y]), textcoords="offset points", xytext=(4, 4), fontsize=7)
    ax.set_xlabel(label(x))
    ax.set_ylabel(label(y))
    ax.grid(alpha=.3)
    if ax.get_legend_handles_labels()[0]:
        ax.legend(fontsize=8)
    return f


def fig_contour(df_all: pd.DataFrame, x: str, y: str, z: str,
                band: Optional[Tuple[str, float, float]] = None, levels: int = 12,
                use_all: bool = False) -> Figure:
    """Mapa de isolíneas de z en el plano x–y (interpolado entre los casos convergidos), con una
    banda sombreada opcional donde otra columna está entre dos valores (p. ej. potencia, Figs. 6.3–6.4).
    use_all: df_all ya es la selección del usuario (que puede incluir casos no convergidos a propósito)."""
    from .plots import _smooth_contour
    import matplotlib
    f = _fig(8, 6)
    ax = f.subplots()
    if use_all or "status" not in df_all:
        d = df_all.dropna(subset=[x, y, z])
    else:
        d = df_all[df_all["status"].isin(GOOD)].dropna(subset=[x, y, z])
    flagged = d[~d["status"].isin(GOOD)] if use_all and "status" in d else d.iloc[0:0]
    note = ""
    if len(d) and d.duplicated([x, y]).any():
        # otros parámetros cambian en el mismo punto (x, y): se promedia y se avisa
        others = [c for c in varying(d) if c not in (x, y)]
        note = (f"averaged over {', '.join(label(c) for c in others) or 'repeated cases'} — "
                "filter them to see one map")
        cols = [z] + ([band[0]] if band and band[0] in d and band[0] != z else [])
        d = d.groupby([x, y], as_index=False)[cols].mean()
    if len(d) < 3 or d[x].nunique() < 2 or d[y].nunique() < 2:
        return _empty(f, "A contour map needs at least 3 " + ("selected" if use_all else "converged")
                      + " cases spread in both x and y")
    try:
        (xs, ys, _, _), (gx, gy, X, Y) = _smooth_contour(ax, f, d[x], d[y], d[z], levels, label=label(z),
                                                         fmt="%.4g")
    except Exception as e:  # noqa: BLE001 - puntos alineados, etc.
        return _empty(_fig(8, 6), f"Cannot interpolate: {e}")
    if band and band[0] in d:
        from scipy.interpolate import griddata
        col, lo, hi = band
        gb = griddata((xs, ys), d[col].to_numpy(float), (gx, gy), method="cubic" if len(d) >= 6 else "linear")
        with matplotlib.rc_context({"hatch.color": "0.3", "hatch.linewidth": 0.5}):
            ax.contourf(X, Y, gb, levels=[lo, hi], colors="none", hatches=["//"])
        ax.contour(X, Y, gb, levels=[lo, hi], colors="#cf222e", linewidths=1.6)
        note = f"hatched: {lo:g} ≤ {label(col)} ≤ {hi:g}" + (f"\n{note}" if note else "")
    if note:
        ax.set_title(note, fontsize=9)
    ax.scatter(d[x], d[y], c="k", s=12, zorder=3)
    if len(flagged):
        ax.scatter(flagged[x], flagged[y], marker="o", facecolors="none", edgecolors="#cf222e", s=60, zorder=4,
                   label="not converged (included)")
        ax.legend(fontsize=8, loc="best")
    rest = df_all.dropna(subset=[x, y]).iloc[0:0] if use_all else df_all.dropna(subset=[x, y])
    if "status" in rest:
        rest = rest[~rest["status"].isin(GOOD)]
    if len(rest):
        ax.scatter(rest[x], rest[y], marker="x", c="0.45", s=26, zorder=3, label="not converged / failed")
        ax.legend(fontsize=8, loc="best")
    ax.set_xlabel(label(x))
    ax.set_ylabel(label(y))
    ax.grid(alpha=.3)
    return f


def is_grid_study(df: pd.DataFrame) -> bool:
    """The cases differ in the grid (a grid-independence study)."""
    return any(str(k).startswith("grid.") for k in varying(df, params(df))) if not df.empty else False


def grid_convergence(points: Sequence[float], values: Sequence[float]) -> Dict:
    """Richardson extrapolation and grid convergence index (Celik et al. 2008, J. Fluids Eng.
    130, 078001) from the three finest grids. points: number of grid points of each case;
    the representative spacing is h = N^(-1/3). Refinement ratios may differ (r21 ≠ r32).
    Returns h, phi (finest first), r21, r32, p (observed order), phi_ext, e_a21 (relative
    change fine–medium), gci_fine and gci_medium (fractions), asym (≈1 in the asymptotic range),
    oscillatory, note. With two grids only the relative change is given."""
    pts = np.asarray(points, float)
    val = np.asarray(values, float)
    ok = np.isfinite(pts) & np.isfinite(val) & (pts > 0)
    pts, val = pts[ok], val[ok]
    order = np.argsort(-pts)                          # finest first
    pts, val = pts[order], val[order]
    # one value per grid (duplicates averaged)
    up, uv = [], []
    for n, v in zip(pts, val):
        if up and abs(n - up[-1]) < 0.5:
            uv[-1].append(v)
        else:
            up.append(n)
            uv.append([v])
    pts = np.array(up)
    val = np.array([float(np.mean(v)) for v in uv])
    out: Dict = {"n_grids": len(pts), "points": pts.tolist(), "phi": val.tolist(), "p": None,
                 "phi_ext": None, "gci_fine": None, "gci_medium": None, "asym": None,
                 "oscillatory": False, "note": ""}
    if len(pts) < 2:
        out["note"] = "At least two grids are needed."
        return out
    h = pts ** (-1.0 / 3.0)
    out["h"] = h.tolist()
    out["e_a21"] = float(abs((val[0] - val[1]) / val[0])) if val[0] else None
    out["r21"] = float(h[1] / h[0])
    if len(pts) < 3:
        out["note"] = "Two grids: only the change between them is known; a third grid gives the order " \
                      "of convergence and the extrapolated value."
        return out
    f1, f2, f3 = val[:3]
    r21, r32 = h[1] / h[0], h[2] / h[1]
    out["r32"] = float(r32)
    e21, e32 = f2 - f1, f3 - f2
    scale = max(abs(f1), abs(f2), abs(f3), 1e-30)
    if abs(e21) < 1e-12 * scale or abs(e32) < 1e-12 * scale:
        out.update(p=None, phi_ext=float(f1), gci_fine=0.0,
                   note="The results do not change with the grid (to the printed precision).")
        return out
    s = math.copysign(1.0, e32 / e21)
    out["oscillatory"] = s < 0
    p = 2.0
    conv = False
    for _ in range(200):
        try:
            q = math.log((r21 ** p - s) / (r32 ** p - s))
            pn = abs(math.log(abs(e32 / e21)) + q) / math.log(r21)
        except (ValueError, ZeroDivisionError, OverflowError):
            break
        if abs(pn - p) < 1e-7:
            p, conv = pn, True
            break
        p = 0.5 * p + 0.5 * pn
    if not conv or not (0.05 < p < 20):
        out["note"] = ("The order of convergence could not be found: the grids are probably not in the "
                       "asymptotic range (the results do not approach a limit steadily).")
        return out
    ext = (r21 ** p * f1 - f2) / (r21 ** p - 1)
    ea21 = abs((f1 - f2) / f1) if f1 else float("nan")
    ea32 = abs((f2 - f3) / f2) if f2 else float("nan")
    gci21 = 1.25 * ea21 / (r21 ** p - 1)
    gci32 = 1.25 * ea32 / (r32 ** p - 1)
    out.update(p=float(p), phi_ext=float(ext), gci_fine=float(gci21), gci_medium=float(gci32),
               asym=float(gci32 / (r21 ** p * gci21)) if gci21 else None)
    notes = []
    if s < 0:
        notes.append("oscillatory convergence (the results go up and down with the grid): the "
                     "extrapolation is less reliable")
    if p > 4 or p < 0.5:
        notes.append(f"the observed order ({p:.2f}) is far from the order of the scheme (≈2), so the grids "
                     "are probably not in the asymptotic range")
    asym = out["asym"]
    if asym is not None and not 0.7 <= asym <= 1.3 and not notes:
        notes.append(f"the asymptotic check ({asym:.2f}) is far from 1: the grids are probably not yet in the "
                     "asymptotic range, so take the GCI as a rough estimate")
    out["note"] = ("; ".join(notes)[0].upper() + "; ".join(notes)[1:] + ".") if notes else ""
    return out


def fig_grid_convergence(df_all: pd.DataFrame, y: str = "eta_tt") -> Figure:
    """y against the representative grid spacing h/h_finest = (N_finest/N)^(1/3), with the
    Richardson-extrapolated value at h = 0 and the GCI error band of the finest grid. Uses the
    cases given (the selection of Explore), except failed ones; unconverged ones are hollow."""
    f = _fig(8.5, 5.5)
    ax = f.subplots()
    if "grid_points" not in df_all or y not in df_all:
        return _empty(f, "No grid sizes in these results")
    d = df_all.dropna(subset=["grid_points", y])
    if "status" in d:
        d = d[~d["status"].eq("failed")]
    if d["grid_points"].round().nunique() < 2:
        return _empty(f, "At least two cases with different grids are needed")
    res = grid_convergence(d["grid_points"], d[y])
    nmax = max(res["points"])
    hrel = lambda n: (nmax / np.asarray(n, float)) ** (1 / 3)
    ax.plot(hrel(res["points"]), res["phi"], "o-", color="C0", ms=7, lw=1.3, zorder=3, label="cases")
    unconv = d[~d["status"].isin(GOOD)] if "status" in d else d.iloc[0:0]
    if len(unconv):
        ax.plot(hrel(unconv["grid_points"]), unconv[y], "o", mfc="white", mec="C0", ms=7, mew=1.5, zorder=4,
                label="not converged (included: tick only converged cases to leave them out)")
    for n, v in zip(res["points"], res["phi"]):
        ax.annotate(f"{n / 1e6:.2f} M points", (hrel(n), v),
                    textcoords="offset points", xytext=(6, 6), fontsize=8)
    lines = []
    yl = label(y)
    if res.get("phi_ext") is not None and res.get("p"):
        ext = res["phi_ext"]
        hs = np.linspace(0, hrel(res["points"][0]), 30)
        p = res["p"]
        # Richardson curve through the two finest grids: phi(h) = ext + C h^p
        h1 = hrel(res["points"][0])
        C = (res["phi"][0] - ext) / (h1 ** p) if h1 else 0.0
        ax.plot(hs, ext + C * hs ** p, "--", color="C1", lw=1.2, label=f"Richardson, order p = {p:.2f}")
        ax.plot([0], [ext], "*", color="C1", ms=13, zorder=4, label="extrapolated (infinitely fine grid)")
        band = res["gci_fine"] * abs(res["phi"][0])
        ax.errorbar([h1], [res["phi"][0]], yerr=[band], color="C3", capsize=6, lw=1.5, zorder=2,
                    label=f"GCI of the finest grid ±{res['gci_fine']:.2%}")
        lines += [f"Extrapolated: {ext:.5g}", f"Observed order p = {p:.2f}",
                  f"GCI finest grid = {res['gci_fine']:.3%}", f"GCI middle grid = {res['gci_medium']:.3%}"]
        if res.get("asym"):
            lines.append(f"Asymptotic check = {res['asym']:.3f} (≈ 1 is good)")
    elif res.get("e_a21") is not None:
        lines.append(f"Change finest–next grid = {res['e_a21']:.3%}")
    if res.get("note"):
        import textwrap
        lines += textwrap.wrap(res["note"], 52)
    if lines:
        ax.text(0.98, 0.03, "\n".join(lines), transform=ax.transAxes, ha="right", va="bottom", fontsize=8.5,
                bbox=dict(boxstyle="round", fc="white", ec="0.7", alpha=.92))
    ax.set_xlim(left=-0.05)
    ax.set_xlabel("Grid spacing  h / h_finest = (N_finest / N)^(1/3)     (0 = infinitely fine grid)")
    ax.set_ylabel(yl)
    ax.set_title(f"Grid convergence of {yl}")
    ax.grid(alpha=.3)
    ax.legend(fontsize=8, loc="upper left")
    return f


def offdesign(df_all: pd.DataFrame, design_rpm: Optional[float] = None) -> Figure:
    """Mapa off-design (Fig. 7.1) a partir de un estudio off-design."""
    from .plots import offdesign_map
    # el mapa del núcleo solo usa casos convergidos; aquí manda la selección hecha por el usuario
    d = df_all.assign(status="stable") if "status" in df_all else df_all
    d.attrs = dict(df_all.attrs)
    design = None
    base = d
    for k in ("rpm_scale", "pdown_scale", "pt_scale", "tt_scale"):
        if k in base:
            base = base[np.isclose(base[k], 1.0)]
    if len(base):
        b = base.iloc[0]
        rpm = design_rpm
        if rpm is None:
            pj = Path(d.attrs.get("folder", ".")) / "project.json"
            try:
                rpm = json.loads(pj.read_text(encoding="utf-8"))["machine"]["rpm"]
            except (OSError, ValueError, KeyError):
                rpm = 1.0
        design = {"rpm": rpm, "t0_in": b["t0_in"], "dh_corr": b["cp"] * (b["t0_in"] - b["t0_out"]) / b["t0_in"]}
    if "cp" not in d:
        return _empty(_fig(), "No cp in the results")
    return offdesign_map(d, design)


# ------------------------------------------------------------------- informe
def write_report(folder: str | Path, output: str = "eta_tt", query: str = "",
                 statuses: Sequence[str] = GOOD, out: Optional[str | Path] = None) -> Path:
    """Tablas (Excel si hay openpyxl, si no CSV) y figuras del estudio en <carpeta>/analysis."""
    df_all = load_study(folder)
    out = Path(out or Path(folder) / "analysis")
    out.mkdir(parents=True, exist_ok=True)
    if df_all.empty:
        raise ValueError(f"{folder} has no computed cases")
    df = select(df_all, statuses, query)
    ins = varying(df)
    outs = [o for o in MAIN_OUTPUTS if o in df and df[o].notna().any()]
    desc = describe(df, ins + outs)
    r, p = correlation(df, ins + outs, "spearman")
    sens = {o: sensitivity(df, o, ins) for o in outs}
    tables = {"Data": df_all, "Selected": df, "Descriptive": desc, "Correlation (Spearman)": r,
              "p-values": p}
    if is_grid_study(df_all):
        gc = []
        for o in outs:
            g = grid_convergence(df["grid_points"], df[o]) if "grid_points" in df else {}
            gc.append({"output": o, **{k: g.get(k) for k in ("n_grids", "p", "phi_ext", "gci_fine",
                                                              "gci_medium", "asym", "note")},
                       "finest": (g.get("phi") or [None])[0]})
        tables["Grid convergence"] = pd.DataFrame(gc).set_index("output")
    for o, s in sens.items():
        t = s.copy()
        t.loc["(model)", "src"] = s.attrs.get("r2")
        tables[f"Sensitivity {o}"[:31]] = t
    try:
        import openpyxl  # noqa: F401
        path = out / "analysis.xlsx"
        with pd.ExcelWriter(path) as xw:
            for name, t in tables.items():
                t.to_excel(xw, sheet_name=name[:31], index=name not in ("Data", "Selected"))
    except ImportError:
        for name, t in tables.items():
            t.to_csv(out / (name.replace(" ", "_").replace("(", "").replace(")", "") + ".csv"))
    figs = {"histograms": fig_histograms(df, outs), "correlation": fig_correlation(r, p, "spearman")}
    if len(ins) >= 1:
        figs["main_effects"] = fig_main_effects(df, ins, output)
        figs["sensitivity"] = fig_tornado(sens.get(output, sensitivity(df, output, ins)),
                                          "src" if len(df) > len(ins) + 1 else "spearman")
    if len(ins) >= 2:
        figs["map"] = fig_contour(select(df_all, STATUSES, query), ins[0], ins[1], output)
    if df_all.attrs.get("kind") == "offdesign":
        figs["offdesign_map"] = offdesign(df_all)
    if is_grid_study(df_all):
        figs["grid_convergence"] = fig_grid_convergence(df_all, output)
    for k, fg in figs.items():
        fg.savefig(out / f"{k}.png", dpi=130)
    return out
