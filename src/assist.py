"""Assisted first-pass NAICS suggestions: blind sample, sealing, and agreement with the coder.

Suggestions are evidence placed beside the coder's input, never a code. A fixed-seed blind sample is drawn before any
suggestion is written. Its suggestions are sealed (base64 text plus a SHA-256 digest recorded at sealing) until the
coder has coded every blind case; agreement is then computed and the sealed rows are released to the workbook.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ASSIST_COLS = ["assist_group", "assist_naics", "assist_alt", "assist_tier", "assist_reason", "assist_sources",
               "assist_flags"]
ASSIST_TIERS = ["High candidate", "Medium", "Low", "Unclassified"]
SEALED_NOTE = "sealed: blind sample, code this case before the suggestion is released"
BLIND_FILE, SEALED_FILE, OPEN_FILE = "assist_blind.json", "assist_sealed.b64", "assist_suggestions.csv"


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def rc_window(cases: pd.DataFrame, lo: int, hi: int) -> pd.Series:
    y = pd.to_datetime(cases["date_filed"], errors="coerce").dt.year
    return (cases["case_type"] == "RC") & y.between(lo, hi)


def signal(screen: pd.DataFrame) -> pd.Series:
    # same rule as the workbook triage column: a keyword group, a keyword tie, or a generic manufacturing term
    kw = screen["keyword_group"].notna() | (screen["keyword_hits"].fillna("") != "")
    return kw | (screen["generic_mfg"] == 1)


def draw_blind(cases: pd.DataFrame, screen: pd.DataFrame, seed: int, frac: float, lo: int, hi: int) -> dict:
    # Equal allocation across two strata (manufacturing signal / none) so that agreement on manufacturing cases is
    # measured with enough cases; overall agreement is re-weighted to the population with w = N_s / n_s.
    f = cases.assign(_sig=signal(screen).to_numpy())[rc_window(cases, lo, hi).to_numpy()].sort_values("case_number")
    n = int(frac * len(f))
    rng = np.random.default_rng(seed)
    out, strata = [], {}
    for k, (name, part) in enumerate((("signal", f[f["_sig"]]), ("no_signal", f[~f["_sig"]]))):
        size = min(len(part), n // 2 + (n % 2 if k == 1 else 0))
        pick = sorted(rng.choice(part["case_number"].to_numpy(), size=size, replace=False).tolist())
        strata[name] = {"N": int(len(part)), "n": int(size)}
        out += [{"case_number": c, "stratum": name} for c in pick]
    return {"seed": seed, "frac": frac, "window": [lo, hi], "case_type": "RC", "drawn_at": now(), "strata": strata,
            "cases": out, "sealed_sha256": None, "sealed_at": None, "unsealed_at": None}


def pack(df: pd.DataFrame) -> tuple[str, str]:
    raw = df.to_csv(index=False).encode("utf-8")
    return base64.b64encode(raw).decode("ascii"), hashlib.sha256(raw).hexdigest()


def unpack(text: str, sha: str) -> pd.DataFrame:
    raw = base64.b64decode(text.encode("ascii"))
    if hashlib.sha256(raw).hexdigest() != sha:
        raise ValueError("sealed suggestions do not match the digest recorded at sealing")
    return pd.read_csv(io.BytesIO(raw), dtype=str).fillna("")


def read_blind(manual: Path) -> dict | None:
    f = manual / BLIND_FILE
    return json.loads(f.read_text()) if f.exists() else None


def write_blind(manual: Path, meta: dict) -> None:
    (manual / BLIND_FILE).write_text(json.dumps(meta, indent=1) + "\n")


def for_workbook(manual: Path, case_numbers: pd.Series) -> tuple[pd.DataFrame, str]:
    # Open suggestions for every case; blind cases stay sealed until `unseal` has run.
    out = pd.DataFrame("", index=pd.Index(case_numbers, name="case_number"), columns=ASSIST_COLS)
    f = manual / OPEN_FILE
    if f.exists():
        s = pd.read_csv(f, dtype=str).fillna("").drop_duplicates("case_number", keep="last").set_index("case_number")
        hit = out.index.intersection(s.index)
        out.loc[hit, ASSIST_COLS] = s.loc[hit, ASSIST_COLS].to_numpy()
    meta, status = read_blind(manual), "no assisted suggestions" if not f.exists() else "assisted suggestions loaded"
    if meta:
        blind = [c["case_number"] for c in meta["cases"]]
        hit = out.index.intersection(blind)
        if meta.get("unsealed_at") and (manual / SEALED_FILE).exists():
            s = unpack((manual / SEALED_FILE).read_text().strip(), meta["sealed_sha256"]).set_index("case_number")
            hit2 = hit.intersection(s.index)
            out.loc[hit2, ASSIST_COLS] = s.loc[hit2, ASSIST_COLS].to_numpy()
            status += f"; blind sample released {meta['unsealed_at']}"
        else:
            out.loc[hit, ASSIST_COLS] = ""
            out.loc[hit, "assist_reason"] = SEALED_NOTE
            status += f"; {len(hit)} blind cases sealed"
    return out.reset_index(), status


def _cat(v: str) -> str:
    v = (v or "").strip()
    return v if v else "unclassified"


def kappa(a: pd.Series, b: pd.Series, w: pd.Series | None = None) -> float:
    # Cohen's kappa; with weights, observed and chance agreement use weighted proportions.
    w = pd.Series(1.0, index=a.index) if w is None else w.astype(float)
    w = w / w.sum()
    po = float((w * (a == b)).sum())
    cats = sorted(set(a) | set(b))
    pe = float(sum((w * (a == k)).sum() * (w * (b == k)).sum() for k in cats))
    return np.nan if np.isclose(pe, 1.0) else (po - pe) / (1 - pe)


# Exposure: a blind case is "exposed" when another case of the same employer showed a suggestion or a draft code
# before the blind case was coded. Same employer = the extract's employer_key, or the same first distinctive word of the
# employer name (generic words and place names dropped). Exposure only grows; it is recorded before unsealing.
EXPOSURE_RULE = ("same employer_key, or same first distinctive word of the employer name, as a case outside the blind "
                 "sample whose suggestion or draft code was visible")
_STOP = set("""the american national first south southern north northern east west united us usa city county state general
international inc llc co company corp corporation new group services service systems solutions industries manufacturing
technologies global america of and dba georgia alabama carolina tennessee atlanta memphis nashville chattanooga
knoxville birmingham huntsville savannah charlotte raleigh greensboro columbia charleston augusta macon mobile
montgomery durham greenville jackson""".split())


def first_word(name: str) -> str:
    words = [t for t in re.findall(r"[a-z0-9]+", (name or "").lower()) if len(t) > 1 and t not in _STOP]
    return words[0] if words else ""


def exposed_cases(cases: pd.DataFrame, blind: set[str], visible: set[str]) -> list[str]:
    """Blind cases whose employer has a visible suggestion or draft in another case (see EXPOSURE_RULE)."""
    c = cases[["case_number", "employer_key", "employer_name_raw"]].fillna("").copy()
    c["word"] = c["employer_name_raw"].map(first_word)
    vis = c[c["case_number"].isin(visible - blind)]
    keys, words = set(vis["employer_key"]) - {""}, set(vis["word"]) - {""}
    b = c[c["case_number"].isin(blind)]
    hit = b["employer_key"].isin(keys) | b["word"].isin(words)
    return sorted(b.loc[hit, "case_number"])


def agreement(coder: pd.DataFrame, sealed: pd.DataFrame, meta: dict, targets: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    m = pd.DataFrame(meta["cases"]).merge(coder, on="case_number", how="left").merge(
        sealed[["case_number", "assist_group", "assist_tier"]], on="case_number", how="left").fillna("")
    m["coder_cat"], m["assist_cat"] = m["industry_group"].map(_cat), m["assist_group"].map(_cat)
    m["coder_target"] = m["coder_cat"].isin(targets).map({True: "target", False: "not target"})
    m["assist_target"] = m["assist_cat"].isin(targets).map({True: "target", False: "not target"})
    wt = {k: v["N"] / v["n"] for k, v in meta["strata"].items() if v["n"]}
    m["weight"] = m["stratum"].map(wt)
    exposed = set((meta.get("exposure") or {}).get("exposed", []))
    m["exposed"] = m["case_number"].isin(exposed).astype(int)
    rows = []
    parts = [("signal", m[m.stratum == "signal"]), ("no_signal", m[m.stratum == "no_signal"]), ("overall (weighted)", m)]
    if exposed:  # descriptive check: cases coded without a sibling suggestion in view (unweighted)
        parts.append(("unexposed (unweighted)", m[m["exposed"] == 0]))
    for label, part in parts:
        w = part["weight"] if label.startswith("overall") else None
        for measure, a, b in (("industry group", "coder_cat", "assist_cat"), ("target vs not", "coder_target", "assist_target")):
            ww = pd.Series(1.0, index=part.index) if w is None else w
            rows.append({"stratum": label, "measure": measure, "n": len(part),
                         "agreement": float((ww * (part[a] == part[b])).sum() / ww.sum()) if len(part) else np.nan,
                         "kappa": kappa(part[a], part[b], w) if len(part) else np.nan})
    return pd.DataFrame(rows), m
