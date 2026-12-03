# HeatScape Bengaluru

An open, reproducible study of Bengaluru's land-cover change and land-surface heat from satellite data. The project will map four epochs (1995, 2005, 2015, 2025), examine heat patterns and vegetation relationships, estimate ward-level heat vulnerability, and build a decision-support dashboard.

## Project scope

- Study area: current Greater Bengaluru Authority ward union plus an 8 km analysis buffer. The configured boundary vintage is the final 2025 GBA map (369 wards); use a different source only if the approved proposal specifies an older BBMP boundary.
- Epochs: 1995, 2005, 2015, 2025; dry-season composites (January–April).
- Land-cover classes: built-up, tree/dense vegetation, cropland/grass/shrub, water, barren/open.
- Analysis grid: 500 m; ward polygons are the decision unit (1 km grid fallback).
- Dashboard MVP: Google Earth Engine App.

The historical maps and results are now available. Important limits remain: Phase 2 manual labels and independent accuracy assessment were skipped, so LULC-derived findings are provisional; Phase 3 SUHI is negative under the current reference-ring definition; Phase 5 scenarios are illustrative 500 m cell-level statistical associations, not physical forecasts.

The current ward boundary input is OpenCity's [final 2025 Greater Bengaluru Authority ward map](https://data.opencity.in/dataset/gba-wards-delimitation-2025), listed as 369 wards, downloaded from a [direct GeoJSON mirror](https://bharatlas.com/view/wards_bengaluru_gba). It represents a newer and broader boundary vintage than older BBMP ward files, so confirm it matches the accepted course proposal. The same 2025 boundaries will be used to aggregate every epoch; historical ward statistics therefore describe today's geography, not historical ward lines. OpenStreetMap data will be attributed to OpenStreetMap contributors under the ODbL.

## Setup

Create the Conda environment from the repository root:

```bash
conda env create -f environment.yml
conda activate heatscape
python -m pip install -e . --no-deps
```

Copy `.env.example` to `.env` and set `GEE_PROJECT` to your registered Earth Engine Cloud project ID. Never commit `.env` or credentials.

Authenticate Earth Engine once, then run the access smoke test:

```bash
earthengine authenticate
python scripts/00_smoke_gee.py
```

Start PostGIS and run its connection check:

```bash
docker compose up -d db
python scripts/00_smoke_postgis.py
```

Run the Phase 0 checks with `make check PHASE=0`. See [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) for the phase gates and methods.

## Phase 1 data workflow

Phase 1 is complete for this project. Wards, AOIs, the snapped grid, OSM roads/parks/water, and all expected Earth Engine raster assets are present and verified. OSM building polygons are omitted because the full-area request exceeded laptop RAM; built-up fractions will come from GEE land-cover classification. The project owner visually reviewed the 2025 layers and reports similar maps for the other epochs; the observations and quantitative checks are recorded in `results/tables/qa_notes_phase1.md`. Satellite rasters stay in Earth Engine; Drive GeoTIFF copies are optional (`python scripts/01_export_composites.py --also-drive`, `python scripts/03_export_ancillary.py --also-drive`). To repeat only the verification, activate the Conda environment and run `make check PHASE=1`; this does not queue new exports.

## Phase 2 workflow

Phase 2 classifies the four Landsat composites into built-up, tree/dense vegetation, cropland/grass/shrub, water and barren land, then measures transitions. Start with `make phase2-prepare` to create stable 2025 auto-training points from WorldCover/Dynamic World. Before classification, manually digitize `data/training_points/points_1995.csv`, `points_2005.csv`, `points_2015.csv`, and independent `points_2025_validation.csv` using `data/training_points/PROTOCOL.md` and `points_TEMPLATE.csv`. Then run `make phase2` to validate/block-split the points and queue LULC asset exports. Wait for all four GEE tasks to complete before running `make phase2-evaluate` for held-out accuracy and change tables/assets. OSM building polygons are not used; built-up fractions come from the GEE LULC classes.

**Submission-deadline fallback:** at the owner's request, manual labels are skipped. `make phase2-auto-fallback` exports provisional maps using JRC GHSL built-surface history (built-up where a 100 m cell has at least 5,000 m² built surface) and NDVI/MNDWI rules for other classes; then `python scripts/22_change_detection.py` can summarize them after exports complete. GHSL built-up is native 100 m and the other classes are spectral proxies. These are not supervised RF classifications and have no independent accuracy assessment; do not report proxy agreement as accuracy or claim the Phase 2 quality gate passed.

## Phase 3 workflow

After the Phase 2 fallback assets finish exporting, run `make phase3` for LST summaries, provisional SUHI, UTFVI, LST-by-class, index correlations and MODIS checks, then run `make check PHASE=3`. If LULC assets are not yet ready, `make phase3-lst` runs the LST-only, UTFVI and MODIS parts first. SUHI and class-wise results use provisional LULC masks; describe them accordingly. `make phase3-landcover` can run those later.

After UTFVI exports finish, run `gee/02_phase3_visual_qa.js` in the Earth Engine Code Editor. Inspect LST holes and UTFVI patterns for 2025, then repeat with `year` set to 1995, 2005 and 2015. LST is land-surface skin temperature; differences across epochs also reflect sensor and acquisition differences.

## Phase 5 workflow

Phase 5 loads the Phase 4 products and OSM vectors into PostGIS, benchmarks four spatial SQL queries before and after GiST indexes, derives a greening-priority list, and runs a coarse-cell Markov/suitability back-test plus BAU and green 2035 scenarios. See [Phase 5 methods and limits](results/tables/phase5_notes.md).

**Live Earth Engine dashboard:** [HeatScape Bengaluru](https://headscape-bengaluru.projects.earthengine.app/view/heatscape-bengaluru). The public App compares LULC proxy and Landsat surface-temperature layers across 1995–2025 and displays relative ward HVI. The owner confirmed the updated layout in incognito and reports teammate approval. LULC remains unvalidated proxy data, and LST is land-surface skin temperature rather than air temperature.

```bash
docker compose up -d --wait db
make phase5-db
make phase5-index
make phase5-scenario
```

The OSM `highway` query result is loaded in 5,000-feature chunks into a generic PostGIS geometry column, preserving its line, point, and polygon records. The scenario workflow uses the committed 500 m cell-year table because the 30 m LULC rasters remain in Earth Engine and are not downloaded locally. The 35 MB Phase 4 RF model is ignored by Git; if it is missing, recreate it with `make phase4-drivers` before `make phase5-scenario`.

The Earth Engine App source is in `gee/04_dashboard_app.js`. Its nine required assets (`wards_hvi`, four `lulc_*` images, and four `lst_*` images) are public. The App is published at the live link above; the owner confirmed the revised sidebar, legends, map layers, and ward ranking in incognito and reports teammate approval.
