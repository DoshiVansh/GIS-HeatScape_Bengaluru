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
