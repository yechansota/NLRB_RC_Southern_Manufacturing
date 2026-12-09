"""Exploratory county maps after the freeze (deviation log DL-3). Counts only; no tests, no models.

    python scripts/exploratory_maps.py                       # reads outputs/review/rc_event_assignment_planA.csv
    python scripts/exploratory_maps.py --events extract.csv  # an extract with the same columns

Seal (DL-3, set before any map was drawn): all-industry RC petitions filed in 2024-2025 are dropped before anything
is counted, and election outcomes are never read. They are reserved for the follow-up study (protocol v3).

Writes figures/fig11a_target_rc_map(.png|_dark.png), figures/fig11b_all_rc_2015_2023_map(.png|_dark.png) and the
county counts behind them in outputs/exploratory/.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import PatchCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Polygon

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.figures import PX, THEMES, style, title  # noqa: E402

ASSET = ROOT / "scripts" / "assets" / "counties_5states.json"
EVENTS = ROOT / "outputs" / "review" / "rc_event_assignment_planA.csv"
OUT_DIR = ROOT / "outputs" / "exploratory"
FIG_DIR = ROOT / "figures"
SEAL_FROM = pd.Timestamp("2024-01-01")
NOTE = ("Exploratory, after the freeze (deviation log DL-3): counts only, no tests. "
        "County outlines: U.S. Census Bureau, cb_2016_us_county_500k.")
BINS = [(0, 0, "0"), (1, 1, "1"), (2, 4, "2–4"), (5, 9, "5–9"), (10, 19, "10–19"), (20, 10**6, "20+")]
RAMP = {"light": ["#efeee9", "#b7d3f6", "#6da7ec", "#2a78d6", "#1c5cab", "#0d366b"],
        "dark": ["#262624", "#104281", "#256abf", "#5598e7", "#9ec5f4", "#cde2fb"]}


def seal(events: pd.DataFrame) -> pd.DataFrame:
    """Keep 2015-2025 petitions, except all-industry (non-target) petitions filed from 2024 on."""
    d = pd.to_datetime(events["date_filed"], errors="coerce")
    in_period = (d >= "2015-01-01") & (d <= "2025-12-31")
    sealed = (events["naics_status"] == "non_target") & (d >= SEAL_FROM)
    return events.loc[in_period & ~sealed].assign(date=d[in_period & ~sealed])


def counties() -> tuple[pd.DataFrame, list[dict]]:
    a = json.loads(ASSET.read_text())
    info = pd.DataFrame([{"county_fips": c["fips"], "county": c["name"], "state": c["state"],
                          "lx": c["label_xy"][0], "ly": c["label_xy"][1]} for c in a["counties"]])
    return info, a


def rings(geom: dict) -> list[list]:
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    return [poly[0] for poly in polys]


def base_map(ax, T, asset, colors: dict[str, str] | None, default: str) -> None:
    patches, faces = [], []
    for c in asset["counties"]:
        for ring in rings(c["geometry"]):
            patches.append(Polygon(ring, closed=True))
            faces.append((colors or {}).get(c["fips"], default))
    ax.add_collection(PatchCollection(patches, facecolors=faces, edgecolors=T["grid"], linewidths=0.35 * PX, zorder=1))
    outlines = [Polygon(r, closed=True) for s in asset["states"] for r in rings(s["geometry"])]
    ax.add_collection(PatchCollection(outlines, facecolors="none", edgecolors=T["base"], linewidths=1.4 * PX,
                                      zorder=2))
    ax.set_xlim(-91.0, -75.2)
    ax.set_ylim(30.1, 37.1)
    ax.set_aspect(1 / np.cos(np.deg2rad(33.6)))
    ax.axis("off")


def label(ax, T, x: float, y: float, text: str, dx: float, dy: float, ha: str = "left") -> None:
    ax.annotate(text, (x, y), xytext=(x + dx, y + dy), textcoords="data", ha=ha, va="center",
                fontsize=10.5 * PX, color=T["ink"], zorder=6,
                path_effects=[pe.withStroke(linewidth=3 * PX, foreground=T["surface"])],
                arrowprops=dict(arrowstyle="-", color=T["muted"], lw=0.8 * PX, shrinkA=0, shrinkB=3))


def target_counts(ev: pd.DataFrame, info: pd.DataFrame) -> pd.DataFrame:
    t = ev[ev["naics_status"] == "target"]
    out = (t.assign(in_panel=(t["assignment"] == "in_panel").astype(int))
           .groupby("county_fips").agg(target_rc=("date", "size"), in_panel=("in_panel", "sum")).reset_index())
    out["outside_panel"] = out["target_rc"] - out["in_panel"]
    return (out.merge(info[["county_fips", "county", "state"]], on="county_fips", how="left")
            [["county_fips", "county", "state", "target_rc", "in_panel", "outside_panel"]]
            .sort_values(["target_rc", "county_fips"], ascending=[False, True]))


def all_counts(ev: pd.DataFrame, info: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    a = ev[ev["date"] < SEAL_FROM]
    unknown = int(a["county_fips"].isna().sum())
    a = a.dropna(subset=["county_fips"])
    out = (a.assign(target=(a["naics_status"] == "target").astype(int))
           .groupby("county_fips").agg(rc_2015_2023=("date", "size"), target_rc_2015_2023=("target", "sum"))
           .reset_index())
    out = (out.merge(info[["county_fips", "county", "state"]], on="county_fips", how="left")
           [["county_fips", "county", "state", "rc_2015_2023", "target_rc_2015_2023"]]
           .sort_values(["rc_2015_2023", "county_fips"], ascending=[False, True]))
    return out, unknown


TARGET_LABELS = {  # county fips -> label offset in degrees (dx, dy)
    "47065": (0.9, 0.55), "47119": (-1.3, 0.6), "37081": (0.6, 0.65), "01089": (-1.2, 0.55),
    "01015": (1.0, 0.35), "01081": (1.0, -0.35), "45019": (0.7, -0.45)}
ALL_LABELS = {"13121": (1.6, -0.95), "47157": (0.9, 0.5), "37119": (1.3, -0.75), "13089": (1.3, 0.6),
              "01073": (-1.4, 0.45)}


def fig_target(T, theme: str, info: pd.DataFrame, asset, tc: pd.DataFrame) -> plt.Figure:
    fig, ax = plt.subplots(figsize=(10.5, 5.6))
    base_map(ax, T, asset, None, T["surface"])
    d = tc.merge(info[["county_fips", "lx", "ly"]], on="county_fips")
    size = lambda n: 46 * PX * n  # marker area grows with the count
    ax.scatter(d["lx"], d["ly"], s=size(d["target_rc"]), color=T["s1"], alpha=0.9, edgecolors=T["surface"],
               linewidths=1.5 * PX, zorder=4)
    out = d[d["outside_panel"] > 0]
    ax.scatter(out["lx"], out["ly"], s=size(out["target_rc"]) * 2.1, facecolors="none", edgecolors=T["s2"],
               linewidths=1.8 * PX, zorder=5)
    for r in d.itertuples():
        if r.county_fips in TARGET_LABELS:
            dx, dy = TARGET_LABELS[r.county_fips]
            label(ax, T, r.lx, r.ly, f"{r.county}, {r.state} · {r.target_rc}", dx, dy, "left" if dx > 0 else "right")
    n, k, c = int(tc["target_rc"].sum()), int(tc["in_panel"].sum()), len(tc)
    title(ax, "RC petitions in the seven study industries, by county, 2015–2025",
          f"{n} petitions in {c} counties; {k} entered the analysis panel. Circle area = number of petitions.")
    handles = [Line2D([], [], ls="", marker="o", ms=np.sqrt(size(v)), color=T["s1"], mec=T["surface"],
                      label=f"{v} petition{'s' if v > 1 else ''}") for v in (1, 3, 6)]
    handles.append(Line2D([], [], ls="", marker="o", ms=np.sqrt(size(3) * 2.1), mfc="none", mec=T["s2"],
                          mew=1.8 * PX, label="Includes petitions outside the panel\n(no QCEW establishments at t−1)"))
    ax.legend(handles=handles, loc="lower right", labelspacing=1.1, borderpad=0.2, handletextpad=0.8)
    fig.text(0.01, 0.01, NOTE, fontsize=9 * PX, color=T["muted"])
    return fig


def fig_all(T, theme: str, info: pd.DataFrame, asset, ac: pd.DataFrame, unknown: int) -> plt.Figure:
    fig, ax = plt.subplots(figsize=(10.5, 5.6))
    ramp = RAMP[theme]
    colors = {}
    for r in ac.itertuples():
        colors[r.county_fips] = next(ramp[i] for i, (lo, hi, _) in enumerate(BINS) if lo <= r.rc_2015_2023 <= hi)
    base_map(ax, T, asset, colors, ramp[0])
    d = ac.merge(info[["county_fips", "lx", "ly"]], on="county_fips")
    for r in d.itertuples():
        if r.county_fips in ALL_LABELS:
            dx, dy = ALL_LABELS[r.county_fips]
            label(ax, T, r.lx, r.ly, f"{r.county}, {r.state} · {r.rc_2015_2023}", dx, dy, "left" if dx > 0 else "right")
    total = int(ac["rc_2015_2023"].sum())
    title(ax, "RC petitions in all industries, by county, 2015–2023",
          f"{total + unknown} petitions; {total} mapped to {len(ac)} counties, {unknown} with unknown county. "
          "2024–2025 sealed for the follow-up study.")
    handles = [Patch(facecolor=ramp[i], edgecolor=T["grid"], label=lab) for i, (_, _, lab) in enumerate(BINS)]
    ax.legend(handles=handles, title="Petitions per county", loc="lower right", ncol=1, title_fontsize=10.5 * PX)
    fig.text(0.01, 0.01, NOTE + " Counts follow the size of the local economy; no exposure adjustment.",
             fontsize=9 * PX, color=T["muted"])
    return fig


def summary(tc: pd.DataFrame, ac: pd.DataFrame, unknown: int) -> str:
    top10 = ac.head(10)
    mapped = int(ac["rc_2015_2023"].sum())
    lines = [
        "# Exploratory county maps (deviation log DL-3)", "",
        "Counts only; no tests and no models. Seal: all-industry RC petitions filed in 2024-2025 were dropped before",
        "counting, and election outcomes were not read; both are reserved for the follow-up study (protocol v3).", "",
        "## Study industries, 2015-2025 (figure 11a)", "",
        f"- Petitions: {int(tc['target_rc'].sum())} ({int(tc['in_panel'].sum())} in the analysis panel, "
        f"{int(tc['outside_panel'].sum())} without QCEW establishments at t-1)",
        f"- Counties with at least one petition: {len(tc)}",
        f"- Top three counties hold {int(tc.head(3)['target_rc'].sum())} petitions: "
        + "; ".join(f"{r.county}, {r.state} ({r.target_rc})" for r in tc.head(3).itertuples()), "",
        "## All industries, 2015-2023 (figure 11b)", "",
        f"- Petitions: {mapped + unknown} ({mapped} mapped, {unknown} with unknown county)",
        f"- Counties with at least one petition: {len(ac)} of 467",
        f"- Top ten counties hold {int(top10['rc_2015_2023'].sum())} of {mapped} mapped petitions "
        f"({top10['rc_2015_2023'].sum() / mapped:.0%})",
        "- Counts are not adjusted for the size of the local economy.", ""]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--events", type=Path, default=EVENTS)
    args = ap.parse_args()
    ev = seal(pd.read_csv(args.events, dtype=str))
    info, asset = counties()
    tc = target_counts(ev, info)
    ac, unknown = all_counts(ev, info)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    tc.to_csv(OUT_DIR / "fig11a_target_rc_by_county.csv", index=False)
    ac.to_csv(OUT_DIR / "fig11b_all_rc_2015_2023_by_county.csv", index=False)
    (OUT_DIR / "map_summary.md").write_text(summary(tc, ac, unknown))
    for theme, T in THEMES.items():
        style(T)
        suffix = "" if theme == "light" else "_dark"
        for name, fig in (("fig11a_target_rc_map", fig_target(T, theme, info, asset, tc)),
                          ("fig11b_all_rc_2015_2023_map", fig_all(T, theme, info, asset, ac, unknown))):
            fig.savefig(FIG_DIR / f"{name}{suffix}.png", dpi=200, bbox_inches="tight")
            plt.close(fig)
    print(f"target {int(tc['target_rc'].sum())} in {len(tc)} counties; all-industry 2015-2023 "
          f"{int(ac['rc_2015_2023'].sum())} mapped + {unknown} unknown county")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
