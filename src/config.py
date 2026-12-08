"""Load the pre-registration file and resolve project paths."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = REPO_ROOT / "config" / "prereg.yaml"
LEXICON = REPO_ROOT / "config" / "lexicon.yaml"


def load_config(path: str | Path | None = None) -> dict[str, Any]:
    cfg_path = Path(path or os.environ.get("PREREG_CONFIG", DEFAULT_CONFIG))
    with open(cfg_path, encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh)
    root = os.environ.get("PROJECT_ROOT")
    cfg["_root"] = Path(root).resolve() if root else REPO_ROOT
    cfg["_config_path"] = cfg_path
    return cfg


def load_lexicon(path: str | Path | None = None) -> dict[str, Any]:
    with open(path or os.environ.get("LEXICON_CONFIG", LEXICON), encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def p(cfg: dict[str, Any], key: str, *parts: str, mkdir: bool = True) -> Path:
    out = cfg["_root"] / cfg["paths"][key]
    for part in parts:
        out = out / part
    if mkdir:
        (out.parent if out.suffix else out).mkdir(parents=True, exist_ok=True)
    return out
