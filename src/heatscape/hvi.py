"""Reproducible Heat Vulnerability Index calculations."""

from __future__ import annotations

import numpy as np
import pandas as pd


def minmax(values: pd.Series) -> pd.Series:
    """Normalize a numeric component to [0, 1]; a constant field maps to 0.5."""
    values = pd.to_numeric(values, errors="coerce").astype(float)
    low, high = values.min(), values.max()
    if not np.isfinite(low) or not np.isfinite(high):
        raise ValueError("Cannot normalize a component with no finite values")
    if np.isclose(high, low):
        return pd.Series(0.5, index=values.index, dtype=float)
    return (values - low) / (high - low)


def add_hvi_components(frame: pd.DataFrame) -> pd.DataFrame:
    """Attach normalized E/S/A values and their inverse-capacity components."""
    result = frame.copy()
    result["E"] = minmax(result["exposure"])
    result["S"] = minmax(result["sensitivity"])
    result["A"] = minmax(result["adaptive"])
    return result


def hvi(frame: pd.DataFrame, weights=(1, 1, 1)) -> pd.Series:
    """Combine normalized exposure, sensitivity, and inverse adaptive capacity."""
    if len(weights) != 3 or any(float(weight) < 0 for weight in weights) or sum(weights) <= 0:
        raise ValueError("HVI requires three non-negative weights with a positive sum")
    e, s, a = (frame[name] for name in ("E", "S", "A"))
    return (weights[0] * e + weights[1] * s + weights[2] * (1 - a)) / sum(weights)
