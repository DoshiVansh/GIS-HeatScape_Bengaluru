"""Unit checks for Phase 4 grid construction and class-fraction invariants."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import box

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "phase4_grid_builder", ROOT / "scripts/40_build_grid_features.py"
)
grid_builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(grid_builder)


def test_grid_clips_cells_and_assigns_wards_by_centroid():
    core = gpd.GeoDataFrame(
        {"geometry": [box(0, 0, 1000, 1000)]}, crs="EPSG:32643"
    )
    wards = gpd.GeoDataFrame(
        {"ward_id": [10, 20], "geometry": [box(0, 0, 500, 1000), box(500, 0, 1000, 1000)]},
        crs="EPSG:32643",
    )

    grid = grid_builder._make_grid(core, wards, size=500)

    assert len(grid) == 4
    assert grid["cell_id"].is_unique
    assert grid["cell_area_m2"].sum() == pytest.approx(1_000_000)
    assert set(grid["ward_id"]) == {10, 20}
    assert (grid.geometry.area - 250_000).abs().max() < 1e-6


def test_lulc_fraction_validation_accepts_complete_class_partition():
    fractions = pd.DataFrame({
        "pct_built": [0.2], "pct_tree": [0.1], "pct_vegetation": [0.3],
        "pct_water": [0.1], "pct_barren": [0.3],
    })
    assert grid_builder._valid_class_fraction(fractions.iloc[0])


def test_lulc_fraction_fixture_detects_incomplete_partition():
    fractions = [0.2, 0.1, 0.3, 0.1, 0.2]
    assert not grid_builder._valid_class_fraction(fractions)
