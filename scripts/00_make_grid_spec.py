"""Create the snapped 30 m project grid from the processed analysis AOI."""

from __future__ import annotations

import argparse
import json

import geopandas as gpd

from heatscape.config import ROOT, load_config
from heatscape.raster_utils import snap_bounds


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--aoi",
        default="data/processed/vectors/aoi_analysis_utm.gpkg",
        help="Analysis AOI GeoPackage in the configured analysis CRS",
    )
    args = parser.parse_args()

    cfg = load_config()
    source = ROOT / args.aoi
    if not source.exists():
        raise SystemExit(
            f"Analysis AOI not found: {source}. Run scripts/02_fetch_vectors.py first."
        )

    aoi = gpd.read_file(source)
    analysis_crs = cfg["crs"]["analysis"]
    if aoi.crs is None:
        raise SystemExit(f"AOI has no CRS: {source}")
    if aoi.crs.to_string() != analysis_crs:
        aoi = aoi.to_crs(analysis_crs)
    if aoi.empty or aoi.geometry.is_empty.all():
        raise SystemExit(f"Analysis AOI is empty: {source}")

    pixel_size = int(cfg["pixel_size_m"])
    grid = snap_bounds(tuple(aoi.total_bounds), pixel_size)
    grid.update(
        {
            "crs": analysis_crs,
            "pixel_size": pixel_size,
            "grid_origin_x": grid["xmin"],
            "grid_origin_y": grid["ymax"],
            "crs_transform": [pixel_size, 0, grid["xmin"], 0, -pixel_size, grid["ymax"]],
            "native_grid_exceptions": ["worldpop_*.tif"],
            "aoi_path": args.aoi,
        }
    )

    destination = ROOT / "config" / "grid.json"
    temporary = destination.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(grid, indent=2) + "\n", encoding="utf-8")
    temporary.replace(destination)
    print(
        f"Grid written to {destination}: {grid['ncols']} x {grid['nrows']} pixels, "
        f"{pixel_size} m, {analysis_crs}"
    )


if __name__ == "__main__":
    main()
