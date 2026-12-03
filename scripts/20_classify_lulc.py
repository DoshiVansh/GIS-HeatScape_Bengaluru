"""Prepare stable 2025 auto-labels and classify Phase 2 epochs in Earth Engine."""

from __future__ import annotations

import argparse
import json
import os
from datetime import date

import ee
import geopandas as gpd
import pandas as pd
from dotenv import load_dotenv
from shapely.geometry import mapping

from heatscape.config import ROOT, load_config
from heatscape.gee_utils import ensure_asset_folder, grid_region, grid_transform
from heatscape.labels import DYNAMIC_WORLD_TO_CLASS, WORLD_COVER_TO_CLASS
from heatscape.metrics import log_metric


def _initialize_ee(cfg: dict) -> str:
    load_dotenv()
    project = os.environ.get(cfg["gee"]["project_env"])
    if not project:
        raise SystemExit(f"Set {cfg['gee']['project_env']} in your local .env file.")
    ee.Initialize(project=project)
    return project


def _aoi_geometry(cfg: dict) -> ee.Geometry:
    path = ROOT / "data/processed/vectors/aoi_analysis.gpkg"
    frame = gpd.read_file(path, layer="aoi_analysis").to_crs("EPSG:4326")
    if frame.empty:
        raise ValueError(f"Analysis AOI is empty: {path}")
    return ee.Geometry(mapping(frame.geometry.union_all()))


def _remap(image: ee.Image, mapping_table: dict[int, int], source_band: str) -> ee.Image:
    source_codes = list(mapping_table)
    target_codes = [mapping_table[code] for code in source_codes]
    return image.select(source_band).remap(source_codes, target_codes, 0).rename("class").toByte()


def prepare_2025_auto_points(cfg: dict) -> Path:
    """Sample agreed, interior WorldCover/Dynamic World pixels and save CSV locally."""
    project = _initialize_ee(cfg)
    aoi = _aoi_geometry(cfg)
    worldcover_raw = ee.ImageCollection("ESA/WorldCover/v200").first().select("Map")
    worldcover = _remap(worldcover_raw, WORLD_COVER_TO_CLASS, "Map")
    dynamic_world = (
        ee.ImageCollection("GOOGLE/DYNAMICWORLD/V1")
        .filterBounds(aoi)
        .filterDate("2024-01-01", "2026-05-01")
        .select("label")
        .mode()
    )
    dynamic_class = _remap(dynamic_world, DYNAMIC_WORLD_TO_CLASS, "label")

    agreement = worldcover.eq(dynamic_class).And(worldcover.gt(0))
    stable = worldcover.updateMask(agreement).rename("class")

    eroded_core = ee.Image(0).toByte()
    for class_code in (1, 2, 4):
        agreed_class = worldcover.eq(class_code).And(dynamic_class.eq(class_code)).unmask(0)
        class_core = agreed_class.focalMin(radius=1, kernelType="square", units="pixels")
        eroded_core = eroded_core.Or(class_core)
    non_eroded_classes = stable.eq(3).Or(stable.eq(5))
    stable = stable.updateMask(eroded_core.Or(non_eroded_classes)).rename("class")

    class_codes = sorted(int(code) for code in cfg["lulc"]["classes"])
    n_per_class = int(cfg["lulc"]["auto_points_per_class"])
    sampled = stable.stratifiedSample(
        numPoints=n_per_class,
        classBand="class",
        region=aoi,
        scale=30,
        classValues=class_codes,
        classPoints=[n_per_class] * len(class_codes),
        seed=int(cfg["seed"]),
        geometries=True,
        tileScale=4,
    )
    info = sampled.getInfo()
    records = []
    for index, feature in enumerate(info.get("features", []), start=1):
        props = feature.get("properties", {})
        coordinates = feature.get("geometry", {}).get("coordinates")
        if not coordinates or props.get("class") is None:
            continue
        records.append(
            {
                "id": f"2025_A{index:05d}",
                "year": 2025,
                "class": int(props["class"]),
                "lon": float(coordinates[0]),
                "lat": float(coordinates[1]),
                "split": "",
                "source": "worldcover_dynamicworld_stable",
                "annotator": "EarthEngine-auto",
                "verified_years": "2025",
            }
        )
    points = pd.DataFrame(records)
    if points.empty:
        raise RuntimeError("Earth Engine returned no stable 2025 auto-label points")
    counts = points["class"].value_counts().reindex(class_codes, fill_value=0)
    minimum = int(cfg["lulc"]["min_points_per_class"])
    if counts.lt(minimum).any():
        raise RuntimeError(
            "Stable WorldCover/Dynamic World sample did not meet the per-class "
            f"minimum of {minimum}: {counts.to_dict()}. Check class remapping and "
            "the study-area label availability before continuing."
        )
    destination = ROOT / "data" / "training_points" / "points_2025_train_auto.csv"
    destination.parent.mkdir(parents=True, exist_ok=True)
    points.to_csv(destination, index=False)
    for class_code in class_codes:
        count = int(counts[class_code])
        log_metric(f"n_auto_train.2025.{class_code}", count, "Stable WorldCover/Dynamic World points")
        print(f"2025 auto labels: class {class_code} = {count}")
    print(f"Saved {len(points)} points to {destination.relative_to(ROOT)} (project {project}).")
    return destination


