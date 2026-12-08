"""Second human coder for NAICS reliability (docs/CODING_MANUAL.md, section 8).

    python scripts/second_coder.py draw      # once: stratified 10% of RC/RM cases + every boundary case
    python scripts/second_coder.py build     # data/manual/second_coder_RC_RM.xlsx (evidence only, no proposed codes)
    python scripts/second_coder.py status
    python scripts/second_coder.py agree     # once, after both coders have coded every sampled case

The second workbook is not named naics_review*, so the pipeline never reads it as coder input. Agreement is computed
once, before the coders discuss disagreements; outputs go to outputs/coding/second_coder_agreement*.csv.
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.assist import for_workbook, now, signal  # noqa: E402
from src.config import load_config, load_lexicon, p  # noqa: E402
from src.naics_coding import TIERS, _norm_review, is_reviewed, keyword_screen, prior_entries  # noqa: E402
from src.nlrb_cases import apply_exclusions  # noqa: E402
from src.second_coder import CODER, EVIDENCE, agreement, draw, read_sample, write_sample  # noqa: E402

FONT = "Arial"


def boundary_set(cfg, cases: pd.DataFrame, entries: pd.DataFrame) -> set[str]:
    sug, _ = for_workbook(p(cfg, "manual", mkdir=False), cases["case_number"])
    flagged = set(sug.loc[sug["assist_flags"].str.contains("decision:", regex=False), "case_number"])
    return flagged | set(entries.loc[entries["naics_notes"].str.contains("decision:", regex=False), "case_number"])


def read_second(path: Path) -> pd.DataFrame:
    d = _norm_review(pd.read_excel(path, sheet_name="coding", dtype=object))
    return d.reindex(columns=["case_number", *CODER]).fillna("")


def write_book(cfg, path: Path, rows: pd.DataFrame, links: dict[str, dict[str, str]], meta: dict) -> None:
    wb = Workbook()
    ws_i = wb.active
    ws_i.title = "안내"
    groups = [*cfg["industries"]["groups"], "non-target"]
    lines = [("두 번째 코더용 NAICS 코딩 시트", True),
             (f"표본 {len(rows)}건: 무작위 {sum(v['n'] for v in meta['strata'].values())}건(키워드 신호 유무로 층화) + "
              f"경계 사례 {meta['n_boundary']}건(겹침 포함). 추출 {meta['drawn_at']}, seed {meta['seed']}.", False),
             ("", False),
             ("노란색 열만 입력합니다. 정의와 규칙은 docs/CODING_MANUAL.md 2~5절과 같습니다.", False),
             ("이 시트에는 첫 번째 코더의 코드, 파이프라인의 제안 산업군, 보조 제안(초록색 열)이 없습니다. "
              "본 코딩 워크북(naics_review_*.xlsx)과 첫 번째 코더의 메모는 열지 않습니다.", False),
             ("공개 자료(회사·정부 문서, NAICS 정의)와 NLRB 사건 페이지는 첫 번째 코더처럼 찾아봐도 됩니다. "
              "근거는 naics_source에 적습니다.", False),
             ("naics_reviewer에 이니셜, naics_review_date에 날짜를 넣어야 코딩된 것으로 셉니다.", False),
             ("일치도는 두 코더가 모두 끝낸 뒤 한 번만, 논의 전에 계산합니다(python scripts/second_coder.py agree).", False),
             ("", False),
             ("industry_group 목록: " + ", ".join(groups), False),
             ("naics_confidence 목록: " + ", ".join(TIERS), False)]
    for r, (text, bold) in enumerate(lines, start=1):
        c = ws_i.cell(row=r, column=1, value=text)
        c.font = Font(name=FONT, size=11 if bold else 10, bold=bold)
    ws_i.column_dimensions["A"].width = 120
    ws = wb.create_sheet("coding")
    cols = [*EVIDENCE, *CODER]
    for j, col in enumerate(cols, start=1):
        c = ws.cell(row=1, column=j, value=col)
        c.font = Font(name=FONT, size=10, bold=True)
        c.fill = PatternFill("solid", fgColor="FFE699" if col in CODER else "D9D9D9")
        c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.column_dimensions[get_column_letter(j)].width = 34 if col in (
            "employer_name", "case_name", "facility_address", "petitioner", "unit_description", "osha_match",
            "petition_items", "naics_source", "naics_notes") else 13
    for i, rec in enumerate(rows.to_dict("records"), start=2):
        for j, col in enumerate(cols, start=1):
            v = rec.get(col, "")
            c = ws.cell(row=i, column=j, value=None if v in ("", None) or (isinstance(v, float) and pd.isna(v)) else v)
            c.font = Font(name=FONT, size=10)
            c.alignment = Alignment(wrap_text=col not in CODER, vertical="top")
            if col in CODER:
                c.fill = PatternFill("solid", fgColor="FFF2CC")
                c.number_format = "yyyy-mm-dd" if col == "naics_review_date" else "@"
            if col in ("case_number", "petition_document") and links.get(rec["case_number"], {}).get(col):
                c.hyperlink = links[rec["case_number"]][col]
                c.font = Font(name=FONT, size=10, color="0563C1", underline="single")
    last = len(rows) + 1
    letter = {c: get_column_letter(j) for j, c in enumerate(cols, start=1)}
    for col, f1 in (("industry_group", '"' + ",".join(groups) + '"'), ("naics_confidence", '"' + ",".join(TIERS) + '"')):
        dv = DataValidation(type="list", formula1=f1, allow_blank=True, showErrorMessage=True, errorTitle=col)
        dv.add(f"{letter[col]}2:{letter[col]}{last}")
        ws.add_data_validation(dv)
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(cols))}{last}"
    wb.save(path)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["draw", "build", "status", "agree"])
    ap.add_argument("--extract", help="extract folder (default data/extracts/rc_rm)")
    ap.add_argument("--book", help="main coding workbook (default data/manual/naics_review_RC_RM.xlsx)")
    ap.add_argument("--force", action="store_true", help="build: overwrite a second workbook that holds entries")
    a = ap.parse_args()
    cfg = load_config()
    sc = cfg["second_coder"]
    manual = p(cfg, "manual")
    sample_path, book2 = manual / sc["sample_file"], manual / sc["workbook"]
    meta = read_sample(sample_path)
    entries = prior_entries(cfg)

    if a.action == "draw":
        if meta:
            print(f"{sample_path.name} exists (drawn {meta['drawn_at']}); the sample is never redrawn")
            return 1
        src = Path(a.extract) if a.extract else cfg["_root"] / "data" / "extracts" / "rc_rm"
        cases = apply_exclusions(cfg, pd.read_csv(src / "cases.csv", dtype=str))
        cases = cases[cases["case_type"].isin(cfg["naics_coding"]["review_all_case_types"])]
        scr = keyword_screen(cases, load_lexicon()).set_index("case_number")
        sig = cases["case_number"].map(signal(scr)).fillna(False).astype(bool)  # same rule as the blind sample
        bnd = boundary_set(cfg, cases, entries) if sc.get("include_boundary", True) else set()
        meta = draw(cases, sig, bnd, int(sc["seed"]), float(sc["frac"]))
        write_sample(sample_path, meta)
        print(f"drew {len(meta['cases'])} cases: {meta['strata']}, boundary census {meta['n_boundary']} -> {sample_path}")
        return 0
    if not meta:
        print(f"{sample_path.name} not found: run `draw` first")
        return 1
    sample = [c["case_number"] for c in meta["cases"]]

    if a.action == "build":
        if book2.exists() and not a.force and (read_second(book2)[CODER] != "").any().any():
            print(f"{book2.name} already holds entries; use --force only to discard them")
            return 1
        book = Path(a.book) if a.book else manual / "naics_review_RC_RM.xlsx"
        main_rows = pd.read_excel(book, sheet_name="coding", dtype=str).fillna("")
        ws = load_workbook(book)["coding"]
        head = [c.value for c in ws[1]]
        links = {}
        for row in ws.iter_rows(min_row=2):
            cn = row[head.index("case_number")].value
            links[cn] = {k: (row[head.index(k)].hyperlink.target if row[head.index(k)].hyperlink else "")
                         for k in ("case_number", "petition_document")}
        rows = main_rows[main_rows["case_number"].isin(sample)]
        if missing := sorted(set(sample) - set(rows["case_number"])):
            print(f"{len(missing)} sampled cases are not in {book.name}: {', '.join(missing[:10])}")
            return 1
        rows = rows.reindex(columns=EVIDENCE).fillna("")
        for col in CODER:
            rows[col] = ""
        write_book(cfg, book2, rows, links, meta)
        print(f"{len(rows)} cases -> {book2}")
        return 0

    first = entries[entries["case_number"].isin(sample)]
    first = first[is_reviewed(first)]
    second = read_second(book2) if book2.exists() else pd.DataFrame(columns=["case_number", *CODER])
    second = second[second["case_number"].isin(sample) & is_reviewed(second)]
    todo1, todo2 = sorted(set(sample) - set(first["case_number"])), sorted(set(sample) - set(second["case_number"]))
    if a.action == "status":
        print(f"sample {len(sample)}; first coder done {len(sample) - len(todo1)}; second coder done "
              f"{len(sample) - len(todo2)}; agreement {meta.get('agreement_at') or 'not computed'}")
        return 0
    if meta.get("agreement_at"):
        print(f"agreement was computed at {meta['agreement_at']}; it is computed once, before adjudication")
        return 1
    if todo1 or todo2:
        print(f"not ready: first coder {len(todo1)} open, second coder {len(todo2)} open (a tier and initials are "
              f"needed): {', '.join((todo1 + todo2)[:10])}")
        return 1
    summary, rows = agreement(first, second, meta, list(cfg["industries"]["groups"]), cfg["naics_coding"]["main_tiers"])
    out = p(cfg, "outputs", "coding")
    meta["agreement_at"] = now()
    summary.assign(computed_at=meta["agreement_at"]).to_csv(out / "second_coder_agreement.csv", index=False)
    rows.to_csv(out / "second_coder_agreement_cases.csv", index=False)
    write_sample(sample_path, meta)
    print(summary.round(3).to_string(index=False))
    print(f"-> {out / 'second_coder_agreement.csv'}; now resolve disagreements and note changes in naics_notes "
          f"(computed {datetime.fromisoformat(meta['agreement_at'].replace('Z', '+00:00')):%Y-%m-%d %H:%M} UTC)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
