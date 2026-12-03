"""Array helpers for LST and surface urban heat-island metrics."""

from __future__ import annotations

import numpy as np


def utfvi(lst_c: np.ndarray) -> np.ndarray:
    """Calculate UTFVI from Celsius LST using scene-wide mean Kelvin LST."""
    values = np.asarray(lst_c, dtype=float)
    kelvin = values + 273.15
    mean_kelvin = np.nanmean(kelvin)
    if not np.isfinite(mean_kelvin) or mean_kelvin <= 0:
        raise ValueError("UTFVI requires at least one valid positive Kelvin temperature")
    return (kelvin - mean_kelvin) / mean_kelvin


def suhi(
    lst_c: np.ndarray,
    lulc: np.ndarray,
    core_mask: np.ndarray,
    ring_mask: np.ndarray,
    *,
    dem_m: np.ndarray | None = None,
    elevation_tolerance_m: float | None = None,
    excluded_reference_classes: tuple[int, ...] = (1, 4),
) -> dict[str, float | int]:
    """Calculate mean built-up core minus non-built/non-water ring LST.

    `lulc` may be a provisional proxy classification. Callers should preserve
    that caveat in result metadata when manual reference labels are absent.
    """
    temperature = np.asarray(lst_c, dtype=float)
    classes = np.asarray(lulc)
    core = np.asarray(core_mask, dtype=bool)
    ring = np.asarray(ring_mask, dtype=bool)
    if not (temperature.shape == classes.shape == core.shape == ring.shape):
        raise ValueError("LST, LULC and AOI masks must have matching shapes")
    valid = np.isfinite(temperature)
    urban = valid & core & (classes == 1)
    reference = valid & ring & ~np.isin(classes, excluded_reference_classes)

    if dem_m is not None and elevation_tolerance_m is not None:
        elevation = np.asarray(dem_m, dtype=float)
        if elevation.shape != temperature.shape:
            raise ValueError("DEM shape must match LST")
        urban &= np.isfinite(elevation)
        reference &= np.isfinite(elevation)
        if not urban.any():
            raise ValueError("No valid built-up core pixels available for SUHI")
        median_urban_elevation = float(np.nanmedian(elevation[urban]))
        elevation_match = np.abs(elevation - median_urban_elevation) <= elevation_tolerance_m
        urban &= elevation_match
        reference &= elevation_match

    if not urban.any() or not reference.any():
        raise ValueError("SUHI requires valid urban-core and reference-ring pixels")
    urban_mean = float(np.mean(temperature[urban]))
    reference_mean = float(np.mean(temperature[reference]))
    return {
        "urban_mean_c": urban_mean,
        "reference_mean_c": reference_mean,
        "suhi_c": urban_mean - reference_mean,
        "n_urban": int(urban.sum()),
        "n_reference": int(reference.sum()),
    }
