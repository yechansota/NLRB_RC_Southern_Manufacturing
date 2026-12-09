"""Exploratory campaign tables and site timeline (deviation log DL-4). Counts only; no tests.

    python scripts/campaign_tables.py

Reads outputs/exploratory/target_campaign_features.csv (scripts/campaign_features.py) and the county counts of
scripts/exploratory_maps.py. Writes
  outputs/exploratory/t1_campaign_features.csv   petitions, sites and workers by unit size, union family, site
                                                  history and period (T1)
  outputs/exploratory/t2_county_contrast.csv     study-industry and other-industry petitions by county, 2015-2023 (T2)
  outputs/exploratory/campaign_tables.md         both tables with notes
  figures/fig12_target_rc_sites_timeline(.png|_dark.png)   one row per site (C1)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.figures import PX, THEMES, style  # noqa: E402

EXP = ROOT / "outputs" / "exploratory"
FIG = ROOT / "figures"
ASSET = ROOT / "scripts" / "assets" / "counties_5states.json"
CEMEX = pd.Timestamp("2023-08-25")
GROUPS = {"333": "Machinery", "3359": "Other electrical equipment", "335R": "Electrical equipment, other",
          "3361": "Motor vehicles", "3362": "Bodies and trailers", "3363": "Motor vehicle parts", "3364": "Aerospace"}
SIZE_ORDER = ["<50", "50-199", "200-999", "1000+", "unknown"]
PERIOD_ORDER = ["2015-2019", "2020-2023Q2", "2023Q3-2025"]
HISTORY_ORDER = ["first petition at site", "refiled in the same campaign", "repeat petition at site"]
UNION_GROUPS = ["UAW", "IAM", "Building trades", "Other unions"]
UNION_COLORS = {"light": ["#2a78d6", "#eb6834", "#1baf7a", "#eda100"], "dark": ["#3987e5", "#d95926", "#199e70", "#c98500"]}
NOTE = ("Exploratory, after the freeze (deviation log DL-4): counts only, no tests. Unit size as named on the petition; "
        "NLRB election results not used.")


def load() -> pd.DataFrame:
    f = pd.read_csv(EXP / "target_campaign_features.csv", dtype={"county_fips": str})
    f["date"] = pd.to_datetime(f["date_filed"])
    f["workers"] = f["unit_employees"].where(f["unit_employees"] > 0)
    f.loc[f["workers"].isna(), "size_bin"] = "unknown"
    f["history"] = np.select([f["prior_other_episode"] > 0, f["prior_same_episode"] > 0],
                             HISTORY_ORDER[:0:-1], default=HISTORY_ORDER[0])
    f["union_group"] = f["union_family"].where(f["union_family"].isin(UNION_GROUPS[:3]), "Other unions")
    return f


def t1(f: pd.DataFrame) -> pd.DataFrame:
    total = f["workers"].sum()
    parts = []
    for dim, col, order in (("Unit size (workers on petition)", "size_bin", SIZE_ORDER),
                            ("Petitioning union", "union_family", None),
                            ("Site history", "history", HISTORY_ORDER),
                            ("Period", "period", PERIOD_ORDER)):
        g = f.groupby(col).agg(petitions=("petition_id", "size"), sites=("site_id", "nunique"),
                               workers=("workers", "sum"))
        g = g.reindex([o for o in order if o in g.index]) if order else g.sort_values("petitions", ascending=False)
        g["worker_share"] = g["workers"] / total
        parts.append(g.reset_index(names="category").assign(dimension=dim))
    out = pd.concat(parts)[["dimension", "category", "petitions", "sites", "workers", "worker_share"]]
    out["workers"] = out["workers"].astype(int)
    return out


def t2() -> pd.DataFrame:
    a = pd.read_csv(EXP / "fig11b_all_rc_2015_2023_by_county.csv", dtype={"county_fips": str})
    a["other_industry_rc"] = a["rc_2015_2023"] - a["target_rc_2015_2023"]
    a = a.rename(columns={"target_rc_2015_2023": "study_industry_rc"})
    top_study = a[a["study_industry_rc"] >= 2].sort_values(["study_industry_rc", "county_fips"],
                                                          ascending=[False, True]).assign(
        list="Counties with 2+ study-industry petitions")
    top_all = a.sort_values(["rc_2015_2023", "county_fips"], ascending=[False, True]).head(5).assign(
        list="Five counties with the most petitions, all industries")
    cols = ["list", "county_fips", "county", "state", "study_industry_rc", "other_industry_rc", "rc_2015_2023"]
    return pd.concat([top_study, top_all])[cols]


def md(t1_: pd.DataFrame, t2_: pd.DataFrame, f: pd.DataFrame) -> str:
    lines = ["# Campaign tables (deviation log DL-4)", "",
             "Counts only; no tests. Unit size as named on the petition; NLRB election results not used.", "",
             f"## T1. Features of the {len(f)} study-industry RC petitions, 2015-2025", "",
             f"{len(f)} petitions at {f['site_id'].nunique()} sites; {int(f['workers'].sum()):,} workers named on "
             f"petitions; median unit {int(f['workers'].median())} workers.", ""]
    for dim, g in t1_.groupby("dimension", sort=False):
        lines += [f"**{dim}**", "", "| Category | Petitions | Sites | Workers | Share of workers |", "|---|---|---|---|---|"]
        lines += [f"| {r.category} | {r.petitions} | {r.sites} | {r.workers:,} | {r.worker_share:.0%} |"
                  for r in g.itertuples()]
        lines.append("")
    n_over = int(f.loc[f.get("site_override", 0) == 1, "site_id"].nunique()) if "site_override" in f else 0
    lines += ["Site: same employer_key or first distinctive word, same state and city; sites merged by hand after "
              f"checking employer names and addresses: {n_over} (deviation log DL-4). Repeat: an earlier RC/RM "
              "petition at the site in another 180-day campaign episode (RC/RM from 2013). The 2020 boundary marks the "
              "pandemic year in which the Board suspended elections (PROTOCOL.md); 2023Q3 is the protocol's "
              "post-Cemex split.", "",
              "## T2. Study-industry and other-industry RC petitions by county, 2015-2023", "",
              "| List | County | Study industries | Other industries | All |", "|---|---|---|---|---|"]
    lines += [f"| {r.list} | {r.county}, {r.state} | {r.study_industry_rc} | {r.other_industry_rc} | {r.rc_2015_2023} |"
              for r in t2_.itertuples()]
    lines += ["", "Both columns use 2015-2023, the window of figure 11b (2024-2025 all-industry petitions are sealed "
              "for protocol v3). Counts are not adjusted for the size of the local economy.", ""]
    return "\n".join(lines)


def site_labels(f: pd.DataFrame) -> pd.DataFrame:
    names = {c["fips"]: c["name"] for c in json.loads(ASSET.read_text())["counties"]}
    s = (f.sort_values("date").groupby("site_id")
         .agg(state=("unit_state", "first"), fips=("county_fips", "first"), grp=("industry_group", "first"),
              first=("date", "min"), employer=("case_box_employer", "first")).reset_index())
    short = {"boeing": "Boeing", "volkswagen": "Volkswagen", "electrolux": "Electrolux", "blue": "Blue Bird",
             "mercedes": "Mercedes-Benz"}

    def lab(r) -> str:
        if isinstance(r.employer, str) and r.employer:
            key = next((k for k in short if k in r.employer.lower()), None)
            return f"{short.get(key, r.employer)} · {names.get(r.fips, '')}, {r.state}"
        return f"{GROUPS.get(r.grp, r.grp)} · {names.get(r.fips, '')}, {r.state}"
    s["label"] = s.apply(lab, axis=1)
    dup = s.sort_values("first").groupby("label").cumcount() + 1  # different sites with the same label get #1, #2
    many = s.groupby("label")["site_id"].transform("size") > 1
    s.loc[many, "label"] = s.loc[many, "label"] + " #" + dup[many].astype(str)
    s["bold"] = s["employer"].fillna("").ne("")
    return s.sort_values(["state", "first"]).reset_index(drop=True)


def fig_timeline(T, theme: str, f: pd.DataFrame) -> plt.Figure:
    s = site_labels(f)
    ypos, y, last_state, heads = {}, 0.0, None, []
    for r in s.itertuples():
        if r.state != last_state:
            y += 0.9 if last_state else 0
            heads.append((y, r.state))
            y += 0.85
            last_state = r.state
        ypos[r.site_id] = y
        y += 1
    fig, ax = plt.subplots(figsize=(10.5, 0.27 * y + 1.8))
    colors = dict(zip(UNION_GROUPS, UNION_COLORS[theme]))
    area = lambda w: 14 * PX + 0.11 * PX * w.fillna(30)  # marker area grows with the workers named on the petition
    for sid, g in f.groupby("site_id"):
        if len(g) > 1:
            ax.plot(g["date"], [ypos[sid]] * len(g), color=T["muted"], lw=1.2 * PX, zorder=2)
    for grp in UNION_GROUPS:
        g = f[f["union_group"] == grp]
        ax.scatter(g["date"], g["site_id"].map(ypos), s=area(g["workers"]), color=colors[grp], alpha=0.9,
                   edgecolors=T["surface"], linewidths=1.5 * PX, zorder=3)
    ax.axvline(CEMEX, color=T["base"], lw=1.2 * PX, ls=(0, (4, 3)), zorder=1)
    ax.text(CEMEX, -0.9, " Cemex (Aug 2023)", fontsize=10 * PX, color=T["ink2"], va="bottom")
    ax.set_yticks([ypos[r.site_id] for r in s.itertuples()])
    ax.set_yticklabels(s["label"])
    for tick, bold in zip(ax.get_yticklabels(), s["bold"]):
        tick.set_fontweight("bold" if bold else "normal")
    for yy, st in heads:
        ax.text(-0.01, yy, st, transform=ax.get_yaxis_transform(), ha="right", va="center", fontsize=11 * PX,
                fontweight="bold", color=T["ink"])
    ax.set_ylim(y - 0.2, -1.2)
    ax.set_xlim(pd.Timestamp("2014-10-01"), pd.Timestamp("2026-03-01"))
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.grid(axis="x", color=T["grid"], lw=PX)
    ax.set_axisbelow(True)
    ax.tick_params(axis="y", length=0, labelsize=10 * PX)
    ax.set_title("Study-industry RC petitions by site, 2015–2025", loc="left", pad=30)
    ax.annotate(f"{len(f)} petitions at {f['site_id'].nunique()} sites. Dot area = workers named on the petition; "
                "a line joins petitions at the same site. Named sites: a petitioned unit of 1,000+ workers.",
                (0, 1), xycoords="axes fraction", xytext=(0, 10), textcoords="offset points",
                fontsize=11 * PX, color=T["ink2"], va="bottom")
    handles = [Line2D([], [], ls="", marker="o", ms=8 * PX, color=colors[g], label=g) for g in UNION_GROUPS]
    handles += [Line2D([], [], ls="", marker="o", ms=np.sqrt(float(area(pd.Series([w])).iloc[0])), color=T["muted"],
                       label=f"{w:,} workers") for w in (100, 1000, 5000)]
    ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(1.01, 1), labelspacing=1.4, handletextpad=0.8)
    fig.text(0.01, 0.005, NOTE, fontsize=9 * PX, color=T["muted"])
    return fig


def main() -> int:
    f = load()
    a, b = t1(f), t2()
    a.to_csv(EXP / "t1_campaign_features.csv", index=False)
    b.to_csv(EXP / "t2_county_contrast.csv", index=False)
    (EXP / "campaign_tables.md").write_text(md(a, b, f))
    for theme, T in THEMES.items():
        style(T)
        fig = fig_timeline(T, theme, f)
        fig.savefig(FIG / f"fig12_target_rc_sites_timeline{'' if theme == 'light' else '_dark'}.png", dpi=200,
                    bbox_inches="tight")
        plt.close(fig)
    print(f"T1 {len(a)} rows, T2 {len(b)} rows, timeline of {f['site_id'].nunique()} sites")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
