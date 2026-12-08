import importlib.util
from pathlib import Path

import pandas as pd

from src.petition_evidence import (EVIDENCE_COLS, classify_links, docket_targets, parse_business, parse_items, scrub,
                                   segment_pages, workbook_text)

REPO = Path(__file__).resolve().parents[1]

# Synthetic petition page in pdftotext -layout form; every contact detail here is invented.
LAYOUT = """FORM NLRB-502 (RC)          RC PETITION                              Case No. 10-RC-123456
2a. Name of Employer                                    2b. Address(es) of Establishment(s) involved
Acme Seating LLC                                        100 Main St, Dalton, GA 30720
3a. Employer Representative - Name and Title            3b. Address
Jane Roe, HR Manager                                    100 Main St
3c. Tel. No. (706) 555-0100     3f. E-Mail Address jane.roe@acme.example
4a. Type of Establishment (Factory, mine, wholesaler, etc.)     4b. Identify principal product or service
    Factory                                                       Automotive seat frames and
                                                                  foam assemblies
5a. City and State where unit is located: Dalton, GA
"""


def test_parse_items_layout_label_and_inline():
    assert parse_items(LAYOUT) == ("Factory", "Automotive seat frames and foam assemblies", "layout")
    seq = ("4a. Type of Establishment (Factory, mine, wholesaler, etc.)\nManufacturing plant\n"
           "4b. Identify Principal Product or Service\nHeavy truck transmissions\n5. Unit Involved\n")
    assert parse_items(seq) == ("Manufacturing plant", "Heavy truck transmissions", "label")
    inline = ("4a. Type of Establishment (Factory, mine, wholesaler, etc.): Warehouse\n"
              "4b. Principal Product or Service: parts distribution\n")
    assert parse_items(inline) == ("Warehouse", "parts distribution", "label")
    wrapped = ("4a. Type of Establishment (Factory, mine,       4b. Identify principal product\n"
               "wholesaler, etc.)                               or service\n"
               "Plant                                           Aircraft engine parts\n")
    assert parse_items(wrapped) == ("Plant", "Aircraft engine parts", "layout")
    assert parse_items("no items on this page") == ("", "", "")


def test_scrub_drops_contact_details():
    assert scrub("seats; call (706) 555-0100 or x@y.com") == "seats; call or"
    assert scrub("Jane Roe, Title HR Manager") == ""
    assert scrub("  Factory  ") == "Factory"
    out = parse_items(LAYOUT)
    assert not any(s in " ".join(out) for s in ("Jane", "555", "@", "Main St"))


def test_parse_business_handles_abbreviations():
    t = ("I. FACTS. The parties stipulated that the Employer, Beta Co. of the U.S. Inc., is engaged in the business "
         "of repairing aircraft at Robins Air Force Base. II. ANALYSIS")
    assert parse_business(t) == ("The parties stipulated that the Employer, Beta Co. of the U.S. Inc., is engaged in "
                                 "the business of repairing aircraft at Robins Air Force Base.")
    assert parse_business("nothing relevant here.") == ""


def test_segment_pages_groups_by_case():
    pages = ["Case No. 10-RC-111111 petition", "continuation", "10-RC-222222 10-RC-333333 10-RC-444444",
             "orphan page", "petition for 10-RM-555555", "Case No.: 10-RC-666666 also cites 10-RC-111111 10-RC-2"]
    segs = [(s["case_number"], s["pages"], s["kind"]) for s in segment_pages(pages)]
    assert segs == [("10-RC-111111", [1, 2], "petition"), ("", [3], "listing"), ("10-RM-555555", [5], "petition"),
                    ("10-RC-666666", [6], "petition")]


