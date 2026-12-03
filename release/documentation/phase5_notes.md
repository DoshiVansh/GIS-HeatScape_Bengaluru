# Phase 5 methods and interpretation notes

## PostGIS schema and load

`scripts/50_load_postgis.py` loads the Phase 4 ward/grid products and OSM
parks, water, and roads into the local PostGIS 16 / PostGIS 3.4 database. The
OSM source is read in 5,000-feature chunks. Its 245,647 records include
229,041 lines, 16,368 points, and 238 polygons. The PostGIS `osm_roads` table
uses a generic geometry column and preserves all source records and attributes;
the first line-only load would have discarded valid source records. The Phase 4
`road_density` predictor is separately computed from lines only, because point
and polygon geometries do not represent road length.
Every spatial table has `geom` in EPSG:4326 and `geom_utm` in EPSG:32643;
grid and chronic-hotspot cells also have UTM and web centroids. Primary and
foreign keys are created before `VACUUM ANALYZE`; GiST indexes are deliberately
added only by the benchmark.

The load contains 369 wards, 3,046 grid cells, 12,184 cell-year rows, 3,694
parks, 6,148 water features, and all 245,647 OSM roads-source records. Six grid cells had no
centroid-assigned ward; the loader assigns each to the ward with the largest
polygon overlap. Ward-year percentages and mean LST are area-weighted.
The 2025 HVI is a static index, so it is repeated across historical years in
`ward_year_stats`; it is not a historical HVI series.

The mixed source geometry was also the reason the road-density derivation was
corrected: retaining all OSM records in PostGIS is useful for provenance and
other spatial queries, while line-only filtering is required for road length.
The revised grid, driver/scenario products, PostGIS load, and benchmark have
all been regenerated from that definition.

## Spatial SQL and observed index timings

Each query was run five times with `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)`;
the first run was discarded and the median of four retained. Times are in
milliseconds on this laptop. See `db_timing.csv` for all rows and execution
plan roots.

| Query | What it does | No GiST | GiST | Interpretation |
|---|---|---:|---:|---|
| Q1 | Ward share of hot99 cells | 3.106 | 3.097 | Essentially unchanged at this small scale |
| Q2 | Hot95+ cells with low tree cover and no park within 1 km | 1.519 | 1.363 | 8 candidate cells; small timing difference at this scale |
| Q3 | Nearest park to the Bengaluru reference point (KNN) | 0.027 | 0.038 | No improvement in this run |
| Q4 | Built/tree mix around chronic-hotspot cells | 0.042 | 0.022 | Empty result because strict chronic-hotspot count is 0; do not treat this as a meaningful speedup |

The project has only a few thousand grid and ward features, so the benchmark
does not support a general speedup claim. Q1–Q4 are in `sql/queries.sql`;
`greening_priority.csv` stores the Q2 result.

## Coarse-cell scenario and back-test

The 30 m raster assets are retained in Earth Engine, and downloading them would
add unnecessary local storage/RAM load. The scenario therefore works at the
available 500 m cell scale, using the class with the largest Phase 4 class
fraction in each cell. It is an explicit scale adaptation of the planned
pixel-level model. The suitability model is a Random Forest for built-up
conversion using slope, distance to existing built cells, road density as a
road-access proxy, distance to water, and NDVI. Suitability AUC uses spatial
GroupKFold blocks. Markov transition probabilities determine the expected
number of cells to convert; suitability ranks eligible non-built/non-water
cells for allocation.

Back-test: calibrate on 2005→2015, project 2015→2025, and compare with the
2025 majority-class proxy map. Results: 53 conversions expected/allocated,
41 observed new built cells, spatial suitability AUC 0.887, binary Cohen's
κ=0.864, and Figure of Merit 0.044 versus a mean random-allocation FoM of
0.007 across 100 replicates. The high κ is strongly influenced by the many
unchanged cells; FoM shows that location agreement is modest (4 hits, 37
misses, 49 false alarms). These are not independent accuracy results because
the source LULC classes are unvalidated proxy labels.

For 2035, the 2015→2025 transition rates project 42 additional built cells
from 2025. Current 500 m built-up area is 146.54 km²; the BAU allocation gives
153.83 km². The strict Phase 4 chronic-hotspot set is empty, so the green
intervention uses the 16 current hot95+ cells. Only four contain built fraction
available for conversion. Applying 5%, 10%, and 20% conversion to this small
candidate built area changes tree area by approximately 0.0019, 0.0038, and
0.0075 km². The RF predicts a BAU mean ΔLST of about −0.00094 °C relative to
the reconstructed 2025 baseline; the 20% green case is about −0.00099 °C.
The scenario suitability spatial CV AUC is 0.823. The intervals overlap zero
and the largest difference between BAU and the 20%
green case is far smaller than the Phase 4 CV RMSE (0.72 °C). This run does
not demonstrate a material cooling effect; the scenario is illustrative and
is not a physical heat or weather simulation.

