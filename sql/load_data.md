# Loading Phase 5 data into PostGIS

## Requirements

- Docker Engine running with the Compose plugin.
- Conda environment from `environment.yml` active (`conda activate heatscape`).
- Local `.env` with `PG_PASSWORD` and (for the Earth Engine table export) `GEE_PROJECT`.
- Phase 4 output files present. The loader uses 5,000-feature vector chunks so
  the 245,647-row OSM roads layer is not read into memory all at once.

## Load and index

```bash
docker compose up -d --wait db
python scripts/50_load_postgis.py --chunk-size 5000
python scripts/51_index_benchmark.py
```

The loader replaces the project tables on each run, writes OSM vectors in
bounded-memory chunks, preserves the mixed OSM `highway` query results (points,
lines, and polygons) in a generic PostGIS geometry column, transforms each
geometry into both EPSG:32643 (`geom_utm`) and EPSG:4326 (`geom`), derives
1995, 2005, 2015, and 2025 cell-year statistics from the
committed Phase 4 table, assigns the six previously unassigned grid cells to
their ward with the largest polygon overlap, attaches Gi* values from the grid GeoPackage, creates
primary/foreign keys, and runs `VACUUM ANALYZE`. Spatial GiST indexes are left
out until the benchmark starts.

Tables: `wards`, `grid_cells`, `cell_year_stats`, `ward_year_stats`,
`chronic_hotspots`, `osm_parks`, `osm_water`, and `osm_roads`. `ward_year_stats`
uses cell-area-weighted measurements and repeats the 2025 HVI as a static
relative ward index across epochs. The strict chronic-hotspot set is empty in
this run, so Q4 correctly returns no groups.

The benchmark drops only the named GiST indexes, runs Q1–Q4 five times (first
run discarded, median of the other four), creates indexes, runs `ANALYZE`, and
repeats. It writes `results/tables/db_timing.csv` and the Q2
`results/tables/greening_priority.csv`. Timing is local to this laptop and the
current project scale; it is not a general speedup claim.

## Useful checks

```bash
docker compose exec db psql -U heatscape -d heatscape -c \
  "SELECT PostGIS_Full_Version();"
docker compose exec db psql -U heatscape -d heatscape -c \
  "SELECT 'wards' AS table, count(*) FROM wards UNION ALL SELECT 'grid_cells', count(*) FROM grid_cells UNION ALL SELECT 'cell_year_stats', count(*) FROM cell_year_stats;"
```

To recreate from scratch, stop the database and remove its local volume before
running the load again. This deletes the local PostGIS data:

```bash
docker compose down -v
docker compose up -d --wait db
python scripts/50_load_postgis.py
python scripts/51_index_benchmark.py
```

Do not run the volume-removal command unless you intend to delete the local DB.