def test_classify_links_and_docket_targets():
    seed = "https://www.nlrb.gov/taxonomy/term/18"
    html = ('<a href="/news-outreach/region-10/representation-petitions-may-2020">Representation Petitions May 2020</a>'
            '<a href="/sites/default/files/attachments/pages/node-1/may_2020_rep_petitions.pdf">May 2020</a>'
            '<a href="https://example.com/petition.pdf">elsewhere</a><a href="/taxonomy/term/18?page=1">next</a>'
            '<a href="mailto:x@y.z">mail</a><a href="/sites/default/files/annual_report.pdf">report</a>')
    pdfs, follow = classify_links(seed, html, [seed])
    assert pdfs == [("https://www.nlrb.gov/sites/default/files/attachments/pages/node-1/may_2020_rep_petitions.pdf",
                     "May 2020")]
    assert follow == ["https://www.nlrb.gov/news-outreach/region-10/representation-petitions-may-2020",
                      "https://www.nlrb.gov/taxonomy/term/18?page=1"]
    docket = pd.DataFrame({"case_number": ["A", "A", "A", "A", "B", "Z"],
                           "document": ["Signed RC Petition", "Initial Letter to Petitioner in R case",
                                        "Withdrawal of Petition", "Decision and Direction of Election",
                                        "Signed RM Petition", "Signed RC Petition"],
                           "url": ["u1", "u2", "u3", "u4", None, "u6"], "date": "2020-01-01"})
    t = docket_targets(docket, ["A", "B"])
    assert t[["url", "kind"]].values.tolist() == [["u1", "docket_petition"], ["u4", "docket_decision"]]


def test_workbook_text():
    ev = pd.DataFrame([{"case_number": "A", "source_kind": "docket_petition", "establishment_type_4a": "Factory",
                        "principal_product_4b": "Seats", "employer_business": ""},
                       {"case_number": "A", "source_kind": "docket_decision", "establishment_type_4a": "",
                        "principal_product_4b": "", "employer_business": "is engaged in making seats."},
                       {"case_number": "B", "source_kind": "monthly_compilation", "establishment_type_4a": "",
                        "principal_product_4b": "", "employer_business": ""}])
    s = workbook_text(ev)
    assert s.to_dict() == {"A": "4a Factory · 4b Seats [docket_petition] || business: is engaged in making seats. "
                                "[docket_decision]"}


def test_extract_writes_only_items(tmp_path, monkeypatch, cfg_at, fixture_root):
    spec = importlib.util.spec_from_file_location("fetch_ev", REPO / "scripts" / "fetch_industry_evidence.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    root = tmp_path / "root"
    (root / "data").mkdir(parents=True)
    (root / "prereg.yaml").write_text((fixture_root / "prereg.yaml").read_text())
    cfg = cfg_at(root)
    ext = tmp_path / "extract"
    ext.mkdir()
    pd.DataFrame({"case_number": ["10-RC-123456", "10-RC-777777"]}).to_csv(ext / "cases.csv", index=False)
    raw = root / "data" / "raw" / "nlrb_petitions"
    (raw / "monthly").mkdir(parents=True)
    (raw / "docket").mkdir()
    for f in ("monthly/m.pdf", "docket/d.pdf"):
        (raw / f).write_bytes(b"%PDF-1.4 synthetic")
    pd.DataFrame([{"url": "https://www.nlrb.gov/m.pdf", "kind": "monthly_compilation", "case_number": "",
                   "document": "Representation Petitions", "path": "monthly/m.pdf", "sha256": "s1", "bytes": "1",
                   "fetched_at": "t", "status": "ok"},
                  {"url": "https://apps.nlrb.gov/link/document.aspx/x", "kind": "docket_decision",
                   "case_number": "10-RC-777777", "document": "Decision and Direction of Election",
                   "path": "docket/d.pdf", "sha256": "s2", "bytes": "1", "fetched_at": "t", "status": "ok"}]
                 ).to_csv(raw / "MANIFEST.csv", index=False)
    texts = {"m.pdf": [LAYOUT, "Case No. 11-RC-999999 out of scope\n4a. Type of Establishment\nMine\n"],
             "d.pdf": ["The Employer, Gamma LLC, is engaged in the manufacture of truck frames. Jane Roe testified."]}
    monkeypatch.setattr(mod, "page_texts", lambda f: texts[Path(f).name])
    ev = mod.extract(cfg, raw, ext, ocr=False)
    out = pd.read_csv(root / "data" / "interim" / "industry_evidence.csv", dtype=str).fillna("")
    assert list(out.columns) == EVIDENCE_COLS and len(out) == len(ev) == 2
    row = out.set_index("case_number")
    assert row.loc["10-RC-123456", ["establishment_type_4a", "principal_product_4b"]].tolist() == [
        "Factory", "Automotive seat frames and foam assemblies"]
    assert row.loc["10-RC-777777", "employer_business"] == ("The Employer, Gamma LLC, is engaged in the manufacture of "
                                                            "truck frames.")
    blob = (root / "data" / "interim" / "industry_evidence.csv").read_text()
    assert not any(s in blob for s in ("Jane", "555-0100", "@acme", "Main St", "11-RC-999999"))
