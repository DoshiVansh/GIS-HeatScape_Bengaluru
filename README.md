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

Phase 5 loads the Phase 4 products and OSM vectors into PostGIS, benchmarks four spatial SQL queries before and after GiST indexes, derives a greening-priority list, and runs both the original coarse-cell scenario and an updated ML-based 2035 land-cover what-if. The updated scenario pools historical proxy-LULC transitions to allocate future built cells, then uses the Phase 4 2025 LST Random Forest to estimate cell-level temperature response. It is illustrative: its historical location back-test is weak (FoM 0.087) and mean LST differences are far below the model's 0.72 °C spatial-CV RMSE. See [Phase 5 methods and limits](results/tables/phase5_notes.md).

**Live Earth Engine dashboard:** [HeatScape Bengaluru](https://headscape-bengaluru.projects.earthengine.app/view/heatscape-bengaluru). The public App compares LULC proxy and Landsat surface-temperature layers across 1995–2025 and displays relative ward HVI. The owner confirmed the updated layout in incognito and reports teammate approval. LULC remains unvalidated proxy data, and LST is land-surface skin temperature rather than air temperature.

```bash
docker compose up -d --wait db
make phase5-db
make phase5-index
make phase5-scenario
make phase5-scenario-ml
```

The OSM `highway` query result is loaded in 5,000-feature chunks into a generic PostGIS geometry column, preserving its line, point, and polygon records. The scenario workflow uses the committed 500 m cell-year table because the 30 m LULC rasters remain in Earth Engine and are not downloaded locally. The 35 MB Phase 4 RF model is ignored by Git; if it is missing, recreate it with `make phase4-drivers` before `make phase5-scenario`.

The Earth Engine App source is in `gee/04_dashboard_app.js`. Its existing assets (`wards_hvi`, four `lulc_*` images, and four `lst_*` images) are public. The owner confirmed the revised sidebar, legends, map layers, and ward ranking in incognito and reports teammate approval. The 2035 table was uploaded at `projects/headscape-bengaluru/assets/scenario_ml_2035_gee` because the upload dialog did not expose the `heatscape` subfolder. The updated source points to that asset. Share it with App viewers, then run and republish the updated source. The dashboard includes both estimated scenario temperatures and modelled ΔLST from the 2025 cell values; check the caveats because the model signal is below its error and growth-location validation is weak.

## Phase 6 results and release

**Live dashboard:** [HeatScape Bengaluru Earth Engine App](https://headscape-bengaluru.projects.earthengine.app/view/heatscape-bengaluru)

| Headline result | Value | Interpretation |
|---|---:|---|
| Proxy built class area, 1995 → 2025 | 68.4 → 161.8 km² | GHSL / spectral-rule classes; not independently validated |
| Mean Landsat LST, 1995 → 2025 | 32.8 → 37.6 °C | Three-year Jan–Apr surface temperature composites; not air temperature |
| 2025 Random Forest spatial CV | R² 0.782; RMSE 0.72 °C | Predictive association; not causal |
| Highest baseline ward HVI | D.V Gundappa Ward (0.91) | Relative ranking, not health-outcome validated |

### Figures

![Four-epoch proxy land-cover maps](reports/figures/fig03_lulc_four_epochs.png)

![Four-epoch Landsat surface-temperature maps](reports/figures/fig06_lst_four_epochs.png)

![Ward Heat Vulnerability Index](reports/figures/fig12_hvi_map_top10.png)

All 15 numbered figures and supplementary Figure 11b are in [`reports/figures/`](reports/figures/). Figure maps show 500 m cell summaries derived from the project outputs; original 30 m imagery remains hosted in Earth Engine.

### Reproduction

**Reproduction scope:** packaged tables, vectors, figures, and report can be inspected; figures regenerate from the repository outputs. Full reruns have external prerequisites: `make phase1`, `phase2`, `phase3`, and `phase4-grid` need authenticated Earth Engine access; Phase 2's supervised workflow additionally needs manual point files, which were not created. Phase 1 fetches ward/OSM sources. PostGIS stages need Docker, a database, and OSM input vectors; the complete OSM source vectors are not bundled. Start with `conda env create -f environment.yml`, `conda activate heatscape`, `python -m pip install -e . --no-deps`, copy `.env.example` to `.env`, and follow the relevant phase notes. The public App being viewable does not imply exports can be rerun without an authenticated GEE project.

**Full-workflow reproduction:** requires Earth Engine authentication and project registration, current catalog access, OSM source vectors, Docker/PostGIS, and the Python stack. Manual labels were skipped for this submission, so the current LULC products are proxies and the supervised classification/accuracy gate is not complete.

### Data, licenses, and limits

- Landsat Collection 2 Level-2 surface temperature and reflectance are accessed through Earth Engine; surface temperature uses the USGS scale/offset and represents surface skin temperature ([USGS product notes](https://www.usgs.gov/landsat-missions/landsat-collection-2-surface-temperature)).
- GHSL, WorldCover/Dynamic World, WorldPop, SRTM, and MODIS are catalogued in the Google Earth Engine Data Catalog; cite the collection-specific terms when reusing a source layer.
- OpenStreetMap contributors are credited under the [ODbL](https://www.openstreetmap.org/copyright). OSM source vectors are not bundled in this release.
- Ward boundaries are the 2025 GBA delimitation source identified in `config/config.yaml`; the same modern boundaries are applied retrospectively.
- Negative SUHI from the current reference-ring definition is reported as anomalous and provisional. HVI is relative and unvalidated against health outcomes. The ML-based 2035 scenario is illustrative; its historical growth-location back-test is weak and its small LST differences are below model error. It is not a physical forecast. See [phase notes](results/tables/phase3_notes.md), [Phase 4](results/tables/phase4_notes.md), and [Phase 5](results/tables/phase5_notes.md).

### Citation and release status

See [`CITATION.cff`](CITATION.cff) and [`reports/final_report.pdf`](reports/final_report.pdf). Zenodo DOI: **not yet assigned**; the release package is prepared locally and requires an owner upload and publication. Do not cite a DOI until Zenodo issues one.

**Team:** student project team. Add agreed member names and contributions before submission; no individual roles are inferred here.
