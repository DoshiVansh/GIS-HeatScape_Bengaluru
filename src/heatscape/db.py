"""PostGIS connection, table loading, and schema helpers."""

from __future__ import annotations

import os
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
from dotenv import load_dotenv
from sqlalchemy import URL, create_engine, text

from heatscape.config import ROOT, load_config


def make_engine():
    """Build the configured PostgreSQL engine without logging credentials."""
    load_dotenv(ROOT / ".env")
    cfg = load_config()["db"]
    password = os.getenv(cfg.get("password_env", "PG_PASSWORD"), "heatscape_dev")
    url = URL.create(
        "postgresql+psycopg2",
        username=os.getenv("PG_USER", cfg["user"]),
        password=password,
        host=os.getenv("PG_HOST", cfg["host"]),
        port=int(os.getenv("PG_PORT", cfg["port"])),
        database=os.getenv("PG_DATABASE", cfg["name"]),
    )
    return create_engine(url, pool_pre_ping=True)


def execute_sql_file(engine, path: Path) -> None:
    """Execute a simple SQL file containing semicolon-separated statements."""
    statements = [part.strip() for part in path.read_text(encoding="utf-8").split(";")]
    with engine.begin() as connection:
        for statement in statements:
            if statement:
                connection.execute(text(statement))


def vacuum_analyze(engine, tables: list[str]) -> None:
    """Update planner statistics and reclaim dead tuples outside a transaction."""
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        for table in tables:
            connection.exec_driver_sql(f'VACUUM ANALYZE "{table}"')


def _layer_name(path: Path) -> str:
    layers = pyogrio.list_layers(path)
    if len(layers) == 0:
        raise ValueError(f"No vector layer in {path}")
    return str(layers[0][0])


def _iter_gpkg(path: Path, chunk_size: int):
    layer = _layer_name(path)
    total = int(pyogrio.read_info(path, layer=layer)["features"])
    for offset in range(0, total, chunk_size):
        yield offset, pyogrio.read_dataframe(
            path, layer=layer, skip_features=offset, max_features=chunk_size
        )


def replace_vector_table(engine, path: Path, table: str, *, chunk_size: int = 5000,
                         keep_columns: list[str] | None = None,
                         add_surrogate_id: bool = False) -> int:
    """Replace a PostGIS table from a GeoPackage in bounded-memory chunks."""
    if not path.is_file():
        raise FileNotFoundError(path)
    with engine.begin() as connection:
        connection.execute(text(f'DROP TABLE IF EXISTS "{table}" CASCADE'))
        if table == "osm_roads":
            # OSM `highway` queries return node, way, and area features. Define
            # a generic PostGIS geometry column before appending chunks so the
            # first chunk does not force a POINT/LINESTRING/POLYGON typmod.
            connection.execute(text(
                "CREATE TABLE osm_roads ("
                "osm_id BIGINT, source_osm_id TEXT, osm_type TEXT, highway TEXT, name TEXT, "
                "geom_utm geometry(Geometry, 32643))"
            ))
    precreated = table == "osm_roads"
    loaded = 0
    for offset, frame in _iter_gpkg(path, chunk_size):
        if keep_columns:
            keep = [column for column in keep_columns if column in frame.columns]
            geometry_name = frame.geometry.name
            frame = frame[keep + ([geometry_name] if geometry_name not in keep else [])].copy()
        if "ward_id" in frame.columns:
            frame["ward_id"] = pd.to_numeric(frame["ward_id"], errors="coerce").astype("Int64")
        frame = frame.to_crs("EPSG:32643")
        if add_surrogate_id:
            if table == "osm_roads":
                frame = frame.rename(columns={"osm_id": "source_osm_id"})
                frame["osm_id"] = np.arange(offset + 1, offset + len(frame) + 1, dtype=np.int64)
                columns = ["osm_id", "source_osm_id", "osm_type", "highway", "name"]
                columns = [column for column in columns if column in frame.columns]
                frame = frame[columns + [frame.geometry.name]]
            else:
                frame["osm_id"] = np.arange(offset + 1, offset + len(frame) + 1, dtype=np.int64)
                selected = ["osm_id"]
                if "name" in frame.columns:
                    selected.append("name")
                selected.append(frame.geometry.name)
                frame = frame[selected]
        if frame.empty:
            continue
        if frame.geometry.name != "geom_utm":
            frame = frame.rename_geometry("geom_utm")
        frame.to_postgis(table, engine, if_exists="append" if loaded or precreated else "replace",
                         index=False, chunksize=1000)
        loaded += len(frame)
        print(f"{table}: loaded {loaded:,} features")
    if loaded == 0:
        raise ValueError(f"Refusing to create empty source table: {path}")
    return loaded


