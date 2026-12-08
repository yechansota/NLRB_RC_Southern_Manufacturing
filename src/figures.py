"""Figures in light and dark variants, each with a CSV twin in outputs/figures_data.

    python -m src.figures --stage pre     # outcome-free descriptives (allowed before the freeze)
    python -m src.figures --stage post    # estimates, diagnostics, validation, X-Y descriptives (after the freeze)
"""
from __future__ import annotations

import argparse
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.path import Path as MPath
from matplotlib.patches import Patch, PathPatch
from matplotlib.ticker import FuncFormatter, MaxNLocator
from scipy import stats

from .config import load_config, p
from .models import panel_path
from .utils import write_table

PX = 0.72
THEMES = {
    "light": {"surface": "#fcfcfb", "ink": "#0b0b0b", "ink2": "#52514e", "muted": "#898781", "grid": "#e1e0d9",
              "base": "#c3c2b7", "s1": "#2a78d6", "s2": "#eb6834", "deemph": "#898781"},
    "dark": {"surface": "#1a1a19", "ink": "#f0efec", "ink2": "#c3c2b7", "muted": "#898781", "grid": "#2c2c2a",
             "base": "#383835", "s1": "#3987e5", "s2": "#d95926", "deemph": "#898781"},
}
LABELS = {
    "emp_growth_l1": "Employment growth, t−1 (log YoY)", "wage_growth_l1": "Avg. weekly wage growth, t−1 (log YoY)",
    "real_wage_decline_l1": "Real wage decline, t−1 (0/1)", "real_wage_decline_count_4q": "Real wage declines, t−1…t−4 (count)",
    "prior_ca_a13_4q": "Prior 8(a)(1)/(3) charges, 4 quarters",
    "prior_ca_a5_4q": "Prior 8(a)(5) charges, 4 quarters", "prior_rc_4q": "Prior RC petitions, 4 quarters",
}
ASSIGN = {"in_panel": "In analysis panel", "not_target_industry": "Outside study industries",
          "naics_unclassified": "Industry not yet classified", "naics_low_confidence": "Industry code low confidence",
          "county_low_or_unclassified": "County low confidence / unknown",
          "no_qcew_exposure_at_t_minus_1": "No QCEW establishments at t−1", "outside_outcome_period": "Filed outside 2015–2025"}


def style(T: dict) -> None:
    plt.rcParams.update({
        "figure.facecolor": T["surface"], "axes.facecolor": T["surface"], "savefig.facecolor": T["surface"],
        "font.family": "sans-serif", "font.size": 12 * PX, "axes.titlesize": 14 * PX, "axes.titleweight": "bold",
        "axes.titlecolor": T["ink"], "axes.labelcolor": T["ink2"], "axes.labelsize": 12 * PX, "text.color": T["ink"],
        "xtick.color": T["muted"], "ytick.color": T["muted"], "xtick.labelcolor": T["ink2"], "ytick.labelcolor": T["ink2"],
        "xtick.labelsize": 11 * PX, "ytick.labelsize": 11 * PX, "axes.edgecolor": T["base"], "axes.linewidth": PX,
        "xtick.major.width": PX, "ytick.major.width": PX, "xtick.major.size": 3, "ytick.major.size": 0,
        "axes.grid": False, "grid.color": T["grid"], "grid.linewidth": PX, "grid.linestyle": "-",
        "legend.frameon": False, "legend.fontsize": 11 * PX, "legend.labelcolor": T["ink2"],
        "lines.linewidth": 2 * PX, "lines.solid_capstyle": "round", "lines.solid_joinstyle": "round",
    })


def frame(ax, T, grid_axis="y") -> None:
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.spines["left"].set_visible(grid_axis == "x")
    ax.grid(axis=grid_axis, color=T["grid"], linewidth=PX)
    ax.set_axisbelow(True)


def title(ax, text: str, sub: str | None = None) -> None:
    ax.set_title(text, loc="left", pad=22 if sub else 10)
    if sub:
        ax.text(0, 1.02, sub, transform=ax.transAxes, fontsize=11 * PX, color=plt.rcParams["axes.labelcolor"], va="bottom")


def px_per_unit(ax) -> tuple[float, float]:
    ax.figure.canvas.draw()
    bb = ax.get_window_extent()
    (x0, x1), (y0, y1) = ax.get_xlim(), ax.get_ylim()
    return bb.width / abs(x1 - x0), bb.height / abs(y1 - y0)


