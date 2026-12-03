"""Pure helpers for categorical land-cover transition summaries."""

from __future__ import annotations

import numpy as np


def transition_matrix(
    earlier: np.ndarray,
    later: np.ndarray,
    *,
    n_classes: int = 5,
    nodata: int = 0,
) -> np.ndarray:
    """Return counts with reference classes as rows and later classes as columns."""
    a = np.asarray(earlier)
    b = np.asarray(later)
    if a.shape != b.shape:
        raise ValueError(f"Transition rasters must have the same shape: {a.shape} != {b.shape}")
    valid = (a != nodata) & (b != nodata)
    if not valid.any():
        return np.zeros((n_classes, n_classes), dtype=np.int64)
    a_values = a[valid].astype(np.int64)
    b_values = b[valid].astype(np.int64)
    if (
        (a_values < 1).any()
        or (a_values > n_classes).any()
        or (b_values < 1).any()
        or (b_values > n_classes).any()
    ):
        raise ValueError(f"Valid class codes must be in 1..{n_classes}; nodata={nodata}")
    flat = (a_values - 1) * n_classes + (b_values - 1)
    return np.bincount(flat, minlength=n_classes**2).reshape(n_classes, n_classes)


def histogram_area_km2(histogram: dict[int | str, int | float], pixel_size_m: float) -> dict[int, float]:
    """Convert a categorical frequency histogram to class areas in square kilometres."""
    pixel_area_km2 = float(pixel_size_m) ** 2 / 1_000_000
    result = {}
    for raw_code, raw_count in histogram.items():
        code = int(float(raw_code))
        if code == 0:
            continue
        result[code] = float(raw_count) * pixel_area_km2
    return result
