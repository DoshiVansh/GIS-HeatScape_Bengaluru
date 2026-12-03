"""Summarize Landsat LST, calculate provisional SUHI, and export UTFVI assets."""

from __future__ import annotations

import argparse
import csv

import ee

from heatscape.config import ROOT, load_config
from heatscape.gee_analysis import (
    analysis_aoi_pair,
    asset_root,
    grid_spec,
    initialize,
    reducer_args,
)
from heatscape.gee_utils import ensure_asset_folder, grid_region, grid_transform
from heatscape.metrics import log_metric

UTFVI_BINS = (
    (0, "none", None, 0.0),
    (1, "weak", 0.0, 0.005),
    (2, "middle", 0.005, 0.010),
    (3, "strong", 0.010, 0.015),
    (4, "stronger", 0.015, 0.020),
    (5, "strongest", 0.020, None),
)


def _csv(path, rows: list[dict], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def _put_asset(image: ee.Image, asset_id: str, year: int, grid: dict, force: bool) -> None:
    try:
        ee.data.getAsset(asset_id)
        exists = True
    except ee.EEException:
        exists = False
    if exists and not force:
        print(f"Skipping existing asset {asset_id}; use --force to replace it.")
        return
    if exists:
        ee.data.deleteAsset(asset_id)
    task = ee.batch.Export.image.toAsset(
        image=image,
        description=f"utfvi_{year}",
        assetId=asset_id,
        region=grid_region(grid),
        crs=grid["crs"],
        crsTransform=grid_transform(grid),
        maxPixels=1e13,
    )
    task.start()
    print(f"Started UTFVI export {year}: {task.id}")


def _utfvi(lst: ee.Image, analysis: ee.Geometry, grid: dict) -> ee.Image:
    kelvin = lst.select("lst").add(273.15)
    mean_k = kelvin.reduceRegion(
        reducer=ee.Reducer.mean(), **reducer_args(analysis, grid)
    ).get("lst").getInfo()
    if mean_k is None:
        raise ValueError("Cannot calculate UTFVI: LST has no valid pixels in the analysis AOI")
    return kelvin.subtract(float(mean_k)).divide(float(mean_k)).rename("utfvi").float()


def _utfvi_classes(image: ee.Image, analysis: ee.Geometry, grid: dict, year: int) -> list[dict]:
    value = image.select("utfvi")
    classes = ee.Image.constant(0).toByte().where(value.gt(0), 1)
    classes = classes.where(value.gte(0.005), 2)
    classes = classes.where(value.gte(0.010), 3)
    classes = classes.where(value.gte(0.015), 4)
    classes = classes.where(value.gte(0.020), 5).rename("level").updateMask(value.mask())
    histogram = classes.reduceRegion(
        reducer=ee.Reducer.frequencyHistogram(), **reducer_args(analysis, grid)
    ).get("level").getInfo() or {}
    area_per_pixel_km2 = float(grid["pixel_size"]) ** 2 / 1_000_000
    rows = []
    for code, name, low, high in UTFVI_BINS:
        area = int(histogram.get(str(code), 0)) * area_per_pixel_km2
        rows.append(
            {
                "year": year,
                "level": code,
                "level_name": name,
                "lower_bound": "" if low is None else low,
                "upper_bound": "" if high is None else high,
                "area_km2": area,
            }
        )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, action="append", help="Only process this epoch; repeatable")
    parser.add_argument("--force", action="store_true", help="Replace existing UTFVI assets")
    parser.add_argument("--lst-only", action="store_true", help="Skip SUHI, which requires LULC assets")
    args = parser.parse_args()
    cfg = load_config()
    project = initialize(cfg)
    grid = grid_spec()
    core, analysis, ring = analysis_aoi_pair()
    root = asset_root(project, cfg)
    ensure_asset_folder(root)
    years = args.year or [int(y) for y in cfg["epochs"]]
    unknown = sorted(set(years) - {int(y) for y in cfg["epochs"]})
    if unknown:
        parser.error(f"Unknown epoch(s): {unknown}")

    summary_rows, suhi_rows, all_level_rows = [], [], []
    for year in years:
        lst = ee.Image(f"{root}/lst_{year}").select("lst")
        stats = lst.reduceRegion(
            reducer=(
                ee.Reducer.mean()
                .combine(ee.Reducer.stdDev(), sharedInputs=True)
                .combine(ee.Reducer.percentile([5, 95]), sharedInputs=True)
            ),
            **reducer_args(analysis, grid),
        ).getInfo()
        row = {
            "year": year,
            "mean_c": stats.get("lst_mean"),
            "stddev_c": stats.get("lst_stdDev"),
            "p5_c": stats.get("lst_p5"),
            "p95_c": stats.get("lst_p95"),
        }
        summary_rows.append(row)
        if row["mean_c"] is None:
            raise ValueError(f"No LST pixels found for {year}")
        if row["p5_c"] < 0 or row["p95_c"] > 70:
            print(
                f"WARNING: {year} LST p5/p95 falls outside 0–70 °C "
                f"({row['p5_c']:.2f}, {row['p95_c']:.2f}); inspect before interpreting."
            )
        for key in ("mean_c", "stddev_c", "p5_c", "p95_c"):
            metric_key = {"mean_c": "mean", "stddev_c": "std", "p5_c": "p5", "p95_c": "p95"}[key]
            log_metric(f"lst.{metric_key}_c.{year}", row[key], "Landsat C2 L2 composite; skin temperature")
        print(
            f"{year} LST: mean {row['mean_c']:.2f} °C, p5–p95 "
            f"{row['p5_c']:.2f}–{row['p95_c']:.2f} °C"
        )

        if not args.lst_only:
            lulc = ee.Image(f"{root}/lulc_{year}").select("lulc")
            dem = ee.Image(f"{root}/ancillary/dem").select("elevation")
            core_mask = ee.Image.constant(1).clip(core).mask()
            ring_mask = ee.Image.constant(1).clip(ring).mask()
            urban_mask = lulc.eq(1).And(core_mask).And(dem.mask())
            urban_elev = dem.updateMask(urban_mask).reduceRegion(
                reducer=ee.Reducer.median(), **reducer_args(analysis, grid)
            ).get("elevation").getInfo()
            if urban_elev is None:
                raise ValueError(f"No proxy built-up pixels to calculate SUHI for {year}")
            tolerance = float(cfg["lst"]["reference"]["elevation_tolerance_m"])
            elevation_match = dem.subtract(float(urban_elev)).abs().lte(tolerance)
            urban_lst = lst.updateMask(lulc.eq(1).And(core_mask).And(elevation_match)).rename("urban_lst")
            excluded = cfg["lst"]["reference"]["exclude_classes"]
            reference_mask = lulc.neq(int(excluded[0])).And(lulc.neq(int(excluded[1])))
            reference_lst = lst.updateMask(
                reference_mask.And(elevation_match).And(ring_mask)
            ).rename("reference_lst")
            suhi_stats = urban_lst.addBands(reference_lst).reduceRegion(
                reducer=ee.Reducer.mean().combine(ee.Reducer.count(), sharedInputs=True),
                **reducer_args(analysis, grid),
            ).getInfo()
            urban_mean = suhi_stats.get("urban_lst_mean")
            reference_mean = suhi_stats.get("reference_lst_mean")
            if urban_mean is None or reference_mean is None:
                raise ValueError(f"Insufficient urban/reference LST samples for SUHI {year}")
            suhi = float(urban_mean) - float(reference_mean)
            suhi_rows.append(
                {
                    "year": year,
                    "urban_mean_c": urban_mean,
                    "reference_mean_c": reference_mean,
                    "suhi_c": suhi,
                    "n_urban": suhi_stats.get("urban_lst_count"),
                    "n_reference": suhi_stats.get("reference_lst_count"),
                    "lulc_source": "provisional GHSL/index-rule map",
                }
            )
            log_metric(f"suhi.{year}", suhi, "LULC mask is provisional; analysis AOI ring may be urbanizing")
            print(f"{year} provisional SUHI: {suhi:.2f} °C")

        utfvi = _utfvi(lst, analysis, grid)
        _put_asset(utfvi, f"{root}/utfvi_{year}", year, grid, args.force)
        levels = _utfvi_classes(utfvi, analysis, grid, year)
        all_level_rows.extend(levels)
        for level in levels:
            log_metric(
                f"utfvi.area_km2.{year}.{level['level']}",
                level["area_km2"],
                level["level_name"],
            )

    _csv(ROOT / "results/tables/lst_summary.csv", summary_rows,
         ["year", "mean_c", "stddev_c", "p5_c", "p95_c"])
    if not args.lst_only:
        _csv(ROOT / "results/tables/suhi.csv", suhi_rows,
             ["year", "urban_mean_c", "reference_mean_c", "suhi_c", "n_urban", "n_reference", "lulc_source"])
    _csv(ROOT / "results/tables/utfvi_class_area.csv", all_level_rows,
         ["year", "level", "level_name", "lower_bound", "upper_bound", "area_km2"])
    print("Wrote LST/UTFVI tables; UTFVI raster tasks may still be running.")
    if not args.lst_only:
        print("Wrote suhi.csv using provisional LULC masks.")


if __name__ == "__main__":
    main()
