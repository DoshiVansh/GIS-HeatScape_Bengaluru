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
| T-4.1 500 m grid and zonal features | Complete | Owner reran `make phase4-grid`; it wrote 3,046 clipped cells and 12,184 cell-year rows (3,046 per year), dropped 0 rows, and populated LST, index, class fractions, valid fraction, terrain, WorldPop, OSM road density, and distances to water/parks. Local inspection found no duplicate cell/year rows or missing valid-fraction/OSM fields. All reported LST valid fractions are 1.0; class fractions passed the script's sum-to-one check. |
| T-4.2 Moran/Gi* and chronic hotspots | Run complete | Owner ran the script with 999 permutations. Moran's I / permutation p: 1995 0.6693/0.001; 2005 0.6190/0.001; 2015 0.6557/0.001; 2025 0.5379/0.001. Gi* hot95+ cell counts: 0, 2, 6, 16; chronic hotspots (hot95+ in all four epochs): 0. No islands needed repair. PySAL warned that with row-standardized weights and `star=True`, the default self-weight equals the largest neighbor weight in each row; calculation completed under that documented assumption. |
| T-4.3 Driver model | Run complete | Owner ran the 2025 model: OLS spatial CV R²=0.766, RMSE=0.74 °C, adjusted R²=0.784; RF spatial CV R²=0.782, RMSE=0.72 °C. Top mean-absolute SHAP features: NDBI, NDVI, built fraction, population density, road density. Outputs include `vif.csv`, `driver_cv.csv`, `shap_importance.csv`, and `rf_lst_driver.joblib`. RF improves slightly over OLS; interpret as predictive associations, with correlated spectral/LULC features and provisional proxy classes. |
| T-4.4 Ward HVI | Run complete | Owner ran `make phase4-hvi` with grid/ward overlap-area weighting; the output GeoPackage contains all 369 wards and baseline/sensitivity rankings. Baseline top 10 IDs: 71, 125, 110, 246, 331, 78, 165, 262, 334, 358. Rank Spearman ρ vs baseline / top-10 overlap: exposure-heavy 0.951/7, sensitivity-heavy 0.952/6, capacity-heavy 0.993/9. |
| Gate 4 | Passed for the implemented Phase 4 workflow | `conda run -n heatscape make check PHASE=4`: 8 passed; generated-output validation passed for 12,184 cell-year rows, 3,046 grid cells, and 369 wards. HVI was rerun and `hvi_top10.csv`, `hvi_sensitivity.csv`, and ward scores/ranks were unchanged. |

No additional GEE exports or browser actions are needed for Phase 4: the scripts read existing raster assets and return compact summaries. Phase 4 consumes the unvalidated GHSL/index-rule LULC maps because Phase 2 manual labels were skipped; class fractions and findings that depend on them remain provisional. Gi* uses PySAL's default self-weight assumption for row-standardized weights, local tests have multiple-testing risk, and HVI is a relative index without health-outcome validation. See `results/tables/phase4_notes.md` for methods, results, and interpretation limits.

**Phase 4 status: complete.** The Phase 4 analysis tasks and Gate 4 checks are complete. This does not close the separate Phase 2 supervised LULC accuracy gate; report proxy LULC-dependent conclusions with that limitation.
