"""Earth Engine preprocessing and grid-aligned image export helpers."""

from __future__ import annotations

from typing import Any

import ee

NAMES = ["blue", "green", "red", "nir", "swir1", "swir2"]
OPTICAL_BANDS = NAMES + ["ndvi", "ndbi", "mndwi"]
COMPOSITE_BANDS = OPTICAL_BANDS

BANDS = {
    "L57": {
        "sr": ["SR_B1", "SR_B2", "SR_B3", "SR_B4", "SR_B5", "SR_B7"],
        "st": "ST_B6",
    },
    "L89": {
        "sr": ["SR_B2", "SR_B3", "SR_B4", "SR_B5", "SR_B6", "SR_B7"],
        "st": "ST_B10",
    },
}


def clear_mask(image: ee.Image) -> ee.Image:
    """Mask dilated cloud, cirrus, cloud, shadow and snow in Landsat C2 L2 QA."""
    qa = image.select("QA_PIXEL")
    clear = qa.bitwiseAnd(1 << 1).eq(0)
    for bit in (2, 3, 4, 5):
        clear = clear.And(qa.bitwiseAnd(1 << bit).eq(0))
    return clear.And(image.select("QA_RADSAT").eq(0))


def prep(kind: str, cfg: dict[str, Any]):
    """Return a mapper which scales SR and ST and harmonises Landsat band names."""
    if kind not in BANDS:
        raise ValueError(f"Unsupported Landsat sensor family: {kind}")
    source_bands = BANDS[kind]
    lst_scale = cfg["lst"]["scale_gain"]
    lst_offset = cfg["lst"]["scale_offset"]

    def _prepare(image: ee.Image) -> ee.Image:
        reflectance = (
            image.select(source_bands["sr"])
            .multiply(0.0000275)
            .add(-0.2)
            .rename(NAMES)
        )
        temperature = (
            image.select(source_bands["st"])
            .multiply(lst_scale)
            .add(lst_offset)
            .subtract(273.15)
            .rename("lst")
        )
        return reflectance.addBands(temperature).updateMask(clear_mask(image))

    return _prepare


def add_indices(image: ee.Image) -> ee.Image:
    """Append NDVI, NDBI and MNDWI to a harmonised Landsat image."""
    return image.addBands(
        [
            image.normalizedDifference(["nir", "red"]).rename("ndvi"),
            image.normalizedDifference(["swir1", "nir"]).rename("ndbi"),
            image.normalizedDifference(["green", "swir1"]).rename("mndwi"),
        ]
    )


def epoch_composite(
    epoch_cfg: dict[str, Any],
    season: list[int],
    aoi: ee.Geometry,
    cfg: dict[str, Any],
) -> tuple[ee.Image, ee.Image, ee.Number]:
    """Return spectral composite, LST composite (Celsius), and source-scene count."""
    collection: ee.ImageCollection | None = None
    for collection_id in epoch_cfg["collections"]:
        current = ee.ImageCollection(collection_id)
        collection = current if collection is None else collection.merge(current)
    if collection is None:
        raise ValueError("Epoch configuration must contain at least one collection")

    first_year, last_year = epoch_cfg["years"]
    month_start, month_end = season
    filtered = (
        collection.filterBounds(aoi)
        .filter(ee.Filter.calendarRange(first_year, last_year, "year"))
        .filter(ee.Filter.calendarRange(month_start, month_end, "month"))
        .map(prep(epoch_cfg["kind"], cfg))
    )
    prepared = filtered.median().clip(aoi)
    with_indices = add_indices(prepared)
    return (
        with_indices.select(COMPOSITE_BANDS).float(),
        prepared.select("lst").float(),
        filtered.size(),
    )


def grid_transform(grid: dict[str, Any]) -> list[float]:
    """Return the affine transform used by every aligned export."""
    pixel_size = grid["pixel_size"]
    return [pixel_size, 0, grid["xmin"], 0, -pixel_size, grid["ymax"]]


def grid_region(grid: dict[str, Any]) -> ee.Geometry:
    """Return the snapped rectangular export extent in the analysis CRS."""
    xmin = grid["xmin"]
    ymax = grid["ymax"]
    pixel_size = grid["pixel_size"]
    xmax = xmin + grid["ncols"] * pixel_size
    ymin = ymax - grid["nrows"] * pixel_size
    return ee.Geometry.Rectangle(
        [xmin, ymin, xmax, ymax], proj=grid["crs"], geodesic=False
    )


def export_to_drive(
    image: ee.Image,
    name: str,
    grid: dict[str, Any],
    folder: str,
) -> ee.batch.Task:
    """Queue a float GeoTIFF export to Drive on the project grid."""
    task = ee.batch.Export.image.toDrive(
        image=image.float(),
        description=name,
        folder=folder,
        fileNamePrefix=name,
        region=grid_region(grid),
        crs=grid["crs"],
        crsTransform=grid_transform(grid),
        maxPixels=1e13,
        fileFormat="GeoTIFF",
    )
    task.start()
    return task


def export_to_asset(
    image: ee.Image,
    asset_id: str,
    grid: dict[str, Any],
) -> ee.batch.Task:
    """Queue a float image export to an Earth Engine asset on the project grid."""
    task = ee.batch.Export.image.toAsset(
        image=image.float(),
        description=asset_id.rsplit("/", 1)[-1],
        assetId=asset_id,
        region=grid_region(grid),
        crs=grid["crs"],
        crsTransform=grid_transform(grid),
        maxPixels=1e13,
    )
    task.start()
    return task


def export_native_to_asset(
    image: ee.Image,
    asset_id: str,
    region: ee.Geometry,
    scale: int,
) -> ee.batch.Task:
    """Queue an asset export at the source product's native nominal scale."""
    task = ee.batch.Export.image.toAsset(
        image=image.float(),
        description=asset_id.rsplit("/", 1)[-1],
        assetId=asset_id,
        region=region,
        scale=scale,
        maxPixels=1e13,
    )
    task.start()
    return task


def ensure_asset_folder(folder: str) -> None:
    """Create an asset folder and missing parents beneath a project assets root."""
    try:
        ee.data.getAsset(folder)
        return
    except ee.EEException:
        pass

    parent = folder.rsplit("/", 1)[0]
    if not parent.endswith("/assets"):
        ensure_asset_folder(parent)
    try:
        ee.data.createAsset({"type": "FOLDER"}, folder)
    except ee.EEException:
        # A concurrent process may have created the folder after the first lookup.
        ee.data.getAsset(folder)


def missing_fraction(
    image: ee.Image,
    aoi: ee.Geometry,
    grid: dict[str, Any],
) -> ee.Number:
    """Estimate the fraction of AOI pixels missing any requested image band."""
    valid = image.mask().reduce(ee.Reducer.min()).gt(0)
    missing = valid.Not().rename("missing").unmask(1).clip(aoi)
    result = missing.reduceRegion(
        reducer=ee.Reducer.mean(),
        geometry=aoi,
        crs=grid["crs"],
        crsTransform=grid_transform(grid),
        maxPixels=1e13,
        tileScale=4,
    )
    return ee.Number(result.get("missing"))
