"""Download/prepare Bengaluru ward boundaries and query OpenStreetMap."""

from __future__ import annotations

import argparse
import gc
import hashlib
import json
import os
import time
from datetime import date
from pathlib import Path

import geopandas as gpd
import osmnx as ox
import pandas as pd
import requests
from shapely import make_valid
from shapely.geometry import GeometryCollection, MultiPolygon, Polygon
from shapely.ops import unary_union

from heatscape.config import ROOT, load_config
from heatscape.metrics import log_metric


def _polygon_parts(geometry):
    if geometry is None or geometry.is_empty:
        return []
    fixed = make_valid(geometry)
    if isinstance(fixed, Polygon):
        return [fixed]
    if isinstance(fixed, MultiPolygon):
        return list(fixed.geoms)
    if isinstance(fixed, GeometryCollection):
        return [part for geom in fixed.geoms for part in _polygon_parts(geom)]
    return []


def download_wards(download_url: str, destination: Path) -> str:
    """Download the GeoJSON mirror of the selected public ward boundary."""
    try:
        file_response = requests.get(download_url, timeout=180, stream=True)
        file_response.raise_for_status()
    except requests.RequestException as error:
        raise RuntimeError(
            f"Ward download failed at {download_url}. Open the source page "
            "listed in config/config.yaml, download its final 369-ward KML/GeoJSON, "
            f"and rerun with --wards-file <path>. Details: {error}"
        ) from error
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("wb") as output:
        for chunk in file_response.iter_content(chunk_size=1024 * 1024):
            if chunk:
                output.write(chunk)
    return download_url