The derived files are `backtest.csv`, `scenario_2035.csv`,
`backtest_2025_cells.gpkg`, and `scenario_2035_grid.gpkg`. GeoPackages are used
instead of 30 m GeoTIFFs because the prediction is cell-level and no source
rasters were downloaded.

## Earth Engine App and remaining human steps

The ward table export to
`projects/headscape-bengaluru/assets/heatscape/wards_hvi` completed (task
`MHX2JWSSRMXL2SM4BEPAHXYL`). The App source is `gee/04_dashboard_app.js`; the
local static-data companion is `app/streamlit_app.py`. The Earth Engine source
handles map clicks with no valid LST sample by showing a message instead of an
empty chart. The owner reports public read access enabled for all nine required
assets: `wards_hvi`, four `lulc_*` images, and four `lst_*` images. The owner
reports that App `heatscape-bengaluru`
has been published under `cloud/headscape-bengaluru`. The owner supplied an
incognito screenshot confirming the revised fixed-sidebar layout, layer-specific
color legend, maps, and HVI ranking render publicly. The owner reports teammate
approval. The live URL is recorded in README:
https://headscape-bengaluru.projects.earthengine.app/view/heatscape-bengaluru.

## Phase 5 status

Database schema/load, Q1–Q4, benchmark, Q2 export, back-test, and coarse-cell
2035 scenario are implemented and have run locally. The revised App is published
and confirmed by the owner in incognito; the owner reports teammate approval.
`make check PHASE=5` runs
six checks covering Markov/allocation helpers and the generated back-test,
scenario, and database benchmark outputs. It passed on 2026-12-03. **Gate 5 is
complete.** The independent Phase 2 LULC accuracy gate remains
incomplete.

## Updated ML-based 2035 scenario (December 2026)

The follow-up `scripts/54_ml_scenario_2035.py` adds an ML-based scenario that
uses all three observed proxy-LULC transitions (1995–2005, 2005–2015,
2015–2025) to estimate one more decade of built-cell growth. A spatial
Random Forest ranks candidate cells using terrain, distance to existing
built-up, road density, distance to water, and NDVI. It allocates 98 new
built cells in the BAU case. For the green cases, 5%, 10%, or 20% of the
projected built cover in selected hot, low-tree candidate cells is changed
to tree cover. Green 20% therefore means about 5.99 km² within this candidate
area, not 20% of Bengaluru.

The existing Phase 4 2025 LST Random Forest estimates the temperature
association after changing the land-cover features. Predictions are
anchored to observed 2025 cell LST. Other 2025 factors—including weather,
climate, population, and urban form—are held fixed. This is a land-cover
what-if, not a physical 2035 temperature forecast.

| Scenario | Projected built area | Tree area | Green target | Mean modelled change from 2025 |
|---|---:|---:|---:|---:|
| BAU | 162.88 km² | 41.07 km² | — | −0.0018 °C |
| Green 5% | 161.38 km² | 42.57 km² | 1.50 km² | −0.0068 °C |
| Green 10% | 159.88 km² | 44.07 km² | 2.99 km² | −0.0115 °C |
| Green 20% | 156.89 km² | 47.06 km² | 5.99 km² | −0.0231 °C |

The modeled changes are much smaller than the LST model's 0.72 °C spatial-CV
RMSE. The map's fixed diverging color stretch makes cell-level differences
visible; color contrast is not a confidence measure. The spatial growth
back-test trained on the first two decades and predicted 2015–2025: it
allocated 121 new-built cells while 41 were observed, with 13 hits, 28 missed
conversions, 108 false alarms, and Figure of Merit 0.087. Although
the suitability model's spatial-CV AUC is about 0.88, the back-test shows that
future conversion locations are weakly supported. Both land-cover states are
proxy labels without independent accuracy assessment.

Outputs: `results/tables/ml_scenario_2035.csv`,
`results/tables/ml_scenario_backtest.csv`,
`data/processed/vectors/scenario_ml_2035_grid.gpkg`, and the Shapefile ZIP
`data/processed/vectors/scenario_ml_2035_gee.zip` for Earth Engine upload.
Rebuild with `make phase5-scenario-ml`. The old `scenario_2035.csv` remains
the earlier Markov scenario; the new dashboard layer uses these ML scenario
outputs and the Earth Engine table. The owner uploaded the table to
`projects/headscape-bengaluru/assets/scenario_ml_2035_gee` at the project
root; the dashboard source uses that exact ID.
