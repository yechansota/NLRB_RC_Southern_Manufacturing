"""Second human coder: sample, a workbook without proposed codes, and human-human agreement before adjudication.

The second coder codes a stratified random sample of RC/RM cases plus every boundary case from the same evidence the
first coder had, minus anything that proposes a code (the first coder's columns, the pipeline's suggested group and
the assisted suggestions). Agreement is computed once, before any discussion; disagreements are then resolved by the
first coder and the changes are counted.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .assist import _cat, kappa, now

# evidence columns of the main workbook that the second coder sees (no column that proposes a code)
EVIDENCE = ["case_number", "case_type", "date_filed", "unit_state", "unit_city", "employer_name", "case_name",
            "facility_address", "address_flag", "petitioner", "unit_description", "unit_employees", "employer_cases",
            "campaign_episode", "triage", "petition_document", "osha_match", "seed_match", "petition_items"]
CODER = ["industry_group", "naics_assigned", "naics_level", "naics_confidence", "naics_source", "naics_reviewer",
         "naics_review_date", "naics_notes"]
HIDDEN = ["suggested_group", "suggested_confidence", "suggested_source", "assist_group", "assist_naics", "assist_alt",
          "assist_tier", "assist_reason", "assist_sources", "assist_flags", "assist_decision"]


def draw(cases: pd.DataFrame, signal: pd.Series, boundary: set[str], seed: int, frac: float) -> dict:
    """Equal allocation over keyword-signal strata (as in the blind sample) plus a census of boundary cases."""
    f = cases.assign(_sig=signal.to_numpy()).sort_values("case_number")
    n = int(frac * len(f))
    rng = np.random.default_rng(seed)
    out, strata = {}, {}
    for k, (name, part) in enumerate((("signal", f[f["_sig"]]), ("no_signal", f[~f["_sig"]]))):
        size = min(len(part), n // 2 + (n % 2 if k == 1 else 0))
        pick = sorted(rng.choice(part["case_number"].to_numpy(), size=size, replace=False).tolist()) if size else []
        strata[name] = {"N": int(len(part)), "n": int(size)}
        out.update({c: {"case_number": c, "stratum": name, "boundary": 0} for c in pick})
    census = sorted(set(boundary) & set(f["case_number"]))
    for c in census:
        out.setdefault(c, {"case_number": c, "stratum": "boundary_only", "boundary": 0})["boundary"] = 1
    return {"seed": seed, "frac": frac, "drawn_at": now(), "strata": strata, "n_boundary": len(census),
            "cases": [out[c] for c in sorted(out)], "agreement_at": None}


def read_sample(path: Path) -> dict | None:
    return json.loads(path.read_text()) if path.exists() else None


def write_sample(path: Path, meta: dict) -> None:
    path.write_text(json.dumps(meta, indent=1) + "\n")


def agreement(first: pd.DataFrame, second: pd.DataFrame, meta: dict, targets: list[str],
              classified: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Percent agreement and Cohen's kappa; the random part is weighted by N_s / n_s, the boundary census is not."""
    keep = ["case_number", "industry_group", "naics_confidence"]
    m = (pd.DataFrame(meta["cases"]).merge(first[keep], on="case_number", how="left")
         .merge(second[keep], on="case_number", how="left", suffixes=("_1", "_2")).fillna(""))
    for k in ("1", "2"):
        m[f"group_{k}"] = m[f"industry_group_{k}"].map(_cat)
        m[f"target_{k}"] = np.where(m[f"group_{k}"].isin(targets), "target", "not target")
        m[f"classified_{k}"] = np.where(m[f"naics_confidence_{k}"].isin(classified), "classified", "not classified")
    wt = {s: v["N"] / v["n"] for s, v in meta["strata"].items() if v["n"]}
    m["weight"] = m["stratum"].map(wt)
    rand = m[m["stratum"].isin(list(wt))]
    parts = [("signal", rand[rand["stratum"] == "signal"], False), ("no_signal", rand[rand["stratum"] == "no_signal"], False),
             ("random sample (weighted)", rand, True), ("boundary census (unweighted)", m[m["boundary"] == 1], False)]
    rows = []
    for label, part, weighted in parts:
        for measure in ("group", "target", "classified"):
            a, b = part[f"{measure}_1"], part[f"{measure}_2"]
            w = part["weight"] if weighted else pd.Series(1.0, index=part.index)
            rows.append({"part": label, "measure": {"group": "industry group", "target": "target vs not",
                                                    "classified": "High/Medium vs other"}[measure],
                         "n": len(part), "agreement": float((w * (a == b)).sum() / w.sum()) if len(part) else np.nan,
                         "kappa": kappa(a, b, w if weighted else None) if len(part) else np.nan})
    return pd.DataFrame(rows), m