def rounded_bar(ax, pos: float, length: float, thick: float, color: str, horizontal: bool, base: float = 0.0) -> None:
    if not np.isfinite(length) or length == base:
        return
    ppx, ppy = px_per_unit(ax)
    r_len = 4 / (ppx if horizontal else ppy)
    r_th = 4 / (ppy if horizontal else ppx)
    sgn = np.sign(length - base)
    L = abs(length - base)
    r_len, r_th = min(r_len, L), min(r_th, thick / 2)
    a, b = pos - thick / 2, pos + thick / 2
    e = base + sgn * L
    pts = [(base, a), (e - sgn * r_len, a), (e, a), (e, a + r_th), (e, b - r_th), (e, b), (e - sgn * r_len, b), (base, b), (base, a)]
    codes = [MPath.MOVETO, MPath.LINETO, MPath.CURVE3, MPath.CURVE3, MPath.LINETO, MPath.CURVE3, MPath.CURVE3, MPath.LINETO,
             MPath.CLOSEPOLY]
    if not horizontal:
        pts = [(y, x) for x, y in pts]
    ax.add_patch(PathPatch(MPath(pts, codes), facecolor=color, edgecolor="none", zorder=3))


def bar_thickness(ax, n_bands: int, horizontal: bool, cap_px: float = 24) -> float:
    ppx, ppy = px_per_unit(ax)
    per = ppy if horizontal else ppx
    return min(0.6, cap_px / per)


def hbars(ax, T, labels: list[str], values: list[float], fmt, xmax: float | None = None) -> None:
    n = len(labels)
    xmax = xmax or (max(values) * 1.18 if len(values) and max(values) > 0 else 1)
    ax.set_xlim(0, xmax)
    ax.set_ylim(n - 0.5, -0.5)
    th = bar_thickness(ax, n, True)
    for i, v in enumerate(values):
        rounded_bar(ax, i, v, th, T["s1"], True)
        ax.text(v + xmax * 0.01, i, fmt(v), va="center", ha="left", fontsize=11 * PX, color=T["ink2"])
    ax.set_yticks(range(n), labels)
    ax.tick_params(axis="y", length=0)
    frame(ax, T, "x")
    ax.spines["left"].set_color(T["base"])


def save(cfg, fig, name: str, theme: str) -> None:
    fig.savefig(p(cfg, "figures", f"{name}{'' if theme == 'light' else '_dark'}.png"), dpi=200, bbox_inches="tight")
    plt.close(fig)


def fig_events_by_year(cfg, T):
    panel = pd.read_parquet(panel_path(cfg))
    d = panel.groupby(["year", "core_adjacent"])["rc_count"].sum().unstack(fill_value=0)
    fig, ax = plt.subplots(figsize=(7.2, 3.6), dpi=100)
    names = {"core": "Core (NAICS 3361–3364)", "adjacent": "Adjacent (333, 3359, 335R)"}
    for key, col in (("core", T["s1"]), ("adjacent", T["s2"])):
        if key not in d:
            continue
        ax.plot(d.index, d[key], color=col, label=names[key], zorder=3)
        ax.plot(d.index[-1], d[key].iloc[-1], "o", ms=8 * PX, color=col, mec=T["surface"], mew=2 * PX, zorder=4)
        ax.text(d.index[-1] + 0.25, d[key].iloc[-1], names[key].split(" (")[0], va="center", fontsize=11 * PX, color=T["ink2"])
    ax.set_xlim(d.index.min() - 0.3, d.index.max() + 1.4)
    ax.set_ylim(0, max(1, d.to_numpy().max()) * 1.1)
    ax.yaxis.set_major_locator(MaxNLocator(integer=True, nbins=5))
    yrs = list(d.index)
    ax.set_xticks(yrs[::2] if len(yrs) > 8 else yrs)
    frame(ax, T, "y")
    ax.legend(loc="lower left", ncol=2, bbox_to_anchor=(0, 1.0), borderaxespad=0.2)
    ax.set_title("RC petitions in the analysis panel, by year", loc="left", pad=44)
    ax.text(0, 1.115, "Main confidence tiers (High/Medium); counts of petitions, not rates", transform=ax.transAxes,
            fontsize=11 * PX, color=T["ink2"], va="bottom")
    return fig, d.reset_index()


