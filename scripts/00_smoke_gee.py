"""Verify Earth Engine authentication and access to Bengaluru Landsat data."""

import os

import ee
from dotenv import load_dotenv


def main() -> None:
    load_dotenv()
    project = os.environ.get("GEE_PROJECT")
    if not project:
        raise SystemExit("Set GEE_PROJECT in your local .env before running this script.")

    ee.Initialize(project=project)
    aoi = ee.Geometry.Rectangle([77.40, 12.80, 77.80, 13.18])
    collection = (
        ee.ImageCollection("LANDSAT/LC08/C02/T1_L2")
        .filterBounds(aoi)
        .filterDate("2025-01-01", "2025-05-01")
    )
    count = collection.size().getInfo()
    print(f"Landsat 8 scenes over Bengaluru (Jan-Apr 2025): {count}")
    if count <= 0:
        raise SystemExit("Earth Engine connected, but the smoke-test query returned no scenes.")


if __name__ == "__main__":
    main()
