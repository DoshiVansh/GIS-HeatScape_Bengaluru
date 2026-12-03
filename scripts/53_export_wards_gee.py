"""Queue the ward HVI table export needed by the Earth Engine App."""

from __future__ import annotations

import argparse
import os

import ee
import geemap
import geopandas as gpd
from dotenv import load_dotenv

from heatscape.config import ROOT, load_config


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="Delete an existing target asset first")
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")
    cfg = load_config()
    project = os.getenv(cfg["gee"]["project_env"])
    if not project or project.startswith("your-"):
        raise SystemExit("Set GEE_PROJECT in your local .env before exporting the ward table")
    ee.Initialize(project=project)
    asset_root = f"projects/{project}/assets/{cfg['gee']['asset_root']}"
    asset_id = f"{asset_root}/wards_hvi"
    try:
        ee.data.getAsset(asset_id)
        if not args.force:
            raise SystemExit(f"Asset already exists: {asset_id}; use --force to replace it")
        ee.data.deleteAsset(asset_id)
    except ee.EEException as error:
        if "not found" not in str(error).lower() and "does not exist" not in str(error).lower():
            raise

    path = ROOT / "data/processed/vectors/wards_hvi.gpkg"
    wards = gpd.read_file(path, layer="wards_hvi").to_crs("EPSG:4326")
    fields = ["ward_id", "ward_name", "hvi", "rank", "hvi_exposure_heavy",
              "hvi_rank_exposure_heavy", "hvi_sensitivity_heavy",
              "hvi_rank_sensitivity_heavy", "hvi_capacity_heavy", "hvi_rank_capacity_heavy"]
    wards = wards[[column for column in fields if column in wards.columns] + ["geometry"]]
    features = geemap.gdf_to_ee(wards)
    task = ee.batch.Export.table.toAsset(
        collection=features,
        description="heatscape_wards_hvi",
        assetId=asset_id,
    )
    task.start()
    print(f"Started ward HVI table export: {task.id}")
    print(f"Target asset: {asset_id}")
    print("After the task completes, share this table asset for reading by App viewers.")


if __name__ == "__main__":
    main()
