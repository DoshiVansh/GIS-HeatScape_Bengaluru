import json

from heatscape.config import ROOT
from heatscape.raster_utils import snap_bounds


def test_snapped_grid_spec_has_consistent_dimensions_and_transform():
    grid = json.loads((ROOT / "config" / "grid.json").read_text(encoding="utf-8"))
    pixel_size = grid["pixel_size"]

    assert grid["crs"] == "EPSG:32643"
    assert grid["xmax"] - grid["xmin"] == grid["ncols"] * pixel_size
    assert grid["ymax"] - grid["ymin"] == grid["nrows"] * pixel_size
    assert grid["crs_transform"] == [
        pixel_size,
        0,
        grid["xmin"],
        0,
        -pixel_size,
        grid["ymax"],
    ]
    assert grid["grid_origin_x"] == grid["xmin"]
    assert grid["grid_origin_y"] == grid["ymax"]


def test_snap_bounds_rounds_outward_to_pixel_multiples():
    grid = snap_bounds((1, 1, 61, 61), 30)

    assert grid == {
        "xmin": 0,
        "ymin": 0,
        "xmax": 90,
        "ymax": 90,
        "ncols": 3,
        "nrows": 3,
    }
