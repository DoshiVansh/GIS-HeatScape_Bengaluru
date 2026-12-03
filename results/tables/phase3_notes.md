# Phase 3 interpretation notes

- The epoch LST values summarize three-year January–April Landsat composites. Absolute differences between epochs also reflect sensor changes and acquisition conditions; they are not a continuous annual temperature trend.
- SUHI is negative in all four epochs (−2.00, −2.08, −1.91, −0.98 °C): the non-built/non-water reference ring is warmer than the core built mask under this implementation. Possible contributors include the ring's land-cover mix and daytime surface heating, the urbanizing reference fringe, the coarse GHSL built mask, and the index-rule classes. The LULC masks are provisional; do not treat these values as validated evidence that Bengaluru's urban core is cooler.
- Built-minus-tree LST differences are positive in all epochs (+2.87, +5.46, +3.43, +3.10 °C), but remain exploratory because the land-cover classes are proxy labels.
- LST has negative bivariate correlation with NDVI (r from −0.31 to −0.23), positive correlation with NDBI (r from +0.66 to +0.72), and negative correlation with MNDWI (r from −0.53 to −0.50). These are associations, not independent causal effects; NDVI/NDBI are related predictors.
- MODIS comparisons use 1,830 paired cells per year. Pearson r is 0.639 (2005), 0.773 (2015), and 0.701 (2025); Landsat-minus-MODIS bias is positive in all years (+2.27, +3.68, +6.64 °C). Differences are expected from sensor, spatial resolution, overpass timing, and compositing differences. There is no 1995 MODIS comparison.
- The owner reports the Phase 3 outputs look good. Keep the UTFVI/LST visual QA screenshots with the submission if available.

## Phase 2 dependency and validation status

Phase 2's manual labels and independent accuracy assessment were skipped for the deadline. Therefore SUHI and class-wise LST results use provisional GHSL/index-rule LULC maps, and the Phase 2 supervised accuracy gate was not passed. Phase 3's output checks passed (9 tests), but this does not validate the Phase 2 land-cover classes.
