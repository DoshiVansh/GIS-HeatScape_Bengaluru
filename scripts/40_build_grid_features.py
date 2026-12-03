"""Build the 500 m grid and zonal/static features from Earth Engine and OSM.

Raster data remain in Earth Engine. Only compact per-cell summaries are returned
to the client. OSM roads are queried by small spatial windows so the full
245k-feature GeoPackage is never loaded into memory at once.
"""

from __future__ import annotations

import argparse
import json
import math

import ee
import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
from dotenv import load_dotenv
from pyproj import CRS
from shapely.geometry import box, mapping
from shapely.strtree import STRtree

from heatscape.config import ROOT, load_config
from heatscape.gee_analysis import asset_root, initialize
from heatscape.metrics import log_metric

VECTORS = ROOT / "data/processed/vectors"
OUT_GPKG = VECTORS / "grid_500m.gpkg"
OUT_CSV = ROOT / "results/tables/grid_features_long.csv"
FRACTION_COLUMNS = ["pct_built", "pct_tree", "pct_vegetation", "pct_water", "pct_barren"]


def _valid_class_fraction(values, tolerance: float = 0.01) -> bool:
    """Whether a row contains all five class proportions summing to one."""
    row = np.asarray(values, dtype=float)
    return bool(np.isfinite(row).all() and abs(float(row.sum()) - 1.0) <= tolerance)


def _read_utm(stem: str, layer: str | None = None) -> gpd.GeoDataFrame:
    path = VECTORS / f"{stem}.gpkg"
    layer = layer or {"aoi_core_utm": "aoi_core", "wards_utm": "wards"}.get(stem, stem)
    frame = gpd.read_file(path, layer=layer)
    if frame.crs is None:
        raise ValueError(f"Missing CRS in {path}")
    return frame.to_crs("EPSG:32643")


def _make_grid(core: gpd.GeoDataFrame, wards: gpd.GeoDataFrame, size: int) -> gpd.GeoDataFrame:
    boundary = core.geometry.union_all()
    minx, miny, maxx, maxy = boundary.bounds
    x0, y0 = math.floor(minx / size) * size, math.floor(miny / size) * size
    nx, ny = math.ceil((maxx - x0) / size), math.ceil((maxy - y0) / size)
    ward_key = "ward_id" if "ward_id" in wards.columns else None
    if ward_key is None:
        raise ValueError("wards_utm.gpkg must contain ward_id")
    ward_lookup = wards[[ward_key, "geometry"]].copy()
    records = []
    for row in range(ny):
        y = y0 + row * size
        for col in range(nx):
            x = x0 + col * size
            cell = box(x, y, x + size, y + size)
            if not cell.intersects(boundary):
                continue
            clipped = cell.intersection(boundary)
            if clipped.is_empty or clipped.area <= 0:
                continue
            records.append({"cell_id": row * nx + col, "grid_row": row, "grid_col": col,
                            "cell_area_m2": float(clipped.area), "geometry": clipped})
    grid = gpd.GeoDataFrame(records, crs="EPSG:32643")
    grid["centroid"] = grid.geometry.centroid
    centers = gpd.GeoDataFrame(grid[["cell_id", "centroid"]].copy(),
                               geometry="centroid", crs=grid.crs)
    assigned = gpd.sjoin(centers, ward_lookup, how="left", predicate="within")
    if assigned["cell_id"].duplicated().any():
        assigned = assigned.sort_values("index_right").drop_duplicates("cell_id")
    grid = grid.merge(assigned[["cell_id", ward_key]].rename(columns={ward_key: "ward_id"}),
                      on="cell_id", how="left", validate="one_to_one")
    grid["centroid_x"] = grid.centroid.x
    grid["centroid_y"] = grid.centroid.y
    return grid.drop(columns="centroid")


def _ee_cell_features(grid_chunk: gpd.GeoDataFrame) -> ee.FeatureCollection:
    return ee.FeatureCollection([
        ee.Feature(
            ee.Geometry(mapping(row.geometry), proj="EPSG:32643", geodesic=False),
            {"cell_id": int(row.cell_id)},
        )
        for row in grid_chunk.itertuples()
    ])


