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
| T-1.6 OSM layers | Complete (scoped) | GeoPackages are present in EPSG:32643 (245,647 mixed-geometry records in the OSM `highway` source; 229,041 are line geometries; 3,694 park/recreation features; 6,148 water features). OSM building polygons are excluded after the full-area request exhausted laptop RAM; built-up fractions will come from GEE LULC. |
| T-1.7 Ancillary rasters | Complete | DEM/slope and seasonal MODIS assets are aligned; WorldPop assets are present at native 100 m, verified by the owner's Phase 1 check. |
| T-1.8 Alignment test | Complete | Two local grid tests pass; the owner's Earth Engine check verified all expected raster assets. |

**Phase 1 gate: Complete.** OSM building polygons were dropped because the full-area request exhausted laptop RAM; built-up fractions will come from GEE LULC.

## Phase 2 progress

| Task | Status | Evidence / next action |
|---|---|---|
| T-2.1 Label protocol | Implemented | `data/training_points/PROTOCOL.md` defines five classes, coordinate/schema rules, spacing and per-class targets; CSV template added. |
| T-2.2 Manual reference points | Skipped by owner for deadline | Historical manual labels and independent 2025 validation points were not created. |
| T-2.3 Spatial block split | Implemented; skipped for fallback | No manual training/validation set was available, so the spatial split and supervised workflow were not run. |
| T-2.4 2025 stable auto-labels | Complete | Owner ran `make phase2-prepare`; 300 points per class (1,500 total) were saved to `data/training_points/points_2025_train_auto.csv`. |
| T-2.5 RF maps | Not run; fallback maps complete | Owner confirmed in the Earth Engine Tasks screenshot that the four provisional LULC exports completed. They use GHSL built surface ≥5,000 m²/100 m cell and NDVI/MNDWI rules for other classes. |
| T-2.6 Accuracy | Skipped; no independent reference labels | No OA, Kappa, producer/user accuracy or F1 claims are available. |
| T-2.7 Change detection | Provisional outputs complete | Owner confirmed all four change-map exports completed in Earth Engine. Area and transition CSVs were written locally. Latest thresholded built-class areas in `area_by_class.csv`: 68.43, 103.58, 151.32 and 161.84 km² for 1995, 2005, 2015 and 2025. These are proxy class areas, not validated built-surface totals. |

**Deadline deviation (owner requested):** manual reference labeling is skipped because submission is tomorrow. `scripts/20_lulc_rule_fallback.py` exports provisional maps using JRC GHSL built-surface history (built where a 100 m cell has at least 5,000 m² of built surface) plus NDVI/MNDWI rules for other classes. GHSL is 100 m and the other classes are index-rule proxies; these are not Random Forest results, have no independent accuracy assessment, and do not pass Gate 2's accuracy requirement. Owner confirmed the four LULC and four change-map exports completed; provisional area/transition tables are available locally.

**Phase 2 status:** fallback exports and change outputs are complete. The supervised accuracy gate remains incomplete; describe the maps and tables as provisional in the submission.

## Phase 3 progress

| Task | Status | Evidence / next action |
|---|---|---|
| T-3.1 LST summaries | Run complete | `lst_summary.csv` reports means of 32.81, 37.04, 38.19 and 37.64 °C for 1995/2005/2015/2025, with p5–p95 ranges recorded. |
| T-3.2 SUHI | Run complete; provisional and anomalous | `suhi.csv` gives −2.00, −2.08, −1.91 and −0.98 °C. The ring reference is warmer than the core built mask; investigate and do not interpret as a standard positive SUHI result. The masks use fallback LULC. |
| T-3.3 UTFVI | Complete | Owner's Earth Engine screenshot confirms all four aligned UTFVI exports completed; `utfvi_class_area.csv` was written. |
| T-3.4–3.5 Class LST and correlations | Run complete; class results provisional | `lst_by_class.csv`, `correlations.csv` and four seeded 5,000-sample CSVs were written. LST-NDVI r ranges −0.31 to −0.23; LST-NDBI r ranges 0.66 to 0.72; LST-MNDWI r ranges −0.53 to −0.50. Class-dependent outputs use proxy LULC. |
| T-3.6 MODIS comparison | Run complete | `modis_check.csv`: r=0.639, bias=+2.27 °C, RMSE=2.84 °C (2005); r=0.773, bias=+3.68 °C, RMSE=3.87 °C (2015); r=0.701, bias=+6.64 °C, RMSE=6.74 °C (2025); 1,830 paired cells each. No 1995 MODIS record is available. |
| T-3.7 Output checks | Passed | Owner ran `make check PHASE=3`: 9 passed. |