def fig_coding_funnel(cfg, T):
    ev = pd.read_csv(p(cfg, "outputs", "review", f"rc_event_assignment_plan{cfg['panel']['plan']}.csv"), dtype=str)
    c = ev["assignment"].value_counts()
    c = c.reindex(["in_panel", *[k for k in c.index if k != "in_panel"]]).dropna()
    fig, ax = plt.subplots(figsize=(7.2, 0.42 * len(c) + 1.1), dpi=100)
    hbars(ax, T, [ASSIGN.get(k, k) for k in c.index], c.to_numpy(dtype=float), lambda v: f"{v:,.0f}")
    title(ax, "Where RC petitions in the five study states end up", "All RC cases filed 2013–2025; each case counted once")
    return fig, c.rename("n").rename_axis("assignment").reset_index()


def fig_x_missing(cfg, T):
    panel = pd.read_parquet(panel_path(cfg))
    m = panel.groupby("group")[["emp_growth_l1", "wage_growth_l1"]].apply(lambda d: d.isna().any(axis=1).mean())
    m = m.sort_values(ascending=False)
    labels = {g: f"{g} {s['label']}" for g, s in cfg["industries"]["groups"].items()}
    fig, ax = plt.subplots(figsize=(7.2, 0.42 * len(m) + 1.1), dpi=100)
    hbars(ax, T, [labels.get(g, g) for g in m.index], m.to_numpy(), lambda v: f"{v:.0%}", xmax=1.12)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0%}"))
    title(ax, "Panel cells with suppressed QCEW covariates, by industry group",
          "Share of county-group-quarter cells where t−1 employment or wage growth is not disclosed")
    return fig, m.rename("share_missing").rename_axis("group").reset_index()


def forest(ax, T, d: pd.DataFrame, lab: list[str], colors: list[str]) -> None:
    n = len(d)
    lo = np.nanmin(d["lo"]) if n else 0.5
    hi = np.nanmax(d["hi"]) if n else 2
    span = max(abs(np.log(lo)), abs(np.log(hi)), np.log(1.3)) * 1.15
    ax.set_xscale("log")
    ax.set_xlim(np.exp(-span), np.exp(span))
    ax.set_ylim(n - 0.5, -0.5)
    ax.axvline(1, color=T["base"], linewidth=PX, zorder=1)
    for i, (r, col) in enumerate(zip(d.itertuples(), colors)):
        ax.plot([r.lo, r.hi], [i, i], color=col, zorder=2)
        ax.plot(r.est, i, "o", ms=8 * PX, color=col, mec=T["surface"], mew=2 * PX, zorder=3)
    ax.set_yticks(range(n), lab)
    ax.tick_params(axis="y", length=0)
    ax.figure.canvas.draw()
    width = ax.get_window_extent().width
    ticks = []
    for t in sorted((0.25, 0.5, 0.67, 0.8, 1, 1.25, 1.5, 2, 4), key=lambda v: (v != 1, abs(np.log(v)))):
        pos = width * (np.log(t) + span) / (2 * span)
        if 0 <= pos <= width and all(abs(pos - q) >= 34 for q in ticks):
            ticks.append(pos)
    ticks = sorted(np.exp(np.asarray(ticks) / width * 2 * span - span).round(2))
    ax.set_xticks(ticks, [f"{t:g}" for t in ticks])
    ax.xaxis.set_minor_locator(plt.NullLocator())
    frame(ax, T, "x")


def fig_hypotheses(cfg, T):
    h = pd.read_csv(p(cfg, "outputs", "models", "hypotheses.csv"))
    h = h[h["irr_sd"].notna()]
    d = pd.DataFrame({"est": h["irr_sd"], "lo": h["irr_sd_lo"], "hi": h["irr_sd_hi"]}).reset_index(drop=True)
    lab = [f"{r.hypothesis}  {LABELS.get(r.term.replace(':', '_x_'), r.term)}" for r in h.itertuples()]
    fig, ax = plt.subplots(figsize=(7.2, 0.48 * len(d) + 1.3), dpi=100)
    forest(ax, T, d, lab, [T["s1"]] * len(d))
    ax.set_xlabel("Incidence rate ratio per 1 SD of the predictor (95% CI, log scale)")
    title(ax, "Pre-specified associations with subsequent RC petition filing",
          f"Prereg status: {cfg['meta']['status']} · PPML, state + group + quarter FE, county-clustered SE · not causal")
    return fig, h


