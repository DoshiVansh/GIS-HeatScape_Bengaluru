"""Shared Earth Engine helpers for phase-level analysis scripts."""

from __future__ import annotations

import json
import os

import ee
import geopandas as gpd
from dotenv import load_dotenv
from shapely.geometry import mapping

from .config import ROOT


def initialize(cfg: dict) -> str:
    load_dotenv()
    project = os.environ.get(cfg["gee"]["project_env"])
    if not project:
        raise SystemExit(f"Set {cfg['gee']['project_env']} in your local .env file.")
    ee.Initialize(project=project)
    return project


def geometry(layer: str) -> ee.Geometry:
    path = ROOT / "data" / "processed" / "vectors" / f"{layer}.gpkg"
    frame = gpd.read_file(path, layer=layer).to_crs("EPSG:4326")
    if frame.empty:
        raise ValueError(f"AOI layer is empty: {path} ({layer})")
    return ee.Geometry(mapping(frame.geometry.union_all()))


def analysis_aoi_pair() -> tuple[ee.Geometry, ee.Geometry, ee.Geometry]:
    core = geometry("aoi_core")
    analysis = geometry("aoi_analysis")
    ring = analysis.difference(core, maxError=1)
    return core, analysis, ring


def asset_root(project: str, cfg: dict) -> str:
    return f"projects/{project}/assets/{cfg['gee']['asset_root']}"


def grid_spec() -> dict:
    return json.loads((ROOT / "config" / "grid.json").read_text(encoding="utf-8"))


def reducer_args(region: ee.Geometry, grid: dict) -> dict:
    return {
        "geometry": region,
        "crs": grid["crs"],
        "crsTransform": [
            grid["pixel_size"], 0, grid["xmin"], 0, -grid["pixel_size"], grid["ymax"]
        ],
        "maxPixels": 1e13,
        "tileScale": 4,
    }
