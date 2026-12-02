# Phase progress

| Task | Status | Evidence / next action |
|---|---|---|
| T-0.1 Earth Engine, GitHub | Owner complete | Owner reports GitHub collaborators added, Earth Engine Community project registered, and local Conda environment installed; teammate-specific local setup should be checked as they join. |
| T-0.2 Repository scaffold | Merged | Owner reports the Phase 0 scaffold and ignore cleanup were committed and merged into `main` on GitHub. |
| T-0.3 Config and metrics helpers | Done locally | `config.py` and `metrics.py` implemented; Python syntax compilation passed. |
| T-0.4 Earth Engine smoke test | Passed | Owner's Python client authenticated and found 8 Landsat 8 scenes over Bengaluru (Jan–Apr 2025). |
| T-0.5 PostGIS smoke test | Passed | Owner's local container returned PostGIS 3.4 with GEOS, PROJ and statistics support. |
| T-0.6 Test skeletons | Phase 0 passed | Owner ran the Phase 0 pytest selection: 2 passed. Remaining phase placeholders are intentionally not functional tests yet. |
| T-0.7 Scope and proposal | Partial | Scope recorded in README; team confirmation and proposal submission remain. |

## Phase 1 progress

| Task | Status | Evidence / next action |
|---|---|---|
| T-1.1 Ward boundaries and AOI | Complete | Local GeoPackages contain all 369 wards, the core AOI and the 8 km buffered analysis AOI. Owner confirmed the chosen boundary for this project. |
| T-1.2 Snapped grid | Generated | `config/grid.json`: 1705 × 1674 cells at 30 m in EPSG:32643. |
| T-1.3 Earth Engine utilities | Implemented | Landsat C2 L2 mask/scaling, harmonized bands/indices, composites, Drive/asset exports and missing-data estimate. |
| T-1.4 Composites and LST exports | Complete | Owner ran `make check PHASE=1`; all 13 aligned and 3 native-grid assets were found and verified. |
| T-1.5 Visual QA | Complete | Supplied 2025 screenshots show plausible vegetation, water, urban and LST patterns without obvious broad gaps or shifts; owner reports similar maps for the other epochs. Observations recorded in `results/tables/qa_notes_phase1.md`. |
| T-1.6 OSM layers | Complete (scoped) | GeoPackages are present in EPSG:32643 (245,647 roads; 3,694 park/recreation features; 6,148 water features). OSM building polygons are excluded after the full-area request exhausted laptop RAM; built-up fractions will come from GEE LULC. |
| T-1.7 Ancillary rasters | Complete | DEM/slope and seasonal MODIS assets are aligned; WorldPop assets are present at native 100 m, verified by the owner's Phase 1 check. |
| T-1.8 Alignment test | Complete | Two local grid tests pass; the owner's Earth Engine check verified all expected raster assets. |

**Phase 1 gate: Complete.** OSM building polygons were dropped because the full-area request exhausted laptop RAM; built-up fractions will come from GEE LULC.
