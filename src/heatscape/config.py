"""Load project configuration and resolve repository paths."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def load_config() -> dict:
    """Load the single source of project configuration."""
    with (ROOT / "config" / "config.yaml").open(encoding="utf-8") as stream:
        return yaml.safe_load(stream)


def p(*parts: str) -> Path:
    """Return a path rooted at the repository, e.g. p('data', 'raw')."""
    return ROOT.joinpath(*parts)
