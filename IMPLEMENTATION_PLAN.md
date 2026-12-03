# HeatScape Bengaluru: Complete Implementation Plan

**Audience:** the 4 team members *and* AI coding agents (Claude Code, Codex, Cursor, etc.) that will build the project.
**Source of truth for the idea:** `project_idea.md` (sections 6, 7, 9, 10, 11, 12 are expanded here into executable detail).
**Goal of this file:** an agent that reads only this file plus `project_idea.md` should know *what to build, in which phase, in which file, with which inputs/outputs, and how to prove it works.*

**Viewing the diagrams:** they are Mermaid. They render on GitHub, in VS Code (Markdown Preview Mermaid Support extension) or at <https://mermaid.live>. An ASCII fallback is given right after each key diagram.

---

## Table of Contents
- [Part A: The plan at a glance (diagrams)](#part-a-the-plan-at-a-glance)
- [Part B: Rules for AI agents and humans](#part-b-rules-for-ai-agents-and-humans)
- [Part C: Global conventions (read before writing any code)](#part-c-global-conventions)
- [Part D: Repository layout and tech stack (expands section 9)](#part-d-repository-layout-and-tech-stack)
- [Part E: Phase-by-phase implementation (expands sections 6 and 7)](#part-e-phase-by-phase-implementation)
  - Phase 0 Setup · Phase 1 Data · Phase 2 LULC · Phase 3 LST/UHI · Phase 4 Stats/ML/HVI · Phase 5 DB/Scenario/Dashboard · Phase 6 Release/Demo
- [Part F: Validation and quality checks (expands section 10)](#part-f-validation-and-quality-checks)
- [Part G: Risks, triggers and fallbacks (expands section 11)](#part-g-risks-triggers-and-fallbacks)
- [Part H: Deliverables, demo script, viva prep, resume value (expands section 12)](#part-h-deliverables-demo-script-viva-prep-and-resume-value)
- [Part I: Master checklist and appendices](#part-i-master-checklist-and-appendices)

---

# Part A: The plan at a glance

## A.1 Phase flow with quality gates

Each phase ends in a **gate** (a testable condition). Do not start the next phase until the gate passes (exception: the parallel tracks marked in A.2).

```mermaid
flowchart TD
    P0["PHASE 0: Setup and scoping\nrepo, accounts, config, Docker PostGIS\nGATE 0: GEE script runs, make check passes"]
    P1["PHASE 1: Data acquisition and pre-processing\ncomposites x4 epochs, indices, OSM, wards, DEM, WorldPop\nGATE 1: aligned rasters, masks sensible, LST range plausible"]
    P2["PHASE 2: LULC mapping and change detection\ntraining points, Random Forest, accuracy, transitions\nGATE 2: OA at least 85 percent per year, areas sum correctly"]
    P3["PHASE 3: LST, UHI and relationships\nLST maps, SUHI, UTFVI, correlations, MODIS check\nGATE 3: class-wise LST ordering, MODIS agreement reported"]
    P4["PHASE 4: Spatial statistics, drivers, vulnerability\ngrid, Moran, Gi*, RF+SHAP, HVI\nGATE 4: Moran significant, spatial-CV R2 reported, HVI reproducible"]
    P5["PHASE 5: Database, scenario, dashboard\nPostGIS, SQL, index timing, Markov/CA, GEE App\nGATE 5: dashboard link works, back-test done"]
    P6["PHASE 6: Report, release and demo\nREADME, report, Zenodo, rehearsal\nGATE 6: fresh-clone reproduction, demo timed"]

    P0 --> P1 --> P2 --> P3 --> P4 --> P5 --> P6
    P2 -. "lulc_YYYY.tif" .-> P4
    P3 -. "lst_YYYY.tif" .-> P4
    P2 -. "change rates" .-> P5
```

ASCII fallback:

```
P0 Setup -> P1 Data -> P2 LULC -> P3 LST/UHI -> P4 Stats+ML+HVI -> P5 DB+Scenario+Dashboard -> P6 Release+Demo
              (each arrow = a passed GATE; P2 and P3 outputs both feed P4; P2 change rates feed P5 scenario)
```

## A.2 Timeline (day-numbered so it works from any start date)

`Day 01` = the day you start. Parallel tracks are what let four people work at once.

```mermaid
gantt
    title HeatScape: 25-day plan (Day 01 = start date)
    dateFormat  YYYY-MM-DD
    axisFormat  Day %d
    section P0 Setup
    Accounts, repo, config, Docker           :p0, 2026-01-01, 2d
    section P1 Data
    GEE composites and indices (A)           :p1a, 2026-01-03, 4d
    OSM, wards, WorldPop, DEM (C)            :p1b, 2026-01-03, 4d
    section P2 LULC
    Digitise training and validation points (all) :p2a, 2026-01-05, 5d
    Train RF, accuracy, iterate (A)          :p2b, 2026-01-08, 4d
    Change detection, transition tables (A)  :p2c, after p2b, 2d
    section P3 LST
    LST, UHI, UTFVI, correlations (B)        :p3a, 2026-01-09, 5d
    MODIS cross-check (B)                    :p3b, after p3a, 1d
    section P4 Stats and ML
    Grid build and zonal stats (B/C)         :p4a, 2026-01-13, 2d
    Moran and Gi* (B)                        :p4b, after p4a, 2d
    RF, SHAP, VIF, optional GWR (C)          :p4c, after p4a, 4d
    HVI and sensitivity (C)                  :p4d, after p4c, 2d
    section P5 Integrate
    PostGIS, SQL, index timing (C)           :p5a, 2026-01-17, 3d
    Markov/CA scenario and back-test (D)     :p5b, 2026-01-17, 5d
    GEE App dashboard MVP (D)                :p5c, 2026-01-18, 4d
    section P6 Wrap-up
    Report, README, figures (all)            :p6a, 2026-01-21, 3d
    Zenodo release, rehearsal, buffer (D)    :p6b, 2026-01-23, 3d
```

Letters = owner role from Part E (A Remote sensing lead, B LST/statistics lead, C ML/database lead, D Product/integration lead).

## A.3 Data and artifact flow (which phase produces which file)

```mermaid
flowchart LR
    subgraph IN["Raw inputs"]
        R1["Landsat C2 L2\n(GEE)"]
        R2["WorldCover + Dynamic World\n(GEE)"]
        R3["SRTM, WorldPop\n(GEE)"]
        R4["OSM extract"]
        R5["Ward boundaries"]
        R6["Manual training points CSV"]
    end

    subgraph P1["Phase 1 outputs"]
        O1["Earth Engine assets\ncomposite_YYYY, lst_YYYY"]
        O2["data/processed/vectors/\nwards.gpkg, osm_*.gpkg"]
    end

    subgraph P2["Phase 2 outputs"]
        O3["lulc_YYYY.tif"]
        O4["results/tables/\naccuracy_YYYY.csv, transition_*.csv"]
    end

    subgraph P3["Phase 3 outputs"]
        O5["lst_YYYY.tif, utfvi_YYYY.tif"]
        O6["results/tables/\nsuhi.csv, lst_by_class.csv, correlations.csv"]
    end

    subgraph P4["Phase 4 outputs"]
        O7["data/processed/grid_500m.gpkg"]
        O8["hotspots_YYYY, chronic_hotspots"]
        O9["rf_model.joblib, shap_*.png"]
        O10["wards_hvi.gpkg"]
    end

    subgraph P5["Phase 5 outputs"]
        O11["PostGIS tables + sql/queries.sql"]
        O12["results/scenario_2035.csv, lulc_2035_*.tif"]
        O13["GEE App + optional Streamlit"]
    end

    subgraph P6["Phase 6 outputs"]
        O14["release/ (Zenodo package)"]
        O15["reports/final_report.pdf"]
    end

    R1 --> O1
    R2 --> O1
    R3 --> O1
    R4 --> O2
    R5 --> O2
    R6 --> O3
    O1 --> O3 --> O4
    O1 --> O5 --> O6
    O3 --> O7
    O5 --> O7
    O2 --> O7
    O7 --> O8 --> O10
    O7 --> O9 --> O10
    O3 --> O12
    O9 --> O12
    O8 --> O11
    O10 --> O11
    O11 --> O13
    O12 --> O13
    O11 --> O14
    O13 --> O15
```

## A.4 The loop every task follows (for humans and agents)

```mermaid
flowchart LR
    T["Pick next task\n(T-N.x) in current phase"] --> I["Implement in the file\nnamed by the task"]
    I --> R["Run script +\nmake check"]
    R -->|fails| F["Fix or log blocker\nin HUMAN_TODO.md"]
    F --> I
    R -->|passes| M["Write metric to\nresults/metrics.json"]
    M --> C["Commit with task ID\ne.g. feat T-2.4 lulc rf"]
    C --> G{"All tasks done\nand GATE passes?"}
    G -->|no| T
    G -->|yes| TAG["Tag phase-N-done\nupdate PROGRESS.md"]
```

---

# Part B: Rules for AI agents and humans

## B.1 Hard rules (apply to every phase)

1. **Never invent numbers.** Every number in the README, report, slides or resume bullets must come from `results/metrics.json` or a CSV in `results/tables/`, produced by a script in this repo. If a value is not yet computed, write `TBD`, never a guess.
2. **Stop at human-only steps.** The following cannot be done by an agent: Earth Engine authentication/approval, downloading from Google Drive, digitising training points in Google Earth/QGIS, uploading to Zenodo, publishing the Earth Engine App, recording the demo. When reached, append a line to `HUMAN_TODO.md` (task ID, what is needed, exact file to produce) and continue with any independent task.
3. **No secrets in git.** Earth Engine credentials, Zenodo tokens and DB passwords go in `.env` (gitignored). Commit `.env.example` only.
4. **One config file.** Epochs, class codes, paths, seeds, thresholds, CRS, grid size all live in `config/config.yaml`. No magic numbers in scripts.
5. **Deterministic.** Seed everything with `config.seed` (default 42). Same inputs must give the same outputs.
6. **Same grid everywhere.** All rasters share one grid (Part C.3). A script that produces a raster off-grid is a bug.
7. **Small commits tagged with task IDs.** Format: `T-2.4: train RF for 2015 (OA 0.87)`. Tag each finished phase `phase-N-done`.
8. **Gate before moving on.** Run `make check PHASE=N`. If a gate fails, fix it or invoke the fallback in Part G; do not skip.
9. **Honesty over polish.** If accuracy is lower than target, report the real value and the reason. LST is skin temperature, not air temperature. Results are associations, not causation.
10. **Large files stay out of git.** Rasters live in `data/` (gitignored) and are listed in `data/MANIFEST.md` with source, date, checksum. Commit scripts, configs, small CSV/GPKG results, figures.

## B.2 How to launch an agent on a phase

Paste this into Claude Code / Codex at the repo root (replace `N`):

```
Read IMPLEMENTATION_PLAN.md (Parts B, C, D and Phase N in Part E) and project_idea.md section 6.
Execute the tasks of Phase N in order. For each task: create/modify only the files named in the task,
run it, run `make check PHASE=N`, record metrics via src/heatscape/metrics.py, and commit with the task ID.
If a task needs a human step, append it to HUMAN_TODO.md and move to the next independent task.
Stop when the Phase N gate passes or when only human tasks remain. Do not start Phase N+1.
```

| Phase | One-line agent prompt |
|---|---|
| 0 | "Execute Phase 0: scaffold repo per Part D, write config.yaml, Makefile, Docker compose, tests skeleton." |
| 1 | "Execute Phase 1: implement gee_utils.py composites and exports, fetch OSM/wards, snap and verify grid." |
| 2 | "Execute Phase 2: build point-splitting, RF classification, accuracy tables, change detection." |
| 3 | "Execute Phase 3: LST, SUHI, UTFVI, class-wise stats, correlations, MODIS cross-check." |
| 4 | "Execute Phase 4: 500 m grid, zonal stats, Moran/Gi*, chronic hotspots, RF+SHAP, HVI with sensitivity." |
| 5 | "Execute Phase 5: PostGIS load, SQL + index timing, Markov/CA back-test and 2035 scenarios, GEE App code." |
| 6 | "Execute Phase 6: figures, report skeleton from metrics.json, README, release package, fresh-clone test." |

## B.3 Human roles (4 people)

| Code | Role | Owns |
|---|---|---|
| **A** | Remote sensing lead | Phases 1-2: composites, labels, RF classification, accuracy, change detection |
| **B** | LST and statistics lead | Phases 3-4: LST/UHI, correlations, MODIS check, Moran/Gi*, chronic hotspots |
| **C** | ML and database lead | Phases 4-5: grid features, RF/SHAP/GWR, HVI, PostGIS, SQL, index timing |
| **D** | Product and integration lead | Phases 5-6: scenario model, dashboard, release, README/report, demo |

Everyone digitises training points, everyone can run `make check`, and everyone reviews each other's gate. With 3 people merge D into B and C. With 2 people drop GWR, Streamlit and GeoServer.

---

# Part C: Global conventions

## C.1 Fixed project decisions (from `project_idea.md`)

| Item | Decision |
|---|---|
| Study area | Bengaluru ward union (**core AOI**) plus an 8 km buffer (**analysis AOI**, supplies the rural reference for UHI) |
| Epochs | 1995, 2005, 2015, 2025, each a **3-year dry-season (Jan-Apr) median composite**: 1994-96, 2004-06, 2014-16, 2024-26 |
| Fallback epoch | If 1995 is unusable (see G): replace by 2000 (1999-2001) and update config everywhere |
| LULC classes | 1 Built-up, 2 Tree/dense vegetation, 3 Cropland/grass/shrub, 4 Water, 5 Barren/open |
| Classifier | `ee.Classifier.smileRandomForest`, 150 trees, seed 42 |
| LST source | Landsat C2 L2 surface temperature band (`ST_B6` for L5/L7, `ST_B10` for L8/L9), converted to Celsius |
| Analysis grid | 500 m fishnet in EPSG:32643 |
| Decision unit | Ward polygons (fallback: 1 km fishnet) |
| Storage CRS | EPSG:4326 for vector distribution, **EPSG:32643 (UTM 43N) for all raster work, area and distance maths** |

## C.2 Class codes and label remapping

| Code | Class | ESA WorldCover codes mapped here | Dynamic World labels mapped here |
|---|---|---|---|
| 1 | Built-up | 50 | 6 (built) |
| 2 | Tree | 10, 95 | 1 (trees) |
| 3 | Cropland/grass/shrub | 20, 30, 40 | 2 (grass), 4 (crops), 5 (shrub_and_scrub), 3 (flooded_veg) |
| 4 | Water | 80, 90 | 0 (water) |
| 5 | Barren | 60, 100 | 7 (bare) |
| (ignore) | | 70 | 8 |

WorldCover band name is `Map`. Dynamic World band is `label`; take the **mode** over the epoch window to get a stable label.

## C.3 The one-grid rule (critical)

All rasters must be exported with identical `crs`, `scale` and `crsTransform` so they overlay pixel-for-pixel.

1. Compute the analysis AOI bounds in EPSG:32643 and **snap** them outward to multiples of 30 m: `xmin = floor(xmin/30)*30`, `ymax = ceil(ymax/30)*30`.
2. Store `grid_origin_x`, `grid_origin_y`, `ncols`, `nrows` in `config/grid.json` (written by `scripts/00_make_grid_spec.py`).
3. Every export uses `crsTransform=[30, 0, xmin, 0, -30, ymax]`, `crs="EPSG:32643"`, `region=aoi`.
4. `scripts/04_verify_gee_grid.py` checks every aligned Earth Engine raster asset for the same CRS and transform. `tests/test_grid_alignment.py` also checks any optional local GeoTIFF copies.

Pixel area is then exactly 900 m², so `area_km2 = pixel_count * 900 / 1e6`.

### C.3.1 Raster residency (default)

Keep Landsat composites, LULC, LST, DEM, slope, MODIS and WorldPop images as Earth Engine assets. Do not download satellite GeoTIFFs for the standard workflow. Run pixel-level classification, map algebra, zonal reductions and raster QA against the EE assets. Export compact CSV/GeoJSON summaries (training samples, 500 m cell features, ward/year statistics and scenario tables) for Python, PySAL, SHAP and PostGIS. Drive GeoTIFF copies are opt-in for workflows that specifically require local raster files. Ward and OSM vectors remain local for GIS review and PostGIS; the ward boundary input itself is a small vector file.

## C.4 Naming conventions

| Thing | Pattern | Example |
|---|---|---|
| Rasters | `{layer}_{year}.tif` | `lulc_2015.tif`, `lst_2025.tif`, `ndvi_1995.tif` |
| Future rasters | `lulc_{year}_{scenario}.tif` | `lulc_2035_bau.tif`, `lulc_2035_green.tif` |
| Tables | `results/tables/{topic}_{year or pair}.csv` | `accuracy_2005.csv`, `transition_1995_2005.csv` |
| Figures | `reports/figures/figNN_{slug}.png` (300 dpi) | `fig03_lulc_four_epochs.png` |
| Scripts | `scripts/NN_{verb}_{noun}.py` | `scripts/20_classify_lulc.py` |
| Package modules | `src/heatscape/{module}.py` | `src/heatscape/gee_utils.py` |
| Training points | `data/training_points/points_{year}.csv` | columns `id,year,class,lon,lat,split,source,annotator` |
| GEE assets | `projects/<PROJECT>/assets/heatscape/{layer}_{year}` | `.../lulc_2015` |

## C.5 `metrics.json` contract

`src/heatscape/metrics.py` exposes `log_metric(key: str, value, note: str = "")`, which merges into `results/metrics.json` (creating it if needed). Required keys by phase (the report and resume bullets read these):

| Phase | Keys |
|---|---|
| 2 | `lulc.oa.{year}`, `lulc.kappa.{year}`, `lulc.f1.{year}.{class}`, `area_km2.{class}.{year}`, `change.built_gain_km2.1995_2025`, `change.veg_to_built_km2.1995_2025`, `change.top3_transitions` |
| 3 | `lst.mean_c.{year}`, `lst.by_class_c.{class}.{year}`, `suhi.{year}`, `corr.lst_ndvi.{year}`, `corr.lst_ndbi.{year}`, `modis.r`, `modis.bias_c`, `modis.rmse_c` |
| 4 | `moran.I.{year}`, `moran.p.{year}`, `hotspot.count_hot95.{year}`, `chronic.n_cells`, `chronic.area_km2`, `rf.cv_r2`, `rf.cv_rmse_c`, `ols.cv_r2`, `shap.top5`, `hvi.top10_wards`, `hvi.rank_stability_spearman` |
| 5 | `db.q1_ms_noindex`, `db.q1_ms_index`, `db.speedup_q1`, `scenario.backtest_kappa`, `scenario.backtest_fom`, `scenario.lst_delta_bau_c`, `scenario.lst_delta_green_c` |

---

# Part D: Repository layout and tech stack

This extends section 9 of `project_idea.md`. Reusable logic lives in an importable package (`src/heatscape/`), thin runnable steps live in `scripts/`, and notebooks are only for exploration and figures. This is what makes the project agent-friendly and reproducible.

## D.1 Repository tree (create exactly this in Phase 0)

```
heatscape/
├── README.md                    # what, why, how to run, figure gallery (Phase 6)
├── IMPLEMENTATION_PLAN.md       # this file
├── project_idea.md              # idea and methodology
├── PROGRESS.md                  # one line per finished task (agents append)
├── HUMAN_TODO.md                # steps only humans can do (agents append)
├── LICENSE                      # MIT for code
├── Makefile
├── requirements.txt
├── docker-compose.yml           # PostGIS
├── .env.example                 # GEE_PROJECT, PG_* vars (no secrets)
├── .gitignore                   # data/, .env, *.tif, __pycache__, .ipynb_checkpoints
├── config/
│   ├── config.yaml              # single source of truth (D.4)
│   └── grid.json                # written by scripts/00_make_grid_spec.py
├── gee/                         # JavaScript for the Earth Engine App only
│   └── 04_dashboard_app.js
├── src/heatscape/
│   ├── __init__.py
│   ├── config.py                # load_config(), paths helper
│   ├── metrics.py               # log_metric()
│   ├── gee_utils.py             # masking, composites, indices, exports
│   ├── labels.py                # point splitting, WorldCover/DW label helpers
│   ├── raster_utils.py          # read/align/stack rasters, zonal stats
│   ├── change.py                # transition matrices
│   ├── lst_metrics.py           # SUHI, UTFVI
│   ├── spatial_stats.py         # weights, Moran, Gi*, chronic hotspots
│   ├── drivers.py               # feature table, VIF, RF, spatial CV, SHAP
│   ├── hvi.py                   # normalisation, HVI, sensitivity
│   ├── scenario.py              # Markov, suitability, allocation, back-test
│   └── db.py                    # PostGIS load helpers
├── scripts/                     # runnable, numbered steps (each reads config)
│   ├── 00_make_grid_spec.py
│   ├── 01_export_composites.py
│   ├── 02_fetch_vectors.py
│   ├── 03_export_ancillary.py
│   ├── 10_split_points.py
│   ├── 20_classify_lulc.py
│   ├── 21_accuracy.py
│   ├── 22_change_detection.py
│   ├── 30_lst_uhi.py
│   ├── 31_class_lst_corr.py
│   ├── 32_modis_check.py
│   ├── 40_build_grid_features.py
│   ├── 41_hotspots.py
│   ├── 42_drivers_rf_shap.py
│   ├── 43_hvi.py
│   ├── 50_load_postgis.py
│   ├── 51_index_benchmark.py
│   ├── 52_scenario_2035.py
│   ├── 60_make_figures.py
│   └── 61_build_release.py
├── notebooks/                   # exploration only; never the only place logic lives
├── sql/
│   ├── schema.sql
│   ├── indexes.sql
│   ├── queries.sql              # Q1-Q3 plus extras
│   └── load_data.md
├── app/
│   └── streamlit_app.py         # optional dashboard tier
├── data/                        # gitignored except MANIFEST.md and training_points
│   ├── MANIFEST.md
│   ├── raw/
│   ├── training_points/
│   └── processed/
│       ├── rasters/
│       └── vectors/
├── results/
│   ├── metrics.json
│   ├── tables/
│   └── models/
├── reports/
│   ├── final_report.pdf
│   └── figures/
├── release/                     # Zenodo package built by scripts/61_build_release.py
└── tests/
    ├── test_grid_alignment.py
    ├── test_lulc_outputs.py
    ├── test_lst_outputs.py
    ├── test_grid_features.py
    ├── test_hotspots.py
    ├── test_hvi.py
    ├── test_scenario.py
    └── test_metrics_keys.py
```

## D.2 Tech stack

| Layer | Tool | Why |
|---|---|---|
| Remote sensing and cloud compute | Google Earth Engine (Python `earthengine-api` + `geemap`; JS Code Editor for the App) | No big downloads, free for research |
| Raster and vector | `rasterio`, `rasterstats`, `geopandas`, `shapely`, `pyproj`, `numpy`, `pandas` | Standard Python GIS |
| ML and stats | `scikit-learn`, `statsmodels` (VIF, OLS), `shap`, `libpysal`, `esda`, optional `mgwr` | RF, explainability, spatial statistics |
| OSM access | `osmnx`/Overpass and `geopandas` | Roads, parks, water; built-up area comes from GEE classification |
| Spatial DB | PostgreSQL + PostGIS in Docker, `sqlalchemy`, `psycopg2-binary`, `geoalchemy2` | Spatial SQL and GiST indexing |
| Visualisation | `matplotlib`, `contextily` (optional basemap), `folium` / `leafmap` | Figures and web maps |
| Dashboard | Earth Engine App (MVP), Streamlit (optional), GeoServer (stretch) | Three tiers (project_idea 6.11) |
| Quality | `pytest`, `ruff`, `make` | Gates become executable |
| Cartography/QA | QGIS | Visual checks and training-point digitising |
| VCS | Git + GitHub | Deliverable |

## D.3 `requirements.txt`

```
earthengine-api
geemap
numpy
pandas
geopandas
shapely
pyproj
rasterio
rasterstats
scikit-learn
statsmodels
shap
libpysal
esda
mgwr
osmnx
matplotlib
contextily
folium
leafmap
sqlalchemy
geoalchemy2
psycopg2-binary
pyyaml
python-dotenv
joblib
pytest
ruff
streamlit
streamlit-folium
```

Pin exact versions after the first successful `make setup` (`pip freeze > requirements.lock.txt`) so the fresh-clone test in Phase 6 is reproducible.

## D.4 `config/config.yaml` (create in Phase 0)

```yaml
project: heatscape
city: Bengaluru
seed: 42

crs:
  storage: "EPSG:4326"
  analysis: "EPSG:32643"
pixel_size_m: 30

aoi:
  wards_path: data/processed/vectors/wards.gpkg
  buffer_km: 8

season:
  months: [1, 4]            # Jan-Apr dry season

epochs:
  1995: {years: [1994, 1996], kind: L57, collections: ["LANDSAT/LT05/C02/T1_L2"]}
  2005: {years: [2004, 2006], kind: L57, collections: ["LANDSAT/LT05/C02/T1_L2"]}
  2015: {years: [2014, 2016], kind: L89, collections: ["LANDSAT/LC08/C02/T1_L2"]}
  2025: {years: [2024, 2026], kind: L89, collections: ["LANDSAT/LC08/C02/T1_L2", "LANDSAT/LC09/C02/T1_L2"]}

lulc:
  classes: {1: built, 2: tree, 3: crop_grass_shrub, 4: water, 5: barren}
  rf_trees: 150
  bands: [blue, green, red, nir, swir1, swir2, ndvi, ndbi, mndwi]   # NO lst here (avoid leakage)
  min_points_per_class: 60
  target_points_per_class: 100
  block_size_m: 5000
  train_fraction: 0.7
  target_oa: 0.85
  smooth_majority_kernel_px: 1      # 3x3 majority filter radius; 0 disables

lst:
  scale_gain: 0.00341802
  scale_offset: 149.0
  min_valid_fraction_cell: 0.5
  reference:
    exclude_classes: [1, 4]         # built-up and water excluded from rural reference
    elevation_tolerance_m: 100      # optional filter

grid:
  cell_size_m: 500
  fallback_cell_size_m: 1000

hotspots:
  confidence_levels: {hot99: 2.576, hot95: 1.960, hot90: 1.645}
  permutations: 999
  chronic_min_epochs: 4             # hotspot (>=hot95) in this many epochs

drivers:
  response_year: 2025
  rf_trees: 300
  cv_folds: 5
  shap_sample: 2000
  vif_threshold: 10

hvi:
  weights_baseline: [1, 1, 1]
  weights_sensitivity:
    exposure_heavy: [2, 1, 1]
    sensitivity_heavy: [1, 2, 1]
    capacity_heavy: [1, 1, 2]

scenario:
  backtest: {from: 2005, to: 2015, predict: 2025}
  future_year: 2035
  green_conversion_fractions: [0.0, 0.05, 0.10, 0.20]

db:
  host: localhost
  port: 5432
  name: heatscape
  user: heatscape
  # password via .env PG_PASSWORD

gee:
  project_env: GEE_PROJECT          # read project id from env var
  drive_folder: heatscape
  asset_root: heatscape
```

## D.5 `docker-compose.yml`

```yaml
services:
  db:
    image: postgis/postgis:16-3.4
    container_name: heatscape_db
    environment:
      POSTGRES_DB: heatscape
      POSTGRES_USER: heatscape
      POSTGRES_PASSWORD: ${PG_PASSWORD:-heatscape_dev}
    ports: ["5432:5432"]
    volumes: ["pgdata:/var/lib/postgresql/data"]
volumes:
  pgdata:
```

## D.6 `Makefile` (targets agents should rely on)

```make
PY=python
.PHONY: setup check lint db-up db-down phase0 phase1 phase2 phase3 phase4 phase5 phase6

setup:          ; pip install -r requirements.txt
lint:           ; ruff check src scripts tests
db-up:          ; docker compose up -d db
db-down:        ; docker compose down

# make check PHASE=2  -> runs only tests for that phase (marker or file map below)
check:
	@case "$(PHASE)" in \
	 0) pytest -q tests/test_metrics_keys.py -k phase0 ;; \
	 1) pytest -q tests/test_grid_alignment.py ;; \
	 2) pytest -q tests/test_grid_alignment.py tests/test_lulc_outputs.py ;; \
	 3) pytest -q tests/test_lst_outputs.py ;; \
	 4) pytest -q tests/test_grid_features.py tests/test_hotspots.py tests/test_hvi.py ;; \
	 5) pytest -q tests/test_scenario.py ;; \
	 6) pytest -q ;; \
	 *) pytest -q ;; \
	esac

phase1: ; $(PY) scripts/00_make_grid_spec.py && $(PY) scripts/01_export_composites.py && $(PY) scripts/02_fetch_vectors.py && $(PY) scripts/03_export_ancillary.py
phase2: ; $(PY) scripts/10_split_points.py && $(PY) scripts/20_classify_lulc.py && $(PY) scripts/21_accuracy.py && $(PY) scripts/22_change_detection.py
phase3: ; $(PY) scripts/30_lst_uhi.py && $(PY) scripts/31_class_lst_corr.py && $(PY) scripts/32_modis_check.py
phase4: ; $(PY) scripts/40_build_grid_features.py && $(PY) scripts/41_hotspots.py && $(PY) scripts/42_drivers_rf_shap.py && $(PY) scripts/43_hvi.py
phase5: ; $(PY) scripts/50_load_postgis.py && $(PY) scripts/51_index_benchmark.py && $(PY) scripts/52_scenario_2035.py
phase6: ; $(PY) scripts/60_make_figures.py && $(PY) scripts/61_build_release.py
```

## D.7 `.env.example`

```
GEE_PROJECT=your-gee-cloud-project-id
PG_PASSWORD=heatscape_dev
ZENODO_TOKEN=            # never commit the real token
```

---

# Part E: Phase-by-phase implementation

**Template used for every phase:** Goal · Owner · Days · Depends on · Inputs · Tasks (with IDs, files, details) · Outputs · **Gate** · Pitfalls · Git milestone.

---

## PHASE 0: Setup and scoping

- **Goal:** everyone can run the toolchain; scope frozen; empty-but-valid repo.
- **Owner:** D (lead), all members for accounts.
- **Days:** 01-02. **Depends on:** nothing.
- **Inputs:** this plan, `project_idea.md`, `proposal.pdf`.

### Tasks

**T-0.1 Accounts and tools (HUMAN).** Each member: Google account → sign up for Google Earth Engine (non-commercial) and create/select a Cloud project (note the project ID); install QGIS, Google Earth Pro, Python 3.10+ (venv), Git, Docker Desktop. Record the shared `GEE_PROJECT` in each person's local `.env`.
*Output:* `HUMAN_TODO.md` ticked; screenshot not required.

**T-0.2 Scaffold repo.** Create the tree in D.1 with empty `__init__.py` files, the `.gitignore`, `.env.example`, `requirements.txt` (D.3), `docker-compose.yml` (D.5), `Makefile` (D.6), `config/config.yaml` (D.4), `PROGRESS.md`, `HUMAN_TODO.md`, `data/MANIFEST.md` (table header: file, source, date, CRS, checksum).

**T-0.3 Implement `src/heatscape/config.py` and `metrics.py`.**
```python
# config.py
import yaml, os
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
def load_config():
    with open(ROOT / "config" / "config.yaml") as f:
        return yaml.safe_load(f)
def p(*parts):           # path helper: p("data","processed","rasters")
    return ROOT.joinpath(*parts)

# metrics.py
import json
from .config import p
def log_metric(key, value, note=""):
    path = p("results", "metrics.json"); path.parent.mkdir(parents=True, exist_ok=True)
    d = json.loads(path.read_text()) if path.exists() else {}
    d[key] = {"value": value, "note": note}
    path.write_text(json.dumps(d, indent=2, default=float))
```

**T-0.4 Smoke test Earth Engine (HUMAN then agent).** Human runs `earthengine authenticate` once. Agent writes `scripts/00_smoke_gee.py`: `ee.Initialize(project=os.environ["GEE_PROJECT"])`; print the size of `LANDSAT/LC08/C02/T1_L2` filtered to Bengaluru and one date range; must print a positive integer.

**T-0.5 Database smoke test.** `make db-up`; a Python snippet connects with SQLAlchemy and runs `SELECT PostGIS_Version();`.

**T-0.6 Test skeletons.** Create every test file in `tests/` with at least one placeholder `def test_placeholder(): assert True` so `make check` runs. `test_metrics_keys.py` gets a real test that `config.yaml` loads and the four epochs exist.

**T-0.7 Freeze scope.** Confirm in `README.md` (stub): city, epochs, 5 classes, 500 m grid, ward unit, dashboard tier MVP = Earth Engine App. Submit the proposal.

### Outputs
Repo on GitHub with all four members as collaborators; `make check PHASE=0` green; `PROGRESS.md` first entries.

### GATE 0
- `python scripts/00_smoke_gee.py` prints a positive image count.
- `docker compose up -d db` works and `SELECT PostGIS_Version()` returns a version.
- `make check PHASE=0` passes; every member can `git pull` and run it.

### Pitfalls
GEE project registration for non-commercial use may be required before `ee.Initialize` works; do it on Day 1. On Windows, Docker needs WSL2; if impossible, use Phase 5 fallback (SpatiaLite/GeoPackage).

**Git milestone:** tag `phase-0-done`.

---

## PHASE 1: Data acquisition and pre-processing

- **Goal:** four clean, comparable, grid-aligned composites per epoch with indices and LST; vector layers ready; ancillary rasters on the same grid.
- **Owner:** A (composites), C (vectors/ancillary).
- **Days:** 03-06. **Depends on:** Gate 0.
- **Inputs:** GEE catalogs (IDs in `project_idea.md` section 5), ward boundaries, OSM.

### Tasks

**T-1.1 Ward boundaries and AOI (C).** `scripts/02_fetch_vectors.py` part 1. The selected source is the OpenCity/Greater Bengaluru Authority final 2025 ward map (369 wards; direct GeoJSON mirror and source links in `config/config.yaml`), confirmed by the project owner for this analysis. Clean: make valid geometries, assign unique `ward_id` and `ward_name`, reproject. Save `data/processed/vectors/wards.gpkg` (layer `wards`, EPSG:4326) and a UTM copy. Dissolve → core AOI; buffer by `aoi.buffer_km` in UTM → analysis AOI saved as `aoi_core.gpkg`, `aoi_analysis.gpkg`.
*If wards are unavailable:* generate a 1 km fishnet over the core AOI named `wards.gpkg` with `ward_id = cell_id` and set `hvi.unit = "fishnet"` in config (see Part G).
*Metric:* `n_wards`, `aoi_core_area_km2`.

**T-1.2 Grid spec (A).** `scripts/00_make_grid_spec.py` implements C.3: reads `aoi_analysis_utm.gpkg`, snaps bounds to 30 m multiples in EPSG:32643, writes `config/grid.json` with `xmin, ymax, ncols, nrows, crs, pixel_size` and the affine transform.

**T-1.3 GEE utilities (A).** `src/heatscape/gee_utils.py`:
```python
import ee
NAMES = ["blue", "green", "red", "nir", "swir1", "swir2"]
BANDS = {
  "L57": {"sr": ["SR_B1","SR_B2","SR_B3","SR_B4","SR_B5","SR_B7"], "st": "ST_B6"},
  "L89": {"sr": ["SR_B2","SR_B3","SR_B4","SR_B5","SR_B6","SR_B7"], "st": "ST_B10"},
}
def clear_mask(img):
    qa = img.select("QA_PIXEL")
    return (qa.bitwiseAnd(1 << 1).eq(0).And(qa.bitwiseAnd(1 << 2).eq(0))
              .And(qa.bitwiseAnd(1 << 3).eq(0)).And(qa.bitwiseAnd(1 << 4).eq(0)))
def prep(kind, cfg):
    b = BANDS[kind]
    def _f(img):
        sr = img.select(b["sr"]).multiply(0.0000275).add(-0.2).rename(NAMES)
        lst = (img.select(b["st"]).multiply(cfg["lst"]["scale_gain"])
                 .add(cfg["lst"]["scale_offset"]).subtract(273.15).rename("lst"))
        return sr.addBands(lst).updateMask(clear_mask(img))
    return _f
def add_indices(img):
    return img.addBands([
        img.normalizedDifference(["nir","red"]).rename("ndvi"),
        img.normalizedDifference(["swir1","nir"]).rename("ndbi"),
        img.normalizedDifference(["green","swir1"]).rename("mndwi")])
def epoch_composite(epoch_cfg, season, aoi, cfg):
    colls = None
    for cid in epoch_cfg["collections"]:
        c = ee.ImageCollection(cid)
        colls = c if colls is None else colls.merge(c)
    y0, y1 = epoch_cfg["years"]
    c = (colls.filterBounds(aoi)
              .filter(ee.Filter.calendarRange(y0, y1, "year"))
              .filter(ee.Filter.calendarRange(season[0], season[1], "month"))
              .map(prep(epoch_cfg["kind"], cfg)))
    return add_indices(c.median()).clip(aoi), c.size()      # also return scene count
def export_to_drive(img, name, region, grid, folder):
    t = ee.batch.Export.image.toDrive(image=img.float(), description=name, folder=folder,
        fileNamePrefix=name, region=region, crs=grid["crs"],
        crsTransform=[grid["pixel_size"],0,grid["xmin"],0,-grid["pixel_size"],grid["ymax"]],
        maxPixels=1e10, fileFormat="GeoTIFF")
    t.start(); return t
def export_to_asset(img, asset_id, region, grid):   # same transform, for the dashboard
    ...
```
Notes: all L8/L9 and L5/L7 images are converted to the same band names; composites exclude LST from classification (see config).

**T-1.4 Export composites (A).** `scripts/01_export_composites.py`: for each epoch export `composite_{year}` (bands blue…swir2, ndvi, ndbi, mndwi; float32) and `lst_{year}` (single band, °C) as Earth Engine assets. They are the raster source of truth for later GEE work and the dashboard. Drive GeoTIFF copies are optional via `--also-drive`. Log `scene_count.{year}` and `masked_fraction.{year}` (fraction of AOI pixels with no valid data after compositing; compute with `reduceRegion(mean)` of the mask).

**T-1.5 Visual QA (A, HUMAN eyes).** Run `gee/01_phase1_visual_qa.js` in the Code Editor. Toggle each epoch's true colour, false colour (NIR-red-green), NDVI, NDBI, MNDWI and LST layers. Check for large cloud blotches, visible vegetation at Cubbon Park/Lalbagh, distinguishable water and higher NDBI in the city core. Record findings in `results/tables/qa_notes_phase1.md`; the project owner may sign off without a second reviewer.

**T-1.6 OSM layers (C).** `scripts/02_fetch_vectors.py` part 2: query the analysis AOI for roads (`highway`), parks (`leisure=park|garden`, `landuse=recreation_ground|forest`), and water (`natural=water`, `waterway`), one layer at a time. Reproject to EPSG:32643 and save `osm_roads.gpkg`, `osm_parks.gpkg`, and `osm_water.gpkg`. Do not query building polygons: that full-area Overpass response exceeds available laptop RAM. Use the GEE-derived built-up class/fraction instead. OSMnx HTTP responses are cached on disk, but each requested layer is still assembled in memory while it is processed.

**T-1.7 Ancillary rasters (C).** `scripts/03_export_ancillary.py`: export as Earth Engine assets on the aligned grid `dem` (SRTM `USGS/SRTMGL1_003`), `slope` (`ee.Terrain.slope`), `modis_lst_YYYY` (MOD11A2 `LST_Day_1km`, scale 0.02 → Kelvin, minus 273.15, same Jan-Apr windows, only for years ≥ 2000: 2005, 2015, 2025; 1995 has no MODIS). Export `worldpop_{year}` at nominal native 100 m on a separate grid; use the nearest available year and document it for zonal stats. Drive copies are optional with `--also-drive`.

**T-1.8 Alignment test (A).** Implement `tests/test_grid_alignment.py` to validate the snapped grid specification and any optional local GeoTIFFs. `scripts/04_verify_gee_grid.py` checks that all aligned Earth Engine raster assets use the same CRS and transform; WorldPop assets are expected to remain on their native grid.

### Outputs
`wards.gpkg`, `aoi_*.gpkg`, `osm_*.gpkg`, aligned Earth Engine image assets for composites/LST/DEM/slope/MODIS, native-grid WorldPop assets, optional local GeoTIFF copies, `config/grid.json`, `results/tables/qa_notes_phase1.md`, metrics `scene_count.*`, `masked_fraction.*`, `n_wards`.

### GATE 1
- `make check PHASE=1` passes (grid spec valid; all Earth Engine assets aligned; any optional local rasters aligned).
- `masked_fraction.{year}` < 0.10 for every epoch (else apply Part G trigger R-02).
- LST ranges physically plausible for a Jan-Apr tropical plateau city: scene-wide 2nd-98th percentile roughly 20-50 °C; no values < 0 or > 70 °C after masking.
- Visual QA observations recorded and signed off by the project owner.

### Pitfalls
Do not mix different seasons across epochs. Landsat 7 SLC-off stripes if you add L7 for 2005: only use it to fill gaps and never alone. If `ST_B6` has many masked pixels in 1995 (missing emissivity inputs), record it, because it directly affects Phase 3.

**Git milestone:** tag `phase-1-done`.

---

## PHASE 2: LULC mapping and change detection

- **Goal:** four validated land-cover maps (1995, 2005, 2015, 2025) and quantified change.
- **Owner:** A (lead); everyone digitises points.
- **Days:** 05-12. **Depends on:** Gate 1 (composites exist; label work can start earlier on Day 05).
- **Inputs:** `composite_{year}` Earth Engine assets (or optional `composite_{year}.tif` copies), WorldCover, Dynamic World, Google Earth Pro/QGIS.

### Labelling strategy (read before T-2.1)

| Epoch | Training labels | Validation labels |
|---|---|---|
| 1995, 2005, 2015 | **Manual** points (≥100/class target; minimum 80 to retain 60 training + 20 validation) | **Manual**, spatially separated from training (block split) |
| 2025 | Auto-sampled from **stable pixels** where WorldCover 2021 (remapped) equals Dynamic World mode 2024-26 (remapped); ~300 pts/class | **Manual** only (≥50/class) so validation is independent of WorldCover (avoids circular accuracy) |

Efficiency rule: points for classes that are stable over decades (lakes, Cubbon Park / Lalbagh tree cover, old city core built-up) can be digitised once and **re-verified per year** (set `verified_years` column) instead of redigitised.
Honesty note for the report: 1995 "ground truth" is interpretation of Landsat false-colour composites plus whatever historical imagery exists; call it *reference interpretation*, not ground truth, and expect lower confidence.

### Tasks

**T-2.1 Define point protocol (A).** `data/training_points/PROTOCOL.md`: class definitions with example screenshots, minimum point separation 90 m, avoid mixed pixels (point must sit inside a ≥3×3-pixel homogeneous patch), and the CSV schema `id,year,class,lon,lat,split,source,annotator,verified_years`. `split` is filled by T-2.3, not by hand.

**T-2.2 Digitise points (ALL, HUMAN).** Each member digitises their quarter of the city (split AOI into four sectors for balanced spatial coverage). Tools: QGIS point layer over the composite, or Google Earth Pro, exported to CSV. Output `data/training_points/points_{1995,2005,2015}.csv` and `points_2025_validation.csv`. Budget ~2-3 hours per person; log the time.

**T-2.3 Block split (A).** `scripts/10_split_points.py` + `src/heatscape/labels.py`:
```python
def assign_blocks(df_utm, block_m):
    return (df_utm.geometry.x // block_m).astype(int).astype(str) + "_" + \
           (df_utm.geometry.y // block_m).astype(int).astype(str)
def split_by_block(df, train_frac, seed):
    rng = np.random.default_rng(seed)
    blocks = df["block"].unique(); rng.shuffle(blocks)
    n_train = int(len(blocks) * train_frac)
    train_blocks = set(blocks[:n_train])
    df["split"] = np.where(df["block"].isin(train_blocks), "train", "val")
    return df
```
Check class balance of both splits; if any class has < 20 validation points, reshuffle with the next seed and note it. For 2025: training points come from the auto-sample, validation = manual file. Write `data/training_points/points_{year}_split.csv`. Log `n_train.{year}`, `n_val.{year}` per class.

**T-2.4 Auto-labels for 2025 (A).** Run `make phase2-prepare` or `scripts/20_classify_lulc.py --prepare-2025-auto`: build WorldCover 2021 (`ESA/WorldCover/v200`, band `Map`) and Dynamic World `label` mode over 2024-01-01 to 2026-04-30, remap via C.2, retain agreeing classes and erode 3×3 interiors for built-up/tree/water. `stratifiedSample` at 30 m, seed 42, up to 300 points/class, geometries enabled. Retrieve only the compact sample table to save `data/training_points/points_2025_train_auto.csv` reproducibly.

**T-2.5 Train and classify per epoch (A).** `scripts/20_classify_lulc.py`:
1. Load composite from GEE (same code as Phase 1) and select `lulc.bands` from config (**no `lst`**).
2. Upload train/val CSVs as `ee.FeatureCollection` (via `geemap.csv_to_ee` or build from lists).
3. `img.sampleRegions(collection=train, properties=["class"], scale=30, tileScale=4)`.
4. `ee.Classifier.smileRandomForest(numberOfTrees=cfg.lulc.rf_trees, seed=cfg.seed).train(...)`.
5. Classify; optional 3×3 majority filter (`focalMode`) per config.
6. Export `lulc_{year}` (`uint8`, same grid) to a GEE asset. A Drive GeoTIFF copy is optional.
7. Save the feature importance (`rf.explain()`) to `results/tables/rf_lulc_importance_{year}.json`.

**T-2.6 Accuracy assessment (A).** `scripts/21_accuracy.py`: evaluate on **validation points only** (sample classified image at points; do not recompute in GEE with training samples). Produce per year `results/tables/accuracy_{year}.csv` (confusion matrix, rows=reference, cols=map), plus overall accuracy, Kappa, producer's/user's accuracy and F1 per class; log `lulc.oa.{year}`, `lulc.kappa.{year}`, `lulc.f1.{year}.{class}`. Iteration loop if OA < target: (a) inspect confusion pairs (built-up vs barren is the classic one), (b) add/clean points in the confused areas, (c) add a texture band or another season composite if allowed by Part G, (d) re-run. Stop after 3 iterations and document.
Cross-check (2025 only, informational): % agreement with WorldCover and Dynamic World over the AOI → `lulc.agreement_worldcover_2025`.

**T-2.7 Change detection (A).** `scripts/22_change_detection.py` + `src/heatscape/change.py`:
```python
def transition_matrix(a, b, n_classes=5, nodata=0):
    m = (a != nodata) & (b != nodata)
    idx = (a[m].astype(int) - 1) * n_classes + (b[m].astype(int) - 1)
    cnt = np.bincount(idx, minlength=n_classes**2).reshape(n_classes, n_classes)
    return cnt   # rows=from, cols=to
```
For pairs (1995→2005, 2005→2015, 2015→2025, 1995→2025) calculate transition histograms against the GEE assets and save `transition_{a}_{b}.csv` in **km²** (`count*900/1e6`). Also save `area_by_class.csv` (class × year, km² and %), annual rate of change, net `built_gain_km2` and a gross "what became built-up" breakdown (share from tree, crop/grass, barren, water). Save raster change maps as GEE assets `change_{a}_{b}` (code = from*10+to) on the same grid. Log `area_km2.{class}.{year}`, `change.built_gain_km2.1995_2025`, `change.veg_to_built_km2.1995_2025`, `change.top3_transitions`.
Sanity: sum of all class areas per year equals analysis AOI valid area (±0.1%).

### Outputs
`lulc_{year}` and `change_*` GEE assets, `accuracy_*.csv`, `transition_*.csv`, `area_by_class.csv`, point/sample CSVs, RF importance files, metrics.

### GATE 2
- `make check PHASE=2` passes: raster grid alignment; values ⊂ {0..5}; class areas sum correctly; every `accuracy_{year}.csv` exists.
- `lulc.oa.{year}` ≥ 0.85 for each year **or** a written justification in `results/tables/accuracy_notes.md` (and fallback R-05 applied).
- Validation points were never used in training (test asserts the id sets are disjoint and blocks do not overlap).
- Visual check: built-up area visibly grows 1995→2025; lakes remain water; reviewed by two members.

### Pitfalls
Using `lst` as a classifier input leaks the later analysis. Validating on pixels next to training pixels inflates OA. Don't compare maps from different seasons. Don't forget majority-filter settings must be identical for every year.

### Submission deadline fallback (owner-approved deviation)
If manual labeling cannot be completed, run `make phase2-auto-fallback`. This assigns built-up from JRC GHSL built-surface history and uses fixed NDVI/MNDWI rules for other classes, then exports `lulc_{year}` assets on the shared grid. GHSL is native 100 m; the other classes are exploratory index-rule proxies. These are not Random Forest outputs, do not have independent reference labels, and cannot satisfy the OA ≥ 0.85 gate. After exports finish, `python scripts/22_change_detection.py` can create provisional area and transition summaries. State the method and limitation in the submission; do not describe these tables as accuracy-validated results. Return to the manual-label/RF workflow when time permits.

**Git milestone:** tag `phase-2-done`.

---

## PHASE 3: LST, UHI metrics and relationships

- **Goal:** quantify the heat signal and its link to land cover and vegetation.
- **Owner:** B (lead).
- **Days:** 09-14. **Depends on:** `lst_{year}.tif` (Gate 1) and `lulc_{year}.tif` (Gate 2; start LST maps before Gate 2, finish class-wise stats after).
- **Inputs:** `lst_{year}`, `composite_{year}`, `lulc_{year}`, `modis_lst_*` and `dem` Earth Engine assets (or optional local raster copies).

### Tasks

**T-3.1 LST summary and maps (B).** `scripts/30_lst_uhi.py`: read the GEE LST assets and compute mean, std, p5, p95 over the analysis AOI (valid pixels). Log `lst.mean_c.{year}`. Save map figure data (render later in Phase 6); do not download full rasters.

**T-3.2 SUHI intensity (B).** `src/heatscape/lst_metrics.py`:
```python
def suhi(lst, lulc, dem, cfg, core_mask, ring_mask):
    urban = (lulc == 1) & core_mask & np.isfinite(lst)
    ref = (~np.isin(lulc, cfg["lst"]["reference"]["exclude_classes"])) & ring_mask & np.isfinite(lst)
    # optional elevation filter: |dem - median(dem[urban])| <= tolerance
    return np.nanmean(lst[urban]) - np.nanmean(lst[ref]), urban.sum(), ref.sum()
```
`ring_mask` = analysis AOI minus core AOI. Apply masks and reducers to the GEE assets. Write `results/tables/suhi.csv` (year, urban_mean, ref_mean, SUHII, n_urban, n_ref); log `suhi.{year}`. Record the caveat that fringe areas are themselves urbanising.

**T-3.3 UTFVI (B).**
```python
def utfvi(lst_c):
    ts = lst_c + 273.15
    tm = np.nanmean(ts)
    return (ts - tm) / tm
LEVELS = [(-np.inf, 0, "none"), (0, .005, "weak"), (.005, .010, "middle"),
          (.010, .015, "strong"), (.015, .020, "stronger"), (.020, np.inf, "strongest")]
```
Save `utfvi_{year}` as a GEE asset and `utfvi_class_area_{year}.csv` (km² per level).

**T-3.4 LST by land-cover class (B).** `scripts/31_class_lst_corr.py`: mean/std LST per class per year → `results/tables/lst_by_class.csv`, log `lst.by_class_c.{class}.{year}`. Do not assume the ordering water < tree < crop < barren < built-up; report what the data shows. Also compute the built-up minus tree LST gap per year.

**T-3.5 Correlations (B).** Sample 5,000 random valid pixels per year from GEE assets (seeded; stratify by class if needed) or use the 500 m grid later. Export only the sample table, then compute Pearson and Spearman for LST vs NDVI, NDBI, MNDWI, plus OLS slope of LST on NDVI in Python. Output `results/tables/correlations.csv` (year, pair, pearson_r, spearman_rho, slope, n, p). Log `corr.lst_ndvi.{year}`, `corr.lst_ndbi.{year}`. Save samples as `results/tables/corr_sample_{year}.csv`; do not download the full rasters.
*Interpretation guardrail:* NDVI/NDBI are collinear; do not interpret them as independent effects here (that is Phase 4's VIF-controlled model).

**T-3.6 MODIS cross-check (B).** `scripts/32_modis_check.py`: for years 2005, 2015, 2025 aggregate Landsat LST to the MODIS 1 km grid (mean of valid Landsat pixels within each MODIS cell with ≥ 50 % valid coverage) and compare against the Jan-Apr mean MOD11A2 day LST: Pearson r, bias (Landsat − MODIS), RMSE. Log `modis.r`, `modis.bias_c`, `modis.rmse_c` per year. Expected: strong spatial agreement, non-zero bias (different overpass times, resolution, emissivity). 1995 is not checkable; state that.

**T-3.7 Tests (B).** `tests/test_lst_outputs.py`: LST rasters within [0, 70] °C after masking; SUHI table has four rows; correlations table has expected pair/year combinations.

### Outputs
`suhi.csv`, `utfvi_*.tif`, `utfvi_class_area_*.csv`, `lst_by_class.csv`, `correlations.csv`, `corr_sample_*.csv`, `modis_check.csv`, metrics.

### GATE 3
- `make check PHASE=3` passes.
- You can state with numbers: (i) built-up vs tree LST gap per year, (ii) SUHII per year, (iii) LST-NDVI correlation per year, (iv) MODIS agreement. If any are missing the gate fails.
- Any surprising result (e.g. a decrease in SUHII) has a written candidate explanation (season/scene differences, ring urbanisation, composite window) in `results/tables/phase3_notes.md`.

### Pitfalls
LST is skin temperature; never write "air temperature". Do not compare the *absolute* LST of 1995 and 2025 without noting sensor and calendar differences. Water bodies are cold anchors and strongly affect correlations; report with and without water if results look odd.

**Git milestone:** tag `phase-3-done`.

---

## PHASE 4: Spatial statistics, drivers and vulnerability

- **Goal:** move from maps to inference: significant hotspots, ranked drivers, ward vulnerability.
- **Owner:** B (hotspots), C (drivers, HVI).
- **Days:** 13-20. **Depends on:** Gates 2 and 3; OSM and ancillary layers (Gate 1).
- **Inputs:** GEE raster assets, `wards.gpkg`, `osm_*.gpkg`, and compact grid summary tables.

### Tasks

**T-4.1 Build the 500 m grid (C).** `scripts/40_build_grid_features.py` (+ `raster_utils.py`):
1. Create a fishnet in EPSG:32643 over the analysis AOI at `grid.cell_size_m`, keep cells intersecting the **core** AOI (decision area) but compute reference stats from the full analysis AOI separately. Columns: `cell_id`, `geometry`, `centroid`, `ward_id` (centroid-in-polygon join; cells with centroid outside all wards get `NaN`).
2. Upload the grid or build it in Earth Engine, then use `reduceRegions` against GEE raster assets for: `lst_mean` (also `lst_std`, `valid_frac`), `ndvi_mean`, `ndbi_mean`, `mndwi_mean`, and categorical LULC fractions/majority. Export only the cell-year summary table, not raster pixels.
3. Static features (once): `elev_mean`, `slope_mean`, `pop_density` (WorldPop sum per cell ÷ cell area), `built_frac` (GEE LULC built-up fraction; already computed with the LULC fractions), `road_density` (m of road per km²), `dist_water_m` and `dist_park_m` from the cell centroid to the nearest feature (`geopandas.sjoin_nearest` in UTM).
4. Drop cells with `valid_frac < lst.min_valid_fraction_cell`. Write the compact cell-year table to `results/tables/grid_features_long.csv` and join attributes to `data/processed/vectors/grid_500m.gpkg` (layer `grid`, wide format with `_YYYY` suffixes).
5. Log `grid.n_cells`, `grid.n_dropped`.
Test: `tests/test_grid_features.py` asserts no duplicate `cell_id`, class fractions sum to 1 (±0.01) per cell-year, `lst_mean` in plausible range.

**T-4.2 Spatial autocorrelation and hotspots (B).** `scripts/41_hotspots.py` + `spatial_stats.py`:
```python
import libpysal, esda, numpy as np
def make_weights(gdf):
    w = libpysal.weights.Queen.from_dataframe(gdf, use_index=True)
    w.transform = "r"; return w
def run_year(gdf, col, perms, seed):
    w = make_weights(gdf)
    mi = esda.Moran(gdf[col], w, permutations=perms)
    np.random.seed(seed)
    g = esda.G_Local(gdf[col], w, star=True, permutations=perms, seed=seed)
    z, p = g.Zs, g.p_sim
    cls = np.select([(z>=2.576)&(p<.01), (z>=1.96)&(p<.05), (z>=1.645)&(p<.10),
                     (z<=-2.576)&(p<.01), (z<=-1.96)&(p<.05), (z<=-1.645)&(p<.10)],
                    ["hot99","hot95","hot90","cold99","cold95","cold90"], "ns")
    return mi, z, p, cls
```
For each year add `gi_z_YYYY`, `gi_p_YYYY`, `hot_class_YYYY` to the grid. Chronic hotspot = `hot95`/`hot99` in ≥ `chronic_min_epochs` epochs → boolean `chronic_hot`; also `persistent_hot` (≥3 epochs). Check weights for islands (log count; drop or handle). Log `moran.I.{year}`, `moran.p.{year}`, `hotspot.count_hot95.{year}` (hot95 + hot99), `chronic.n_cells`, `chronic.area_km2`. Table `results/tables/hotspot_summary.csv`.
Document two caveats in `results/tables/phase4_notes.md`: (a) Gi* is *relative to that year's mean*, so absolute warming is shown by mean LST (Phase 3), not by hotspot counts; (b) many local tests imply multiple-testing risk, so treat `hot90` as exploratory and use `hot95+` for claims.

**T-4.3 Driver model (C).** `scripts/42_drivers_rf_shap.py` + `drivers.py`:
- Response: `lst_mean_{response_year}` (2025; optionally repeat for 2015 to check stability).
- Predictors: `ndvi_mean, ndbi_mean, mndwi_mean, pct_built, pct_tree, pct_water, elev_mean, slope_mean, road_density, dist_water_m, dist_park_m, pop_density`. `pct_built` comes from GEE LULC class fractions; do not add an OSM building-footprint feature.
- **VIF** with `statsmodels.stats.outliers_influence.variance_inflation_factor`; iteratively drop the highest VIF above `drivers.vif_threshold` **for the OLS model only**; the RF can keep correlated predictors but SHAP interpretations must note collinearity. Save `results/tables/vif.csv`.
- **OLS baseline** with the VIF-reduced set; report adjusted R² and spatial-CV R².
- **Random Forest** (`RandomForestRegressor(n_estimators=300, random_state=seed, n_jobs=-1)`) evaluated with `GroupKFold(n_splits=5)` where groups are 5 km blocks (spatial block CV). Report mean R² and RMSE (°C) → `rf.cv_r2`, `rf.cv_rmse_c`, `ols.cv_r2`.
- **SHAP:** `shap.TreeExplainer` on the final model fitted to all data, computed on a `shap_sample` of 2,000 cells; save `results/tables/shap_importance.csv`, log `shap.top5`; figures produced in Phase 6 (bar chart + 3 dependence plots: NDVI, pct_built, dist_water_m).
- Save `results/models/rf_lst_driver.joblib`.
- *Optional (C, only if time):* `mgwr` GWR with the 4-5 most important, low-VIF predictors; export local coefficient map of NDVI as `gwr_ndvi_coef.gpkg`.
- Interpretation guardrail: SHAP explains the model, not causal mechanisms.

**T-4.4 Heat Vulnerability Index (C).** `scripts/43_hvi.py` + `hvi.py`:
```python
def minmax(s): return (s - s.min()) / (s.max() - s.min())
def hvi(df, w=(1,1,1)):
    E = minmax(df["exposure"]); S = minmax(df["sensitivity"]); A = minmax(df["adaptive"])
    return (w[0]*E + w[1]*S + w[2]*(1 - A)) / sum(w)
```
Ward aggregation from the grid (area-weighted or centroid-based, say which): `exposure = mean lst_mean_2025` (alternative: `% area in hot95+`), `sensitivity = population density` (WorldPop sum ÷ ward area), `adaptive = (pct_tree + pct_water) mean`, optionally plus park proximity. Compute baseline (1,1,1) and the three sensitivity weightings in config; output `wards_hvi.gpkg` with columns `E,S,A,hvi,rank` and `hvi_rank_{scenario}`; `results/tables/hvi_top10.csv` with a one-line machine-generated reason per ward ("hot (E=0.91), dense (S=0.84), low green (A=0.12)"). Rank stability: Spearman ρ between baseline rank and each sensitivity rank and the overlap of top-10 sets → log `hvi.rank_stability_spearman`, `hvi.top10_wards`.
Test `tests/test_hvi.py`: HVI in [0,1], one row per ward, ranks unique, reproducible on re-run.

### Outputs
`grid_500m.gpkg`, `grid_features_long.csv`, `hotspot_summary.csv`, `chronic_hotspots.gpkg`, `vif.csv`, `shap_importance.csv`, `rf_lst_driver.joblib`, `wards_hvi.gpkg`, `hvi_top10.csv`, notes files, metrics.

### GATE 4
- `make check PHASE=4` passes.
- Moran's I reported with a permutation p-value for all four years (expected positive and significant for LST; if not, investigate the weights and cell filtering before proceeding).
- `rf.cv_r2` and `ols.cv_r2` both reported using **spatial** CV; RF compared against OLS honestly (if RF is not better, say so).
- HVI reproduces exactly when the script is re-run; top-10 table exists with reasons; sensitivity ranking stability reported.

**Completion record (2026-12-03):** Gate 4 passed. The owner ran the complete Phase 4 workflow and `make check PHASE=4` passed 8 tests plus generated-output validation (12,184 cell-year rows, 3,046 grid cells, 369 wards). A repeat HVI run reproduced the ward scores/ranks and both HVI summary CSVs. Results and interpretation limits are recorded in `results/tables/phase4_notes.md` and `PROGRESS.md`. Phase 2's independent LULC accuracy gate remains incomplete; therefore Phase 4 findings that use proxy LULC remain provisional.

### Pitfalls
Random K-fold overstates accuracy for spatial data. Collinearity makes OLS coefficients unstable. HVI weights are a modelling choice, so always show the sensitivity analysis. Cells that are mostly water may dominate the cold tail; consider masking cells with `pct_water > 0.5` in the driver model and mention it.

**Git milestone:** tag `phase-4-done`.

---

## PHASE 5: Spatial database, scenario forecast and dashboard

- **Goal:** turn analysis into a system: queryable spatial database, defensible 2035 scenarios, and a public dashboard.
- **Owner:** C (database), D (scenario, dashboard).
- **Days:** 17-22 (three parallel tracks). **Depends on:** Gate 4 (database and dashboard need grid, hotspots, HVI; scenario needs Phase 2 and the Phase 4 RF model).
- **Inputs:** `grid_500m.gpkg`, `wards_hvi.gpkg`, `osm_*.gpkg`, `lulc_*.tif`, `rf_lst_driver.joblib`, `change` tables.

### Track 5A: PostGIS (owner C)

**T-5.1 Schema (C).** `sql/schema.sql` implements the ER diagram in `project_idea.md` section 4.3, with one deliberate improvement: every spatial table stores **two geometries**, `geom` (EPSG:4326, for web) and `geom_utm` (EPSG:32643, for metric distance queries). Reason: `ST_DWithin(geom::geography, …)` cannot use a plain GiST index on `geom`, whereas `ST_DWithin(geom_utm, pt_utm, 1000)` can.
Tables: `wards`, `grid_cells (cell_id, ward_id, geom, geom_utm, centroid, centroid_utm)`, `cell_year_stats (cell_id, year, mean_lst_c, mean_ndvi, lulc_majority, gi_z, gi_p, hotspot_class)`, `ward_year_stats (ward_id, year, built_pct, veg_pct, water_pct, mean_lst_c, hotspot_pct, hvi)`, `osm_parks`, `osm_water`, `osm_roads`.

**T-5.2 Load data (C).** `scripts/50_load_postgis.py` + `src/heatscape/db.py`: read credentials from `.env`; `GeoDataFrame.to_postgis(..., if_exists="replace")`; then add primary keys and foreign keys via SQL; create **no spatial indexes yet** (they are created in T-5.3 so the benchmark has a before state); run `VACUUM ANALYZE`. Document the commands in `sql/load_data.md`.

**T-5.3 Index benchmark (C).** `sql/indexes.sql` (GiST on `geom`, `geom_utm`, `centroid_utm` for all spatial tables) and `scripts/51_index_benchmark.py`:
1. For each benchmark query run `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` 5 times, discard the first, take the median execution time.
2. Run **without** indexes, then create them, `ANALYZE`, run again.
3. Save `results/tables/db_timing.csv` (query_id, indexed, median_ms, plan_root_node, rows) and log `db.q1_ms_noindex`, `db.q1_ms_index`, `db.speedup_q1`.
4. Benchmark queries (put in `sql/queries.sql`):
   - **Q1** (from project_idea 6.10): top-10 wards by share of `hot99` cells in 2025 (join `wards` and `grid_cells` with `ST_Contains(w.geom_utm, g.centroid_utm)`).
   - **Q2:** hotspot cells with no park within 1 km (`NOT EXISTS … ST_DWithin(g.centroid_utm, p.geom_utm, 1000)`), the **greening-priority list**.
   - **Q3:** nearest park to a point via KNN (`ORDER BY geom_utm <-> point LIMIT 1`).
   - **Q4:** aggregate built-up cell counts/fractions within 500 m of each chronic-hotspot centroid, using the classified LULC-derived cell table.
5. Honest-scale rule: the real project tables have only thousands of cells/wards and tens or hundreds of thousands of roads at most, so report the observed index effects without promising a large speedup. If a large-table demonstration is needed, add a clearly labelled **synthetic** table of 1M points via `generate_series` and say so in the report.

**T-5.4 Export for dashboard (C).** Export `ward_year_stats`, hotspot summary and `greening_priority.csv` (Q2 output) for the dashboard and the release.

### Track 5B: Scenario forecast (owner D)

**T-5.5 Markov matrix and suitability model (D).** `src/heatscape/scenario.py`:
```python
def markov(a, b, n=5):
    m = transition_matrix(a, b, n).astype(float)          # rows=from
    rows = m.sum(1, keepdims=True); rows[rows == 0] = 1
    P = m / rows; return P                                 # P[i, j] = prob class i -> j
def expected_built_gain(P, class_pixels):                  # class_pixels: vector of pixel counts by class at t0
    n_built = 0
    for c in (2, 3, 4, 5):                                  # classes 2..5 -> built (class 1)
        n_built += class_pixels[c-1] * P[c-1, 0]
    return int(round(n_built))
```
Simplification to state explicitly in the report: the spatial model is **binary (built vs non-built)**. Built-up is treated as irreversible; the Markov matrix decides *how many* non-built pixels convert, and the suitability model decides *where*; the loss is taken from whichever class the converted pixel belonged to.
Suitability model: Random Forest classifier (or logistic regression as a baseline) predicting "became built-up between t0 and t1" for pixels that were non-built (and non-water) at t0. Features at t0: `slope`, `dist_to_built_t0` (`scipy.ndimage.distance_transform_edt` on the built mask × 30 m), `dist_to_road` (OSM roads rasterised then distance transform), `dist_to_water`, `ndvi_t0`. Train on a random sample (~200k pixels) with spatial block split; log AUC.

**T-5.6 Back-test (D).** `scripts/52_scenario_2035.py` step 1:
- Calibrate with 2005→2015 (matrix + suitability), apply to the 2015 map, predict 2025.
- Allocate: rank eligible pixels by suitability, convert the top `N = expected_built_gain` pixels to built-up.
- Compare with the **actual** `lulc_2025.tif` using: Cohen's Kappa on the binary built/non-built map, and **Figure of Merit** `FoM = hits / (hits + misses + false_alarms)` computed on the *change* pixels only (new built-up 2015→2025). Baselines: "no change" (FoM 0 by definition) and "random allocation of N pixels". Log `scenario.backtest_kappa`, `scenario.backtest_fom`, `scenario.backtest_fom_random`.
- Save `results/tables/backtest.csv` and a map `backtest_{hits,misses,false_alarms}.tif`.
- If FoM is barely above the random baseline, report that plainly and use the scenario only as an illustrative, trend-extrapolation tool (Part G R-12).

**T-5.7 Future scenarios 2035 (D).**
- **BAU:** matrix from 2015→2025 applied to 2025 → 2035 (suitability retrained on 2015→2025) → `lulc_2035_bau.tif`.
- **Green intervention (fractions in `config.scenario.green_conversion_fractions`):** from the BAU map, take built-up pixels inside **chronic-hotspot cells** ranked by lowest `pct_tree`; convert fraction `f` of them to Tree (class 2) → `lulc_2035_green_{f}.tif`. This is a proxy for adding canopy/parks at 30 m; state that real interventions are finer than a pixel.
- **LST effect:** aggregate each scenario map to the 500 m grid (new `pct_*`); recompute `ndvi_mean`, `ndbi_mean`, `mndwi_mean` as `Σ fraction_c × class-mean index (2025)`; keep all other predictors fixed; predict LST with the Phase 4 RF for both the scenario and the 2025 baseline features, and report **ΔLST = scenario − baseline** (this cancels model bias).
- **Uncertainty:** use per-tree predictions (`[t.predict(X) for t in rf.estimators_]`) to get a 5th-95th percentile range of the mean ΔLST; also report the CV RMSE as context.
- Output `results/tables/scenario_2035.csv` (scenario, f, built_km2, tree_km2, mean_dLST_c, p5, p95, hotspot_cells_dLST) and log `scenario.lst_delta_bau_c`, `scenario.lst_delta_green_c`.
- Language rule: this is a **statistical association applied to a scenario**, not a physical simulation.
- *QGIS fallback:* MOLUSCE plugin (Markov/ANN-CA) if the Python version is not working by Day 20 (Part G R-12).

### Track 5C: Dashboard (owner D)

**T-5.8 Upload assets (HUMAN + agent).** Ensure `lulc_{year}`, `lst_{year}` exist as GEE assets from Phase 1/2 exports; upload `wards_hvi` as a table asset (via `geemap.geopandas_to_ee` + export-to-asset, or shapefile zip in the Code Editor Assets tab). Set sharing to "anyone can read" so App viewers can load them.

**T-5.9 Earth Engine App MVP (D).** `gee/04_dashboard_app.js`:
```javascript
var A = 'projects/YOUR_PROJECT/assets/heatscape/';
var years = [1995, 2005, 2015, 2025];
var lulcPal = ['d73027','1a9850','fee08b','4575b4','bdbdbd'];   // built,tree,crop,water,barren
var lstVis  = {min: 22, max: 48, palette: ['313695','74add1','ffffbf','f46d43','a50026']};
var wards   = ee.FeatureCollection(A + 'wards_hvi');

function layer(kind, y) {
  if (kind === 'LULC') return ee.Image(A + 'lulc_' + y).visualize({min:1, max:5, palette: lulcPal});
  if (kind === 'LST')  return ee.Image(A + 'lst_' + y).select('lst').visualize(lstVis);
  return ee.Image().byte().paint(wards, 'hvi').visualize({min:0, max:1, palette:['ffffcc','fd8d3c','800026']});
}
var left = ui.Map(), right = ui.Map();
var linker = ui.Map.Linker([left, right]);
var split = ui.SplitPanel({firstPanel: left, secondPanel: right, wipe: true});
var kindSel = ui.Select({items: ['LULC','LST','HVI'], value: 'LULC'});
var yl = ui.Select({items: years.map(String), value: '1995'});
var yr = ui.Select({items: years.map(String), value: '2025'});
function refresh() {
  left.layers().reset([ui.Map.Layer(layer(kindSel.getValue(), +yl.getValue()), {}, 'Left')]);
  right.layers().reset([ui.Map.Layer(layer(kindSel.getValue(), +yr.getValue()), {}, 'Right')]);
}
[kindSel, yl, yr].forEach(function(w){ w.onChange(refresh); });
var panel = ui.Panel([ui.Label('HeatScape Bengaluru', {fontWeight:'bold', fontSize:'18px'}),
  kindSel, ui.Label('Left year'), yl, ui.Label('Right year'), yr, ui.Label('', {}, 'chart'), ui.Label('', {}, 'top10')],
  ui.Panel.Layout.flow('vertical'), {width: '320px', position: 'top-left'});
left.add(panel); right.setControlVisibility(false); left.centerObject(wards, 10);
ui.root.clear(); ui.root.add(split); refresh();

// Click -> LST time series at the point
left.onClick(function(c) {
  var pt = ee.Geometry.Point([c.lon, c.lat]);
  var vals = ee.List(years.map(function(y) {
    return ee.Image(A + 'lst_' + y).select('lst').reduceRegion(ee.Reducer.first(), pt, 30).get('lst'); }));
  var chart = ui.Chart.array.values(vals, 0, years).setChartType('LineChart')
    .setOptions({title: 'LST at clicked point (C)', legend: {position: 'none'}, hAxis: {title: 'Year'}});
  panel.widgets().set(6, chart);
});
// Top-10 vulnerable wards
wards.sort('hvi', false).limit(10).aggregate_array('ward_name').evaluate(function(names) {
  panel.widgets().set(7, ui.Label('Top-10 HVI wards: ' + names.join(', '), {whiteSpace: 'pre-wrap'}));
});
```
Adapt names (`lst` band name, `ward_name`, `hvi` property) to the actual assets. Publish via the Code Editor "Apps" button (HUMAN), copy the public link into `README.md`. Acceptance: opens in an incognito window without sign-in.

**T-5.10 Streamlit tier (D, optional, only if Gate 4 and 5A are done).** `app/streamlit_app.py`: sidebar (year, layer); `folium` choropleth of ward HVI; top-10 table with reasons; hotspot map from `grid_500m.gpkg` filtered by `hot_class_{year}`; SHAP bar chart image; scenario slider choosing among **precomputed** `scenario_2035.csv` rows (no model inference inside the app). Deploy to Streamlit Community Cloud with only small result files in the repo (`app/data/`); never ship the large rasters.

### Outputs
`sql/*.sql`, `db_timing.csv`, `greening_priority.csv`, `backtest.csv`, `scenario_2035.csv`, `lulc_2035_*.tif`, `gee/04_dashboard_app.js`, public App link, optional Streamlit link.

### GATE 5
- PostGIS contains all tables; Q1-Q4 run; `db_timing.csv` has indexed vs non-indexed rows for Q4 (and Q1/Q2).
- Back-test metrics logged and compared with a random baseline; scenario CSV exists with uncertainty ranges.
- A teammate not involved in building the App opens the public link and, unaided, identifies the highest-HVI wards and explains how the 1995/2025 LULC and LST maps compare.
- `make check PHASE=5` passes.

**Implementation record (2026-12-03):** PostGIS schema/load, Q1–Q4, five-run before/after GiST timing, Q2 greening candidates, a 500 m cell-level back-test, and BAU/green 2035 tables have run locally. The 30 m source rasters remain in Earth Engine, so the scenario was adapted to the committed 500 m grid and is explicitly documented as coarse and illustrative. The owner shared all nine assets publicly, published the App, and confirmed the revised collapsible-sidebar/color-legend layout in incognito. The owner reports teammate approval. The live App URL is in README. `tests/test_scenario.py` covers scenario helpers and generated outputs; `make check PHASE=5` passed 6 tests. Gate 5 is complete. Full measurements and caveats are in `results/tables/phase5_notes.md`.

### Pitfalls
GEE App breaks silently if assets aren't shared publicly or band names differ. KNN operator `<->` only uses the index with `ORDER BY … LIMIT`. Scenario code that allocates pixels one by one is slow; vectorise with `np.argpartition`. Do not present scenario ΔLST as a forecast of weather.

**Git milestone:** tag `phase-5-done`.

---

## PHASE 6: Documentation, release and demo

- **Goal:** polished, reproducible, presentable.
- **Owner:** D (lead), all members for report sections.
- **Days:** 21-25. **Depends on:** Gate 5 (start figures and README earlier, from Gate 4).
- **Inputs:** everything in `results/`, `reports/figures/`.

### Tasks

**T-6.1 Figures (B+D).** `scripts/60_make_figures.py` regenerates **every** figure from `results/` and `data/processed/` (no manual editing). 300 dpi PNG, consistent palette (same class colours as the App), scale bar, north arrow where maps, source note in the caption.

| Fig | File | Content | Source |
|---|---|---|---|
| 1 | `fig01_pipeline.png` | Pipeline diagram (export from `project_idea.md` 4.1) | static |
| 2 | `fig02_study_area.png` | Wards, AOI, buffer, lakes | `wards.gpkg` |
| 3 | `fig03_lulc_four_epochs.png` | 2×2 LULC maps | `lulc_*.tif` |
| 4 | `fig04_area_by_class.png` | Stacked bars class area per year | `area_by_class.csv` |
| 5 | `fig05_transition_heatmap_1995_2025.png` | From-to heatmap (km²) | `transition_1995_2025.csv` |
| 6 | `fig06_lst_four_epochs.png` | 2×2 LST maps, shared colour scale | `lst_*.tif` |
| 7 | `fig07_lst_by_class.png` | Mean LST by class and year | `lst_by_class.csv` |
| 8 | `fig08_lst_ndvi_scatter.png` | Scatter + trend per year | `corr_sample_*.csv` |
| 9 | `fig09_gi_hotspots_4epochs.png` | Gi* classes per epoch | `grid_500m.gpkg` |
| 10 | `fig10_chronic_hotspots.png` | Chronic hotspot map + wards | `chronic_hotspots.gpkg` |
| 11 | `fig11_shap_importance.png` + `fig11b_shap_dependence.png` | Drivers | `shap_importance.csv`, model |
| 12 | `fig12_hvi_map_top10.png` | HVI choropleth, top-10 labelled | `wards_hvi.gpkg` |
| 13 | `fig13_scenario_2035.png` | BAU vs green ΔLST with ranges | `scenario_2035.csv` |
| 14 | `fig14_db_timing.png` | Indexed vs non-indexed query times | `db_timing.csv` |
| 15 | `fig15_accuracy_table.png` (or LaTeX/MD table) | OA, Kappa, F1 per year | `accuracy_*.csv` |

**T-6.2 README (D).** Must contain: one-paragraph pitch; badges optional; link to the live App and (optional) Streamlit app; 3 headline figures (Fig 3/6/12); "Results at a glance" table populated **from `metrics.json` by a script** (`scripts/60_make_figures.py --readme`); quick start (clone, `.env`, `make setup`, `make db-up`, which phases need GEE/Drive); reproducibility statement (two levels, Part I.4); data sources with licences; limitations; team and roles; citation; licence.

**T-6.3 Report (ALL).** Write per the outline in Part H.2; every number must be a `metrics.json` value or table cell (keep a "claim → evidence" register, Part F.5). Export to PDF → `reports/final_report.pdf`.

**T-6.4 Release package (D).** `scripts/61_build_release.py` builds `release/`:
```
release/
├── README_dataset.md        # what each file is, CRS, grid, units, class codes, caveats, how to cite
├── LICENSE_CC-BY-4.0.txt
├── rasters/                 # lulc_YYYY.tif, lst_YYYY.tif, utfvi_YYYY.tif (compressed, with overviews)
├── vectors/                 # grid_500m_hotspots.gpkg, wards_hvi.gpkg, chronic_hotspots.gpkg
├── tables/                  # accuracy, transitions, suhi, hvi_top10, scenario_2035, db_timing
├── training_points/         # all point CSVs with the split column
├── metadata.json            # Zenodo fields: title, creators, description, keywords, license, version
└── CHECKSUMS.sha256
```
Include only derived data that you may redistribute (Landsat/WorldCover/DW derivatives are fine under their open licences, with attribution; OSM-derived layers carry **ODbL**: add attribution and note the licence in `README_dataset.md`). *HUMAN:* upload to Zenodo, publish, put the DOI in `README.md` and `CITATION.cff`.

**T-6.5 Fresh-clone reproduction test (C or B).** On a clean machine/venv, clone and install from `environment.yml`; regenerate the report figures from the released tables and GeoPackages. Then reproduce the local-only Phase 4 analysis from its committed feature table, and database/scenario steps only when the required OSM inputs and Docker/PostGIS are available. Earth Engine reductions in Phases 1–3 and Phase 4 grid extraction require an authenticated registered GEE project; Phase 2 supervised classification additionally requires manual reference points, which were skipped. Compare deterministic outputs with committed tables/metrics and document any unavailable inputs or differences. Do not describe the full workflow as GEE-free.

**T-6.6 Demo rehearsal (ALL).** Follow the script in Part H.3 at least twice with a stopwatch; record a backup screen-capture video; freeze code **two days before the demo** (tag `demo-freeze`), allowing only text fixes afterwards.

### Outputs
`reports/final_report.pdf`, `reports/figures/*`, `README.md` with links, `release/` + Zenodo DOI, `CITATION.cff`, `demo-freeze` tag, backup video.

### GATE 6
- Fresh-clone reproduction passes (T-6.5).
- All report figures and release artifacts regenerate from one command (`make phase6`) when the documented Conda, Pandoc, and XeLaTeX dependencies are installed.
- Report contains no number absent from `metrics.json`/tables (spot-check 10 numbers).
- Demo completed within 10 minutes twice; backup video exists.
- Every row of the master checklist (Part I.1) is ticked or has a written reason.

**Git milestone:** tag `phase-6-done` and `demo-freeze`.

---

# Part F: Validation and quality checks

Expands section 10 of `project_idea.md`: each check becomes (1) a test or script, (2) a threshold, (3) a metric key.

## F.1 Validation matrix

| # | What | How (file) | Pass threshold | Metric key | Phase |
|---|---|---|---|---|---|
| V1 | Grid alignment | `tests/test_grid_alignment.py` | identical CRS/transform/shape for all rasters | n/a | 1-3 |
| V2 | Cloud/gap masking | `01_export_composites.py` | masked fraction < 10 % per epoch | `masked_fraction.{y}` | 1 |
| V3 | LST plausibility | `tests/test_lst_outputs.py` | 0-70 °C; 2-98 pct ≈ 20-50 °C | `lst.mean_c.{y}` | 1, 3 |
| V4 | LULC accuracy | `21_accuracy.py` (validation points only) | OA ≥ 0.85, Kappa and per-class F1 reported | `lulc.oa.{y}` | 2 |
| V5 | No label leakage | `tests/test_lulc_outputs.py` | train/val ids disjoint; blocks disjoint; `lst` not in classifier bands | n/a | 2 |
| V6 | Label consistency (2025) | `21_accuracy.py` | % agreement with WorldCover/DW reported with explanation | `lulc.agreement_worldcover_2025` | 2 |
| V7 | Area conservation | `tests/test_lulc_outputs.py` | class areas sum to valid AOI area ±0.1 % | n/a | 2 |
| V8 | LST vs MODIS | `32_modis_check.py` | r, bias, RMSE reported (expect positive r; bias explained) | `modis.r` | 3 |
| V9 | Spatial autocorrelation | `41_hotspots.py` | Moran's I and permutation p for each year | `moran.I.{y}` | 4 |
| V10 | Hotspot claims | `41_hotspots.py` | only `hot95`+ used in claims; caveats documented | `chronic.n_cells` | 4 |
| V11 | Model generalisation | `42_drivers_rf_shap.py` | spatial block CV (not random); RF vs OLS reported | `rf.cv_r2` | 4 |
| V12 | Collinearity handled | `42_drivers_rf_shap.py` | VIF table saved; OLS VIF < 10 | n/a | 4 |
| V13 | HVI robustness | `43_hvi.py` | rank stability under alt. weights reported | `hvi.rank_stability_spearman` | 4 |
| V14 | Scenario credibility | `52_scenario_2035.py` | back-test FoM/Kappa reported with random baseline | `scenario.backtest_fom` | 5 |
| V15 | DB index effect | `51_index_benchmark.py` | indexed vs non-indexed medians on a table with ≥100k rows | `db.speedup_q1` | 5 |
| V16 | Reproducibility | fresh-clone test (T-6.5) | metrics match committed values | n/a | 6 |
| V17 | Claim traceability | claim register (F.5) | every report number has a source | n/a | 6 |

## F.2 Example tests (implement and extend)

```python
# tests/test_grid_alignment.py
import glob, json, rasterio, pytest
from heatscape.config import p
def test_all_rasters_share_grid():
    files = sorted(glob.glob(str(p("data","processed","rasters","*.tif"))))
    exceptions = set(json.load(open(p("config","grid.json"))).get("native_grid_exceptions", []))
    ref = None
    for f in files:
        if f.split("/")[-1] in exceptions: continue
        with rasterio.open(f) as r:
            sig = (r.crs.to_string(), tuple(r.transform)[:6], r.width, r.height)
        ref = ref or sig
        assert sig == ref, f"{f} off-grid"

# tests/test_lulc_outputs.py
import numpy as np, rasterio, pandas as pd
from heatscape.config import p, load_config
def test_values_and_areas():
    cfg = load_config()
    for y in cfg["epochs"]:
        with rasterio.open(p("data","processed","rasters",f"lulc_{y}.tif")) as r:
            a = r.read(1)
        assert set(np.unique(a)) <= {0,1,2,3,4,5}
def test_points_disjoint():
    cfg = load_config()
    for y in (1995, 2005, 2015, 2025):
        df = pd.read_csv(p("data","training_points",f"points_{y}_split.csv"))
        tr, va = df[df.split=="train"], df[df.split=="val"]
        assert set(tr.id).isdisjoint(set(va.id))
        assert set(tr.block).isdisjoint(set(va.block))

# tests/test_metrics_keys.py (Phase gates also check required keys exist)
import json
from heatscape.config import p
REQUIRED = {2: ["lulc.oa.1995","lulc.oa.2005","lulc.oa.2015","lulc.oa.2025"],
            3: ["suhi.2025","modis.r"], 4: ["moran.I.2025","rf.cv_r2","hvi.top10_wards"],
            5: ["db.speedup_q1","scenario.backtest_fom"]}
def test_required_metrics_present():
    m = json.load(open(p("results","metrics.json")))
    for phase, keys in REQUIRED.items():
        for k in keys:
            assert k in m, f"missing metric {k} (phase {phase})"
```
(Phase-limited runs: mark with `pytest.mark.phaseN` or use the file mapping in the Makefile.)

## F.3 Reviewer checklist (a different member reviews each gate)

1. Run the phase's `make` target from a clean checkout; does it finish?
2. Open the outputs in QGIS: do they overlay the basemap correctly?
3. Pick 3 random numbers from the phase's tables; trace each to code.
4. Read the notes file for the phase: are limitations written down?
5. Does the commit history show task IDs and `phase-N-done`?

## F.4 Statistical hygiene rules

- Use permutation p-values from `esda` (999 permutations) for Moran's I and Gi*.
- Spatial block CV for every predictive model; random splits are not allowed for reported metrics.
- Report effect sizes with units (°C), not only R².
- "Associated with", not "caused by".
- LST (skin) ≠ air temperature; different overpass times and sensors between years; always mention the Jan-Apr window.

## F.5 Claim → evidence register

Maintain `reports/claim_register.csv` with columns `claim, value, source_file, source_key, script, verified_by`. Every number in the README, report, slides and resume bullets gets a row before Phase 6 closes. This is also the viva safety net: you can point to the exact script behind any number.

---

# Part G: Risks, triggers and fallbacks

Expands section 11 of `project_idea.md`. A **trigger** is a measurable condition that tells you to switch; do not wait and hope. The team lead (D) records each activation in `PROGRESS.md` as `FALLBACK R-xx activated: reason`.

## G.1 Risk register

| ID | Risk | Likelihood | Trigger (measurable) | Action / fallback | Config or file to change |
|---|---|---|---|---|---|
| R-01 | GEE access or project registration delayed | Low-Med | No successful `ee.Initialize` by Day 02 | Use a teammate's approved account for exports; else download Landsat C2 L2 from USGS EarthExplorer and process in QGIS (SCP plugin) and `rasterio`; scale down to 2-3 epochs | `HUMAN_TODO.md`, `docs/FALLBACK_NOGEE.md` |
| R-02 | 1995 imagery poor or missing | Med | `masked_fraction.1995` ≥ 0.30, or < 3 clear scenes in the window | Widen window to 1993-97; else switch the first epoch to **2000** (1999-2001, L5 + L7) | `epochs`, all file names `*_1995` → `*_2000` |
| R-03 | Landsat 7 stripes pollute composites | Med | visible SLC gaps in median composite | Use L7 only to fill gaps (or drop); document | `epochs.*.collections` |
| R-04 | Missing ST pixels (emissivity) in L5 | Med | LST valid fraction < 0.8 in AOI for an epoch | Mask-aware stats; report valid fraction; consider a second epoch window; fall back to MODIS-only comment for 1995 | `phase3_notes.md` |
| R-05 | LULC OA < 0.85 after 3 iterations | High (built-up vs barren) | `lulc.oa.{y}` < 0.85 after iteration 3 | Merge Cropland+Barren → "Non-built open" (4 classes); add texture/second-season composite; accept ≥0.80 with written justification | `lulc.classes`, remap table C.2 |
| R-06 | Labelling effort too high | Med | < 60 pts/class/year by Day 08 | Reduce to 4 classes; reuse stable points across years; share more evenly; auto-label 2015 from Dynamic World 2016 (training only, manual validation) | `lulc.min_points_per_class` |
| R-07 | Ward boundaries unavailable/outdated | Med | No usable polygon file by Day 04 | Use 1 km fishnet as the decision unit; call it "grid-cell vulnerability" | `hvi.unit`, `wards.gpkg` |
| R-08 | OSM building query exceeds laptop memory | High | OOM during full-area Overpass building request | Do not fetch OSM building polygons; derive built-up fraction from GEE LULC assets | `scripts/02_fetch_vectors.py`, `drivers` feature list |
| R-09 | PostGIS install trouble | Low-Med | `docker compose up` fails on Day 17 | Use GeoPackage + SpatiaLite (R-tree index) or SQLite; keep the index experiment | `db.py`, `sql/` |
| R-10 | Moran's I not significant / weights errors | Low | p ≥ 0.05 or many islands | Check CRS, cell filtering, switch to distance-band/KNN weights (k=8) | `spatial_stats.py` |
| R-11 | RF no better than OLS (spatial CV) | Med | `rf.cv_r2` ≤ `ols.cv_r2` | Report honestly; use the simpler model for the scenario ΔLST; discuss spatial non-stationarity | `drivers`, `scenario` |
| R-12 | Scenario model time sink or poor back-test | Med | No back-test by Day 20, or FoM ≈ random baseline | Switch to QGIS MOLUSCE; or present only a trend-extrapolation of built-up area and label it illustrative; skip green scenario spatial logic and use uniform ΔNDVI sensitivity | `scenario.py`, report wording |
| R-13 | Dashboard breakage (assets not public) | Med | App fails in incognito on Day 21 | Share assets publicly; fall back to Streamlit/folium with exported GeoJSON; or a static HTML map exported by `geemap` | `gee/`, `app/` |
| R-14 | Team sync problems | Med | PROGRESS.md untouched for 24 h | Daily 15-minute stand-up; GitHub Issues per task ID; D reassigns | process |
| R-15 | Over-claiming | Med | Any "causes"/"air temperature" wording | Reviewer checklist F.3; claim register F.5 | report |
| R-16 | Calendar compression (demo date earlier than plan) | Med | Gate 3 not reached by Day 14 | Switch to the **Compressed MVP track** (G.3) | plan |

## G.2 Fallback decision tree

```mermaid
flowchart TD
    S["Start of each phase\ncheck triggers"] --> Q1{"1995 masked at least 30 percent\nor fewer than 3 clear scenes?"}
    Q1 -->|yes| A1["R-02: widen window,\nelse epoch 2000"]
    Q1 -->|no| Q2{"LULC OA below 0.85\nafter 3 iterations?"}
    A1 --> Q2
    Q2 -->|yes| A2["R-05: merge to 4 classes,\nadd texture, accept 0.80 or higher with note"]
    Q2 -->|no| Q3{"Wards available?"}
    A2 --> Q3
    Q3 -->|no| A3["R-07: 1 km fishnet\nas decision unit"]
    Q3 -->|yes| Q4{"RF CV R2 not above OLS CV R2?"}
    A3 --> Q4
    Q4 -->|yes| A4["R-11: report honestly,\nuse simpler model for scenario"]
    Q4 -->|no| Q5{"Back-test done by Day 20\nand FoM above random?"}
    A4 --> Q5
    Q5 -->|no| A5["R-12: MOLUSCE or\ntrend-only illustrative scenario"]
    Q5 -->|yes| Q6{"App opens in incognito?"}
    A5 --> Q6
    Q6 -->|no| A6["R-13: share assets,\nelse Streamlit/static map"]
    Q6 -->|yes| OK["Proceed to release"]
    A6 --> OK
```

## G.3 Compressed MVP track (if fewer than ~18 days remain)

Use when R-16 triggers. The MVP is still a strong project; everything cut is clearly labelled "future work".

| Keep (in this order) | Cut (in this order) |
|---|---|
| Phase 1 composites for **three epochs** (2005, 2015, 2025, or 2000 start if 1995 poor) | Phase 4 GWR, Streamlit, GeoServer |
| Phase 2 RF LULC + accuracy + change table | Scenario *spatial* model → keep only Markov area projection (no allocation) |
| Phase 3 LST by class, SUHI, correlations | PostGIS benchmark → keep schema + 3 queries, skip timing if time is out |
| Phase 4 Moran + Gi* + chronic hotspots + HVI (baseline weights) + RF/SHAP (single response year) | MODIS check (keep only if < 0.5 day) |
| Phase 5C Earth Engine App (swipe + click chart + top-10) | Zenodo release (keep release folder, upload later) |
| Phase 6 README + report + demo | Extra figures |

Parallelism for the compressed track: A (Phases 1-2), B (Phase 3 starting from LST exports, then 4), C (vectors, grid, drivers, HVI), D (App + report skeleton from Day 03).

---

# Part H: Deliverables, demo script, viva prep and resume value

Expands section 12 of `project_idea.md`.

## H.1 Deliverables checklist

| # | Deliverable | Path / location | Owner | Done when |
|---|---|---|---|---|
| 1 | Final report (PDF) | `reports/final_report.pdf` | all, D edits | contains all figures + limitations; claim register complete |
| 2 | Code repository | GitHub, tags `phase-0…6-done`, `demo-freeze` | D | README, `make` targets, tests pass |
| 3 | Earth Engine App | link in README | D | opens in incognito, 3 interactions work |
| 4 | Streamlit app (optional) | link in README | D | deployed, loads in < 10 s |
| 5 | PostGIS artifacts | `sql/*.sql`, `results/tables/db_timing.csv` | C | schema + queries + timing table |
| 6 | Open dataset | `release/` + Zenodo DOI | D | DOI in README and CITATION.cff |
| 7 | Backup demo video | `reports/demo_backup.mp4` (or link) | D | 7-10 min, audible |
| 8 | Slides | `reports/slides.pdf` | all | ≤ 10 slides, figures from `reports/figures/` |
| 9 | Claim register | `reports/claim_register.csv` | all | all numbers traced |

## H.2 Report outline (target ≈ 12-20 pages)

1. **Abstract** (150 words, numbers from `metrics.json`).
2. **Introduction:** urban heat problem, Bengaluru context, related work gap (2 prior papers in `project_idea.md` section 14), objectives, research questions RQ1-RQ5 (same as proposal).
3. **Study area and data:** map (Fig 2), data table with licences, caveats (season, sensors, Landsat 5 coverage, OSM completeness).
4. **Methods:** (4.1) composites and indices; (4.2) LULC classification and labelling protocol; (4.3) change detection; (4.4) LST, SUHII, UTFVI; (4.5) spatial statistics; (4.6) driver modelling and spatial CV; (4.7) HVI and sensitivity; (4.8) scenario model and back-test; (4.9) PostGIS design; (4.10) dashboard architecture.
5. **Results:** one subsection per RQ (RQ1 → Figs 3-5; RQ2 → Figs 6-8; RQ3 → Figs 9-10; RQ4 → Fig 11; RQ5 → Figs 12-13); database results (Fig 14).
6. **Validation:** accuracy tables, MODIS check, spatial CV, back-test.
7. **Discussion:** what the numbers mean for planners (priority wards, greening list), comparison with prior Bengaluru studies, limitations (list from F.4).
8. **Conclusion and future work:** stretch ideas (green-route app, Sentinel-2 refinement, deep learning, lake cooling buffers).
9. **References;** appendix: reproduction instructions, point protocol, SQL.

## H.3 Demo script (target 9 minutes, hard limit 10)

| Time | Presenter | What is on screen | Say / do |
|---|---|---|---|
| 0:00-0:40 | D | Title slide + Fig 3 or 6 | Hook with real numbers from `metrics.json`: built-up gain and city-vs-vegetation LST gap |
| 0:40-1:30 | A | Pipeline slide (Fig 1) | One sentence per box: data → GEE → Python → PostGIS → dashboard |
| 1:30-4:30 | D | **Live Earth Engine App** | Swipe 1995 ↔ 2025 LULC; switch to LST; click a hotspot and show the time-series chart; switch to HVI and read the top-3 wards |
| 4:30-6:30 | B + C | Slides: accuracy table, correlation (Fig 8), Moran/Gi* (Fig 9-10), SHAP (Fig 11) | State OA/Kappa, Moran's I with p, top driver with effect size and the caveat "association, not causation" |
| 6:30-7:30 | C | Terminal or pgAdmin | Run Q2 (greening-priority cells) and show Q4 timing before/after index (Fig 14) |
| 7:30-8:30 | D | Fig 13 + `hvi_top10.csv` | BAU vs green ΔLST with range; recommended priority wards |
| 8:30-9:00 | A | Limitations slide | Name three limitations honestly |
| 9:00+ | all | Q&A | Use viva prep (H.4) |

Demo hygiene: open every tab beforehand, pre-click the App once to warm GEE, keep the backup video ready, have `results/metrics.json` open for lookups, run the DB container before starting, and agree who answers which question type.

## H.4 Viva preparation (be able to answer all of these from the repo)

1. **Why Random Forest?** Robust with small labelled sets, handles correlated bands, little tuning, available in GEE; compare with SVM in prior work.
2. **How do you know the maps are accurate?** Held-out, spatially separated manual points; OA/Kappa/F1 per class; 2025 additionally cross-checked with WorldCover/Dynamic World (not used for validation).
3. **Why Jan-Apr composites and 3-year windows?** Fewer clouds, same season across years, median suppresses residual cloud/noise. Cost: not annual means.
4. **Is LST the same as air temperature?** No; skin temperature, sensor overpass ~10:00-11:00 local; relevant to surface heat, not directly to thermal comfort.
5. **What exactly is SUHII and what is your rural reference?** Built-up mean minus the mean of non-built, non-water pixels in the ring outside the ward union; caveat: the fringe is itself urbanising.
6. **What does Getis-Ord Gi\* tell you that a hot colour on a map doesn't?** Statistical significance of clustering relative to neighbours and permutation p-values; relative to each year's mean.
7. **Why spatial block cross-validation?** Neighbouring cells are correlated; random CV leaks information and overstates R².
8. **What do SHAP values mean?** Each variable's contribution to a prediction relative to the average; explains the model, not causal effect.
9. **How are HVI weights chosen?** Equal weights as a transparent baseline; sensitivity analysis shows rank stability; weights are a policy choice.
10. **How credible is the 2035 scenario?** Back-tested on 2015→2025 with Kappa/FoM vs a random baseline; trend-based; ΔLST comes from a statistical model, not a physical one.
11. **What does the GiST index do?** Spatial R-tree-like structure on bounding boxes making `ST_DWithin`/`<->` queries avoid scanning all rows; measured speed-up in `db_timing.csv`.
12. **What would you do with more time?** Sentinel-2 10 m refinement, deep learning segmentation, lake cooling buffers, green-route app, air-temperature validation with weather stations.

## H.5 Resume value

**Skills signalled:** cloud remote sensing (GEE), supervised ML with spatial validation, spatial statistics, explainable ML, spatial SQL/PostGIS, reproducible research, web GIS, open data publishing.

**Bullet templates.** Fill `{…}` from `results/metrics.json` only; delete bullets whose metrics you didn't achieve.

- Built an end-to-end geospatial pipeline in Google Earth Engine and Python that classified 30 years (1995-2025) of Landsat imagery with a Random Forest (overall accuracy `{lulc.oa.2025}`, Kappa `{lulc.kappa.2025}`), quantifying `{change.built_gain_km2.1995_2025}` km² of built-up expansion in Bengaluru, of which `{change.veg_to_built_km2.1995_2025}` km² replaced vegetation.
- Identified statistically significant urban heat hotspots (Getis-Ord Gi\*, Moran's I = `{moran.I.2025}`) and explained surface-temperature variation with Random Forest + SHAP (spatial-CV R² = `{rf.cv_r2}`); ranked wards with a custom Heat Vulnerability Index and a greening-priority list.
- Designed a PostGIS database with GiST indexing (`{db.speedup_q1}`× speed-up on a spatial benchmark) and shipped an interactive Earth Engine dashboard; published derived layers as an open dataset (Zenodo DOI `{doi}`).
- Back-tested a Markov/cellular-automata land-change model (Figure of Merit `{scenario.backtest_fom}`) and estimated `{scenario.lst_delta_green_c}` °C cooling potential under a greening scenario.

**GitHub polish:** pinned repo, clear README with the three headline figures and live links, tagged releases, `CITATION.cff`, short project video/GIF of the swipe map, topics (`remote-sensing`, `google-earth-engine`, `urban-heat-island`, `postgis`, `geospatial`).

**LinkedIn/portfolio blurb (3 lines):** problem, what you built, one result with a number, link.

---

# Part I: Master checklist and appendices

## I.1 Master checklist (tick in `PROGRESS.md`; the repo is complete when all are ticked)

**Phase 0:** [ ] accounts · [ ] repo scaffold · [ ] config.yaml · [ ] GEE smoke test · [ ] PostGIS smoke test · [ ] proposal submitted · [ ] `phase-0-done`
**Phase 1:** [x] wards + AOI · [x] grid spec · [x] gee_utils · [x] 4 composites + LST exported · [x] visual QA · [x] OSM roads/parks/water (building polygons omitted for laptop memory; use GEE built-up class) · [x] DEM/slope/WorldPop/MODIS · [x] alignment test · [ ] `phase-1-done` tag
**Phase 2:** [ ] point protocol · [ ] points digitised (4 epochs) · [ ] block split · [ ] 2025 auto-labels · [ ] 4 RF classifications · [ ] accuracy tables (OA ≥ 0.85 or justified) · [ ] transitions + change maps · [ ] `phase-2-done`
**Phase 3:** [ ] LST summary · [ ] SUHI · [ ] UTFVI · [ ] LST by class · [ ] correlations · [ ] MODIS check · [ ] notes · [ ] `phase-3-done`
**Phase 4:** [ ] 500 m grid features · [ ] Moran + Gi* · [ ] chronic hotspots · [ ] VIF/OLS/RF spatial CV · [ ] SHAP · [ ] HVI + sensitivity · [ ] top-10 table · [ ] `phase-4-done`
**Phase 5:** [x] schema + load · [x] indexes + timing · [x] Q1-Q4 · [x] Markov + suitability at 500 m · [x] back-test · [x] 2035 BAU + green · [x] ward HVI table exported · [x] share GEE assets · [x] revised App published + opens signed out · [x] teammate usability approval · [x] meaningful Phase 5 checks (6 pass) · [x] live App URL in README · [x] `phase-5-done` tag
**Phase 6:** [x] 15 numbered figures (+ supplementary Fig. 11b) · [x] README with live links · [x] report PDF · [x] claim register · [x] local release package · [ ] Zenodo DOI · [ ] fresh-clone reproduction · [ ] two timed rehearsals · [ ] backup video · [ ] `demo-freeze` / `phase-6-done`

Phase 6 local artifacts are generated on branch `phase-6`: numbered figures plus supplementary Figure 11b, report PDF/source, claim register, README results, and release package. Zenodo publication, fresh-clone reproduction, named team contributions, timed rehearsals, backup recording, and final tags remain owner/team actions. The submission-deadline LULC proxy limitation and missing independent accuracy assessment remain explicit in all deliverables.

## I.2 `PROGRESS.md` line format

```
2026-MM-DD | T-2.6 | accuracy for 2015 computed | OA=0.87 | author=A | commit=abc1234
2026-MM-DD | FALLBACK R-05 activated | merged crop+barren for 1995 | OA before 0.79, after 0.84 | author=D
```

## I.3 `HUMAN_TODO.md` line format

```
[ ] T-1.4  Wait for composite/LST Earth Engine asset tasks; verify them with scripts/04_verify_gee_grid.py (Drive copies optional)   (owner: A)
[ ] T-2.2  Digitise 100 pts/class for 1995 in sector NE → data/training_points/points_1995_NE.csv   (owner: C)
[x] T-5.9  Revised public App confirmed in incognito; teammate approval recorded; URL in README.md   (owner: D)
[ ] T-6.4  Replace placeholder creator metadata, upload release/ to Zenodo, publish, and add the issued DOI to README.md and CITATION.cff (owner: D)
```

## I.4 Reproducibility levels (state in README)

- **Level 1, packaged-results reproducible:** regenerate the figures, report and release from the included summaries/GeoPackages; rerun local-only analysis stages when their released inputs exist. This does not regenerate the remote-sensing reductions or the complete OSM database load.
- **Level 2, full workflow:** requires registered, authenticated Earth Engine access for imagery reductions/exports and Phase 4 grid extraction; OSM inputs and Docker/PostGIS for database stages. The supervised Phase 2 workflow additionally needs independent manual points, which were skipped for this submission. The current proxy outputs can be reproduced through the documented fallback path.

## I.5 `sql/schema.sql` (starting point)

```sql
CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE wards (
  ward_id     integer PRIMARY KEY,
  ward_name   text,
  pop_2020    double precision,
  geom        geometry(MultiPolygon, 4326),
  geom_utm    geometry(MultiPolygon, 32643)
);
CREATE TABLE grid_cells (
  cell_id      integer PRIMARY KEY,
  ward_id      integer REFERENCES wards(ward_id),
  geom         geometry(Polygon, 4326),
  geom_utm     geometry(Polygon, 32643),
  centroid     geometry(Point, 4326),
  centroid_utm geometry(Point, 32643)
);
CREATE TABLE cell_year_stats (
  cell_id integer REFERENCES grid_cells(cell_id),
  year integer, mean_lst_c real, mean_ndvi real, lulc_majority smallint,
  gi_z real, gi_p real, hotspot_class text,
  PRIMARY KEY (cell_id, year)
);
CREATE TABLE ward_year_stats (
  ward_id integer REFERENCES wards(ward_id),
  year integer, built_pct real, veg_pct real, water_pct real,
  mean_lst_c real, hotspot_pct real, hvi real,
  PRIMARY KEY (ward_id, year)
);
CREATE TABLE osm_parks     (osm_id bigint PRIMARY KEY, name text, geom geometry(Geometry,4326), geom_utm geometry(Geometry,32643));
CREATE TABLE osm_water     (osm_id bigint PRIMARY KEY, name text, geom geometry(Geometry,4326), geom_utm geometry(Geometry,32643));
-- The OSM `highway` query can return nodes, ways, and polygonal areas.
-- Preserve all source records with a generic geometry type; filter to line
-- geometries only when calculating road length/density.
CREATE TABLE osm_roads     (osm_id bigint PRIMARY KEY, source_osm_id text, osm_type text, highway text, name text, geom geometry(Geometry,4326), geom_utm geometry(Geometry,32643));
```
(The GiST indexes are deliberately in `sql/indexes.sql`, applied *after* the first benchmark run.)

## I.6 Key assumptions (revisit if the situation changes)

1. Four epochs at 10-year spacing; 3-year dry-season windows; 30 m resolution.
2. LULC has five classes; built-up is treated as irreversible in the scenario model.
3. Hotspots are defined on 500 m grid-mean LST, relative to each year's mean.
4. HVI uses equal weights as baseline; weights are not validated against health outcomes (no such data), which must be stated as a limitation.
5. Bengaluru is the default case study; changing city means only updating `config.yaml`, ward and OSM inputs, and re-digitising labels.

---

**End of plan.** If an agent or teammate is unsure what to do next, the answer is: open `PROGRESS.md`, find the lowest-numbered unticked task in the current phase, execute it, run `make check PHASE=N`, log the metric, commit.
