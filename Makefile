PY ?= python
PHASE ?=

.PHONY: setup lint db-up db-down check phase0 phase1 phase2-prepare phase2 phase2-evaluate phase2-auto-fallback phase3 phase3-lst phase3-landcover phase4 phase4-grid phase4-hotspots phase4-drivers phase4-hvi phase5 phase5-db phase5-index phase5-scenario phase5-scenario-ml phase5-gee-ward dashboard-local phase6

setup:
	$(PY) -m pip install -e . --no-deps

lint:
	ruff check src scripts tests

db-up:
	docker compose up -d db

db-down:
	docker compose down

phase0:
	$(MAKE) check PHASE=0

check:
	@case "$(PHASE)" in \
	 0) $(PY) -m pytest -q tests/test_metrics_keys.py -k phase0 ;; \
	 1) $(PY) -m pytest -q tests/test_grid_alignment.py && $(PY) scripts/04_verify_gee_grid.py ;; \
	 2) $(PY) -m pytest -q tests/test_grid_alignment.py tests/test_lulc_outputs.py ;; \
	 3) $(PY) -m pytest -q tests/test_lst_outputs.py ;; \
	 4) $(PY) -m pytest -q tests/test_grid_features.py tests/test_hotspots.py tests/test_hvi.py && $(PY) scripts/44_validate_phase4_outputs.py ;; \
	 5) $(PY) -m pytest -q tests/test_scenario.py ;; \
	 6) $(PY) -m pytest -q ;; \
	 *) $(PY) -m pytest -q ;; \
	esac

phase1:
	$(PY) scripts/02_fetch_vectors.py --wards-only && $(PY) scripts/00_make_grid_spec.py && $(PY) scripts/01_export_composites.py && $(PY) scripts/03_export_ancillary.py && $(PY) scripts/02_fetch_vectors.py --osm-only

phase2-prepare:
	$(PY) scripts/20_classify_lulc.py --prepare-2025-auto

phase2:
	$(PY) scripts/10_split_points.py && $(PY) scripts/20_classify_lulc.py

phase2-evaluate:
	$(PY) scripts/21_accuracy.py && $(PY) scripts/22_change_detection.py

phase2-auto-fallback:
	$(PY) scripts/20_lulc_rule_fallback.py

phase3:
	$(PY) scripts/30_lst_uhi.py && $(PY) scripts/31_class_lst_corr.py && $(PY) scripts/32_modis_check.py

phase3-lst:
	$(PY) scripts/30_lst_uhi.py --lst-only && $(PY) scripts/32_modis_check.py

phase3-landcover:
	$(PY) scripts/30_lst_uhi.py && $(PY) scripts/31_class_lst_corr.py

phase4:
	$(MAKE) phase4-grid && $(MAKE) phase4-hotspots && $(MAKE) phase4-drivers && $(MAKE) phase4-hvi

phase4-grid:
	$(PY) scripts/40_build_grid_features.py --chunk-size 100

phase4-hotspots:
	$(PY) scripts/41_hotspots.py

phase4-drivers:
	$(PY) scripts/42_drivers_rf_shap.py

phase4-hvi:
	$(PY) scripts/43_hvi.py

phase5:
	$(MAKE) phase5-db && $(MAKE) phase5-index && $(MAKE) phase5-scenario

phase5-db:
	$(PY) scripts/50_load_postgis.py --chunk-size 5000

phase5-index:
	$(PY) scripts/51_index_benchmark.py

phase5-scenario:
	$(PY) scripts/52_scenario_2035.py

phase5-scenario-ml:
	$(PY) scripts/54_ml_scenario_2035.py

phase5-gee-ward:
	$(PY) scripts/53_export_wards_gee.py

dashboard-local:
	streamlit run app/streamlit_app.py

phase6:
	$(PY) scripts/60_make_figures.py && $(PY) scripts/61_build_release.py