def _reduce_chunk(image: ee.Image, collection: ee.FeatureCollection,
                  transform: list[float], scale: int | None = None,
                  reducer: ee.Reducer | None = None) -> list[dict]:
    kwargs = {"collection": collection,
              "reducer": reducer if reducer is not None else ee.Reducer.mean()}
    if scale is None:
        kwargs.update({"crs": "EPSG:32643", "crsTransform": transform})
    else:
        kwargs.update({"crs": "EPSG:32643", "scale": scale})
    kwargs["tileScale"] = 4
    reduced = image.reduceRegions(**kwargs).map(
        lambda feature: ee.Feature(None, feature.toDictionary())
    )
    return [feature["properties"] for feature in reduced.getInfo().get("features", [])]


def _annual_image(root: str, year: int, cfg: dict) -> ee.Image:
    lst = ee.Image(f"{root}/lst_{year}").select("lst")
    composite = ee.Image(f"{root}/composite_{year}").select(["ndvi", "ndbi", "mndwi"])
    lulc = ee.Image(f"{root}/lulc_{year}").select("lulc")
    bands = [lst.rename("lst"), composite]
    for code, name in ((1, "pct_built"), (2, "pct_tree"), (3, "pct_vegetation"),
                       (4, "pct_water"), (5, "pct_barren")):
        # Mean of a valid-pixel binary mask is the fraction of that class.
        bands.append(lulc.eq(code).rename(name).updateMask(lulc.mask()))
    return ee.Image.cat(bands).float()


def _annual_features(grid: gpd.GeoDataFrame, years: list[int], root: str,
                     cfg: dict, chunk_size: int, transform: list[float],
                     base: pd.DataFrame | None = None) -> pd.DataFrame:
    rows = []
    if base is None:
        for year in years:
            image = _annual_image(root, year, cfg)
            for start in range(0, len(grid), chunk_size):
                chunk = grid.iloc[start:start + chunk_size]
                result = _reduce_chunk(image, _ee_cell_features(chunk), transform)
                rows.extend({**properties, "year": year} for properties in result)
                print(f"{year}: reduced cells {min(start + chunk_size, len(grid))}/{len(grid)}")
        annual = pd.DataFrame(rows)
    else:
        print("Reusing cached mean LST, index, and LULC reductions")
        annual = base.copy()
    if not annual.empty:
        if base is None:
            rename = {
                "lst": "lst_mean", "ndvi": "ndvi_mean", "ndbi": "ndbi_mean",
                "mndwi": "mndwi_mean", "pct_built": "pct_built",
                "pct_tree": "pct_tree", "pct_vegetation": "pct_vegetation",
                "pct_water": "pct_water", "pct_barren": "pct_barren",
            }
            annual = annual.rename(columns=rename)
        annual = annual.drop(columns=["lst_std", "lst_count", "valid_frac"], errors="ignore")
        # Reuse the cached band means, but compute LST spread and valid coverage
        # together. The mean of a fully-unmasked 0/1 validity band is the valid
        # area fraction and avoids relying on Earth Engine's count output key.
        extra_rows = []
        print("Starting per-cell LST standard-deviation and valid-pixel reductions")
        for year in years:
            lst = ee.Image(f"{root}/lst_{year}").select("lst")
            valid = ee.Image.constant(1).rename("valid_frac").updateMask(lst.mask()).unmask(0)
            stats_image = lst.addBands(valid)
            reducer = ee.Reducer.mean().combine(
                reducer2=ee.Reducer.stdDev(), sharedInputs=True
            )
            for start in range(0, len(grid), chunk_size):
                chunk = grid.iloc[start:start + chunk_size]
                result = stats_image.reduceRegions(
                    collection=_ee_cell_features(chunk), reducer=reducer,
                    crs="EPSG:32643", crsTransform=transform, tileScale=4,
                ).map(lambda feature: ee.Feature(None, feature.toDictionary()))\
                    .getInfo().get("features", [])
                for feature in result:
                    props = feature["properties"]
                    measure_keys = [key for key in props if key != "cell_id"]
                    std_key = next((key for key in measure_keys
                                    if key.lower().startswith("lst") and "stddev" in key.lower()), None)
                    valid_mean_key = next(
                        (key for key in measure_keys
                         if "valid_frac" in key.lower() and "mean" in key.lower()), None
                    )
                    if std_key is None or valid_mean_key is None:
                        raise RuntimeError(
                            "Earth Engine LST std/valid-fraction reduction returned unexpected "
                            f"properties: {list(props)}"
                        )
                    extra_rows.append({"cell_id": props.get("cell_id"), "year": year,
                                       "lst_std": props.get(std_key),
                                       "valid_frac": props.get(valid_mean_key)})
                print(f"{year}: LST std/valid fraction {min(start + chunk_size, len(grid))}/{len(grid)}")
        annual = annual.drop(columns=["lst_std", "lst_count", "valid_frac"], errors="ignore")
        annual = annual.merge(pd.DataFrame(extra_rows), on=["cell_id", "year"], how="left")
        annual["valid_frac"] = annual["valid_frac"].clip(upper=1.0)
        if annual["lst_std"].isna().any() or annual["valid_frac"].isna().any():
            raise RuntimeError(
                "LST std/valid_frac is missing for some cells; refusing to treat missing "
                "coverage as zero. Check the reducer's returned property names."
            )
    return annual


