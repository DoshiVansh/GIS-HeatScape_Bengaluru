"""Assess each LULC map against held-out reference points only."""

from __future__ import annotations

import argparse
import json
import os

import ee
import geopandas as gpd
import numpy as np
import pandas as pd
from dotenv import load_dotenv
from shapely.geometry import mapping

from heatscape.config import ROOT, load_config
from heatscape.labels import DYNAMIC_WORLD_TO_CLASS, WORLD_COVER_TO_CLASS
from heatscape.metrics import log_metric


def _feature_collection(points: pd.DataFrame) -> ee.FeatureCollection:
    features = []
    for _, row in points.iterrows():
        features.append(
            ee.Feature(
                ee.Geometry.Point([float(row["lon"]), float(row["lat"])]),
                {"id": str(row["id"]), "class": int(row["class"])},
            )
        )
    return ee.FeatureCollection(features)


def _kappa(matrix: np.ndarray) -> float:
    total = matrix.sum()
    if total == 0:
        return float("nan")
    observed = np.trace(matrix) / total
    expected = np.dot(matrix.sum(axis=1), matrix.sum(axis=0)) / total**2
    return float((observed - expected) / (1 - expected)) if expected < 1 else float("nan")


def _manual_accuracy(year: int, cfg: dict, project: str) -> tuple[float, float]:
    split_path = ROOT / "data" / "training_points" / f"points_{year}_split.csv"
    if not split_path.is_file():
        raise FileNotFoundError(f"Missing {split_path.relative_to(ROOT)}; split points first.")
    points = pd.read_csv(split_path)
    train = points.loc[points["split"].eq("train")]
    validation = points.loc[points["split"].eq("val")].copy()
    if validation.empty:
        raise ValueError(f"No validation points in {split_path}")
    if set(train["id"].astype(str)).intersection(validation["id"].astype(str)):
        raise ValueError(f"Point ID leakage between training and validation for {year}")
    if "block" in points and set(train["block"]).intersection(validation["block"]):
        raise ValueError(f"Spatial block leakage between training and validation for {year}")
    if year == 2025 and not validation["source"].astype(str).str.lower().str.startswith("manual").all():
        raise ValueError("2025 accuracy must use independent manual validation labels")

    root = f"projects/{project}/assets/{cfg['gee']['asset_root']}"
    image = ee.Image(f"{root}/lulc_{year}").select("lulc")
    sampled = image.sampleRegions(
        collection=_feature_collection(validation),
        properties=["id", "class"],
        scale=30,
        tileScale=4,
        geometries=False,
    ).getInfo()
    rows = []
    for feature in sampled.get("features", []):
        properties = feature.get("properties", {})
        if properties.get("class") is None or properties.get("lulc") is None:
            continue
        rows.append((int(properties["class"]), int(properties["lulc"])))
    if not rows:
        raise ValueError(f"No unmasked validation pixels were sampled for {year}")

    class_codes = sorted(int(code) for code in cfg["lulc"]["classes"])
    actual = np.array([row[0] for row in rows], dtype=int)
    predicted = np.array([row[1] for row in rows], dtype=int)
    matrix = np.zeros((len(class_codes), len(class_codes)), dtype=np.int64)
    for actual_class, predicted_class in rows:
        if actual_class not in class_codes or predicted_class not in class_codes:
            raise ValueError(f"Unexpected LULC class code in validation for {year}")
        matrix[class_codes.index(actual_class), class_codes.index(predicted_class)] += 1

    total = int(matrix.sum())
    oa = float(np.trace(matrix) / total)
    kappa = _kappa(matrix)
    row_totals = matrix.sum(axis=1)
    column_totals = matrix.sum(axis=0)
    diagonal = np.diag(matrix)
    recalls = np.divide(diagonal, row_totals, out=np.full(len(class_codes), np.nan), where=row_totals > 0)
    precisions = np.divide(
        diagonal, column_totals, out=np.full(len(class_codes), np.nan), where=column_totals > 0
    )
    f1 = np.divide(
        2 * precisions * recalls,
        precisions + recalls,
        out=np.full(len(class_codes), np.nan),
        where=(precisions + recalls) > 0,
    )

    records = []
    for index, class_code in enumerate(class_codes):
        record = {
            "reference_class": class_code,
            "class_name": cfg["lulc"]["classes"][class_code],
            "reference_count": int(row_totals[index]),
            "producer_accuracy": recalls[index],
            "user_accuracy": precisions[index],
            "f1": f1[index],
            "overall_accuracy": oa,
            "kappa": kappa,
        }
        for column_index, predicted_code in enumerate(class_codes):
            record[f"predicted_{predicted_code}"] = int(matrix[index, column_index])
        records.append(record)
        class_name = cfg["lulc"]["classes"][class_code]
        log_metric(f"lulc.f1.{year}.{class_name}", float(f1[index]), f"Validation F1, n={total}")

    destination = ROOT / "results" / "tables" / f"accuracy_{year}.csv"
    destination.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(records).to_csv(destination, index=False)
    log_metric(f"lulc.oa.{year}", oa, f"Held-out validation only; n={total}")
    log_metric(f"lulc.kappa.{year}", kappa, f"Held-out validation only; n={total}")
    log_metric(f"lulc.n_validation_used.{year}", total, "Unmasked held-out points evaluated")
    print(f"{year}: overall accuracy={oa:.3f}, Kappa={kappa:.3f}, n={total}; wrote {destination.name}")
    return oa, kappa