Phase 3 analyses and UTFVI exports are complete; `make check PHASE=3` passed (9 tests). Owner reports the outputs look good. Interpretive limitations and anomalous negative SUHI are recorded in `results/tables/phase3_notes.md`. Phase 3 is complete as a deadline fallback analysis; the Phase 2 supervised accuracy gate remains incomplete, so class-dependent findings remain provisional.

## Phase 4 progress

| Task | Status | Evidence / next action |
|---|---|---|
| T-4.1 500 m grid and zonal features | Complete; road metric audited | Rebuilt 3,046 clipped cells and 12,184 cell-year rows from cached Earth Engine/raster reductions. Road density now intersects only OSM LineString/MultiLineString geometries. The previous mixed-geometry calculation had added 63.33 km of polygon perimeter across 107 cells (up to 30.25% local inflation); the corrected field was propagated downstream. |
| T-4.2 Moran/Gi* and chronic hotspots | Run complete | Owner ran the script with 999 permutations. Moran's I / permutation p: 1995 0.6693/0.001; 2005 0.6190/0.001; 2015 0.6557/0.001; 2025 0.5379/0.001. Gi* hot95+ cell counts: 0, 2, 6, 16; chronic hotspots (hot95+ in all four epochs): 0. No islands needed repair. PySAL warned that with row-standardized weights and `star=True`, the default self-weight equals the largest neighbor weight in each row; calculation completed under that documented assumption. |
| T-4.3 Driver model | Run complete; refreshed | Refit after line-only road-density correction. OLS spatial CV R²=0.766, RMSE=0.74 °C, adjusted R²=0.784; RF spatial CV R²=0.782, RMSE=0.72 °C. Top mean-absolute SHAP features remain NDBI, NDVI, built fraction, population density, and road density. Interpret as predictive associations, not causal effects. |
| T-4.4 Ward HVI | Run complete | Owner ran `make phase4-hvi` with grid/ward overlap-area weighting; the output GeoPackage contains all 369 wards and baseline/sensitivity rankings. Baseline top 10 IDs: 71, 125, 110, 246, 331, 78, 165, 262, 334, 358. Rank Spearman ρ vs baseline / top-10 overlap: exposure-heavy 0.951/7, sensitivity-heavy 0.952/6, capacity-heavy 0.993/9. |
| Gate 4 | Passed for the implemented Phase 4 workflow | `conda run -n heatscape make check PHASE=4`: 8 passed; generated-output validation passed for 12,184 cell-year rows, 3,046 grid cells, and 369 wards. HVI was rerun and `hvi_top10.csv`, `hvi_sensitivity.csv`, and ward scores/ranks were unchanged. |

No additional GEE exports or browser actions are needed for Phase 4: the scripts read existing raster assets and return compact summaries. Phase 4 consumes the unvalidated GHSL/index-rule LULC maps because Phase 2 manual labels were skipped; class fractions and findings that depend on them remain provisional. Gi* uses PySAL's default self-weight assumption for row-standardized weights, local tests have multiple-testing risk, and HVI is a relative index without health-outcome validation. See `results/tables/phase4_notes.md` for methods, results, and interpretation limits.

