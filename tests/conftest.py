from pathlib import Path

import pytest

from src.config import DEFAULT_CONFIG, load_config
from tests.fixtures import draft_config, make

REPO = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def fixture_root(tmp_path_factory) -> Path:
    root = tmp_path_factory.mktemp("fixture")
    make(root)
    (root / "prereg.yaml").write_text(draft_config(Path(DEFAULT_CONFIG).read_text(encoding="utf-8")), encoding="utf-8")
    return root


@pytest.fixture()
def cfg_at(monkeypatch):
    def _cfg(root: Path):
        monkeypatch.setenv("PROJECT_ROOT", str(root))
        monkeypatch.setenv("PREREG_CONFIG", str(root / "prereg.yaml"))
        return load_config()
    return _cfg
