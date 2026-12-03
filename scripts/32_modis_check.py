"""Compare Landsat LST composites with season-matched native-grid MODIS LST."""

from __future__ import annotations

import argparse
import csv

import ee
import numpy as np
from scipy import stats

from heatscape.config import ROOT, load_config
from heatscape.gee_analysis import asset_root, geometry, initialize
from heatscape.metrics import log_metric


def _write(path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    columns = ["year", "pearson_r", "bias_landsat_minus_modis_c", "rmse_c", "n_cells", "status"]
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, action="append", help="Compare only this epoch; repeatable")
    args = parser.parse_args()
    cfg = load_config()
    project = initialize(cfg)
    root = asset_root(project, cfg)
    analysis = geometry("aoi_analysis")
    years = args.year or [2005, 2015, 2025]
    unknown = sorted(set(years) - {2005, 2015, 2025})
    if unknown:
        parser.error(f"MODIS comparison is planned for 2005, 2015 and 2025 only; got {unknown}")

    rows = []
    for year in years:
        first_year, last_year = cfg["epochs"][year]["years"]
        collection = (
            ee.ImageCollection(cfg["ancillary"]["modis_collection"])
            .filterBounds(analysis)
            .filter(ee.Filter.calendarRange(first_year, last_year, "year"))
            .filter(ee.Filter.calendarRange(1, 4, "month"))
        )

        def prepare(image: ee.Image) -> ee.Image:
            qa = image.select("QC_Day").bitwiseAnd(3)
            return (
                image.select("LST_Day_1km")
                .multiply(0.02)
                .subtract(273.15)
                .rename("modis_c")
                .updateMask(qa.lte(1))
            )

        modis_collection = collection.map(prepare)
        if int(modis_collection.size().getInfo()) == 0:
            raise ValueError(f"No MODIS daytime LST scenes in the {year} season window")
        # ImageCollection.mean() can carry a coarse default projection. Keep
        # the native MODIS grid from a source image for aggregation/sampling.
        native_projection = ee.Image(collection.first()).select("LST_Day_1km").projection()
        modis = (
            modis_collection.mean()
            .select("modis_c")
            .setDefaultProjection(native_projection)
        )
        landsat = ee.Image(f"{root}/lst_{year}").select("lst")
        valid_fraction = (
            landsat.mask()
            .reduceResolution(reducer=ee.Reducer.mean(), maxPixels=4096)
            .reproject(native_projection)
            .rename("valid_fraction")
        )
        landsat_1km = (
            landsat.reduceResolution(reducer=ee.Reducer.mean(), maxPixels=4096)
            .reproject(native_projection)
            .updateMask(valid_fraction.gte(float(cfg["lst"]["min_valid_fraction_cell"])))
            .rename("landsat_c")
        )
        paired = landsat_1km.addBands(modis).sample(
            region=analysis,
            projection=native_projection,
            scale=1000,
            numPixels=5000,
            seed=int(cfg["seed"]),
            dropNulls=True,
            geometries=False,
            tileScale=4,
        ).getInfo().get("features", [])
        values = [feature.get("properties", {}) for feature in paired]
        landsat_values = np.asarray([v["landsat_c"] for v in values], dtype=float)
        modis_values = np.asarray([v["modis_c"] for v in values], dtype=float)
        if len(landsat_values) < 3:
            raise ValueError(f"Only {len(landsat_values)} paired MODIS cells available for {year}")
        correlation = float(stats.pearsonr(landsat_values, modis_values).statistic)
        difference = landsat_values - modis_values
        bias = float(np.mean(difference))
        rmse = float(np.sqrt(np.mean(np.square(difference))))
        row = {
            "year": year,
            "pearson_r": correlation,
            "bias_landsat_minus_modis_c": bias,
            "rmse_c": rmse,
            "n_cells": int(len(difference)),
            "status": "computed; different sensors, resolutions, and overpass times",
        }
        rows.append(row)
        log_metric(f"modis.r.{year}", correlation, f"Native MODIS grid, paired cells n={len(difference)}")
        log_metric(f"modis.bias_c.{year}", bias, "Landsat minus MODIS daytime LST")
        log_metric(f"modis.rmse_c.{year}", rmse, "Landsat versus MODIS daytime LST")
        print(f"{year}: r={correlation:.3f}, bias={bias:.2f} °C, RMSE={rmse:.2f} °C, n={len(difference)}")

    _write(ROOT / "results/tables/modis_check.csv", rows)
    print("Wrote results/tables/modis_check.csv; 1995 is unavailable because MODIS began later.")


if __name__ == "__main__":
    main()