**Phase 4 status: complete.** The Phase 4 analysis tasks and Gate 4 checks are complete. This does not close the separate Phase 2 supervised LULC accuracy gate; report proxy LULC-dependent conclusions with that limitation.

## Phase 5 progress

| Task | Status | Evidence / next action |
|---|---|---|
| T-5.1 PostGIS schema | Implemented and loaded | `sql/schema.sql` adds primary/foreign keys. Spatial tables keep EPSG:4326 `geom` and EPSG:32643 `geom_utm`; grid/chronic tables have centroids. |
| T-5.2 PostGIS load | Complete locally; refreshed | Loaded 369 wards, 3,046 grid cells, 12,184 cell-year rows, 3,694 parks, 6,148 water features, and all 245,647 mixed-geometry OSM records in bounded-memory chunks; `VACUUM ANALYZE` completed. Six unassigned grid cells were assigned by maximum ward overlap. |
| T-5.3 Index benchmark | Complete locally; refreshed | Q1–Q4 each ran five times, first discarded. Latest medians: Q1 3.106→3.097 ms, Q2 1.519→1.363 ms, Q3 0.027→0.038 ms; Q4 is empty because there are no chronic hotspots. No broad index-speedup claim at this project scale. |
| T-5.4 Database exports | Complete locally | Q2 greening-priority CSV has 8 cells (`results/tables/greening_priority.csv`). |
| T-5.5–5.6 Scenario and back-test | Complete at 500 m cell scale; refreshed | Back-test suitability AUC 0.887; κ=0.864; FoM=0.044 vs random mean 0.007 (4 hits, 37 misses, 49 false alarms). This is a modest location result from unvalidated proxy LULC labels, not independent validation. |
| T-5.7 2035 scenarios | Complete at 500 m cell scale; refreshed | Markov expected/allocated 42 new built cells; BAU built area 153.83 km². The scenario suitability spatial-CV AUC is 0.823. Green scenarios target only four 2025 hot95+ cells with built cover; predicted ΔLST differences remain near zero and far below the 0.72 °C CV RMSE. |
| T-5.8 HVI Earth Engine table | Export complete; assets shared | `wards_hvi` exported to `projects/headscape-bengaluru/assets/heatscape/wards_hvi`; task `MHX2JWSSRMXL2SM4BEPAHXYL` completed. Owner reports public read enabled for this table and all eight `lulc_*`/`lst_*` image assets. |
| T-5.9 Earth Engine App | Complete | Revised fixed sidebar, layer-specific legend, maps, and top-10 HVI list confirmed in incognito. Owner reports teammate approval. Live URL recorded in README. |
| T-5.10 Streamlit | Optional local app implemented | `app/streamlit_app.py`; run with `make dashboard-local` if a local demonstration is useful. It has not been deployed. |
| Gate 5 | Complete | Database/scenario outputs, six Phase 5 checks, public App, incognito visual check, teammate approval, and live README URL are complete. Phase 2's independent LULC accuracy gate remains incomplete and is documented as a project limitation. |

Scenario adaptation: the original plan asked for 30 m pixel simulations, but those rasters remain in Earth Engine and are not downloaded. The implemented Markov/allocation scenario uses the available 500 m cell-year fractions; the small predicted green effect is reported as near zero rather than presented as a cooling benefit. Phase 2's separate supervised LULC accuracy gate remains incomplete.

## Phase 6 progress