def _static_raster_features(grid: gpd.GeoDataFrame, root: str, chunk_size: int,
                            transform: list[float]) -> pd.DataFrame:
    print("Starting DEM, slope, and WorldPop zonal reductions")
    terrain = ee.Image(f"{root}/ancillary/dem").select("elevation")
    slope = ee.Image(f"{root}/ancillary/slope").select("slope")
    pop = ee.Image(f"{root}/ancillary/worldpop_2025").select("population")
    terrain_rows, pop_rows = [], []
    for start in range(0, len(grid), chunk_size):
        chunk = grid.iloc[start:start + chunk_size]
        collection = _ee_cell_features(chunk)
        terrain_rows.extend(_reduce_chunk(ee.Image.cat([terrain, slope]), collection, transform))
        print(f"Terrain: reduced cells {min(start + chunk_size, len(grid))}/{len(grid)}")
        pop_rows.extend(_reduce_chunk(pop, collection, transform, scale=100,
                                      reducer=ee.Reducer.sum()))
        print(f"WorldPop: reduced cells {min(start + chunk_size, len(grid))}/{len(grid)}")
    if len(terrain_rows) != len(grid) or len(pop_rows) != len(grid):
        raise RuntimeError(
            f"Static Earth Engine reductions returned {len(terrain_rows)} terrain and "
            f"{len(pop_rows)} population rows; expected {len(grid)} each"
        )
    terrain_df = pd.DataFrame(terrain_rows).rename(columns={"elevation": "elev_mean",
                                                             "slope": "slope_mean"})
    pop_df = pd.DataFrame(pop_rows)
    population_fields = [column for column in pop_df.columns if column != "cell_id"]
    if len(population_fields) != 1:
        raise RuntimeError(
            "Expected one WorldPop sum field plus cell_id; Earth Engine returned "
            f"properties {list(pop_df.columns)}"
        )
    pop_df = pop_df.rename(columns={population_fields[0]: "population_sum"})
    static = terrain_df.merge(pop_df[["cell_id", "population_sum"]], on="cell_id", validate="one_to_one")
    static = static.merge(grid[["cell_id", "cell_area_m2"]], on="cell_id", validate="one_to_one")
    static["pop_density"] = static["population_sum"] / (static["cell_area_m2"] / 1_000_000)
    return static.drop(columns="cell_area_m2")


def _nearest_distance(grid: gpd.GeoDataFrame, stem: str) -> pd.Series:
    features = _read_utm(stem)
    features = features.loc[~features.geometry.is_empty & features.geometry.notna()].copy()
    points = gpd.GeoDataFrame(grid[["cell_id"]].copy(), geometry=grid.centroid, crs=grid.crs)
    if features.empty:
        return pd.Series(np.nan, index=grid.index)
    joined = gpd.sjoin_nearest(points, features[["geometry"]], how="left", distance_col="distance_m")
    if joined["cell_id"].duplicated().any():
        joined = joined.groupby("cell_id", as_index=False)["distance_m"].min()
        return grid["cell_id"].map(joined.set_index("cell_id")["distance_m"])
    return grid["cell_id"].map(joined.set_index("cell_id")["distance_m"])


