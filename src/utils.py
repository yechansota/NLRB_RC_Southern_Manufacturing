"""Shared helpers: downloads, hashing, quarter arithmetic, name and address normalisation."""
from __future__ import annotations

import hashlib
import os
import re
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

LEGAL_SUFFIX = re.compile(
    r"\b(incorporated|inc|llc|l l c|lllp|llp|lp|l p|corp|corporation|co|company|companies|ltd|limited|pllc|plc|pc)\b"
)
DBA_SPLIT = re.compile(r"\b(?:d\s*/?\s*b\s*/?\s*a|doing business as|a\s*/?\s*k\s*/?\s*a|f\s*/?\s*k\s*/?\s*a)\b", re.I)
ZIP_RE = re.compile(r"\b(\d{5})(?:-?\d{4})?\b")
CITY_STATE_RE = re.compile(r"^\s*(.+?),\s*([A-Z]{2})\s*(\d{5}(?:-?\d{4})?)?\s*$")


def user_agent(cfg: dict[str, Any]) -> str:
    email = os.environ.get("CONTACT_EMAIL") or cfg["network"].get("contact_email") or ""
    ua = cfg["network"]["user_agent"]
    return f"{ua} ({email})" if email else ua


def download(url: str, dest: Path, cfg: dict[str, Any], overwrite: bool = False, **kwargs) -> Path:
    import requests

    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0 and not overwrite:
        return dest
    tmp = dest.with_name(dest.name + ".part")
    headers = {"User-Agent": user_agent(cfg)} | kwargs.pop("headers", {})
    method = kwargs.pop("method", "GET")
    last: Exception | None = None
    for attempt in range(int(cfg["network"]["retries"])):
        try:
            with requests.request(method, url, headers=headers, stream=True,
                                  timeout=cfg["network"]["timeout"], **kwargs) as r:
                r.raise_for_status()
                with open(tmp, "wb") as fh:
                    for chunk in r.iter_content(1 << 20):
                        fh.write(chunk)
            tmp.replace(dest)
            return dest
        except Exception as exc:
            last = exc
            time.sleep(float(cfg["network"]["backoff_seconds"]) * (attempt + 1))
    if tmp.exists():
        tmp.unlink()
    raise RuntimeError(f"download failed after retries: {url} -> {last}")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def qindex(year, qtr):
    return np.asarray(year, dtype="int64") * 4 + np.asarray(qtr, dtype="int64") - 1


def qparse(label: str) -> int:
    y, q = str(label).upper().split("Q")
    return int(y) * 4 + int(q) - 1


def qlabel(qi: int) -> str:
    y, q = divmod(int(qi), 4)
    return f"{y}Q{q + 1}"


def date_to_qi(values) -> pd.Series:
    d = pd.to_datetime(pd.Series(values), errors="coerce")
    return (d.dt.year * 4 + d.dt.quarter - 1).astype("Int64")


def norm_name(s: Any) -> str:
    if not isinstance(s, str):
        return ""
    s = s.lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = LEGAL_SUFFIX.sub(" ", s)
    return re.sub(r"\s+", " ", s).strip()


def name_variants(*names: Any) -> list[str]:
    out: list[str] = []
    for n in names:
        if not isinstance(n, str):
            continue
        for part in [n, *DBA_SPLIT.split(n)]:
            v = norm_name(part)
            if v and v not in out:
                out.append(v)
    return out


def norm_city(s: Any) -> str:
    if not isinstance(s, str):
        return ""
    s = s.lower().replace(".", " ").replace("-", " ")
    s = re.sub(r"\bsaint\b", "st", s)
    s = re.sub(r"\bfort\b", "ft", s)
    s = re.sub(r"\bmount\b", "mt", s)
    s = re.sub(r"\b(city|town|village|cdp|borough)$", "", s.strip())
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def zip5(s: Any) -> str | None:
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return None
    m = ZIP_RE.search(str(s))
    return m.group(1) if m else None


def parse_address_block(text: Any) -> dict[str, str | None]:
    out = {"street": None, "city": None, "state": None, "zip": None}
    if not isinstance(text, str) or not text.strip():
        return out
    lines = [ln.strip() for ln in text.replace("\r", "").split("\n") if ln.strip()]
    if lines and ZIP_RE.fullmatch(lines[-1].replace(" ", "")):
        out["zip"] = zip5(lines.pop())
    for i in range(len(lines) - 1, -1, -1):
        m = CITY_STATE_RE.match(lines[i])
        if m:
            out["city"], out["state"] = m.group(1).strip(), m.group(2)
            if m.group(3) and not out["zip"]:
                out["zip"] = zip5(m.group(3))
            street = ", ".join(lines[:i])
            out["street"] = street or None
            break
    return out


def write_table(df: pd.DataFrame, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix == ".parquet":
        df.to_parquet(path, index=False)
    else:
        df.to_csv(path, index=False)
    return path


def banner(text: str) -> None:
    print(f"\n{'=' * 78}\n  {text}\n{'=' * 78}")