| Task | Status | Evidence / next action |
|---|---|---|
| T-6.1 Figures | Complete locally | `scripts/60_make_figures.py` builds 15 numbered figures plus supplementary Figure 11b from result tables and GeoPackages. Map panels show 500 m summaries, not the hosted 30 m imagery. Figure 15 transparently states that independent LULC accuracy was not computed. |
| T-6.2 README | Complete locally | Public App URL, three headline figures, metric table, setup/reproduction notes, licenses, and limitations are included. Zenodo DOI remains pending. |
| T-6.3 Report and claim register | Complete locally | `reports/final_report.md`, PDF, and `reports/claim_register.csv` are generated from result tables and metrics. Pandoc and XeLaTeX are required to regenerate the PDF. |
| T-6.4 Release package | Complete locally; publication pending | Refreshed with `scripts/61_build_release.py`: 55 payload files (26.1 MB) in a 17.1 MB ZIP, including the ML scenario tables/vector, updated report/claim register, figures, metadata, attribution notes, and checksums. Raster imagery/raw OSM are not bundled. Owner must replace creator placeholder and publish on Zenodo. |
| T-6.5 Fresh-clone reproduction | Pending owner run | Must be executed after commit from a fresh clone. GEE phases need an authenticated project; PostGIS phases need Docker. |
| T-6.6 Demo rehearsal and freeze | Pending team | `reports/demo_script.md` is prepared. Team must assign speakers, rehearse twice, record backup video, then create final tags. |

**Phase 6 status:** Local deliverables are complete and regenerated with `make phase6` in the `heatscape` Conda environment. The PDF contains 16 pages; the claim register covers the report's result and method claims. `git diff --check`, release payload checksums, ZIP hash, and ZIP integrity pass. The formal gate remains open until the owner completes Zenodo publication, fresh-clone reproduction after commit, two timed rehearsals, and backup capture; final Git tags follow those actions. No new Earth Engine task or screenshot is required for Phase 6.

## Dashboard scenario follow-up

| Task | Status | Evidence / next action |
|---|---|---|
| Dashboard visual refresh | Complete | Owner confirmed revised fixed sidebar, legends, swipe maps and HVI ranking in incognito. The ML scenario follow-up below supersedes the earlier static chart. |

The initial chart was superseded by the ML scenario below. Its limits should not be confused with uncertainty bounds from the earlier chart.

## ML-based 2035 scenario follow-up

| Task | Status | Evidence / next action |
|---|---|---|
| Historical growth + temperature scenario | Implemented and run locally | `scripts/54_ml_scenario_2035.py` pools 1995–2025 proxy-LULC transitions, ranks future built-cell candidates with a spatial Random Forest, and estimates land-cover-linked LST changes with the Phase 4 2025 LST RF. Outputs include four scenarios, a temporal back-test, GeoPackage, and Earth Engine Shapefile ZIP. |
| Scenario evidence | Complete locally | 98 new BAU built cells; Green 20 changes 5.99 km² in the selected hot/low-tree candidate cells. Mean changes: BAU −0.0018 °C; Green 5 −0.0068 °C; Green 10 −0.0115 °C; Green 20 −0.0231 °C. All are far below 0.72 °C spatial-CV RMSE. Back-test allocated 121 cells against 41 observed, with 13 hits, 28 misses, 108 false alarms (FoM 0.087); growth counts and locations are weakly supported. |
| Updated dashboard source | Source aligned to uploaded asset; app update pending | Owner screenshot shows successful ingestion at `projects/headscape-bengaluru/assets/scenario_ml_2035_gee` (project root). Local `gee/04_dashboard_app.js` now uses this exact asset path and adds absolute-temperature and modelled-ΔLST layers. The owner must share this new table with App viewers, replace the older Code Editor source with the local version, run, and update the existing App. |
| Updated report and guide | Complete locally | `scripts/60_make_figures.py`, the generated report/claim register, README, `reports/HeatScape_Bengaluru_Project_Guide.md`, and Phase 5 notes describe the ML scenario and its validation limits. |

The scenario is an illustrative land-cover what-if, not a physical forecast. It holds 2025 weather/climate, population, and other context fixed. The ΔLST map is deliberately stretched to show small modelled spatial changes; colors are not a measure of confidence. The low back-test Figure of Merit and unvalidated proxy LULC maps limit conclusions about where growth will occur.