def _add_web_geometries(engine, tables: list[str]) -> None:
    with engine.begin() as connection:
        for table in tables:
            connection.execute(text(
                f'ALTER TABLE "{table}" ADD COLUMN geom geometry(Geometry, 4326)'
            ))
            connection.execute(text(
                f'UPDATE "{table}" SET geom = ST_Transform(geom_utm, 4326)'
            ))
        connection.execute(text(
            "ALTER TABLE grid_cells ADD COLUMN centroid_utm geometry(Point, 32643)"
        ))
        connection.execute(text(
            "UPDATE grid_cells SET centroid_utm = ST_PointOnSurface(geom_utm)"
        ))
        connection.execute(text(
            "ALTER TABLE grid_cells ADD COLUMN centroid geometry(Point, 4326)"
        ))
        connection.execute(text(
            "UPDATE grid_cells SET centroid = ST_Transform(centroid_utm, 4326)"
        ))
        connection.execute(text(
            "UPDATE grid_cells AS g SET ward_id = ("
            "SELECT w.ward_id FROM wards AS w "
            "ORDER BY ST_Area(ST_Intersection(g.geom_utm, w.geom_utm)) DESC, "
            "ST_Distance(g.centroid_utm, ST_PointOnSurface(w.geom_utm)) ASC LIMIT 1) "
            "WHERE g.ward_id IS NULL"
        ))
        connection.execute(text(
            "ALTER TABLE chronic_hotspots ADD COLUMN centroid_utm geometry(Point, 32643)"
        ))
        connection.execute(text(
            "UPDATE chronic_hotspots SET centroid_utm = ST_PointOnSurface(geom_utm)"
        ))


def _cell_year_table(engine) -> pd.DataFrame:
    tables = ROOT / "results/tables"
    frame = pd.read_csv(tables / "grid_features_long.csv")
    grid = gpd.read_file(ROOT / "data/processed/vectors/grid_500m.gpkg", layer="grid")
    hotspot_fields = ["cell_id"]
    for year in sorted(frame["year"].unique().astype(int)):
        hotspot_fields += [f"gi_z_{year}", f"gi_p_{year}", f"hot_class_{year}"]
    lookup = grid[[column for column in hotspot_fields if column in grid.columns]].copy()
    ward_mapping = pd.read_sql_query("SELECT cell_id, ward_id FROM grid_cells", engine)
    frame = frame.drop(columns=["ward_id"], errors="ignore")
    frame = frame.merge(lookup, on="cell_id", how="left", validate="many_to_one")
    frame = frame.merge(ward_mapping, on="cell_id", how="left", validate="many_to_one")
    if frame["ward_id"].isna().any():
        raise ValueError("Some Phase 4 cell-year rows have no ward_id")
    frame["ward_id"] = frame["ward_id"].astype("int64")
    fractions = [f"pct_{name}" for name in ("built", "tree", "vegetation", "water", "barren")]
    frame["lulc_majority"] = frame[fractions].to_numpy().argmax(axis=1) + 1
    frame["hotspot_class"] = frame.apply(
        lambda row: row.get(f"hot_class_{int(row['year'])}"), axis=1
    )
    frame["gi_z"] = frame.apply(lambda row: row.get(f"gi_z_{int(row['year'])}"), axis=1)
    frame["gi_p"] = frame.apply(lambda row: row.get(f"gi_p_{int(row['year'])}"), axis=1)
    rename = {"year": "year", "lst_mean": "mean_lst_c", "ndvi_mean": "mean_ndvi",
              "ndbi_mean": "mean_ndbi", "mndwi_mean": "mean_mndwi",
              "lst_std": "std_lst_c"}
    frame = frame.rename(columns=rename)
    keep = ["cell_id", "year", "mean_lst_c", "std_lst_c", "valid_frac", "mean_ndvi",
            "mean_ndbi", "mean_mndwi", *fractions, "lulc_majority", "gi_z", "gi_p",
            "hotspot_class", "elev_mean", "slope_mean", "population_sum", "pop_density",
            "road_density", "dist_water_m", "dist_park_m"]
    return frame[[column for column in keep if column in frame.columns]]