def fig_sensitivity(cfg, T):
    c = pd.read_csv(p(cfg, "outputs", "models", "coefficients.csv"))
    prim = cfg["models"]["primary"]["id"]
    terms = [v["term"] for v in cfg["models"]["hypotheses"].values() if v["model"] == prim]
    c = c[c["term"].isin(terms) & c["irr_sd"].notna() & ~c["spec_id"].str.endswith("_count")]
    specs = list(dict.fromkeys([prim, *c["spec_id"]]))
    fig, axes = plt.subplots(1, len(terms), figsize=(7.2, 0.17 * len(specs) + 1.6), dpi=100, sharey=True)
    axes = np.atleast_1d(axes)
    for ax, t in zip(axes, terms):
        d = c[c["term"] == t].set_index("spec_id").reindex(specs)
        dd = pd.DataFrame({"est": d["irr_sd"], "lo": d["irr_sd_lo"], "hi": d["irr_sd_hi"]}).reset_index(drop=True)
        forest(ax, T, dd, specs, [T["s1"] if s == prim else T["deemph"] for s in specs])
        ax.set_title(LABELS.get(t, t).split(",")[0], loc="left", fontsize=12 * PX)
        ax.tick_params(axis="y", labelsize=9 * PX)
    axes[0].set_xlabel("IRR per 1 SD (95% CI)")
    H = fig.get_figheight()
    fig.suptitle("Primary estimate (blue) against every pre-specified sensitivity specification", x=0.01, y=1 - 0.05 / H,
                 ha="left", fontsize=14 * PX, fontweight="bold", color=T["ink"])
    fig.tight_layout(rect=(0, 0, 1, 1 - 0.12 / H))
    return fig, c


def fig_rootogram(cfg, T):
    f = pd.read_parquet(p(cfg, "outputs", "models", "primary_fitted.parquet"))
    kmax = int(min(max(f["y"].max(), 2), 5))
    ks = np.arange(kmax + 1)
    mu = f["mu"].to_numpy()
    exp = np.array([stats.poisson.pmf(k, mu).sum() for k in ks[:-1]] + [stats.poisson.sf(kmax - 1, mu).sum()])
    yv = np.minimum(f["y"].to_numpy(), kmax)
    obs = np.array([(yv == k).sum() for k in ks], dtype=float)
    fig, ax = plt.subplots(figsize=(7.2, 3.6), dpi=100)
    top = np.sqrt(exp)
    ax.set_xlim(-0.6, kmax + 0.6)
    ax.set_ylim(min(0, (top - np.sqrt(obs)).min()) * 1.3 - 1, top.max() * 1.12)
    th = bar_thickness(ax, len(ks), False)
    for k in ks:
        rounded_bar(ax, k, top[k] - np.sqrt(obs[k]), th, T["s1"], False, base=top[k])
    ax.plot(ks, top, color=T["s2"], zorder=4, label="Expected under the primary Poisson model (√ frequency)")
    ax.plot(ks, top, "o", ms=8 * PX, color=T["s2"], mec=T["surface"], mew=2 * PX, zorder=5)
    ax.axhline(0, color=T["base"], linewidth=PX)
    handles, _ = ax.get_legend_handles_labels()
    handles = [Patch(color=T["s1"], label="Observed (√ frequency), hanging from expected"), handles[0]]
    ax.set_xticks(ks, [str(k) for k in ks[:-1]] + [f"{kmax}+"])
    ax.set_xlabel("RC petitions in a county-group-quarter cell")
    ax.set_ylabel("√ number of cells")
    frame(ax, T, "y")
    ax.legend(handles=handles, loc="upper right")
    title(ax, "Hanging rootogram: observed vs expected count frequencies",
          "Bars ending above zero = fewer cells than expected; below zero = more cells than expected")
    return fig, pd.DataFrame({"k": ks, "observed": obs, "expected": exp})