def _append_manifest(path: Path, source: str, crs: str, checksum: str) -> None:
    manifest = ROOT / "data" / "MANIFEST.md"
    relative_path = path.relative_to(ROOT) if path.is_relative_to(ROOT) else path
    content = manifest.read_text(encoding="utf-8")
    if path.name in content:
        return
    row = (
        f"| {relative_path} | {source} | {date.today().isoformat()} | {crs} | "
        f"{checksum} |\n"
    )
    with manifest.open("a", encoding="utf-8") as output:
        output.write(row)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _normalize_gpkg_fields(frame: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Make OSM's heterogeneous tag columns safe for GeoPackage writing."""
    frame = frame.dropna(axis="columns", how="all").copy()
    # SQLite/GeoPackage field names are case-insensitive. OSM can contain both
    # `Note` and `note`, which otherwise collide while OGR creates the layer.
    used_names = {frame.geometry.name.casefold()}
    renamed = {}
    for column in frame.columns:
        if column == frame.geometry.name:
            continue
        base = str(column).strip() or "osm_tag"
        candidate = base
        suffix = 2
        while candidate.casefold() in used_names:
            candidate = f"{base}_{suffix}"
            suffix += 1
        used_names.add(candidate.casefold())
        renamed[column] = candidate
    frame = frame.rename(columns=renamed)

    for column in frame.columns:
        if column == frame.geometry.name or frame[column].dtype != "object":
            continue

        def as_text(value):
            if value is None or (
                not isinstance(value, (list, tuple, dict, set)) and pd.isna(value)
            ):
                return None
            if isinstance(value, (list, tuple, dict, set)):
                return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
            return str(value)

        frame[column] = frame[column].map(as_text)
    return frame


def _name_field(frame: gpd.GeoDataFrame) -> str | None:
    candidates = ("ward_name", "Ward Name", "Ward_Name", "name", "Name", "NAME")
    by_lower = {str(column).lower(): column for column in frame.columns}
    for candidate in candidates:
        column = by_lower.get(candidate.lower())
        if column and column != frame.geometry.name:
            return column
    return next((c for c in frame.columns if c != frame.geometry.name), None)


def prepare_wards(
    source: Path,
    cfg: dict,
    expected_count: int | None,
    download_url: str | None,
) -> tuple[gpd.GeoDataFrame, str]:
    if not source.exists():
        if download_url is None:
            raise FileNotFoundError(f"Custom ward boundary file not found: {source}")
        download_wards(download_url, source)

    wards = gpd.read_file(source)
    if wards.crs is None:
        # OpenCity distributes this KML in geographic coordinates. For other
        # local sources, require the file to declare its CRS instead of guessing.
        if source.suffix.lower() == ".kml":
            wards = wards.set_crs("EPSG:4326")
        else:
            raise ValueError(f"Ward source has no CRS: {source}")
    wards = wards.to_crs(cfg["crs"]["storage"])
    name_field = _name_field(wards)
    if name_field is None:
        wards["source_name"] = [f"Ward feature {i + 1}" for i in range(len(wards))]
        name_field = "source_name"

    records = []
    for source_index, row in wards.iterrows():
        parts = _polygon_parts(row.geometry)
        if not parts:
            continue
        name = str(row[name_field]).strip() if row[name_field] is not None else ""
        if not name or name.lower() == "nan":
            name = f"Ward feature {source_index + 1}"
        geom = unary_union(parts)
        records.append((name, geom))

    if not records:
        raise ValueError(f"No polygon features found in ward source: {source}")

    # Stable IDs are assigned after deterministic sorting. Keep the source name
    # intact as an attribute because the source may not expose numeric ward IDs.
    records.sort(key=lambda item: (item[0].casefold(), item[1].centroid.x, item[1].centroid.y))
    cleaned = gpd.GeoDataFrame(
        {
            "ward_id": range(1, len(records) + 1),
            "ward_name": [item[0] for item in records],
        },
        geometry=[item[1] for item in records],
        crs=cfg["crs"]["storage"],
    )
    if expected_count is not None and len(cleaned) != expected_count:
        raise ValueError(
            f"Expected {expected_count} wards from {cfg['wards']['vintage']}, found {len(cleaned)}. "
            "Check whether the source vintage or resource has changed before continuing."
        )
    return cleaned, _sha256_file(source)


def save_vectors(
    wards: gpd.GeoDataFrame,
    cfg: dict,
    source: Path,
    checksum: str,
    boundary_vintage: str,
    source_description: str,
) -> gpd.GeoDataFrame:
    vector_dir = ROOT / "data" / "processed" / "vectors"
    vector_dir.mkdir(parents=True, exist_ok=True)
    storage_crs = cfg["crs"]["storage"]
    analysis_crs = cfg["crs"]["analysis"]

    wards_path = ROOT / cfg["aoi"]["wards_path"]
    wards.to_file(wards_path, layer="wards", driver="GPKG")
    wards_utm = wards.to_crs(analysis_crs)
    wards_utm.to_file(vector_dir / "wards_utm.gpkg", layer="wards", driver="GPKG")

    core_geometry = unary_union(wards_utm.geometry.tolist())
    core_geometry = unary_union(_polygon_parts(core_geometry))
    core_utm = gpd.GeoDataFrame({"aoi": ["core"]}, geometry=[core_geometry], crs=analysis_crs)
    buffer_distance = float(cfg["aoi"]["buffer_km"]) * 1000
    analysis_geometry = core_geometry.buffer(buffer_distance)
    analysis_utm = gpd.GeoDataFrame(
        {"aoi": ["analysis"], "buffer_km": [buffer_distance / 1000]},
        geometry=[analysis_geometry],
        crs=analysis_crs,
    )

    core_path = vector_dir / "aoi_core.gpkg"
    analysis_path = vector_dir / "aoi_analysis.gpkg"
    core_utm.to_file(vector_dir / "aoi_core_utm.gpkg", layer="aoi_core", driver="GPKG")
    analysis_utm.to_file(
        vector_dir / "aoi_analysis_utm.gpkg", layer="aoi_analysis", driver="GPKG"
    )
    core_utm.to_crs(storage_crs).to_file(core_path, layer="aoi_core", driver="GPKG")
    analysis_utm.to_crs(storage_crs).to_file(
        analysis_path, layer="aoi_analysis", driver="GPKG"
    )

    log_metric("n_wards", len(wards), boundary_vintage)
    log_metric(
        "aoi_core_area_km2",
        float(core_geometry.area / 1_000_000),
        f"Projected area in {analysis_crs}",
    )
    _append_manifest(source, source_description, "EPSG:4326", checksum)
    print(
        f"Prepared {len(wards)} wards; core AOI {core_geometry.area / 1_000_000:.2f} km²; "
        f"analysis AOI includes {buffer_distance / 1000:g} km buffer."
    )
    return analysis_utm


def _fetch_osm_features(polygon, tags: dict, label: str) -> gpd.GeoDataFrame:
    """Fetch one OSM layer, retrying transient Overpass capacity errors."""
    retry_delays = (10, 20, 40)
    for attempt in range(len(retry_delays) + 1):
        try:
            return ox.features_from_polygon(polygon, tags=tags)
        except Exception as error:
            message = str(error).lower()
            transient = isinstance(error, (requests.ConnectionError, requests.Timeout)) or any(
                marker in message
                for marker in (
                    "429",
                    "502",
                    "503",
                    "504",
                    "gateway timeout",
                    "currently at capacity",
                )
            )
            if not transient or attempt == len(retry_delays):
                raise
            delay = retry_delays[attempt]
            print(
                f"Overpass is busy for {label} (attempt {attempt + 1}/4); "
                f"retrying in {delay}s."
            )
            time.sleep(delay)
    raise RuntimeError(f"Unable to fetch OSM {label}")


def fetch_osm(
    analysis_aoi: gpd.GeoDataFrame,
    cfg: dict,
    selected_layers: list[str] | None = None,
    force: bool = False,
) -> None:
    """Fetch selected OSM feature groups clipped to the analysis AOI."""
    polygon = analysis_aoi.to_crs("EPSG:4326").geometry.iloc[0]
    ox.settings.timeout = 240
    ox.settings.use_cache = True
    ox.settings.log_console = True
    ox.settings.cache_folder = str(ROOT / "data" / "raw" / "osmnx_cache")
    ox.settings.overpass_url = os.environ.get(
        "OVERPASS_URL", "https://overpass-api.de/api"
    )
    # Building polygons over the full analysis AOI exceed available laptop RAM.
    # Built-up fractions come from the classified Earth Engine rasters instead.
    feature_sets = {
        "roads": {"highway": True},
        "parks": {
            "leisure": ["park", "garden"],
            "landuse": ["recreation_ground", "forest"],
        },
        "water": {"natural": "water", "waterway": True},
    }
    selected_layers = selected_layers or list(feature_sets)
    output_dir = ROOT / "data" / "processed" / "vectors"
    output_dir.mkdir(parents=True, exist_ok=True)
    for label in selected_layers:
        tags = feature_sets[label]
        path = output_dir / f"osm_{label}.gpkg"
        if path.exists() and not force:
            print(f"Skipping existing OSM {label}: {path.relative_to(ROOT)}")
            continue
        print(f"Requesting OSM {label}...")
        features = _fetch_osm_features(polygon, tags, label)
        features = features.reset_index()
        rename = {}
        if "element" in features.columns:
            rename["element"] = "osm_type"
        if "id" in features.columns:
            rename["id"] = "osm_id"
        features = features.rename(columns=rename)
        features = gpd.GeoDataFrame(features, geometry="geometry", crs="EPSG:4326")
        if features.crs is None:
            raise ValueError(f"OSM {label} response has no CRS")
        features = features.to_crs(cfg["crs"]["analysis"])
        features = _normalize_gpkg_fields(features)
        temporary_path = path.with_name(f".{path.stem}.tmp.gpkg")
        if features.empty:
            raise RuntimeError(f"OSM returned no {label}; not writing an empty layer: {path}")
        temporary_path.unlink(missing_ok=True)
        try:
            features.to_file(
                temporary_path,
                layer=f"osm_{label}",
                driver="GPKG",
                geometry_type="Unknown",
            )
            temporary_path.replace(path)
        finally:
            temporary_path.unlink(missing_ok=True)
        log_metric(f"osm.count.{label}", len(features), "OpenStreetMap feature count")
        digest = _sha256_file(path)
        _append_manifest(
            path,
            f"OpenStreetMap contributors via OSMnx/Overpass ({tags}; ODbL)",
            cfg["crs"]["analysis"],
            digest,
        )
        print(f"Wrote {len(features)} OSM {label} features to {path.relative_to(ROOT)}")
        # The layers can contain hundreds of thousands of geometries. Drop the
        # frame before starting another Overpass request instead of retaining
        # the previous layer through the next response's peak-memory period.
        del features
        gc.collect()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wards-file", help="Local GeoPackage, GeoJSON or KML ward file")
    parser.add_argument(
        "--ward-vintage",
        help="Describe a custom --wards-file vintage for metrics and the manifest",
    )
    parser.add_argument("--wards-only", action="store_true", help="Prepare wards/AOI, skip OSM")
    parser.add_argument("--osm-only", action="store_true", help="Fetch OSM; require prepared AOI")
    parser.add_argument(
        "--osm-layers",
        nargs="+",
        choices=("roads", "parks", "water"),
        help="Limit --osm-only to selected OSM layers; completed GeoPackages are skipped",
    )
    parser.add_argument(
        "--force-osm",
        action="store_true",
        help="Replace selected existing OSM GeoPackages",
    )
    args = parser.parse_args()
    if args.wards_only and args.osm_only:
        parser.error("--wards-only and --osm-only cannot be combined")

    cfg = load_config()
    if args.osm_only:
        aoi_path = ROOT / "data/processed/vectors/aoi_analysis_utm.gpkg"
        if not aoi_path.exists():
            raise SystemExit("Analysis AOI is missing. Run this script without --osm-only first.")
        aoi = gpd.read_file(aoi_path, layer="aoi_analysis")
        fetch_osm(aoi, cfg, args.osm_layers, args.force_osm)
        return

    custom_source = bool(args.wards_file)
    source = ROOT / args.wards_file if custom_source else ROOT / cfg["wards"]["source_file"]
    boundary_vintage = (
        args.ward_vintage or source.stem if custom_source else cfg["wards"]["vintage"]
    )
    expected_count = None if custom_source else cfg["wards"]["expected_count"]
    source_description = (
        f"team-provided boundary ({boundary_vintage}); document its origin/license"
        if custom_source
        else (
            f"{boundary_vintage} ({cfg['wards']['source_page']}; mirror: "
            f"{cfg['wards']['mirror_page']}; CC0 snapshot)"
        )
    )
    try:
        download_url = None if custom_source else cfg["wards"]["download_url"]
        wards, checksum = prepare_wards(source, cfg, expected_count, download_url)
    except Exception as error:
        raise SystemExit(f"Could not prepare ward boundaries: {error}") from error
    analysis_aoi = save_vectors(
        wards, cfg, source, checksum, boundary_vintage, source_description
    )
    if not args.wards_only:
        fetch_osm(analysis_aoi, cfg)


if __name__ == "__main__":
    main()
