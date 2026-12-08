"""Fetch public NLRB documents and extract industry evidence: petition items 4a/4b and decisions' business text.

Run where nlrb.gov is reachable (the machine that built this repository could not reach it):

    python scripts/fetch_industry_evidence.py crawl      # find Region 10 monthly "Representation Petitions" PDFs
    python scripts/fetch_industry_evidence.py download   # those PDFs + docket petitions/decisions for extract cases
    python scripts/fetch_industry_evidence.py extract    # -> data/interim/industry_evidence.csv
    python scripts/fetch_industry_evidence.py all        # the three steps in order

Then rebuild the coding workbook: its last column, petition_items, shows what was found.

PDFs are kept under data/raw/nlrb_petitions/ (git-ignored). Petition forms carry names, addresses, phone numbers
and e-mail addresses of employer and union contacts; only items 4a/4b and the decision's sentence on the employer's
business are written out. PDFs saved by hand into data/raw/nlrb_petitions/manual/ are read by `extract` too.
Requests are spaced (--delay), follow robots.txt and identify the script in the User-Agent header.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib import robotparser
from urllib.parse import urlparse

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.config import load_config, p  # noqa: E402
from src.petition_evidence import (EVIDENCE_COLS, classify_links, docket_targets, parse_business,  # noqa: E402
                                   parse_items, scrub, segment_pages)

SEEDS = ["https://www.nlrb.gov/taxonomy/term/18"]  # Region 10 (Atlanta) news listing; override with --seed
UA = "NLRB-RC-Southern-Manufacturing research script/1.0 (public records; python-requests)"
MANIFEST_COLS = ["url", "kind", "case_number", "document", "path", "sha256", "bytes", "fetched_at", "status"]
FILE_LOG_COLS = ["path", "kind", "pages", "pages_without_text", "ocr", "segments", "cases_in_scope", "parsed"]


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Client:
    """Polite HTTP client: one request every `delay` seconds, robots.txt respected, a few retries."""

    def __init__(self, delay: float) -> None:
        self.delay, self.last, self.robots = delay, 0.0, {}
        self.s = requests.Session()
        self.s.headers["User-Agent"] = UA

    def allowed(self, url: str) -> bool:
        # robots.txt read with this client's User-Agent; RFC 9309: 2xx parse, 4xx no rules, 5xx/unreachable disallow
        u = urlparse(url)
        host = f"{u.scheme}://{u.netloc}"
        if host not in self.robots:
            rp = robotparser.RobotFileParser()
            try:
                r = self.s.get(host + "/robots.txt", timeout=30)
                if r.status_code < 300:
                    rp.parse(r.text.splitlines())
                elif r.status_code < 500:
                    rp.allow_all = True
                else:
                    rp.disallow_all = True
            except requests.RequestException:
                rp.disallow_all = True
            if rp.disallow_all:
                print(f"  robots.txt for {host} unavailable or disallows all: skipping that host")
            self.robots[host] = rp
        return self.robots[host].can_fetch(UA, url)

    def get(self, url: str, tries: int = 3) -> requests.Response:
        if not self.allowed(url):
            raise PermissionError("disallowed by robots.txt")
        for k in range(tries):
            if (wait := self.delay - (time.monotonic() - self.last)) > 0:
                time.sleep(wait)
            self.last = time.monotonic()
            try:
                r = self.s.get(url, timeout=90)
                if r.status_code in (429, 500, 502, 503, 504) and k < tries - 1:
                    time.sleep(10 * (k + 1))
                    continue
                r.raise_for_status()
                return r
            except requests.ConnectionError:
                if k == tries - 1:
                    raise
                time.sleep(10 * (k + 1))
        raise RuntimeError("unreachable")


def crawl(client: Client, seeds: list[str], max_pages: int, out: Path) -> pd.DataFrame:
    seen, queue, pdfs = set(), list(seeds), {}
    while queue and len(seen) < max_pages:
        u = queue.pop(0)
        if u in seen:
            continue
        seen.add(u)
        try:
            r = client.get(u)
        except Exception as e:  # report and keep crawling
            print(f"  skip {u}: {e}")
            continue
        if "html" not in r.headers.get("Content-Type", ""):
            continue
        found, follow = classify_links(u, r.text, seeds)
        for url, text in found:
            pdfs.setdefault(url, (text, u))
        queue += [f for f in follow if f not in seen]
    df = pd.DataFrame([{"url": k, "link_text": t, "found_on": f} for k, (t, f) in pdfs.items()],
                      columns=["url", "link_text", "found_on"])
    df.to_csv(out, index=False)
    print(f"crawled {len(seen)} pages; {len(df)} petition PDF links -> {out}")
    if not len(df):
        print("  none found: open a Region 10 'Representation Petitions' post on nlrb.gov in a browser and pass its "
              "listing page with --seed URL, or list PDF URLs in a text file and pass --pdf-list FILE")
    return df


def _slug(s: str, n: int = 40) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", s or "").strip("_")[:n] or "document"


def read_manifest(raw: Path) -> pd.DataFrame:
    f = raw / "MANIFEST.csv"
    return pd.read_csv(f, dtype=str).fillna("") if f.exists() else pd.DataFrame(columns=MANIFEST_COLS)


def download(cfg, client: Client, raw: Path, extract: Path, pdf_list: Path | None, limit: int | None) -> pd.DataFrame:
    cases = pd.read_csv(extract / "cases.csv", dtype=str)
    docket = pd.read_csv(extract / "raw" / "docket.csv", dtype=str)
    targets = docket_targets(docket, cases["case_number"]).assign(path="")
    targets["path"] = [str(Path("docket") / f"{c}_{_slug(d)}_{hashlib.sha1(u.encode()).hexdigest()[:8]}.pdf")
                       for c, d, u in zip(targets["case_number"], targets["document"], targets["url"])]
    monthly = []
    if (raw / "monthly_urls.csv").exists():
        monthly += pd.read_csv(raw / "monthly_urls.csv", dtype=str)["url"].dropna().tolist()
    if pdf_list:
        monthly += [x.strip() for x in pdf_list.read_text().splitlines() if x.strip().startswith("http")]
    mon = pd.DataFrame({"url": list(dict.fromkeys(monthly))})
    mon = mon.assign(kind="monthly_compilation", case_number="", document="Representation Petitions",
                     path=[str(Path("monthly") / f"{_slug(Path(urlparse(u).path).stem, 60)}_"
                                                 f"{hashlib.sha1(u.encode()).hexdigest()[:8]}.pdf") for u in mon["url"]])
    todo = pd.concat([mon, targets[["url", "kind", "case_number", "document", "path"]]], ignore_index=True)
    man = read_manifest(raw)
    done = set(man.loc[man["status"] == "ok", "url"])
    todo = todo[~todo["url"].isin(done)]
    if limit is not None:
        todo = todo.head(limit)
    print(f"{len(todo)} documents to fetch ({len(done)} already in the manifest)")
    rows = []
    for k, t in enumerate(todo.itertuples(index=False), start=1):
        rec = {**t._asdict(), "sha256": "", "bytes": "", "fetched_at": now(), "status": ""}
        try:
            r = client.get(t.url)
            body = r.content
            if not body.startswith(b"%PDF"):
                rec["status"] = f"not a PDF ({r.headers.get('Content-Type', '?')})"
            else:
                dest = raw / t.path
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(body)
                rec.update(sha256=hashlib.sha256(body).hexdigest(), bytes=str(len(body)), status="ok")
        except Exception as e:  # keep going; the manifest records the failure
            rec["status"] = f"error: {type(e).__name__}: {str(e)[:120]}"
        rows.append(rec)
        if k % 25 == 0:
            print(f"  {k}/{len(todo)}")
    man = pd.concat([man[~man["url"].isin([r["url"] for r in rows])], pd.DataFrame(rows, columns=MANIFEST_COLS)],
                    ignore_index=True)
    man.to_csv(raw / "MANIFEST.csv", index=False)
    print(man["status"].str.split(":").str[0].value_counts().to_string())
    return man


def page_texts(pdf: Path) -> list[str]:
    if shutil.which("pdftotext"):
        r = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(pdf), "-"], capture_output=True, timeout=900)
        if r.returncode == 0:
            pages = r.stdout.decode("utf-8", "replace").split("\f")
            return pages[:-1] if len(pages) > 1 and not pages[-1].strip() else pages
    from pypdf import PdfReader
    return [(pg.extract_text() or "") for pg in PdfReader(str(pdf)).pages]


def form_items(pdf: Path) -> tuple[str, str]:
    # e-filed petitions may keep their form fields; take 4a/4b from them when present
    try:
        from pypdf import PdfReader
        fields = PdfReader(str(pdf)).get_fields() or {}
    except Exception:
        return "", ""
    a = b = ""
    for name, f in fields.items():
        v = str(f.get("/V") or "") if hasattr(f, "get") else ""
        key = name.lower()
        if not a and ("4a" in key or "establishment" in key):
            a = scrub(v)
        if not b and ("4b" in key or "product" in key):
            b = scrub(v)
    return a, b


def ocr_copy(pdf: Path, ocr_dir: Path) -> Path | None:
    if not shutil.which("ocrmypdf"):
        return None
    out = ocr_dir / pdf.name
    if not out.exists():
        ocr_dir.mkdir(parents=True, exist_ok=True)
        r = subprocess.run(["ocrmypdf", "--skip-text", "--quiet", str(pdf), str(out)], capture_output=True, timeout=3600)
        if r.returncode != 0:
            return None
    return out


def extract(cfg, raw: Path, extract_dir: Path, ocr: bool) -> pd.DataFrame:
    scope = set(pd.read_csv(extract_dir / "cases.csv", dtype=str)["case_number"])
    man = read_manifest(raw)
    files = [(raw / r.path, r.kind, r.case_number, r.document, r.url, r.sha256)
             for r in man[man["status"] == "ok"].itertuples(index=False)]
    for f in sorted((raw / "manual").glob("*.pdf")) if (raw / "manual").exists() else []:
        files.append((f, "manual", "", f.name, "", hashlib.sha256(f.read_bytes()).hexdigest()))
    rows, log, no_ocr = [], [], 0
    for path, kind, case, doc, url, sha in files:
        if not path.exists():
            continue
        pages = page_texts(path)
        empty = sum(len(re.sub(r"\s", "", t)) < 30 for t in pages)
        used_ocr = ""
        if pages and empty / len(pages) >= 0.5:
            if ocr and (o := ocr_copy(path, raw / "ocr")):
                pages, used_ocr = page_texts(o), "yes"
                empty = sum(len(re.sub(r"\s", "", t)) < 30 for t in pages)
            else:
                no_ocr += 1
                used_ocr = "needed"
        base = {"source_kind": kind, "document": doc, "source_url": url, "source_file": str(path.relative_to(raw)),
                "file_sha256": sha, "extracted_at": now()}
        found = []
        if kind in ("monthly_compilation", "manual"):
            segs = [s for s in segment_pages(pages) if s["kind"] == "petition"]
            for s in segs:
                if s["case_number"] not in scope:
                    continue
                a, b, how = parse_items(s["text"])
                found.append({**base, "case_number": s["case_number"], "establishment_type_4a": a,
                              "principal_product_4b": b, "employer_business": "", "parse_method": how,
                              "pages": f"{s['pages'][0]}-{s['pages'][-1]}"})
        else:
            text = "\n".join(pages)
            a, b, how = parse_items(text) if kind == "docket_petition" else ("", "", "")
            if kind == "docket_petition" and not (a or b):
                a, b = form_items(path)
                how = "form_field" if a or b else ""
            biz = parse_business(text) if kind == "docket_decision" else ""
            found.append({**base, "case_number": case, "establishment_type_4a": a, "principal_product_4b": b,
                          "employer_business": biz, "parse_method": how or ("sentence" if biz else ""),
                          "pages": f"1-{len(pages)}"})
            segs = [None]
        rows += found
        log.append({"path": str(path.relative_to(raw)), "kind": kind, "pages": len(pages), "pages_without_text": empty,
                    "ocr": used_ocr, "segments": len(segs), "cases_in_scope": len({r["case_number"] for r in found}),
                    "parsed": sum(bool(r["establishment_type_4a"] or r["principal_product_4b"] or r["employer_business"])
                                  for r in found)})
    ev = pd.DataFrame(rows, columns=EVIDENCE_COLS)
    out = p(cfg, "interim", "industry_evidence.csv")
    ev.to_csv(out, index=False)
    pd.DataFrame(log, columns=FILE_LOG_COLS).to_csv(p(cfg, "interim", "industry_evidence_files.csv"), index=False)
    got = ev[(ev[["establishment_type_4a", "principal_product_4b", "employer_business"]] != "").any(axis=1)]
    print(f"{len(files)} files; {len(ev)} case documents; evidence for {got['case_number'].nunique()} cases -> {out}")
    if no_ocr:
        print(f"  {no_ocr} files look scanned (little text). Install ocrmypdf and rerun with --ocr to read them.")
    return ev


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["crawl", "download", "extract", "all"])
    ap.add_argument("--seed", action="append", help="listing page to crawl (repeatable)")
    ap.add_argument("--max-pages", type=int, default=300)
    ap.add_argument("--pdf-list", type=Path, help="text file with one monthly PDF URL per line")
    ap.add_argument("--extract-dir", type=Path, help="extract folder (default data/extracts/rc_rm)")
    ap.add_argument("--delay", type=float, default=2.0, help="seconds between requests")
    ap.add_argument("--limit", type=int, help="fetch at most this many documents (testing)")
    ap.add_argument("--ocr", action="store_true", help="OCR scanned PDFs with ocrmypdf if installed")
    a = ap.parse_args()
    cfg = load_config()
    raw = p(cfg, "raw", "nlrb_petitions")
    ext = a.extract_dir or cfg["_root"] / "data" / "extracts" / "rc_rm"
    client = Client(a.delay)
    if a.action in ("crawl", "all"):
        crawl(client, a.seed or SEEDS, a.max_pages, raw / "monthly_urls.csv")
    if a.action in ("download", "all"):
        download(cfg, client, raw, ext, a.pdf_list, a.limit)
    if a.action in ("extract", "all"):
        extract(cfg, raw, ext, a.ocr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