def _feature_collection(points: pd.DataFrame) -> ee.FeatureCollection:
    features = []
    for _, row in points.iterrows():
        properties = {
            "id": str(row["id"]),
            "class": int(row["class"]),
        }
        features.append(
            ee.Feature(
                ee.Geometry.Point([float(row["lon"]), float(row["lat"])]), properties
            )
        )
    return ee.FeatureCollection(features)


def _asset_exists(asset_id: str) -> bool:
    try:
        ee.data.getAsset(asset_id)
    except ee.EEException:
        return False
    return True


def _classify_year(
    year: int,
    cfg: dict,
    project: str,
    grid: dict,
    *,
    also_drive: bool,
    force: bool,
) -> None:
    point_path = ROOT / "data" / "training_points" / f"points_{year}_split.csv"
    if not point_path.is_file():
        raise FileNotFoundError(
            f"Missing {point_path.relative_to(ROOT)}. Digitize labels and run "
            "scripts/10_split_points.py first; see data/training_points/PROTOCOL.md."
        )
    points = pd.read_csv(point_path)
    train_points = points.loc[points["split"].eq("train")].copy()
    if train_points.empty:
        raise ValueError(f"No training points marked split=train in {point_path}")

    class_codes = sorted(int(code) for code in cfg["lulc"]["classes"])
    class_minimum = int(cfg["lulc"]["min_points_per_class"])
    train_counts = train_points["class"].value_counts().reindex(class_codes, fill_value=0)
    if train_counts.lt(class_minimum).any():
        raise ValueError(
            f"Insufficient training points for {year}: {train_counts.to_dict()}; "
            f"need at least {class_minimum} per class."
        )

    asset_root = f"projects/{project}/assets/{cfg['gee']['asset_root']}"
    asset_id = f"{asset_root}/lulc_{year}"
    if _asset_exists(asset_id) and not force:
        print(f"Skipping existing asset {asset_id}; use --force to replace it.")
        return

    composite = ee.Image(f"{asset_root}/composite_{year}").select(cfg["lulc"]["bands"])
    train_features = composite.sampleRegions(
        collection=_feature_collection(train_points),
        properties=["id", "class"],
        scale=30,
        tileScale=4,
        geometries=False,
    )
    sampled_count = int(train_features.size().getInfo())
    sampled_histogram = train_features.aggregate_histogram("class").getInfo()
    sampled_counts = {int(key): int(value) for key, value in sampled_histogram.items()}
    low_classes = {
        code: sampled_counts.get(code, 0)
        for code in class_codes
        if sampled_counts.get(code, 0) < class_minimum
    }
    if low_classes:
        raise ValueError(
            f"Too few unmasked composite samples for {year}: {low_classes}. "
            "Move the affected points away from masked pixels and rerun the split."
        )

    classifier = ee.Classifier.smileRandomForest(
        numberOfTrees=int(cfg["lulc"]["rf_trees"]),
        seed=int(cfg["seed"]),
    ).train(
        features=train_features,
        classProperty="class",
        inputProperties=cfg["lulc"]["bands"],
    )
    classified = composite.classify(classifier).rename("lulc").toByte()
    radius = int(cfg["lulc"].get("smooth_majority_kernel_px", 0))
    if radius > 0:
        classified = classified.focalMode(
            radius=radius, kernelType="square", units="pixels"
        ).rename("lulc").toByte().updateMask(composite.mask().reduce(ee.Reducer.min()))

    if force and _asset_exists(asset_id):
        ee.data.deleteAsset(asset_id)
    ensure_asset_folder(asset_root)
    task = ee.batch.Export.image.toAsset(
        image=classified,
        description=f"lulc_{year}",
        assetId=asset_id,
        region=grid_region(grid),
        crs=grid["crs"],
        crsTransform=grid_transform(grid),
        maxPixels=1e13,
    )
    task.start()
    explanation = classifier.explain().getInfo()
    importance_path = ROOT / "results" / "tables" / f"rf_lulc_importance_{year}.json"
    importance_path.parent.mkdir(parents=True, exist_ok=True)
    importance_path.write_text(
        json.dumps(
            {
                "year": year,
                "bands": cfg["lulc"]["bands"],
                "training_point_count": sampled_count,
                "training_class_counts": sampled_counts,
                "classifier": explanation,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    for class_code in class_codes:
        log_metric(
            f"n_train_used.{year}.{class_code}",
            sampled_counts.get(class_code, 0),
            "Unmasked points sampled from the composite and used by the RF",
        )
    print(f"Started LULC export {asset_id}: {task.id}; training samples={sampled_count}.")
    if also_drive:
        drive = ee.batch.Export.image.toDrive(
            image=classified,
            description=f"lulc_{year}",
            folder=cfg["gee"]["drive_folder"],
            fileNamePrefix=f"lulc_{year}",
            region=grid_region(grid),
            crs=grid["crs"],
            crsTransform=grid_transform(grid),
            maxPixels=1e13,
            fileFormat="GeoTIFF",
        )
        drive.start()
        print(f"Started optional Drive export lulc_{year}: {drive.id}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--prepare-2025-auto",
        action="store_true",
        help="Only generate stable WorldCover/Dynamic World training points for 2025",
    )
    parser.add_argument("--year", type=int, action="append", help="Only process this epoch; repeatable")
    parser.add_argument("--also-drive", action="store_true", help="Also export classification GeoTIFFs to Drive")
    parser.add_argument("--force", action="store_true", help="Delete and replace existing LULC assets")
    args = parser.parse_args()
    cfg = load_config()
    if args.prepare_2025_auto:
        if args.year or args.also_drive or args.force:
            parser.error("--prepare-2025-auto cannot be combined with classification options")
        prepare_2025_auto_points(cfg)
        return

    project = _initialize_ee(cfg)
    grid_path = ROOT / "config" / "grid.json"
    if not grid_path.is_file():
        raise SystemExit("Missing config/grid.json; finish Phase 1 first.")
    grid = json.loads(grid_path.read_text(encoding="utf-8"))
    years = args.year or [int(year) for year in cfg["epochs"]]
    unknown = sorted(set(years) - {int(year) for year in cfg["epochs"]})
    if unknown:
        parser.error(f"Unknown epoch(s): {unknown}")
    for year in years:
        _classify_year(year, cfg, project, grid, also_drive=args.also_drive, force=args.force)


if __name__ == "__main__":
    main()
