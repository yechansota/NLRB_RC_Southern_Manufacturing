"""Parse public NLRB documents for industry evidence: petition items 4a/4b and a decision's account of the business.

Petition item 4a is the type of establishment ("Factory, mine, wholesaler, etc.") and item 4b the principal product
or service. A Decision and Direction of Election usually states what the employer is engaged in. Only these items are
returned. Petition forms also carry names, addresses, phone numbers and e-mail addresses of employer and union
contacts: none of that is kept, e-mail addresses and phone numbers that slip into a parsed item are removed, and a
parsed value that looks like a contact field (name, title, address, phone) is dropped.
"""
from __future__ import annotations

import re
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

import numpy as np
import pandas as pd

EVIDENCE_COLS = ["case_number", "source_kind", "document", "establishment_type_4a", "principal_product_4b",
                 "employer_business", "parse_method", "pages", "source_url", "source_file", "file_sha256",
                 "extracted_at"]
CASE_RE = re.compile(r"\b(\d{2})\s*-\s*(R[CMD])\s*-\s*(\d{6})\b", re.I)
CASE_LABEL_RE = re.compile(r"Case\s*(?:No\.?|Number)\s*[:#.]?\s*(\d{2}\s*-\s*R[CMD]\s*-\s*\d{6})", re.I)
LABEL_A = re.compile(r"4\s*a\s*\.?\s*Type\s+of\s+Establishment(?:\s*\([^)\n]*\)?)?", re.I)
LABEL_B = re.compile(r"4\s*b\s*\.?\s*(?:Identify\s+)?(?:the\s+)?Principal\s+Product(?:\s*\(s\))?(?:\s+or\s+Services?)?",
                     re.I)
ITEM_START = re.compile(r"^\s*\d{1,2}\s*[a-z]?\s*\.\s+\S", re.I)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"(?:\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}\b")
CONTACT = re.compile(r"\b(?:name|title|address|tel|telephone|fax|cell|e-?mail|signature|zip)\b", re.I)
BUSINESS = re.compile(r"\b(?:is|are|was)\s+engaged\s+in\b", re.I)
ABBR = re.compile(r"\b(?:Inc|Co|Corp|Ltd|LLC|L\.L\.C|U\.S|No|St|Mr|Ms|Mrs|Dr|Jr|Sr|[A-Z])\.$")
PETITION_DOC = re.compile(r"\bpetition\b", re.I)
SKIP_DOC = re.compile(r"withdraw|request|review|letter|brief|motion|objection", re.I)
DECISION_DOC = re.compile(r"decision and direction of election", re.I)
MAX_ITEM, MAX_BUSINESS = 160, 300


def scrub(v: str, limit: int = MAX_ITEM) -> str:
    """Remove e-mail addresses and phone numbers; drop values that look like a contact field."""
    v = PHONE.sub(" ", EMAIL.sub(" ", v or ""))
    v = re.sub(r"\s+", " ", v).strip(" :;,.-–—|_")
    return "" if CONTACT.search(v) or v.startswith("/") else v[:limit]


def _remnant(s: str) -> bool:
    # wrapped pieces of the printed labels, e.g. "(Factory, mine, wholesaler, etc.)" or "or Service"
    s = s.strip().lower()
    return ("wholesaler" in s and "etc" in s) or s in {"etc.)", "etc)", "or service", "or services"}


def _split_at(line: str, col: int) -> tuple[str, str]:
    # Split a layout line into the 4a column and the 4b column at the run of spaces closest to the 4b label column.
    if len(line.rstrip()) <= col - 2:
        return line.strip(), ""
    best, dist = None, 13
    for m in re.finditer(r"\s{2,}", line):
        d = 0 if m.start() <= col <= m.end() else min(abs(m.start() - col), abs(m.end() - col))
        if d < dist:
            best, dist = m, d
    if best is None:
        return line[:col].strip(), line[col:].strip()
    return line[:best.start()].strip(), line[best.end():].strip()


def _stop(line: str) -> bool:
    return bool(ITEM_START.match(line) or LABEL_A.search(line) or LABEL_B.search(line))


def _after(lines: list[str], label: re.Pattern) -> str:
    # Value on the label's own line (after a colon or the label text), else on the next non-empty line.
    for i, ln in enumerate(lines):
        m = label.search(ln)
        if not m:
            continue
        rest = ln[m.end():]
        if label is LABEL_A and (b := LABEL_B.search(rest)):
            rest = rest[:b.start()]
        rest = re.sub(r"^\s*\([^)]*\)?", "", rest)
        if (v := scrub(rest)) and not _remnant(v):
            return v
        for nxt in lines[i + 1:i + 3]:
            s = nxt.strip()
            if not s or _remnant(s):
                continue
            return "" if _stop(nxt) else scrub(s)
        return ""
    return ""


def parse_items(text: str) -> tuple[str, str, str]:
    """Return (item 4a, item 4b, method) from the text of one petition; method is '' when nothing is found."""
    lines = (text or "").splitlines()
    for i, ln in enumerate(lines):
        ma, mb = LABEL_A.search(ln), LABEL_B.search(ln)
        if not (ma and mb and ma.start() < mb.start()):
            continue
        # labels side by side (pdftotext -layout): the values sit below them in the same two columns
        a_parts, b_parts, used = [], [], 0
        for nxt in lines[i + 1:i + 6]:
            if not nxt.strip():
                if used:
                    break
                continue
            if _stop(nxt) or used == 2:
                break
            left, right = _split_at(nxt, mb.start())
            left, right = ("" if _remnant(x) else x for x in (left, right))
            a_parts += [left] if left else []
            b_parts += [right] if right else []
            used += bool(left or right)  # wrapped label pieces do not count as value lines
        a, b = scrub(" ".join(a_parts)), scrub(" ".join(b_parts))
        if a or b:
            return a, b, "layout"
    a, b = _after(lines, LABEL_A), _after(lines, LABEL_B)
    return (a, b, "label") if a or b else ("", "", "")


