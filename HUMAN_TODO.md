# Human-only tasks

- [ ] T-0.1 Each teammate installs QGIS, Google Earth Pro, Docker Desktop, Git and Miniconda; creates local `.env` with the shared `GEE_PROJECT` and a private `PG_PASSWORD`.
- [ ] T-0.4 On each computer, activate the Conda environment, run `earthengine authenticate`, then `python scripts/00_smoke_gee.py`.
- [ ] T-0.5 Start Docker Desktop, run `docker compose up -d db`, then `python scripts/00_smoke_postgis.py`.
- [ ] T-0.7 Confirm study scope with the team and submit the course proposal.
- [ ] T-0.2 Push the completed scaffold to GitHub and confirm every teammate can clone/pull and run the Phase 0 check.
- [x] T-1.1 Owner confirmed the selected 2025 GBA boundary vintage.
- [x] T-1.1–1.4, 1.6–1.8 Phase 1 preparation completed: wards/AOI/grid created; GEE exports, ancillary assets and grid verified; roads/parks/water saved; visual QA recorded. OSM buildings are deliberately omitted due to laptop RAM limits.
- [x] T-2.1 LULC point protocol and CSV template added in `data/training_points/`.
- [x] Deadline deviation documented: manual labels skipped at owner's request; `scripts/20_lulc_rule_fallback.py` creates provisional GHSL/index-rule maps. These are not RF classifications and have no independent accuracy assessment.
- [x] T-2.4 Ran `make phase2-prepare`; `points_2025_train_auto.csv` contains 300 stable auto-training points per class (1,500 total).
- [x] T-2.2 Manual labels skipped by owner due to submission deadline; no independent validation labels were created.
- [x] T-2.5–2.7 Deadline fallback run: GHSL/index-rule LULC maps exported; provisional area/transition CSVs generated; four change-map exports queued. No accuracy assessment was run.
- [x] Owner confirmed in Earth Engine Tasks that all latest provisional LULC and change-map exports completed. Keep outputs labeled provisional; Phase 2 Gate 2 remains unpassed because accuracy validation was skipped.
- [x] Phase 3 run completed; owner reports visual results look good; `make check PHASE=3` passed (9 tests). Phase 2 manual validation was skipped, so SUHI and class-wise LST remain provisional.
- [x] T-4.1 Owner reran `make phase4-grid`: 3,046 cells, 12,184 cell-year rows, 0 dropped, all valid-fraction quantiles 1.0. No duplicate cell/year rows or missing OSM/valid-fraction fields were found.
- [x] T-4.2 Owner ran `make phase4-hotspots`: Moran/Gi* summaries and chronic-hotspot layer were written. The row-standardized Gi* self-weight warning is documented; it was non-fatal.
- [x] T-4.3 Owner ran `make phase4-drivers`: OLS spatial-CV R²=0.766/RMSE=0.74 °C; RF spatial-CV R²=0.782/RMSE=0.72 °C; SHAP outputs and model saved.
- [x] T-4.4 Owner ran `make phase4-hvi`; all 369 wards have HVI values and scenario ranks. Top-10 and rank-sensitivity outputs were written; see `results/tables/phase4_notes.md`.
- [x] Gate 4: `conda run -n heatscape make check PHASE=4` passed (8 tests plus generated-output validation: 12,184 cell-year rows, 3,046 grid cells, 369 wards). HVI was rerun; ward scores/ranks and both HVI CSVs were unchanged. Phase 4 is complete; retain the separate Phase 2 proxy-LULC/accuracy caveat.
- [x] T-5.1–5.4 PostGIS schema/load, four SQL queries, GiST benchmark, and Q2 greening-priority export ran locally. PostGIS retains all 245,647 mixed-geometry OSM road-source records; Phase 4 road density uses line geometries only. The refreshed DB timing results and eight candidate cells are in `results/tables/`.
- [x] T-5.5–5.7 Coarse 500 m cell-level scenario/back-test reran after the road-density correction: κ=0.864, FoM=0.044 vs random 0.007, expected 42 built-cell conversions in 2035. Interpret cautiously; source classes are unvalidated proxies, back-test location agreement is modest, and green ΔLST is near zero.
- [x] T-5.8 The `wards_hvi` table asset export completed at `projects/headscape-bengaluru/assets/heatscape/wards_hvi` (task `MHX2JWSSRMXL2SM4BEPAHXYL`).
- [x] T-5.8 Owner reports public read access enabled for all nine App assets: `wards_hvi`, `lulc_1995/2005/2015/2025`, and `lst_1995/2005/2015/2025`.
- [x] T-5.9 Owner published the public Earth Engine App `heatscape-bengaluru` under `cloud/headscape-bengaluru`.
- [x] T-5.9 Owner confirmed the published app opens in incognito; screenshots show the maps and top-10 HVI list load without sign-in.
- [x] T-5.9 Owner republished the revised UI from `gee/04_dashboard_app.js`; incognito screenshot confirms the fixed sidebar, layer-specific color legend, maps, and HVI list render publicly.
- [x] T-5.9 Owner reports teammate approval of the public dashboard; live URL added to README.
- [x] T-5.10 Optional local Streamlit companion implemented in `app/streamlit_app.py`; `make dashboard-local` runs it.
- [x] Gate 5 complete: database/scenario workflows, public App, teammate approval, live URL, and six Phase 5 checks passed. The Phase 2 independent LULC accuracy gate remains a separate limitation.

## Phase 6 owner actions

- [ ] T-6.4 Review `release/metadata.json`, replace placeholder creator/institution details, upload `release/HeatScape_Bengaluru_v1.0.0.zip` to Zenodo, publish, then add the issued DOI to README.md and CITATION.cff.
- [ ] T-6.5 After this branch is committed, use a fresh clone and clean Conda environment to reproduce the documented local workflows; record any missing inputs or differences.
- [ ] T-6.6 Assign demo presenters, rehearse `reports/demo_script.md` twice with a timer, and save a backup screen recording outside Git if the file is large.
- [ ] T-6.6 Create `demo-freeze` and `phase-6-done` tags only after the remaining gate items are actually complete.

## Dashboard scenario follow-up

- [x] Owner uploaded the ML scenario table; screenshot shows completed ingestion at `projects/headscape-bengaluru/assets/scenario_ml_2035_gee`.
- [ ] Share `scenario_ml_2035_gee` with App viewers (or make it publicly readable).
- [ ] Replace the older Code Editor source with `gee/04_dashboard_app.js`, run it, update the existing Earth Engine App, and verify both 2035 scenario map modes in an incognito window.
