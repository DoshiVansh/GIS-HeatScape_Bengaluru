"""Queue Landsat composites and LST exports for all configured epochs."""

from __future__ import annotations

import argparse
import json
import os

import ee
import geopandas as gpd
from dotenv import load_dotenv
from shapely.geometry import mapping

from heatscape.config import ROOT, load_config
from heatscape.gee_utils import (
    ensure_asset_folder,
    epoch_composite,
    export_to_asset,
    export_to_drive,
    missing_fraction,
)
from heatscape.metrics import log_metric


def _aoi_geometry(path: str, layer: str, target_crs: str) -> ee.Geometry:
    frame = gpd.read_file(ROOT / path, layer=layer)
    if frame.empty:
        raise ValueError(f"AOI layer is empty: {path} ({layer})")
    geometry = frame.to_crs(target_crs).geometry.union_all()
    geometry = gpd.GeoSeries([geometry], crs=target_crs).to_crs("EPSG:4326").iloc[0]
    return ee.Geometry(mapping(geometry))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, action="append", help="Only export this epoch (repeatable)")
    parser.add_argument(
        "--also-drive",
        action="store_true",
        help="Make optional GeoTIFF copies in Drive (assets remain the source of truth)",
    )
    args = parser.parse_args()

    load_dotenv()
    cfg = load_config()
    project = os.environ.get(cfg["gee"]["project_env"])
    if not project:
        raise SystemExit(f"Set {cfg['gee']['project_env']} in your local .env file.")
    ee.Initialize(project=project)

    grid_path = ROOT / "config" / "grid.json"
    grid = json.loads(grid_path.read_text(encoding="utf-8"))
    if not grid.get("ncols") or not grid.get("nrows"):
        raise SystemExit("Grid specification is empty; run scripts/00_make_grid_spec.py first.")
    aoi = _aoi_geometry("data/processed/vectors/aoi_analysis.gpkg", "aoi_analysis", "EPSG:4326")
    selected_years = set(args.year or cfg["epochs"].keys())
    unknown = selected_years - set(cfg["epochs"])
    if unknown:
        raise SystemExit(f"Unknown epoch(s): {sorted(unknown)}")

    asset_folder = f"projects/{project}/assets/{cfg['gee']['asset_root']}"
    ensure_asset_folder(asset_folder)

    for year, epoch_cfg in cfg["epochs"].items():
        if year not in selected_years:
            continue
        composite, lst, count = epoch_composite(
            epoch_cfg, cfg["season"]["months"], aoi, cfg
        )
        scene_count = int(count.getInfo())
        if scene_count == 0:
            raise RuntimeError(f"No Landsat scenes found for {year}; refusing empty exports.")

        masked = float(missing_fraction(composite, aoi, grid).getInfo())
        lst_stats = lst.reduceRegion(
            reducer=ee.Reducer.percentile([2, 98]).combine(
                reducer2=ee.Reducer.minMax(), sharedInputs=True
            ),
            geometry=aoi,
            crs=grid["crs"],
            crsTransform=[
                grid["pixel_size"], 0, grid["xmin"], 0, -grid["pixel_size"], grid["ymax"]
            ],
            maxPixels=1e13,
            tileScale=4,
        ).getInfo()
        if not lst_stats or lst_stats.get("lst_p2") is None:
            raise RuntimeError(f"LST has no valid pixels for {year}; refusing empty exports.")
        p2, p98 = float(lst_stats["lst_p2"]), float(lst_stats["lst_p98"])
        minimum, maximum = float(lst_stats["lst_min"]), float(lst_stats["lst_max"])
        log_metric(f"scene_count.{year}", scene_count, "Post-filter Landsat scenes in Jan-Apr window")
        log_metric(f"masked_fraction.{year}", masked, "Missing fraction across composite bands and AOI")
        log_metric(f"lst.p2_c.{year}", p2, "Pre-export Landsat LST percentile")
        log_metric(f"lst.p98_c.{year}", p98, "Pre-export Landsat LST percentile")
        log_metric(f"lst.min_c.{year}", minimum, "Pre-export Landsat LST minimum")
        log_metric(f"lst.max_c.{year}", maximum, "Pre-export Landsat LST maximum")
        print(
            f"Epoch {year}: {scene_count} scenes; missing {masked:.2%}; "
            f"LST p2–p98 {p2:.1f}–{p98:.1f} °C; min/max {minimum:.1f}/{maximum:.1f} °C"
        )
        if masked >= 0.10:
            print(f"WARNING: {year} missing fraction is at least 10%; review Phase 1 fallback R-02.")
        if p2 < 20 or p98 > 50 or minimum < 0 or maximum > 70:
            print(f"WARNING: {year} LST is outside the plan's expected QA range; inspect before use.")

        for name, image in ((f"composite_{year}", composite), (f"lst_{year}", lst)):
            asset_id = f"{asset_folder}/{name}"
            asset_task = export_to_asset(image, asset_id, grid)
            print(f"Started Earth Engine asset export {name}: {asset_task.id} ({asset_id})")
            if args.also_drive:
                drive_task = export_to_drive(image, name, grid, cfg["gee"]["drive_folder"])
                print(f"Started optional Drive export {name}: {drive_task.id}")


if __name__ == "__main__":
    main()
