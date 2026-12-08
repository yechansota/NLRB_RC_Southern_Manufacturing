"""
================================================================================
 Labor-market conditions and NLRB representation petitions in Southern manufacturing
 County x industry-group x quarter panel, GA AL SC NC TN, 2015Q1-2025Q4
================================================================================

 Stages (run in order; each stops at the first failing step and appends to results_log.txt):

   data         download every public input, then check files and write data/raw/MANIFEST.csv
   build        NLRB case master -> county coding -> NAICS coding -> QCEW -> CPI -> panel
   feasibility  numeric stop rules, precision simulation, outcome-free descriptive figures
   (manual)     complete data/manual/naics_review.csv, read outputs/feasibility/feasibility_report.md,
                then: python scripts/freeze.py
   models       freeze verification -> models -> validation -> post-freeze figures -> audit
                (analysis_mode "descriptive": freeze verification -> descriptive tables -> figures -> audit)

 Usage:
   python run_pipeline.py --stage data
   python run_pipeline.py --stage build [--no-geocoder]
   python run_pipeline.py --stage feasibility [--draws 200]
   python scripts/freeze.py
   python run_pipeline.py --stage models
   python run_pipeline.py --stage models --allow-unfrozen     # labelled dry run, not confirmatory
   python run_pipeline.py --stage models --allow-unfrozen --descriptive   # dry run of the descriptive path
================================================================================
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def steps(args) -> dict[str, list[tuple[str, list[str]]]]:
    geo = ["--no-geocoder"] if args.no_geocoder else []
    draws = ["--draws", str(args.draws)] if args.draws is not None else []
    unfrozen = ["--allow-unfrozen"] if args.allow_unfrozen else []
    freeze = [] if args.allow_unfrozen else [("FREEZE CHECK - prereg, manual coding and raw inputs unchanged",
                                              ["scripts/freeze.py", "--verify"])]
    descriptive = [*freeze,
                   ("DESCRIPTIVE - counts and rates by covariate bin; no model or test", ["-m", "src.descriptive", *unfrozen]),
                   ("FIGURES - descriptive", ["-m", "src.figures", "--stage", "descriptive"]),
                   ("AUDIT - cross-path checks", ["-m", "src.audit", "--descriptive"])]
    return {
        "data": [("DOWNLOAD - public sources into data/raw", ["-m", "src.download", "--source", "all"]),
                 ("DATA CHECK - required files, SHA-256 manifest", ["scripts/check_downloads.py"])],
        "build": [("NLRB CASE MASTER - RC, RM, RD, CA in scope", ["-m", "src.nlrb_cases"]),
                  ("COUNTY CODING - geocoder, ZCTA, place; confidence tiers", ["-m", "src.geocode", *geo]),
                  ("NAICS CODING - OSHA ITA match, keyword screen, manual review merge", ["-m", "src.naics_coding"]),
                  ("QCEW - county and state, industry groups, suppression", ["-m", "src.qcew"]),
                  ("CPI-U - national and divisions, quarterly YoY", ["-m", "src.cpi"]),
                  ("PANEL - lags by quarter index, outcomes, prior windows", ["-m", "src.panel"])],
        "feasibility": [("FEASIBILITY - stop rules and precision simulation", ["-m", "src.feasibility", *draws]),
                        ("FIGURES - outcome-free descriptives", ["-m", "src.figures", "--stage", "pre"])],
        "models": descriptive if args.mode == "descriptive" else [*freeze,
                   ("MODELS - ladder, primary, hypotheses, sensitivity", ["-m", "src.models", *unfrozen]),
                   ("VALIDATION - out-of-time, forecastable specification", ["-m", "src.validation", *unfrozen]),
                   ("FIGURES - estimates, diagnostics, validation, X-Y descriptives", ["-m", "src.figures", "--stage", "post"]),
                   ("AUDIT - cross-path checks", ["-m", "src.audit"])],
    }


def banner(text: str) -> str:
    return f"\n{'=' * 78}\n  {text}\n{'=' * 78}\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="Run pipeline stages and append the console output to results_log.txt")
    ap.add_argument("--stage", default="build", choices=["data", "build", "feasibility", "models", "all"])
    ap.add_argument("--no-geocoder", action="store_true")
    ap.add_argument("--draws", type=int, default=None)
    ap.add_argument("--allow-unfrozen", action="store_true")
    ap.add_argument("--descriptive", action="store_true", help="with --allow-unfrozen: dry run of the descriptive path")
    args = ap.parse_args()
    sys.path.insert(0, str(ROOT))
    from src.config import load_config
    frozen_mode = load_config()["meta"].get("analysis_mode")
    args.mode = "descriptive" if frozen_mode == "descriptive" or (args.descriptive and args.allow_unfrozen) else "models"
    plan = steps(args)
    order = ["data", "build", "feasibility", "models"] if args.stage == "all" else [args.stage]
    root = Path(os.environ.get("PROJECT_ROOT", ROOT))
    log = root / "results_log.txt"
    out = [banner(f"STAGE {' + '.join(order).upper()}"), f"Started (UTC): {datetime.now(timezone.utc).isoformat(timespec='seconds')}\n"]
    ok = True
    for stage in order:
        for title, cmd in plan[stage]:
            t0 = time.time()
            res = subprocess.run([sys.executable, *cmd], cwd=ROOT, capture_output=True, text=True)
            out += [banner(title), res.stdout]
            if res.stderr.strip():
                out.append("[stderr]\n" + res.stderr)
            out.append(f"-> exit {res.returncode} ({time.time() - t0:.1f} s)\n")
            print(f"[{'OK' if res.returncode == 0 else 'FAIL'}] {title} ({time.time() - t0:.1f} s)")
            if res.returncode != 0:
                ok = False
                print(res.stdout[-3000:], res.stderr[-3000:], sep="\n")
                break
        if not ok:
            break
    out.append(banner("STAGE " + ("COMPLETED" if ok else "STOPPED - see the failing step above")))
    with open(log, "a", encoding="utf-8") as fh:
        fh.write("".join(out))
    print(f"Log appended to {log}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