def _sentence_ends(s: str) -> list[int]:
    # positions just after a period that ends a sentence (not "Inc.", "Co.", "U.S." and similar)
    return [m.end() for m in re.finditer(r"\.(?=\s+[A-Z(\"']|\s*$)", s) if not ABBR.search(s[:m.end()])]


def parse_business(text: str) -> str:
    """The sentence saying what the employer is engaged in (decisions and directions of election)."""
    flat = re.sub(r"\s+", " ", (text or "")[:30000])
    for m in BUSINESS.finditer(flat):
        before = [e for e in _sentence_ends(flat[:m.start()]) if m.start() - e <= 400]
        start = before[-1] if before else max(0, m.start() - 400)
        after = _sentence_ends(flat[m.end():])
        end = m.end() + after[0] if after else min(len(flat), m.end() + MAX_BUSINESS)
        s = re.sub(r"\s+", " ", PHONE.sub(" ", EMAIL.sub(" ", flat[start:end]))).strip()
        if len(s) > 20:
            return s[:MAX_BUSINESS]
    return ""


def norm_case(s: str) -> str:
    m = CASE_RE.search(s or "")
    return f"{m.group(1)}-{m.group(2).upper()}-{m.group(3)}" if m else ""


def case_on_page(text: str) -> tuple[str, int]:
    """Case a page belongs to ('' if none or ambiguous) and the number of distinct case numbers on the page."""
    found = {f"{a}-{b.upper()}-{c}" for a, b, c in CASE_RE.findall(text or "")}
    if m := CASE_LABEL_RE.search(text or ""):
        return norm_case(m.group(1)), len(found)
    return (next(iter(found)) if len(found) == 1 else ""), len(found)


def segment_pages(pages: list[str], listing_min: int = 3) -> list[dict]:
    """Group the pages of a compiled PDF by case.

    A page with a 'Case No.' label or a single case number opens that case's segment; pages without a case number
    continue the open segment; a page listing several case numbers without a label is a listing page and closes it.
    """
    segs, cur = [], None
    for i, t in enumerate(pages, start=1):
        case, n = case_on_page(t)
        if n >= listing_min and not CASE_LABEL_RE.search(t or ""):
            cur = None
            segs.append({"case_number": "", "pages": [i], "text": "", "kind": "listing"})
            continue
        if case and (cur is None or case != cur["case_number"]):
            cur = {"case_number": case, "pages": [], "text": "", "kind": "petition"}
            segs.append(cur)
        if cur is not None:
            cur["pages"].append(i)
            cur["text"] += (t or "") + "\n"
    return segs


def docket_targets(docket: pd.DataFrame, cases) -> pd.DataFrame:
    """Docket documents worth reading for industry evidence: signed petitions and decisions and directions."""
    d = docket[docket["case_number"].isin(set(cases)) & docket["url"].notna()].copy()
    doc = d["document"].fillna("")
    pet = doc.str.contains(PETITION_DOC) & ~doc.str.contains(SKIP_DOC)
    d["kind"] = np.where(pet, "docket_petition", np.where(doc.str.contains(DECISION_DOC), "docket_decision", ""))
    return d[d["kind"] != ""][["case_number", "date", "document", "url", "kind"]].drop_duplicates("url")


class _Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self._href, self._text = dict(attrs).get("href"), []

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._href is not None:
            self.links.append((self._href, re.sub(r"\s+", " ", "".join(self._text)).strip()))
            self._href = None


def classify_links(page_url: str, html: str, follow_prefixes: list[str]) -> tuple[list[tuple[str, str]], list[str]]:
    """From one nlrb.gov listing page: petition PDF links [(url, link text)] and pages to follow."""
    parser = _Links()
    parser.feed(html or "")
    pdfs, follow = [], []
    for href, text in parser.links:
        if not href or href.startswith(("mailto:", "tel:", "#", "javascript:")):
            continue
        u = urljoin(page_url, href).split("#")[0]
        part = urlparse(u)
        if not part.netloc.endswith("nlrb.gov"):
            continue
        blob = f"{text} {part.path}".lower().replace("-", " ").replace("_", " ")
        if part.path.lower().endswith(".pdf"):
            if "petition" in blob:
                pdfs.append((u, text))
        elif "representation petitions" in blob or any(u.startswith(f) for f in follow_prefixes):
            follow.append(u)
    return pdfs, follow


def workbook_text(ev: pd.DataFrame) -> pd.Series:
    """One line of evidence per case for the coding workbook (petition_items column)."""
    if ev is None or not len(ev):
        return pd.Series(dtype=str)
    ev = ev.fillna("").astype(str)
    def one(r) -> str:
        bits = [f"4a {r.establishment_type_4a}" if r.establishment_type_4a else "",
                f"4b {r.principal_product_4b}" if r.principal_product_4b else "",
                f"business: {r.employer_business}" if r.employer_business else ""]
        bits = [b for b in bits if b]
        return f"{' · '.join(bits)} [{r.source_kind}]" if bits else ""
    t = ev.assign(_t=[one(r) for r in ev.itertuples(index=False)])
    t = t[t["_t"] != ""]
    return t.groupby("case_number")["_t"].agg(lambda s: " || ".join(dict.fromkeys(s)))