def _agreement_2025(cfg: dict, project: str) -> None:
    aoi_path = ROOT / "data/processed/vectors/aoi_analysis.gpkg"
    aoi_frame = gpd.read_file(aoi_path, layer="aoi_analysis").to_crs("EPSG:4326")
    aoi = ee.Geometry(mapping(aoi_frame.geometry.union_all()))
    grid = json.loads((ROOT / "config/grid.json").read_text(encoding="utf-8"))
    transform = [grid["pixel_size"], 0, grid["xmin"], 0, -grid["pixel_size"], grid["ymax"]]
    root = f"projects/{project}/assets/{cfg['gee']['asset_root']}"
    lulc = ee.Image(f"{root}/lulc_2025").select("lulc")
    wc = ee.ImageCollection("ESA/WorldCover/v200").first().select("Map")
    wc_codes = list(WORLD_COVER_TO_CLASS)
    wc_values = [WORLD_COVER_TO_CLASS[code] for code in wc_codes]
    wc_class = wc.remap(wc_codes, wc_values, 0)
    dw = (
        ee.ImageCollection("GOOGLE/DYNAMICWORLD/V1")
        .filterBounds(aoi)
        .filterDate("2024-01-01", "2026-05-01")
        .select("label")
        .mode()
    )
    dw_codes = list(DYNAMIC_WORLD_TO_CLASS)
    dw_values = [DYNAMIC_WORLD_TO_CLASS[code] for code in dw_codes]
    dw_class = dw.remap(dw_codes, dw_values, 0)
    reducer_args = {
        "reducer": ee.Reducer.mean(),
        "geometry": aoi,
        "crs": grid["crs"],
        "crsTransform": transform,
        "maxPixels": 1e13,
        "tileScale": 4,
    }
    wc_mask = wc_class.gt(0).And(lulc.gt(0))
    dw_mask = dw_class.gt(0).And(lulc.gt(0))
    wc_agreement = lulc.eq(wc_class).rename("agreement").updateMask(wc_mask).reduceRegion(**reducer_args)
    dw_agreement = lulc.eq(dw_class).rename("agreement").updateMask(dw_mask).reduceRegion(**reducer_args)
    wc_value = float(wc_agreement.get("agreement").getInfo())
    dw_value = float(dw_agreement.get("agreement").getInfo())
    log_metric("lulc.agreement_worldcover_2025", wc_value, "AOI agreement with remapped ESA WorldCover 2021")
    log_metric("lulc.agreement_dynamicworld_2025", dw_value, "AOI agreement with remapped Dynamic World 2024–2026 mode")
    print(f"2025 agreement: WorldCover={wc_value:.3f}; Dynamic World={dw_value:.3f}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, action="append", help="Only assess this epoch; repeatable")
    args = parser.parse_args()
    load_dotenv()
    cfg = load_config()
    project = os.environ.get(cfg["gee"]["project_env"])
    if not project:
        raise SystemExit(f"Set {cfg['gee']['project_env']} in your local .env file.")
    ee.Initialize(project=project)
    years = args.year or [int(year) for year in cfg["epochs"]]
    unknown = sorted(set(years) - {int(year) for year in cfg["epochs"]})
    if unknown:
        parser.error(f"Unknown epoch(s): {unknown}")
    for year in years:
        oa, _ = _manual_accuracy(year, cfg, project)
        target = float(cfg["lulc"]["target_oa"])
        if oa < target:
            print(
                f"WARNING: {year} OA={oa:.3f} is below target {target:.2f}; "
                "review the confusion matrix and add/clean reference points."
            )
    if 2025 in years:
        _agreement_2025(cfg, project)


if __name__ == "__main__":
    main()
