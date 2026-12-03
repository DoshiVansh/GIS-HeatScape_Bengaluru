# HeatScape Bengaluru: land-cover change, surface heat, and ward vulnerability (1995–2025)

**Project report · 3 December 2026 · Student project team**

## Abstract

This project assembled a cloud-to-database geospatial workflow to examine four dry-season epochs of land cover and Landsat land-surface temperature (LST) across Greater Bengaluru. The 2025 Greater Bengaluru Authority ward boundaries define the current study geography and are used consistently for historical summaries. Across the satellite analysis AOI, the provisional built class increases from 68.4 km² in 1995 to 161.8 km² in 2025; the provisional tree class changes from 35.1 to 95.4 km². Mean LST is 32.8 °C in the 1995 composite and 37.6 °C in the 2025 composite. These are surface temperatures, not air temperatures. Manual reference labels and independent LULC validation were skipped for the submission deadline, so land-cover classes and class-dependent findings are proxy results, not validated classification estimates. Moran's I indicates spatial clustering in all epochs; the strict chronic-hotspot set is empty. The 2025 random-forest driver model obtains mean spatial-fold R² 0.782 and RMSE 0.72 °C, which describes predictive association rather than causation. The ward HVI is a relative screening index. The 2035 outputs are coarse cell-level scenarios, not physical forecasts. The project delivers a public Earth Engine dashboard, reproducible analysis scripts, and a locally prepared release package.

## 1. Introduction

Urban land conversion can alter surface energy balance and the distribution of heat exposure. Bengaluru research has previously examined urban growth and LST using satellite observations; this project does not claim to be the first such study. Its contribution is an integrated, inspectable workflow joining multi-epoch remote sensing, spatial statistics, model explanation, a relative ward screening index, spatial database queries, a scenario demonstration, and a public dashboard.

The questions are: (1) how do proxy land-cover fractions differ across 1995, 2005, 2015, and 2025? (2) how do Landsat surface-temperature summaries and vegetation associations vary across those composites? (3) where are statistically clustered hot cells? (4) which available cell features help predict 2025 LST? (5) how can ward screening and illustrative land-cover scenarios be exposed to users?

![End-to-end workflow](figures/fig01_pipeline.png)

## 2. Study area and data

The analysis uses the union of 369 final 2025 GBA wards and an 8 km analysis buffer for satellite processing. The 500 m grid contains 3,046 cells clipped to the ward union. The same contemporary ward geometry is used for every historical epoch; historical ward results therefore describe today's boundary geography, not historical administrative boundaries.

![Study area and ward boundaries](figures/fig02_study_area.png)

