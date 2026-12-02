"""Verify that exported Earth Engine raster assets share the configured grid."""

from __future__ import annotations

import json
import math
import os

import ee
from dotenv import load_dotenv

from heatscape.config import ROOT, load_config


def _close_transform(actual: list[float], expected: list[float]) -> bool:
    return len(actual) == len(expected) and all(
        math.isclose(float(left), float(right), rel_tol=0, abs_tol=1e-7)
        for left, right in zip(actual, expected)
    )


def main() -> None:
    load_dotenv()
    cfg = load_config()
    project = os.environ.get(cfg["gee"]["project_env"])
    if not project:
        raise SystemExit(f"Set {cfg['gee']['project_env']} in your local .env file.")
    ee.Initialize(project=project)

    grid = json.loads((ROOT / "config" / "grid.json").read_text(encoding="utf-8"))
    if not grid.get("ncols") or not grid.get("nrows"):
        raise SystemExit("Grid specification is empty; prepare the AOI first.")
    expected_transform = [
        grid["pixel_size"], 0, grid["xmin"], 0, -grid["pixel_size"], grid["ymax"]
    ]
    root = f"projects/{project}/assets/{cfg['gee']['asset_root']}"
    aligned_assets = [
        f"{root}/{layer}_{year}"
        for year in cfg["epochs"]
        for layer in ("composite", "lst")
    ]
    aligned_assets += [f"{root}/ancillary/{name}" for name in ("dem", "slope")]
    aligned_assets += [
        f"{root}/ancillary/modis_lst_{year}" for year in (2005, 2015, 2025)
    ]
    native_assets = [
        f"{root}/ancillary/worldpop_{year}"
        for year in cfg["ancillary"]["worldpop_target_years"]
    ]

    failures = []
    for asset_id in aligned_assets:
        try:
            projection = ee.Image(asset_id).select(0).projection().getInfo()
        except ee.EEException as error:
            failures.append(f"{asset_id}: unavailable ({error})")
            continue
        if projection.get("crs") != grid["crs"] or not _close_transform(
            projection.get("transform", []), expected_transform
        ):
            failures.append(
                f"{asset_id}: off-grid projection {projection.get('crs')} "
                f"{projection.get('transform')}"
            )

    for asset_id in native_assets:
        try:
            ee.data.getAsset(asset_id)
        except ee.EEException as error:
            failures.append(f"{asset_id}: unavailable ({error})")

    if failures:
        raise SystemExit("Earth Engine asset grid check failed:\n- " + "\n- ".join(failures))
    print(
        f"Verified {len(aligned_assets)} aligned Earth Engine assets and "
        f"{len(native_assets)} native-grid WorldPop assets."
    )


if __name__ == "__main__":
    main()
