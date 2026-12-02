"""Raster alignment, stacking and zonal-statistic helpers (Phase 1 onward)."""

from __future__ import annotations

import math


def snap_bounds(
    bounds: tuple[float, float, float, float], pixel_size: int
) -> dict[str, int]:
    """Snap ``(xmin, ymin, xmax, ymax)`` outward to a fixed pixel grid."""
    min_x, min_y, max_x, max_y = bounds
    xmin = math.floor(min_x / pixel_size) * pixel_size
    ymin = math.floor(min_y / pixel_size) * pixel_size
    xmax = math.ceil(max_x / pixel_size) * pixel_size
    ymax = math.ceil(max_y / pixel_size) * pixel_size
    return {
        "xmin": xmin,
        "ymin": ymin,
        "xmax": xmax,
        "ymax": ymax,
        "ncols": (xmax - xmin) // pixel_size,
        "nrows": (ymax - ymin) // pixel_size,
    }