Landsat Collection 2 Level-2 imagery is composited over January–April multi-year windows around each epoch. Earth Engine assets remain cloud-hosted. LST is derived from the surface-temperature band using the collection scale and offset described by USGS ([product documentation](https://www.usgs.gov/landsat-missions/landsat-collection-2-surface-temperature)). Inputs also include GHSL built-surface history, spectral indices, terrain, WorldPop, MODIS for cross-checking, and OSM parks, water and road-source features. OSM attribution is © OpenStreetMap contributors, available under ODbL. The ward boundary source and exact inputs are recorded in `config/config.yaml` and `project_idea.md`.

## 3. Methods

### 3.1 Composites and indices

Cloud-masked, scaled Landsat scenes are composited for four nominal epochs using multi-year January–April windows. NDVI, NDBI and MNDWI summarize vegetation, built surfaces, and water-related reflectance patterns. Epoch differences can reflect sensor generations and acquisition conditions as well as land change.

### 3.2 Provisional land-cover mapping and change

The planned manual labels and supervised Random Forest LULC validation were not completed. At the owner's request, deadline fallback maps instead classify built-up using GHSL built surface of at least 5,000 m² per native 100 m cell, then apply NDVI/MNDWI rules to other classes. The 30 m image products are summarized to class fractions and majority classes on the 500 m grid for downstream analyses. This fallback has no independent accuracy assessment. The reported transitions are therefore changes in proxy categories and can reflect rule behavior, source resolution, and sensor differences.

### 3.3 LST, SUHI, and associations

LST is Landsat land-surface skin temperature in degrees Celsius. It is not 2 m air temperature, human heat exposure, or a continuous annual climate trend. The project computes epoch summaries and compares Landsat with 1 km MODIS observations where available. SUHI is calculated from the current built mask and a non-built/non-water reference ring. The resulting values are negative in all epochs: 1995 -2.00 °C, 2005 -2.08 °C, 2015 -1.91 °C, 2025 -0.98 °C. This is anomalous under the chosen definition and is retained as a diagnostic; no conclusion that the urban core is cooler is drawn. Class-wise LST uses the unvalidated proxy labels. Correlations are bivariate and do not establish causal cooling effects.

### 3.4 Spatial statistics and driver model

Global Moran's I and local Getis–Ord Gi* use a 500 m grid and queen contiguity; islands are repaired by nearest-neighbor links. Gi* uses the documented PySAL default self-weight for the row-standardized weights. The strict chronic criterion requires hot95+ status in all four epochs. The driver analysis uses 5 km spatial GroupKFold cross-validation, VIF-screened OLS, a Random Forest regression, and TreeSHAP. Predictors include spectral indices, class fractions, terrain, population, roads, and distances to water/parks. SHAP values explain model predictions and are not causal effects. A previous road-density audit removed non-line OSM geometries from road length; the corrected line-only metric was propagated through downstream analyses.

### 3.5 Ward HVI and scenarios

HVI combines normalized heat exposure, population-density sensitivity, and inverse green/blue adaptive capacity with equal baseline weights. Grid/ward intersection areas provide weights. Sensitivity variants change the component weights. HVI is a relative ranking without health-outcome validation. The 2035 scenario uses 500 m cell-level class proportions, Markov transition rates, a suitability model, and a statistical LST association model. It is an illustrative scenario, not a physical climate or urban-growth forecast.

### 3.6 Spatial database and dashboard

PostGIS stores ward, grid, annual cell, and OSM features with EPSG:4326 and EPSG:32643 geometries. GiST benchmark comparisons use five runs per query with the first run discarded. At this small data scale, results are workload-specific. The public Earth Engine App supports layer/year selection and swipe comparison and displays the HVI ranking: [open HeatScape Bengaluru](https://headscape-bengaluru.projects.earthengine.app/view/heatscape-bengaluru).

## 4. Results

### 4.1 Provisional land-cover change

The proxy built class rises from 68.43 km² to 161.84 km²; this is a 93.41 km² difference between proxy outputs, not an independently validated built-up gain estimate. Proxy tree area changes from 35.11 to 95.43 km². Fig. 3 and Fig. 4 show the 500 m majority-class maps and area summaries. Fig. 5 shows the full-period proxy transition matrix.

![Proxy land cover](figures/fig03_lulc_four_epochs.png)

![Proxy class area](figures/fig04_area_by_class.png)

![Proxy transitions](figures/fig05_transition_heatmap_1995_2025.png)

### 4.2 Surface temperature

Mean Landsat LST summaries are 1995 32.81 °C, 2005 37.04 °C, 2015 38.19 °C, 2025 37.64 °C. The 5th–95th percentile ranges are 1995 28.3–36.9 °C, 2005 31.9–41.7 °C, 2015 34.1–41.7 °C, 2025 34.1–41.2 °C. These composite summaries are not a continuous warming series. Mean built-minus-tree LST gaps from the proxy classes are 1995 2.9 °C, 2005 5.5 °C, 2015 3.4 °C, 2025 3.1 °C; they remain exploratory because labels are proxies.

![LST maps](figures/fig06_lst_four_epochs.png)

![LST by proxy class](figures/fig07_lst_by_class.png)

The LST–NDVI Pearson correlations are 1995 r=-0.28, 2005 r=-0.31, 2015 r=-0.26, 2025 r=-0.23. They are negative in these samples, consistent with an association between higher vegetation index and lower surface temperature, but confounding and correlated indices prevent causal interpretation.

![LST and NDVI samples](figures/fig08_lst_ndvi_scatter.png)

The MODIS cross-check reports Pearson r / Landsat-minus-MODIS bias / RMSE of 2005 0.64 / 2.27 / 2.84 °C, 2015 0.77 / 3.68 / 3.87 °C, 2025 0.70 / 6.64 / 6.74 °C. MODIS begins after 1995, so no 1995 comparison is reported. Sensor resolution, timing, and compositing differ.

### 4.3 Hotspots

Moran's I is 1995 0.669, 2005 0.619, 2015 0.656, 2025 0.538, with permutation p=0.001 in each epoch. The hot95+ cell counts are 1995 0, 2005 2, 2015 6, 2025 16. No grid cell is hot95+ in all four epochs; thus no chronic cell satisfies the strict definition. Local significance categories are exploratory and subject to multiple-testing risk.

![Gi* maps](figures/fig09_gi_hotspots_4epochs.png)

![Chronic hotspot screening](figures/fig10_chronic_hotspots.png)

### 4.4 LST driver associations

Spatial CV gives OLS mean R² 0.766, RMSE 0.74 °C, and adjusted R² 0.784; Random Forest mean R² 0.782 and RMSE 0.72 °C. The top mean-absolute SHAP predictors are ndbi_mean, ndvi_mean, pct_built, pop_density, road_density. The RF improvement over OLS is modest (ΔR² 0.016; RMSE change -0.03 °C). Spatial cross-validation is more appropriate than random splitting for spatially clustered observations, but model fit does not validate LULC proxy inputs or imply causality.

![SHAP importance](figures/fig11_shap_importance.png)

Supplementary SHAP dependence views: [open Figure 11b](figures/fig11b_shap_dependence.png).

### 4.5 Ward screening and 2035 scenario

The five highest baseline HVI wards are D.V Gundappa Ward, Hongasandra, Govindapura, Nagavara, Swatantra Palya Ward. HVI sensitivity rank correlations against the baseline are exposure_heavy Spearman r=0.951, top-10 overlap=7/10, sensitivity_heavy Spearman r=0.952, top-10 overlap=6/10, capacity_heavy Spearman r=0.993, top-10 overlap=9/10. Treat the ranking as relative screening; it is not validated against health outcomes.

![Ward HVI](figures/fig12_hvi_map_top10.png)

The updated scenario uses historical proxy-majority transitions from 1995–2005, 2005–2015, and 2015–2025 to estimate one more decade of built-cell growth and a spatial suitability model to rank candidate cells. The 2025 LST Random Forest then estimates the effect of changing land-cover features, while other 2025 context is held fixed. This projects 98 new built cells; its back-test for 2015–2025 allocated 121 cells against 41 observed, with 13 hits, 28 misses, 108 false alarms, and Figure of Merit 0.087, so both growth counts and locations are weakly validated. The Green 20% case changes 5.99 km² from built to tree within cells selected as hot and low-tree, and not across 20% of the whole city. The modelled grid mean changes are -0.002 °C under BAU and -0.023 °C under Green 20%. These values are much smaller than the 2025 driver model's 0.72 °C spatial-CV RMSE. The 2035 map shows modelled cell-level change from the 2025 observation; it is a land-cover what-if, not a reliable physical or climate forecast. The dashboard uses a zoomed color scale to make this small modeled signal visible; do not treat pixel contrast as confidence.

![Illustrative scenario](figures/fig13_scenario_2035.png)

### 4.6 Database benchmark

For query Q1 the median was 3.106 ms without GiST and 3.096 ms with GiST; Q2 was 1.519 and 1.363 ms. Other queries also show small workload-dependent differences. There is no general index-speedup claim from this small project database.

![PostGIS timings](figures/fig14_db_timing.png)

## 5. Validation and deviations

Phase 1 alignment checks passed for 13 Earth Engine raster assets and three native-grid WorldPop assets. The owner reports visual inspection of the four epochs. Phase 3 local checks passed (9); Phase 4 checks passed (8 plus generated-output validation for 12,184 cell-year rows, 3,046 cells and 369 wards); Phase 5 checks passed (6). MODIS provides an independent coarse-resolution temperature comparison for 2005–2025, not LULC validation. Spatial cross-validation evaluates prediction over held-out spatial blocks. The planned supervised LULC confusion matrices cannot be provided because manual reference points were skipped.

![Accuracy status](figures/fig15_accuracy_table.png)

## 6. Discussion

The workflow's strongest contribution is operational integration: the same ward geography connects Earth Engine-derived indicators, 500 m spatial analysis, model summaries, PostGIS and a public dashboard. The outputs identify spatial structure and relative screening priorities, but the evidence does not support strong land-cover change or health-risk claims. The proxy LULC maps may have class confusion and resolution mismatch. The negative SUHI under the selected reference ring shows that a metric definition and fringe composition can materially affect interpretation. The zero chronic-hotspot count is a strict persistence result, not evidence that no neighborhood is ever hot. GiST timing effects are too small and mixed to generalize. The coarse scenario changes produce negligible predicted temperature differences compared with model error.

## 7. Limitations

1. Manual historical training labels and independent 2025 validation labels were skipped for the deadline; no OA, Kappa, producer/user accuracy or F1 is available.
2. LULC uses GHSL threshold and index rules, including scale mismatch between native 100 m built history and 30 m Landsat features.
3. LST is satellite surface skin temperature at overpass time, not air temperature, thermal comfort, or annual mean temperature.
4. Sensor generations and acquisition dates differ across epochs; the selected reference ring gives negative SUHI values.
5. OSM coverage/completeness varies. OSM buildings were excluded due laptop memory constraints; road density uses line geometries only.
6. HVI is relative and lacks health-outcome validation. HVI uses contemporary wards and static 2025 population context.
7. The scenario is based on 500 m cell classes, a small back-test, and a statistical LST model; it is not a physical forecast.
8. Earth Engine raster assets remain cloud-hosted; the local public release contains derived vectors/tables and figures, not the full 30 m raster stack.

## 8. Conclusion and next steps

HeatScape Bengaluru demonstrates a reproducible open-data workflow and public dashboard for exploring multi-epoch surface heat and related spatial indicators. Results should be used as an exploratory screening product. The next scientific priority is independent reference labeling and LULC validation; other priorities are reviewing the SUHI reference ring, adding health or air-temperature data, and testing the workflow with additional city boundaries.

## References

1. Gorelick, N. et al. (2017). Google Earth Engine: Planetary-scale geospatial analysis for everyone. *Remote Sensing of Environment*, 202, 18–27.
2. Ermida, S. L. et al. (2020). Google Earth Engine open-source code for land surface temperature estimation from the Landsat series. *Remote Sensing*, 12(9), 1471.
3. Brown, C. F. et al. (2022). Dynamic World, Near real-time global 10 m land use land cover mapping. *Scientific Data*, 9, 251.
4. [Understanding the Linkage between Urban Growth and Land Surface Temperature—A Case Study of Bangalore City, India](https://doi.org/10.3390/rs14174241). *Remote Sensing* (2022), 14(17), 4241.
5. USGS, [Landsat Collection 2 Surface Temperature product documentation](https://www.usgs.gov/landsat-missions/landsat-collection-2-surface-temperature).

## Reproduction appendix

Use `environment.yml`, `.env.example`, and the documented Make targets. Packaged figures regenerate from the released summary tables and GeoPackages. Full reruns require Earth Engine authentication for remote-sensing reductions, OSM source vectors for the complete database load, and Docker/PostGIS for database operations. Phase 2's current outputs are fallback proxies. The GEE App source is `gee/04_dashboard_app.js`.