def fig_calibration(cfg, T):
    cal = pd.read_csv(p(cfg, "outputs", "validation", "calibration_bins.csv"))
    cal = cal[(cal["stage"] == "holdout") & (cal["subset"] == "all")]
    unit, note = "decile bin", "Decile bins of predicted counts; diagonal = perfect calibration"
    if cal.empty:
        parts = []
        for m in ("baseline_fe_trend", "covariates"):
            a = pd.read_csv(p(cfg, "outputs", "validation", f"aggregate_holdout_{m}.csv"))
            parts.append(a.rename(columns={"y": "observed", "mu": "predicted"}).assign(model=m))
        cal = pd.concat(parts, ignore_index=True)
        unit = "state-year"
        note = (f"State × year totals (under {cfg['validation']['min_events_for_bins']} holdout events, no decile bins); "
                "diagonal = perfect calibration")
    fig, ax = plt.subplots(figsize=(5.4, 4.4), dpi=100)
    hi = max(cal["observed"].max(), cal["predicted"].max(), 1) * 1.1
    ax.plot([0, hi], [0, hi], color=T["base"], linewidth=PX, zorder=1)
    names = {"baseline_fe_trend": "Baseline: FE + trend", "covariates": "With pre-specified covariates"}
    for (m, col) in (("baseline_fe_trend", T["s2"]), ("covariates", T["s1"])):
        d = cal[cal["model"] == m]
        ax.plot(d["predicted"], d["observed"], "o", ms=8 * PX, color=col, mec=T["surface"], mew=2 * PX, label=names[m], zorder=3)
    ax.set_xlim(0, hi)
    ax.set_ylim(0, hi)
    ax.set_xlabel(f"Predicted RC petitions per {unit}")
    ax.set_ylabel(f"Observed RC petitions per {unit}")
    frame(ax, T, "y")
    ax.legend(loc="lower right")
    v = cfg["validation"]["holdout"]
    title(ax, f"Holdout calibration, {v[0]}–{v[1]}", note)
    return fig, cal


def fig_xy_binned(cfg, T):
    panel = pd.read_parquet(panel_path(cfg))
    out, fig = [], None
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.4), dpi=100, sharey=True)
    for ax, x in zip(axes, ["emp_growth_l1", "wage_growth_l1"]):
        d = panel[panel[x].notna()].copy()
        d["bin"] = pd.qcut(d[x].rank(method="first"), 10, labels=False) + 1
        g = d.groupby("bin").agg(rc=("rc_count", "sum"), estab=("estab_l1", "sum"), x_mid=(x, "median"))
        g["rate"] = 100 * g["rc"] / g["estab"]
        out.append(g.reset_index().assign(variable=x))
        ax.set_xlim(0.4, 10.6)
        ax.set_ylim(0, max(g["rate"].max(), 1e-9) * 1.2)
        th = bar_thickness(ax, 10, False)
        for b, r in g["rate"].items():
            rounded_bar(ax, b, r, th, T["s1"], False)
        ax.set_xticks(range(1, 11))
        ax.set_xlabel(f"Decile of {LABELS[x].split(',')[0].lower()}")
        frame(ax, T, "y")
    axes[0].set_ylabel("RC petitions per 100 establishment-quarters")
    fig.suptitle("Descriptive: petition rate by decile of lagged growth (no adjustment)", x=0.01, ha="left",
                 fontsize=14 * PX, fontweight="bold", color=T["ink"])
    return fig, pd.concat(out)


def fig_rolling_origin(cfg, T):
    s = pd.read_csv(p(cfg, "outputs", "validation", "rolling_origin_summary.csv"), dtype={"origin": str})
    s = s[(s["stratum"] == "all") & (s["score"] == "deviance")].copy()
    s["label"] = s["origin"].replace({"pooled": "Pooled"})
    s = s.set_index("label").loc[sorted(x for x in s["label"] if x != "Pooled") + ["Pooled"]].reset_index()
    fig, ax = plt.subplots(figsize=(6.4, 4.2), dpi=100)
    ax.axhline(0, color=T["base"], linewidth=PX, zorder=1)
    ax.axvline(len(s) - 1.5, color=T["grid"], linewidth=PX, zorder=1)
    for i, r in enumerate(s.itertuples()):
        col = T["ink"] if r.label == "Pooled" else T["s1"]
        if np.isfinite(r.lo) and np.isfinite(r.hi):
            ax.plot([i, i], [r.lo, r.hi], color=col, zorder=2)
        ax.plot(i, r.improvement, "o", ms=8 * PX, color=col, mec=T["surface"], mew=2 * PX, zorder=3)
    ax.set_xticks(range(len(s)), [f"{r.label}\n{r.observed_events:,.0f} events" + ("\nCOVID-19" if r.label == "2020" else "")
                                  for r in s.itertuples()])
    ax.tick_params(axis="x", length=0)
    ax.set_xlim(-0.6, len(s) - 0.4)
    ax.set_ylabel("Mean deviance per cell, baseline minus covariates")
    frame(ax, T, "y")
    t = cfg["validation"]["rolling_origin"]["test_years"]
    title(ax, f"Rolling-origin check, test years {t[0]}–{t[1]}",
          "Above 0 = covariates predict the test year better · bars = 95% county-cluster bootstrap CI")
    return fig, s


