"""Persist analysis metrics as JSON."""

import json
from typing import Any

from .config import p


def log_metric(key: str, value: Any, note: str = "") -> None:
    """Add or replace one metric entry in results/metrics.json."""
    path = p("results", "metrics.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    data[key] = {"value": value, "note": note}
    path.write_text(json.dumps(data, indent=2, default=float) + "\n", encoding="utf-8")