def _ward_year_table(engine) -> pd.DataFrame:
    frame = pd.read_csv(ROOT / "results/tables/grid_features_long.csv")
    ward_mapping = pd.read_sql_query("SELECT cell_id, ward_id FROM grid_cells", engine)
    frame = frame.drop(columns=["ward_id"], errors="ignore").merge(
        ward_mapping, on="cell_id", how="left", validate="many_to_one")
    frame["ward_id"] = frame["ward_id"].astype("int64")
    grid = gpd.read_file(ROOT / "data/processed/vectors/grid_500m.gpkg", layer="grid")
    hotspots = ["cell_id"]
    for year in sorted(frame["year"].unique().astype(int)):
        hotspots += [f"hot_class_{year}"]
    lookup = grid[[column for column in hotspots if column in grid.columns]]
    frame = frame.merge(lookup, on="cell_id", how="left", validate="many_to_one")
    frame["hotspot"] = frame.apply(
        lambda row: row.get(f"hot_class_{int(row['year'])}") in ("hot95", "hot99"), axis=1
    )
    area = frame["cell_area_m2"].fillna(0).clip(lower=0)
    frame["_area"] = area
    frame["_lst_area"] = frame["lst_mean"] * area
    frame["_hot_area"] = frame["hotspot"].astype(float) * area
    frame["_built_area"] = frame["pct_built"] * area
    frame["_veg_area"] = (frame["pct_tree"] + frame["pct_vegetation"]) * area
    frame["_water_area"] = frame["pct_water"] * area
    grouped = frame.groupby(["ward_id", "year"], dropna=True).agg(
        cell_area_m2=("_area", "sum"), lst_area=("_lst_area", "sum"),
        hotspot_area=("_hot_area", "sum"), built_area=("_built_area", "sum"),
        veg_area=("_veg_area", "sum"), water_area=("_water_area", "sum"),
    ).reset_index()
    denominator = grouped["cell_area_m2"].replace(0, np.nan)
    grouped["mean_lst_c"] = grouped["lst_area"] / denominator
    grouped["hotspot_pct"] = 100 * grouped["hotspot_area"] / denominator
    grouped["built_pct"] = 100 * grouped["built_area"] / denominator
    grouped["veg_pct"] = 100 * grouped["veg_area"] / denominator
    grouped["water_pct"] = 100 * grouped["water_area"] / denominator
    hvi = gpd.read_file(ROOT / "data/processed/vectors/wards_hvi.gpkg", layer="wards_hvi")
    years = sorted(frame["year"].astype(int).unique())
    all_ward_years = pd.MultiIndex.from_product(
        [hvi["ward_id"].astype(int).tolist(), years], names=["ward_id", "year"]
    ).to_frame(index=False)
    grouped = all_ward_years.merge(grouped, on=["ward_id", "year"], how="left")
    grouped = grouped.merge(hvi[["ward_id", "hvi"]], on="ward_id", how="left")
    grouped = grouped.drop(columns=["cell_area_m2", "lst_area", "hotspot_area", "built_area",
                                    "veg_area", "water_area"], errors="ignore")
    return grouped[["ward_id", "year", "built_pct", "veg_pct", "water_pct",
                    "mean_lst_c", "hotspot_pct", "hvi"]]


def load_project_tables(engine, *, chunk_size: int = 5000) -> dict[str, int]:
    """Load all Phase 5 dimensions, statistics, and OSM layers."""
    vectors = ROOT / "data/processed/vectors"
    with engine.begin() as connection:
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
        connection.execute(text("DROP TABLE IF EXISTS ward_year_stats, cell_year_stats, "
                                "chronic_hotspots, grid_cells, osm_roads, osm_water, "
                                "osm_parks, wards CASCADE"))
    counts = {}
    counts["wards"] = replace_vector_table(
        engine, vectors / "wards_hvi.gpkg", "wards", chunk_size=chunk_size,
        keep_columns=["ward_id", "ward_name", "hvi", "rank", "E", "S", "A"])
    counts["grid_cells"] = replace_vector_table(
        engine, vectors / "grid_500m.gpkg", "grid_cells", chunk_size=chunk_size,
        keep_columns=["cell_id", "ward_id", "cell_area_m2", "chronic_hot"])
    for name in ("osm_parks", "osm_water", "osm_roads"):
        counts[name] = replace_vector_table(engine, vectors / f"{name}.gpkg", name,
                                            chunk_size=chunk_size, add_surrogate_id=True)
    with engine.begin() as connection:
        connection.execute(text(
            "CREATE TABLE chronic_hotspots AS SELECT cell_id, geom_utm FROM grid_cells WHERE false"
        ))
        connection.execute(text(
            "INSERT INTO chronic_hotspots(cell_id, geom_utm) "
            "SELECT cell_id, geom_utm FROM grid_cells WHERE chronic_hot IS TRUE"
        ))
    _add_web_geometries(engine, ["wards", "grid_cells", "osm_parks", "osm_water", "osm_roads"])
    with engine.begin() as connection:
        connection.execute(text(
            "ALTER TABLE chronic_hotspots ADD COLUMN geom geometry(Geometry,4326)"
        ))
        connection.execute(text("UPDATE chronic_hotspots SET geom=ST_Transform(geom_utm,4326)"))
    # Derived annual metrics are compact and written in one transaction each.
    cells = _cell_year_table(engine)
    cells.to_sql("cell_year_stats", engine, if_exists="replace", index=False, chunksize=3000)
    wards = _ward_year_table(engine)
    wards.to_sql("ward_year_stats", engine, if_exists="replace", index=False, chunksize=3000)
    execute_sql_file(engine, ROOT / "sql/schema.sql")
    vacuum_analyze(engine, ["wards", "grid_cells", "cell_year_stats", "ward_year_stats",
                            "chronic_hotspots", "osm_parks", "osm_water", "osm_roads"])
    with engine.connect() as connection:
        version = connection.execute(text("SELECT PostGIS_Full_Version()")).scalar_one()
    print("PostGIS load complete:", counts)
    print(version)
    return counts
