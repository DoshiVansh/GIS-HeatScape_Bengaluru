"""Queue SRTM, WorldPop and MODIS ancillary exports."""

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
    export_native_to_asset,
    export_to_asset,
    export_to_drive,
    grid_region,
)
from heatscape.metrics import log_metric


def _aoi_geometry(path: str, layer: str) -> ee.Geometry:
    frame = gpd.read_file(ROOT / path, layer=layer).to_crs("EPSG:4326")
    geometry = frame.geometry.union_all()
    return ee.Geometry(mapping(geometry))


def _export_aligned(
    image: ee.Image,
    name: str,
    grid: dict,
    asset_folder: str,
    drive_folder: str,
    also_drive: bool,
) -> None:
    asset_id = f"{asset_folder}/{name}"
    asset_task = export_to_asset(image, asset_id, grid)
    print(f"Started Earth Engine asset export {name}: {asset_task.id} ({asset_id})")
    if also_drive:
        drive_task = export_to_drive(image, name, grid, drive_folder)
        print(f"Started optional Drive export {name}: {drive_task.id}")


def _export_dem_and_slope(
    aoi: ee.Geometry,
    grid: dict,
    asset_folder: str,
    drive_folder: str,
    also_drive: bool,
) -> None:
    dem = ee.Image("USGS/SRTMGL1_003").select("elevation").rename("elevation").clip(aoi)
    slope = ee.Terrain.slope(dem).rename("slope").clip(aoi)
    for name, image in (("dem", dem), ("slope", slope)):
        _export_aligned(image, name, grid, asset_folder, drive_folder, also_drive)


def _export_modis(
    aoi: ee.Geometry,
    grid: dict,
    cfg: dict,
    asset_folder: str,
    also_drive: bool,
) -> None:
    collection = ee.ImageCollection(cfg["ancillary"]["modis_collection"])
    for year in (2005, 2015, 2025):
        first_year, last_year = cfg["epochs"][year]["years"]

        def prepare(image: ee.Image) -> ee.Image:
            qa = image.select("QC_Day").bitwiseAnd(3)
            return (
                image.select("LST_Day_1km")
                .multiply(0.02)
                .subtract(273.15)
                .rename("lst_c")
                .updateMask(qa.lte(1))
            )

        seasonal = (
            collection.filterBounds(aoi)
            .filter(ee.Filter.calendarRange(first_year, last_year, "year"))
            .filter(ee.Filter.calendarRange(1, 4, "month"))
            .map(prepare)
        )
        count = int(seasonal.size().getInfo())
        if count == 0:
            raise RuntimeError(f"No MODIS LST scenes for {year} dry-season window")
        image = seasonal.median().resample("bilinear").clip(aoi)
        _export_aligned(
            image,
            f"modis_lst_{year}",
            grid,
            asset_folder,
            cfg["gee"]["drive_folder"],
            also_drive,
        )
        log_metric(f"modis.scene_count.{year}", count, "MOD11A2 scenes in matching Jan-Apr window")
        print(f"MODIS LST {year}: {count} scenes")


def _export_worldpop(
    aoi: ee.Geometry,
    grid: dict,
    cfg: dict,
    asset_folder: str,
    also_drive: bool,
) -> None:
    collection = ee.ImageCollection(cfg["ancillary"]["worldpop_collection"]).filterBounds(aoi)
    available = collection.aggregate_array("year").distinct().sort().getInfo()
    available_years = sorted({int(value) for value in available if value is not None})
    if not available_years:
        raise RuntimeError("WorldPop returned no year metadata for the analysis AOI")

    region = grid_region(grid)
    for target_year in cfg["ancillary"]["worldpop_target_years"]:
        selected_year = min(available_years, key=lambda value: (abs(value - target_year), value))
        image = ee.Image(
            collection.filter(ee.Filter.eq("year", selected_year)).first()
        ).select("population").rename("population").clip(aoi)
        name = f"worldpop_{target_year}"
        asset_id = f"{asset_folder}/{name}"
        task = export_native_to_asset(image, asset_id, region, scale=100)
        log_metric(
            f"worldpop.source_year.{target_year}",
            selected_year,
            f"Nearest available year from {cfg['ancillary']['worldpop_collection']}",
        )
        print(
            f"Started native-scale Earth Engine export {name}: {task.id} "
            f"(source year {selected_year}; nominal 100 m; {asset_id})"
        )
        if also_drive:
            drive_task = ee.batch.Export.image.toDrive(
                image=image.float(),
                description=name,
                folder=cfg["gee"]["drive_folder"],
                fileNamePrefix=name,
                region=region,
                scale=100,
                maxPixels=1e13,
                fileFormat="GeoTIFF",
            )
            drive_task.start()
            print(f"Started optional native-grid Drive export {name}: {drive_task.id}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-dem", action="store_true")
    parser.add_argument("--skip-modis", action="store_true")
    parser.add_argument("--skip-worldpop", action="store_true")
    parser.add_argument("--also-drive", action="store_true", help="Also create local-downloadable Drive copies")
    args = parser.parse_args()

    load_dotenv()
    cfg = load_config()
    project = os.environ.get(cfg["gee"]["project_env"])
    if not project:
        raise SystemExit(f"Set {cfg['gee']['project_env']} in your local .env file.")
    ee.Initialize(project=project)
    grid = json.loads((ROOT / "config" / "grid.json").read_text(encoding="utf-8"))
    if not grid.get("ncols") or not grid.get("nrows"):
        raise SystemExit("Grid specification is empty; run scripts/00_make_grid_spec.py first.")
    aoi = _aoi_geometry("data/processed/vectors/aoi_analysis.gpkg", "aoi_analysis")

    asset_folder = f"projects/{project}/assets/{cfg['gee']['asset_root']}/ancillary"
    ensure_asset_folder(asset_folder)
    if not args.skip_dem:
        _export_dem_and_slope(
            aoi, grid, asset_folder, cfg["gee"]["drive_folder"], args.also_drive
        )
    if not args.skip_modis:
        _export_modis(aoi, grid, cfg, asset_folder, args.also_drive)
    if not args.skip_worldpop:
        _export_worldpop(aoi, grid, cfg, asset_folder, args.also_drive)


if __name__ == "__main__":
    main()
