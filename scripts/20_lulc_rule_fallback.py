"""Create explicitly provisional LULC maps from composite spectral indices.

This deadline fallback does not use training labels. The maps are heuristic
proxies and must not be reported as supervised Random Forest classifications
or independently validated accuracy results.
"""

from __future__ import annotations

import argparse
import json
import os

import ee
from dotenv import load_dotenv

from heatscape.config import ROOT, load_config
from heatscape.gee_utils import ensure_asset_folder, grid_region, grid_transform


def classify_proxy(composite: ee.Image, year: int, cfg: dict) -> ee.Image:
    """Apply simple index rules; class codes follow config/config.yaml."""
    rules = cfg["lulc"]["proxy_thresholds"]
    ndvi = composite.select("ndvi")
    mndwi = composite.select("mndwi")

    water = mndwi.gt(float(rules["water_mndwi_min"])).And(
        ndvi.lt(float(rules["water_ndvi_max"]))
    )
    # GHSL provides epoch-specific built-surface estimates, avoiding unstable
    # spectral-only built-up thresholds across the Landsat sensor eras. Its
    # native 100 m scale is coarser than this project's output grid.
    ghsl = ee.Image(f"JRC/GHSL/P2023A/GHS_BUILT_S/{year}").select("built_surface")
    built = ghsl.gt(float(rules["ghsl_built_surface_min_m2"]))
    tree = ndvi.gte(float(rules["tree_ndvi_min"])).And(water.Not())
    vegetation = ndvi.gte(float(rules["vegetation_ndvi_min"])).And(water.Not())

    # Start with open/barren as the residual category, then assign the
    # increasingly specific masks. Keep the composite's valid-data mask.
    result = ee.Image.constant(5).toByte()
    result = result.where(vegetation, 3)
    result = result.where(tree, 2)
    result = result.where(built, 1)
    result = result.where(water, 4)
    result = result.rename("lulc").updateMask(composite.mask().reduce(ee.Reducer.min()))

    radius = int(cfg["lulc"].get("smooth_majority_kernel_px", 0))
    if radius > 0:
        result = result.focalMode(radius=radius, kernelType="square", units="pixels")
        result = result.rename("lulc").updateMask(composite.mask().reduce(ee.Reducer.min()))
    return result.toByte()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, action="append", help="Epoch to export; repeatable")
    parser.add_argument("--force", action="store_true", help="Replace existing LULC assets")
    args = parser.parse_args()

    load_dotenv()
    cfg = load_config()
    project = os.environ.get(cfg["gee"]["project_env"])
    if not project:
        raise SystemExit(f"Set {cfg['gee']['project_env']} in your local .env file.")
    ee.Initialize(project=project)

    grid_path = ROOT / "config" / "grid.json"
    if not grid_path.is_file():
        raise SystemExit("Missing config/grid.json; finish Phase 1 first.")
    grid = json.loads(grid_path.read_text(encoding="utf-8"))
    years = args.year or [int(year) for year in cfg["epochs"]]
    unknown = sorted(set(years) - {int(year) for year in cfg["epochs"]})
    if unknown:
        parser.error(f"Unknown epoch(s): {unknown}")

    asset_root = f"projects/{project}/assets/{cfg['gee']['asset_root']}"
    ensure_asset_folder(asset_root)
    for year in years:
        asset_id = f"{asset_root}/lulc_{year}"
        try:
            ee.data.getAsset(asset_id)
            exists = True
        except ee.EEException:
            exists = False
        if exists and not args.force:
            print(f"Skipping existing asset {asset_id}; use --force to replace it.")
            continue
        if exists:
            ee.data.deleteAsset(asset_id)

        composite = ee.Image(f"{asset_root}/composite_{year}")
        classified = classify_proxy(composite, year, cfg)
        task = ee.batch.Export.image.toAsset(
            image=classified,
            description=f"lulc_proxy_{year}",
            assetId=asset_id,
            region=grid_region(grid),
            crs=grid["crs"],
            crsTransform=grid_transform(grid),
            maxPixels=1e13,
        )
        task.start()
        print(
            f"Started PROXY LULC export {year}: {task.id}. "
            "Built-up uses GHSL cells with at least 5,000 m² built surface; "
            "other classes use spectral rules. No independent validation."
        )


if __name__ == "__main__":
    main()