def fig_descriptive_rates(cfg, T):
    s = cfg["descriptive"]
    rb = pd.read_csv(p(cfg, "outputs", "descriptive", "rate_by_bin.csv"))
    rcol = f"rate_per_{int(s['rate_per'])}"
    show = [c for c in ("emp_growth_l1", "wage_growth_l1", "prior_ca_a13_4q") if c in set(rb["covariate"])]
    rb = rb[(rb["outcome"] == s["outcomes"][0]) & rb["covariate"].isin(show)]
    fig, axes = plt.subplots(1, len(show), figsize=(7.2, 3.6), dpi=100, sharey=True, squeeze=False)
    top = max(float(rb[rcol].max()) if len(rb) else 0.0, 1e-9) * 1.3
    for ax, c in zip(axes[0], show):
        g = rb[rb["covariate"] == c].reset_index(drop=True)
        ax.set_xlim(-0.6, len(g) - 0.4)
        ax.set_ylim(0, top)
        th = bar_thickness(ax, len(g), False)
        for i, r in g.iterrows():
            col = T["muted"] if r["bin"] == "missing" else T["s1"]
            val = 0.0 if pd.isna(r[rcol]) else float(r[rcol])
            rounded_bar(ax, i, val, th, col, False)
            ax.text(i, val + top * 0.02, f"{r['events']:.0f}", ha="center", va="bottom", fontsize=10 * PX, color=T["ink2"])
        ax.set_xticks(range(len(g)), ["n/d" if b == "missing" else str(b) for b in g["bin"]])
        ax.tick_params(axis="x", length=0)
        ax.set_xlabel(LABELS.get(c, c).split(",")[0])
        frame(ax, T, "y")
    axes[0][0].set_ylabel(f"Petitions per {int(s['rate_per']):,} establishment-quarters")
    fig.suptitle("Descriptive: petition rate by covariate bin (no model, no test)", x=0.01, ha="left",
                 fontsize=14 * PX, fontweight="bold", color=T["ink"])
    fig.text(0.01, 0.92, "Numbers above bars are petitions; grey bar (n/d) = cells where the covariate is not disclosed",
             fontsize=11 * PX, color=T["ink2"])
    return fig, rb


PRE = {"fig1_rc_events_by_year": fig_events_by_year, "fig2_rc_assignment": fig_coding_funnel,
       "fig3_qcew_suppression": fig_x_missing}
POST = {"fig4_hypotheses": fig_hypotheses, "fig5_sensitivity": fig_sensitivity, "fig6_rootogram": fig_rootogram,
        "fig7_calibration": fig_calibration, "fig8_xy_binned": fig_xy_binned, "fig9_rolling_origin": fig_rolling_origin}
DESCRIPTIVE = {"fig10_descriptive_rates": fig_descriptive_rates}


def run(cfg, stage: str) -> list[str]:
    todo = {**(PRE if stage in ("pre", "all") else {}), **(POST if stage in ("post", "all") else {}),
            **(DESCRIPTIVE if stage == "descriptive" else {})}
    done = []
    for name, fn in todo.items():
        for theme, T in THEMES.items():
            style(T)
            try:
                fig, table = fn(cfg, T)
            except FileNotFoundError as exc:
                print(f"  [SKIP] {name}: {exc}")
                break
            save(cfg, fig, name, theme)
            if theme == "light":
                write_table(table, p(cfg, "outputs", "figures_data", f"{name}.csv"))
        else:
            done.append(name)
    return done


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="pre", choices=["pre", "post", "all", "descriptive"])
    args = ap.parse_args()
    cfg = load_config()
    if args.stage != "pre" and cfg["meta"]["status"] != "frozen":
        print("[UNFROZEN] post-freeze figures are labelled with prereg status 'draft'")
    print("figures:", ", ".join(run(cfg, args.stage)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
