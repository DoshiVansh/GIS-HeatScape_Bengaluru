"""Compute LST summaries by provisional LULC class and index correlations."""

from __future__ import annotations

import argparse
import csv

import ee
import numpy as np
import pandas as pd
from scipy import stats

from heatscape.config import ROOT, load_config
from heatscape.gee_analysis import asset_root, geometry, grid_spec, initialize, reducer_args
from heatscape.metrics import log_metric

INDEX_BANDS = ("ndvi", "ndbi", "mndwi")


def _write_csv(path, rows: list[dict], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def _as_number(values: list[float]) -> np.ndarray:
    return np.asarray(values, dtype=float)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, action="append", help="Only process this epoch; repeatable")
    parser.add_argument("--sample-size", type=int, default=5000, help="Random valid pixels per year")
    args = parser.parse_args()
    if args.sample_size < 2:
        parser.error("--sample-size must be at least 2")

    cfg = load_config()
    project = initialize(cfg)
    root = asset_root(project, cfg)
    grid = grid_spec()
    analysis = geometry("aoi_analysis")
    years = args.year or [int(y) for y in cfg["epochs"]]
    unknown = sorted(set(years) - {int(y) for y in cfg["epochs"]})
    if unknown:
        parser.error(f"Unknown epoch(s): {unknown}")

    class_rows, corr_rows = [], []
    for year in years:
        lst = ee.Image(f"{root}/lst_{year}").select("lst")
        lulc = ee.Image(f"{root}/lulc_{year}").select("lulc")
        class_means = {}
        for class_code, class_name in cfg["lulc"]["classes"].items():
            code = int(class_code)
            masked_lst = lst.updateMask(lulc.eq(code))
            values = masked_lst.reduceRegion(
                reducer=ee.Reducer.mean().combine(ee.Reducer.stdDev(), sharedInputs=True),
                **reducer_args(analysis, grid),
            ).getInfo()
            mean_c = values.get("lst_mean")
            std_c = values.get("lst_stdDev")
            count = masked_lst.reduceRegion(
                reducer=ee.Reducer.count(), **reducer_args(analysis, grid)
            ).get("lst").getInfo()
            class_means[code] = mean_c
            class_rows.append(
                {
                    "year": year,
                    "class": code,
                    "class_name": class_name,
                    "mean_lst_c": mean_c,
                    "std_lst_c": std_c,
                    "n_pixels": int(count or 0),
                    "lulc_source": "provisional GHSL/index-rule map",
                }
            )
            if mean_c is not None:
                log_metric(
                    f"lst.by_class_c.{class_name}.{year}",
                    float(mean_c),
                    "Class mask is provisional; do not interpret as independently validated",
                )

        built_mean, tree_mean = class_means.get(1), class_means.get(2)
        gap = float(built_mean) - float(tree_mean) if built_mean is not None and tree_mean is not None else None
        log_metric(f"lst.built_minus_tree_c.{year}", gap, "Uses provisional LULC classes")
        print(f"{year} proxy built-minus-tree LST gap: {gap if gap is not None else 'unavailable'} °C")

        composite = ee.Image(f"{root}/composite_{year}")
        sample_image = lst.addBands(composite.select(list(INDEX_BANDS)))
        samples = sample_image.sample(
            region=analysis,
            scale=int(grid["pixel_size"]),
            numPixels=args.sample_size,
            seed=int(cfg["seed"]),
            dropNulls=True,
            geometries=False,
            tileScale=4,
        ).getInfo().get("features", [])
        records = [feature.get("properties", {}) for feature in samples]
        frame = pd.DataFrame(records)
        if frame.empty:
            raise ValueError(f"No valid LST/index sample points returned for {year}")
        sample_path = ROOT / "results" / "tables" / f"corr_sample_{year}.csv"
        sample_path.parent.mkdir(parents=True, exist_ok=True)
        frame.to_csv(sample_path, index=False)

        lst_values = _as_number(frame["lst"].tolist())
        for band in INDEX_BANDS:
            x_values = _as_number(frame[band].tolist())
            finite = np.isfinite(lst_values) & np.isfinite(x_values)
            x, y = x_values[finite], lst_values[finite]
            pearson = stats.pearsonr(x, y) if len(x) >= 2 and np.std(x) and np.std(y) else None
            spearman = stats.spearmanr(x, y) if len(x) >= 2 else None
            slope = stats.linregress(x, y).slope if len(x) >= 2 and np.std(x) else None
            row = {
                "year": year,
                "pair": f"lst_{band}",
                "pearson_r": float(pearson.statistic) if pearson else "",
                "pearson_p": float(pearson.pvalue) if pearson else "",
                "spearman_rho": float(spearman.statistic) if spearman else "",
                "spearman_p": float(spearman.pvalue) if spearman else "",
                "slope_c_per_index": float(slope) if slope is not None else "",
                "n": int(len(x)),
            }
            corr_rows.append(row)
            if pearson:
                log_metric(f"corr.lst_{band}.{year}", float(pearson.statistic), f"Seeded sample, n={len(x)}")
            print(f"{year} LST-{band}: n={len(x)}, Pearson r={row['pearson_r']}")

    _write_csv(
        ROOT / "results/tables/lst_by_class.csv",
        class_rows,
        ["year", "class", "class_name", "mean_lst_c", "std_lst_c", "n_pixels", "lulc_source"],
    )
    _write_csv(
        ROOT / "results/tables/correlations.csv",
        corr_rows,
        ["year", "pair", "pearson_r", "pearson_p", "spearman_rho", "spearman_p", "slope_c_per_index", "n"],
    )
    print("Wrote lst_by_class.csv, correlations.csv and corr_sample_YYYY.csv files.")


if __name__ == "__main__":
    main()
