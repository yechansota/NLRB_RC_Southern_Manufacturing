"""Check raw inputs and write data/raw/MANIFEST.csv (path, bytes, SHA-256). Raw files are never modified.

    python scripts/check_downloads.py
"""
from __future__ import annotations

import csv
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.config import load_config, p  # noqa: E402
from src.utils import sha256  # noqa: E402


def expected(cfg) -> list[tuple[str, list[str], bool]]:
    q, g = cfg["qcew"], cfg["geography"]
    out = [("NLRB case database", [cfg["nlrb"]["raw_file"]] if cfg["nlrb"]["source"] == "labordata"
            else [cfg["nlrb"]["export_glob"]], True)]
    if q["source"] == "zip":
        out += [(f"QCEW {y}", [f"qcew/{y}_qtrly_by_industry.zip"], True) for y in range(q["first_year"], q["last_year"] + 1)]
    else:
        out.append(("QCEW API slices", ["qcew/api/*.csv"], True))
    out.append(("BLS CPI-U", ["cpi/bls_cpi_*.json"], True))
    out += [(f"Census {k.split('_url')[0]}", [f"geo/{Path(urlparse(g[k]).path).name}"], True)
            for k in ("county_list_url", "place_county_url", "zcta_county_url")]
    out += [(f"OSHA ITA {y}", [f"osha/{y}_" + unquote(Path(urlparse(u).path).name).replace(' ', '_')], False)
            for y, u in cfg["osha"]["urls"].items()]
    return out


def main() -> int:
    cfg = load_config()
    raw = p(cfg, "raw")
    ok = True
    for label, pats, required in expected(cfg):
        hits = [h for pat in pats for h in raw.glob(pat) if h.is_file() and h.stat().st_size > 0]
        status = "PASS" if hits else ("MISSING" if required else "OPTIONAL-MISSING")
        ok &= bool(hits) or not required
        print(f"  [{status}] {label}: data/raw/{pats[0]}")
    rows = [{"path": f.relative_to(cfg["_root"]).as_posix(), "bytes": f.stat().st_size, "sha256": sha256(f),
             "checked_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
            for f in sorted(raw.rglob("*")) if f.is_file() and f.name not in {"MANIFEST.csv", "README.md", ".gitkeep"}
            and not f.name.endswith(".part")]
    with open(raw / "MANIFEST.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["path", "bytes", "sha256", "checked_at_utc"])
        w.writeheader()
        w.writerows(rows)
    if not [f for f in raw.glob("osha/*") if f.is_file() and f.name != ".gitkeep" and f.stat().st_size > 0]:
        print("  [WARN] no OSHA ITA files: CA charges are coded to industry groups through OSHA matches, so the "
              "prior-charge measures (H3) will be empty. Download them before the build (docs/DATA_SOURCES.md).")
    print(f"\nManifest written: data/raw/MANIFEST.csv ({len(rows)} files)")
    print("RESULT:", "ALL REQUIRED FILES PRESENT" if ok else "REQUIRED FILES MISSING - see docs/DATA_SOURCES.md")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
