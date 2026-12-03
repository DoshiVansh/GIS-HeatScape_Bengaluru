"""Summarize class areas/transitions and export Earth Engine change maps."""

from __future__ import annotations

import argparse
import csv
import json
import os

import ee
import pandas as pd
from dotenv import load_dotenv

from heatscape.config import ROOT, load_config
from heatscape.gee_utils import ensure_asset_folder, grid_region, grid_transform
from heatscape.metrics import log_metric

PAIRS = ((1995, 2005), (2005, 2015), (2015, 2025), (1995, 2025))


def _histogram(image: ee.Image, band: str, grid: dict) -> dict[int, int]:
    result = image.reduceRegion(
        reducer=ee.Reducer.frequencyHistogram(),
        geometry=grid_region(grid),
        crs=grid["crs"],
        crsTransform=grid_transform(grid),
        maxPixels=1e13,
        tileScale=4,
    ).get(band).getInfo()
    return {int(float(key)): int(value) for key, value in (result or {}).items()}


def _get_image(root: str, year: int) -> ee.Image:
    return ee.Image(f"{root}/lulc_{year}").select("lulc").toByte()


def _write_area_table(
    class_counts: dict[int, dict[int, int]],
    cfg: dict,
    pixel_area_km2: float,
) -> dict[int, dict[int, float]]:
    class_codes = sorted(int(code) for code in cfg["lulc"]["classes"])
    years = sorted(class_counts)
    areas = {
        year: {code: class_counts[year].get(code, 0) * pixel_area_km2 for code in class_codes}
        for year in years
    }
    rows = []
    previous_year = None
    for year in years:
        valid_count = sum(class_counts[year].get(code, 0) for code in class_codes)
        valid_area = valid_count * pixel_area_km2
        if valid_count == 0:
            raise ValueError(f"LULC {year} has no valid classified pixels")
        for code in class_codes:
            count = class_counts[year].get(code, 0)
            area = areas[year][code]
            previous_area = areas[previous_year][code] if previous_year else None
            delta_years = year - previous_year if previous_year else None
            rows.append(
                {
                    "year": year,
                    "class": code,
                    "class_name": cfg["lulc"]["classes"][code],
                    "pixel_count": count,
                    "area_km2": area,
                    "percent_valid_area": area / valid_area * 100,
                    "annual_rate_km2_per_year": (
                        (area - previous_area) / delta_years if previous_year else ""
                    ),
                    "valid_area_km2": valid_area,
                }
            )
        if abs(sum(areas[year].values()) - valid_area) > pixel_area_km2:
            raise AssertionError(f"Class areas for {year} do not sum to valid classified area")
        log_metric(f"lulc.valid_area_km2.{year}", valid_area, "Area with valid class code 1..5")
        for code in class_codes:
            log_metric(f"area_km2.{code}.{year}", areas[year][code], cfg["lulc"]["classes"][code])
        previous_year = year

    destination = ROOT / "results" / "tables" / "area_by_class.csv"
    destination.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(destination, index=False)
    return areas


def _transition_rows(
    histogram: dict[int, int], cfg: dict, pixel_area_km2: float
) -> list[dict]:
    class_codes = sorted(int(code) for code in cfg["lulc"]["classes"])
    rows = []
    for source in class_codes:
        for target in class_codes:
            encoded = source * 10 + target
            count = histogram.get(encoded, 0)
            rows.append(
                {
                    "from_class": source,
                    "from_name": cfg["lulc"]["classes"][source],
                    "to_class": target,
                    "to_name": cfg["lulc"]["classes"][target],
                    "pixel_count": count,
                    "area_km2": count * pixel_area_km2,
                }
            )
    return rows