def _road_lengths_chunked(grid: gpd.GeoDataFrame, tile_size: int = 5000) -> pd.Series:
    print("Starting OSM road-density calculation in 5 km tiles")
    path = VECTORS / "osm_roads.gpkg"
    road_crs = pyogrio.read_info(path).get("crs")
    if road_crs is None:
        raise ValueError("osm_roads.gpkg has no CRS")
    roads_crs = CRS.from_user_input(road_crs)
    if roads_crs != CRS.from_epsg(32643):
        raise ValueError(f"Expected roads in EPSG:32643; found {roads_crs.to_string()}")
    tile_x = np.floor(grid["centroid_x"] / tile_size).astype(int)
    tile_y = np.floor(grid["centroid_y"] / tile_size).astype(int)
    lengths = pd.Series(0.0, index=grid.index)
    group_codes = pd.DataFrame({"tx": tile_x, "ty": tile_y}, index=grid.index)
    for (tx, ty), indices in group_codes.groupby(["tx", "ty"]).groups.items():
        selection = grid.loc[indices]
        bounds = box(tx * tile_size - 300, ty * tile_size - 300,
                     (tx + 1) * tile_size + 300, (ty + 1) * tile_size + 300).bounds
        roads = gpd.read_file(path, bbox=bounds, columns=["geometry"])
        if roads.empty:
            continue
        roads = roads.to_crs("EPSG:32643")
        # This field is road-network length per area, so only OSM linework
        # contributes. The source GeoPackage also preserves point and polygon
        # OSM features for other uses; polygon boundaries are not road length.
        roads = roads.loc[roads.geometry.geom_type.isin(["LineString", "MultiLineString"])]
        if roads.empty:
            continue
        polygons = selection.geometry.to_numpy()
        tree = STRtree(polygons)
        local = np.zeros(len(selection), dtype=float)
        geometry_indices = {id(geometry): index for index, geometry in enumerate(polygons)}
        for line in roads.geometry:
            if line is None or line.is_empty:
                continue
            for candidate in tree.query(line):
                if isinstance(candidate, (int, np.integer)):
                    idx = int(candidate)
                else:
                    idx = geometry_indices[id(candidate)]
                local[idx] += float(line.intersection(polygons[idx]).length)
        lengths.loc[selection.index] = local
        print(f"OSM road density: processed tile {tx},{ty} ({len(roads)} lines)")
        del roads, tree
    return lengths / (grid["cell_area_m2"] / 1_000_000)


