# Phase 4 methods and interpretation notes

## Implementation status

The Phase 4 implementation and owner-run analysis are complete. The first grid run completed annual summaries, terrain/WorldPop, and tiled OSM
processing but produced 0 retained cell-year rows. Its LST count property did
not match the assumed name, so every `valid_frac` was missing and the old code
silently filtered out all rows. The code now derives coverage as the mean of a
binary LST-validity band and rejects an empty result. It can reuse the existing
cached annual means and static raster features under the ignored
`data/processed/phase4_cache/` directory; OSM processing will run again.
The rerun succeeded: 3,046 clipped cells, 12,184 cell-year rows (3,046 for each
of 1995/2005/2015/2025), and 0 dropped rows. Valid-fraction quantiles were all
1.0. The script's class-fraction sum-to-one validation passed, and local file
inspection found no duplicate cell/year rows or missing valid-fraction/OSM
values. Hotspot, model, and HVI processing subsequently completed; run evidence
and the Gate 4 checks are recorded below.
The workflow reads the existing Landsat, LULC, DEM, slope, and WorldPop assets;
it does not queue new exports or download raster imagery. `scripts/40_build_grid_features.py`
limits each Earth Engine response to 100 cells by default through `make phase4-grid`.
The large OSM roads GeoPackage is queried by 5 km windows and is not read into
memory as one complete layer.

## Analysis choices

- The fishnet uses 500 m cells, clipped to the core AOI. Ward assignment uses
  each clipped cell's centroid. Features are measured in EPSG:32643.
- Zonal LST, spectral indices, and LULC fractions come from GEE assets. A
  cell-year is retained when at least the configured 50% of its area has valid
  LST pixels. Elevation, slope, and 2025 WorldPop are static cell attributes.
- The `pct_*` LULC columns store proportions on [0, 1] so the five class
  fractions sum to one; the prefix follows the predictor names in the plan.
- Road density is total OSM road-line length per square kilometre. Only
  LineString and MultiLineString geometries contribute; the source also has
  points and polygons, whose perimeters are not road length. Water and park
  proximity are centroid distances to the nearest available OSM geometry.
- Queen contiguity is used for Moran and Gi*. Any queen-weight islands are
  connected to their eight nearest grid cells. Hotspot classes use the
  configured permutation p-values and z thresholds. `hot90` is exploratory;
  local tests have a multiple-testing risk.
- Driver modelling uses 5 km spatial GroupKFold folds. OLS predictors are
  iteratively reduced using the configured VIF threshold. RF and SHAP are
  descriptive model associations, not causal effects. Cells with more than
  50% water are omitted from the model.
- HVI is a relative index. Exposure, population density, and tree-plus-water
  fraction are min–max scaled across the wards. Grid/ward polygon intersections
  are weighted by their actual overlap area, including cells that straddle ward
  boundaries. Equal weights are the baseline; configured alternatives show ranking
  sensitivity. No health outcome data are available to validate HVI weights.

## Data limitations

Phase 2 manual historical labels and independent validation were skipped at the
owner's request for the submission deadline. The LULC assets therefore use
GHSL built-surface thresholds and spectral rules, not a validated Random
Forest. Phase 4 values that use class fractions or built/tree/water masks are
provisional. The Phase 2 accuracy gate remains incomplete, so Phase 4 cannot
turn these proxy inputs into validated land-cover or policy claims.

## Run evidence

Hotspot run completed with 999 permutations and no queen-weight islands:

| Year | Moran's I | Permutation p | Gi* hot95+ cells | Gi* hot90+ cells |
|---:|---:|---:|---:|---:|
| 1995 | 0.6693 | 0.001 | 0 | 20 |
| 2005 | 0.6190 | 0.001 | 2 | 29 |
| 2015 | 0.6557 | 0.001 | 6 | 38 |
| 2025 | 0.5379 | 0.001 | 16 | 35 |

The chronic-hotspot set is empty under the strict rule of hot95+ in all four
epochs. PySAL emitted a non-fatal warning: with row-standardized weights and
`star=True`, it uses the maximum neighbor weight in each row for the self-weight.
These Gi* results use that default. The 999-permutation p-value is reported at
its minimum resolution (0.001). The Phase 2 proxy LULC limitation still applies.

After an audit of the mixed-geometry OSM roads source, the Phase 4 grid was
recomputed with line geometries only. The earlier implementation had counted
polygon boundaries as road length: 63.33 km in aggregate across 107 cells,
with a maximum local inflation of 30.25%. The corrected line-only road-density
feature was propagated through hotspot, driver, HVI, scenario, and PostGIS
outputs. Annual Earth Engine reductions and static raster features were reused
from cache; no new imagery export was started. Driver validation summaries and
HVI ward rankings were unchanged at the reported precision.

The 2025 driver model completed. OLS GroupKFold by 5 km block: mean R²=0.766,
mean RMSE=0.74 °C, adjusted R²=0.784. Random Forest spatial CV: mean R²=0.782,
mean RMSE=0.72 °C. The RF gain over OLS is small (ΔR²=0.016, ΔRMSE=−0.02 °C).
Top mean-absolute TreeSHAP features were NDBI, NDVI, built fraction, population
density, and road density. The correlated NDVI/NDBI/built features make SHAP
rankings descriptive model attributions, not independent or causal effects.
All land-cover-derived inputs remain provisional because Phase 2 had no
independent validation. The first HVI execution stopped because four wards
(42, 204, 209, 224) contained no grid-cell centroid. The revised script uses
grid/ward polygon intersections weighted by actual overlap area. The successful
run wrote all 369 wards. Baseline top-10 ward IDs are 71, 125, 110, 246, 331,
78, 165, 262, 334, and 358. Baseline-vs-sensitivity rank Spearman ρ and
top-10 overlap are: exposure-heavy 0.951 and 7/10; sensitivity-heavy 0.952 and
6/10; capacity-heavy 0.993 and 9/10. These are relative index results using
proxy LULC classes, not validated health-risk estimates.

## Verification and status

`conda run -n heatscape make check PHASE=4` passed: 8 automated tests passed,
then generated-output validation passed for 12,184 cell-year rows, 3,046 grid
cells, and all 369 wards. The checks cover grid construction/feature fractions,
hotspot thresholds and island repair, and HVI bounds/determinism/weight input.
The validation also checks required generated tables and GeoPackage layers,
unique cell/year and ward IDs, expected epochs/CRS, configured LST coverage,
significant Moran results, spatial-CV output, and retained caveat text.

HVI reproducibility was checked by running `scripts/43_hvi.py` a second time;
`hvi_top10.csv`, `hvi_sensitivity.csv`, and all ward scores/ranks were
unchanged. The small reproducible Phase 4 products and tables are committed;
the fitted 35 MB `rf_lst_driver.joblib` and temporary GEE feature cache remain
local/ignored and can be regenerated by rerunning the driver workflow.

**Phase 4 and Gate 4 are complete.** This means the planned Phase 4 workflow
and its checks are complete; it does not mean the separate Phase 2 supervised
LULC accuracy gate passed. Class-derived land-cover results remain provisional
and HVI is a relative index without independent health-outcome validation.