def _export_change_asset(
    change: ee.Image,
    asset_id: str,
    grid: dict,
    *,
    force: bool,
) -> str:
    try:
        ee.data.getAsset(asset_id)
        exists = True
    except ee.EEException:
        exists = False
    if exists and not force:
        print(f"Skipping existing change asset {asset_id}; use --force to replace it.")
        return "existing"
    if exists:
        ee.data.deleteAsset(asset_id)
    task = ee.batch.Export.image.toAsset(
        image=change.toUint8(),
        description=asset_id.rsplit("/", 1)[-1],
        assetId=asset_id,
        region=grid_region(grid),
        crs=grid["crs"],
        crsTransform=grid_transform(grid),
        maxPixels=1e13,
    )
    task.start()
    print(f"Started change raster export {asset_id}: {task.id}")
    return task.id


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-raster-exports", action="store_true", help="Write tables only")
    parser.add_argument("--force", action="store_true", help="Replace existing change assets")
    args = parser.parse_args()

    load_dotenv()
    cfg = load_config()
    project = os.environ.get(cfg["gee"]["project_env"])
    if not project:
        raise SystemExit(f"Set {cfg['gee']['project_env']} in your local .env file.")
    ee.Initialize(project=project)
    grid = json.loads((ROOT / "config" / "grid.json").read_text(encoding="utf-8"))
    root = f"projects/{project}/assets/{cfg['gee']['asset_root']}"
    pixel_area_km2 = float(grid["pixel_size"]) ** 2 / 1_000_000
    class_counts = {
        year: _histogram(_get_image(root, year), "lulc", grid)
        for year in sorted(int(value) for value in cfg["epochs"])
    }
    areas = _write_area_table(class_counts, cfg, pixel_area_km2)
    all_transitions: dict[tuple[int, int], dict[int, int]] = {}
    ensure_asset_folder(root)

    for earlier_year, later_year in PAIRS:
        earlier = _get_image(root, earlier_year)
        later = _get_image(root, later_year)
        valid = earlier.mask().And(later.mask()).And(earlier.gt(0)).And(later.gt(0))
        encoded = earlier.multiply(10).add(later).rename("transition").updateMask(valid).toByte()
        histogram = _histogram(encoded, "transition", grid)
        all_transitions[(earlier_year, later_year)] = histogram
        rows = _transition_rows(histogram, cfg, pixel_area_km2)
        path = ROOT / "results" / "tables" / f"transition_{earlier_year}_{later_year}.csv"
        path.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(rows).to_csv(path, index=False)

        ranked = sorted(rows, key=lambda row: row["pixel_count"], reverse=True)
        log_metric(
            f"change.top3_transitions.{earlier_year}_{later_year}",
            [
                {
                    "from": row["from_name"],
                    "to": row["to_name"],
                    "area_km2": row["area_km2"],
                }
                for row in ranked[:3]
            ],
            "Top transitions by area",
        )
        if not args.no_raster_exports:
            asset_id = f"{root}/change_{earlier_year}_{later_year}"
            _export_change_asset(encoded, asset_id, grid, force=args.force)

    long_start, long_end = 1995, 2025
    long_hist = all_transitions[(long_start, long_end)]
    built_gain = areas[long_end][1] - areas[long_start][1]
    source_codes = {2: "tree", 3: "crop_grass_shrub", 4: "water", 5: "barren"}
    gross_by_source = {}
    for source, name in source_codes.items():
        area = long_hist.get(source * 10 + 1, 0) * pixel_area_km2
        gross_by_source[name] = area
        log_metric(
            f"change.to_built_from_{name}_km2.{long_start}_{long_end}",
            area,
            "Gross area transitioning into built-up",
        )
    veg_gain = gross_by_source["tree"] + gross_by_source["crop_grass_shrub"]
    log_metric(
        f"change.built_gain_km2.{long_start}_{long_end}",
        built_gain,
        "Net built-up area change across the period",
    )
    log_metric(
        f"change.veg_to_built_km2.{long_start}_{long_end}",
        veg_gain,
        "Gross tree and crop/grass/shrub area transitioning to built-up",
    )
    total_gross = sum(gross_by_source.values())
    with (ROOT / "results/tables/what_became_built_1995_2025.csv").open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=["source_class", "area_km2", "share_percent"])
        writer.writeheader()
        for name, area in gross_by_source.items():
            writer.writerow(
                {
                    "source_class": name,
                    "area_km2": area,
                    "share_percent": area / total_gross * 100 if total_gross else 0,
                }
            )
    print("Wrote area_by_class.csv, four transition tables and 1995–2025 built-up transition breakdown.")


if __name__ == "__main__":
    main()