def _static_osm_features(grid: gpd.GeoDataFrame) -> pd.DataFrame:
    return pd.DataFrame({
        "cell_id": grid["cell_id"],
        "road_density": _road_lengths_chunked(grid).to_numpy(),
        "dist_water_m": _nearest_distance(grid, "osm_water").to_numpy(),
        "dist_park_m": _nearest_distance(grid, "osm_parks").to_numpy(),
    })


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--years", type=int, nargs="+", help="Epochs; defaults to all configured years")
    parser.add_argument("--chunk-size", type=int, default=250,
                        help="Number of 500 m cell polygons per Earth Engine request")
    parser.add_argument("--skip-osm", action="store_true", help="Skip local road/proximity features")
    args = parser.parse_args()
    if args.chunk_size < 1 or args.chunk_size > 500:
        parser.error("--chunk-size must be between 1 and 500 to keep requests bounded")

    load_dotenv()
    cfg = load_config()
    project = initialize(cfg)
    grid_spec = json.loads((ROOT / "config/grid.json").read_text(encoding="utf-8"))
    transform = [float(v) for v in grid_spec["crs_transform"]]
    size = int(cfg["grid"]["cell_size_m"])
    core, wards = _read_utm("aoi_core_utm"), _read_utm("wards_utm")
    grid = _make_grid(core, wards, size)
    print(f"Built {len(grid)} clipped 500 m grid cells")

    root = asset_root(project, cfg)
    years = args.years or [int(year) for year in cfg["epochs"]]
    unknown = sorted(set(years) - {int(year) for year in cfg["epochs"]})
    if unknown:
        parser.error(f"Unknown epoch(s): {unknown}")

    cache_dir = ROOT / "data/processed/phase4_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    annual_cache = cache_dir / "annual_features.csv"
    annual = None
    if annual_cache.exists():
        cached = pd.read_csv(annual_cache)
        base_cache_valid = (
            len(cached) == len(grid) * len(years)
            and {"cell_id", "year", "lst_mean", "ndvi_mean", "ndbi_mean", "mndwi_mean",
                 "pct_built", "pct_tree", "pct_vegetation", "pct_water", "pct_barren"}
                .issubset(cached.columns)
            and set(cached["year"].astype(int)) == set(years)
            and not cached.duplicated(["cell_id", "year"]).any()
            and set(cached["cell_id"].astype(int)) == set(grid["cell_id"].astype(int))
        )
        valid_cache = (
            base_cache_valid
            and {"lst_std", "valid_frac"}.issubset(cached.columns)
            and cached["lst_std"].notna().all()
            and cached["valid_frac"].notna().all()
        )
        if valid_cache:
            annual = cached
            print(f"Reusing cached annual Earth Engine reductions: {annual_cache.name}")
        elif base_cache_valid:
            annual = _annual_features(grid, years, root, cfg, args.chunk_size,
                                      transform, base=cached)
            annual.to_csv(annual_cache, index=False)
        else:
            annual_cache.unlink()
    if annual is None:
        annual = _annual_features(grid, years, root, cfg, args.chunk_size, transform)
        annual.to_csv(annual_cache, index=False)
    print("Finished annual LST, index, and LULC reductions; checking returned rows")
    if annual.empty:
        raise RuntimeError("Earth Engine returned no grid summaries")
    if annual.duplicated(["cell_id", "year"]).any():
        raise RuntimeError("Earth Engine reductions returned duplicate cell/year rows")
    bad_fractions = ~annual[FRACTION_COLUMNS].apply(_valid_class_fraction, axis=1)
    if bad_fractions.any():
        raise RuntimeError(f"LULC class fractions are incomplete or do not sum to 1 in {bad_fractions.sum()} rows")
    if annual["lst_mean"].dropna().empty:
        raise RuntimeError("Earth Engine returned no valid LST means")
    print("Valid LST fraction quantiles:",
          annual["valid_frac"].quantile([0, .25, .5, .75, 1]).round(3).to_dict())
    if ((annual["lst_mean"] < 0) | (annual["lst_mean"] > 70)).any():
        print("WARNING: some grid-cell LST means fall outside 0–70 °C; inspect the input assets")
    min_valid = float(cfg["lst"]["min_valid_fraction_cell"])
    before = len(annual)
    annual = annual.loc[annual["valid_frac"] >= min_valid].copy()
    dropped = before - len(annual)
    if annual.empty:
        raise RuntimeError(
            f"All {before} cell-year rows failed valid_frac >= {min_valid}; "
            "refusing to write empty Phase 4 outputs. Inspect the count field and grid coverage."
        )
    for column in FRACTION_COLUMNS:
        annual[column] = annual[column].clip(0, 1)
    static_cache = cache_dir / "static_raster_features.csv"
    static = None
    if static_cache.exists():
        cached = pd.read_csv(static_cache)
        if (len(cached) == len(grid)
                and set(cached["cell_id"].astype(int)) == set(grid["cell_id"].astype(int))):
            static = cached
            print(f"Reusing cached terrain and WorldPop reductions: {static_cache.name}")
        else:
            static_cache.unlink()
    if static is None:
        static = _static_raster_features(grid, root, args.chunk_size, transform)
        static.to_csv(static_cache, index=False)
    if not args.skip_osm:
        osm_cache = cache_dir / "static_osm_features.csv"
        osm = None
        if osm_cache.exists():
            cached = pd.read_csv(osm_cache)
            if (len(cached) == len(grid)
                    and set(cached["cell_id"].astype(int)) == set(grid["cell_id"].astype(int))):
                osm = cached
                print(f"Reusing cached OSM density/proximity features: {osm_cache.name}")
            else:
                osm_cache.unlink()
        if osm is None:
            osm = _static_osm_features(grid)
            osm.to_csv(osm_cache, index=False)
        static = static.merge(osm, on="cell_id", validate="one_to_one")
    else:
        static["road_density"] = np.nan
        static["dist_water_m"] = np.nan
        static["dist_park_m"] = np.nan
    annual = annual.merge(static, on="cell_id", how="left", validate="many_to_one")
    annual = annual.merge(
        grid[["cell_id", "ward_id", "cell_area_m2", "centroid_x", "centroid_y"]],
        on="cell_id", how="left", validate="many_to_one",
    )
    annual = annual.sort_values(["year", "cell_id"]).reset_index(drop=True)
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    annual.to_csv(OUT_CSV, index=False)

    wide = annual.pivot(index="cell_id", columns="year")
    wide.columns = [f"{name}_{year}" for name, year in wide.columns]
    wide = wide.reset_index()
    grid_out = grid.merge(wide, on="cell_id", how="left", validate="one_to_one")
    if OUT_GPKG.exists():
        OUT_GPKG.unlink()
    grid_out.to_file(OUT_GPKG, layer="grid", driver="GPKG", index=False)
    log_metric("grid.n_cells", len(grid), "500 m clipped cells intersecting core AOI")
    log_metric("grid.n_dropped", dropped, f"Cell-year rows with valid_frac < {min_valid}")
    log_metric("grid.cell_size_m", size, "EPSG:32643; clipped to core AOI")
    print(f"Wrote {len(annual)} cell-year rows; dropped {dropped} below valid-data threshold")
    print(f"Wrote {OUT_CSV.relative_to(ROOT)} and {OUT_GPKG.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
