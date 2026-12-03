# HeatScape Bengaluru: project walkthrough and results guide

**Purpose:** a plain-language guide to what the project does, how its data move through the workflow, what the results mean, and what we should be cautious about when presenting them.

**Study period:** nominal epochs 1995, 2005, 2015, and 2025

**Study geography:** the 2025 Greater Bengaluru Authority (GBA) ward union, with an 8 km buffer for satellite analysis

**Current status:** the code and project checks are substantially complete; several scientific validation steps were skipped or remain inconclusive. “The script ran” and “the result is scientifically confirmed” are different statements.

---

## 1. The project in one minute

HeatScape combines satellite imagery, open geographic data, spatial statistics, machine learning, and a map dashboard to explore how land cover and **surface temperature** vary across Greater Bengaluru. It produces four historical map epochs, 500 m analysis cells, hotspot and driver summaries, a relative ward vulnerability ranking, and an illustrative land-cover scenario.

The strongest claim we can make is that we built an integrated, reproducible **screening and exploration workflow**. We cannot claim that every mapped land-cover class is accurate, that vegetation changes caused the observed temperature changes, that the HVI predicts health harm, or that our scenario forecasts Bengaluru’s actual 2035 temperature. Independent land-cover labels were not collected, and the 2035 calculation is a small land-cover sensitivity exercise.

## 2. What question is the project trying to help with?

Urban planners and researchers need to explore:

1. Where do built, vegetated, open, and water-like surfaces appear in the study area?
2. How do satellite-measured surface temperatures vary spatially and across selected dry-season epochs?
3. Are warmer cells clustered together?
4. Which available cell characteristics help predict the 2025 surface-temperature pattern?
5. Which wards rank high when heat exposure, population density, and green/blue cover are combined?

The dashboard and derived tables help a user **screen locations and ask better follow-up questions**. They do not by themselves establish cause, health risk, or the cooling benefit of a particular planting program.

## 3. Workflow at a glance

```mermaid
flowchart LR
  A[Source datasets] --> B[GEE: mask and prepare Landsat scenes]
  B --> C[Pixel-wise Jan-Apr median composites]
  C --> D[30 m spectral indices and Landsat surface temperature]
  A --> E[GEE: GHSL and spectral-rule land-cover proxy]
  D --> F[Earth Engine assets]
  E --> F
  A --> G[Python: wards, OSM, grid, terrain and population]
  F --> H[Python asks GEE for small zonal summaries]
  G --> H
  H --> I[500 m cell-year dataset]
  I --> J[Hotspots, drivers, HVI, scenario, PostGIS]
  J --> K[Tables, figures, report, release package]
  F --> L[Earth Engine App]
  J --> L
```

### Why use both Earth Engine and Python?

Earth Engine holds and processes large satellite rasters in Google’s cloud. That avoids downloading many large images to a laptop that has already run into memory limits. Python handles the tasks that benefit from local GIS and data tools: ward and OSM vector preparation, building the analysis grid, statistics and models, database loading, reports, and compact tables. For Phase 4, Python sends requests to Earth Engine in chunks and receives per-cell summaries instead of caching the whole raster stack in RAM.

```mermaid
flowchart TB
  subgraph CLOUD[Google Earth Engine]
    L[Catalog Landsat and ancillary imagery]
    M[Cloud / shadow / saturation masking]
    N[Reflectance and ST scaling]
    O[Composite, indices, proxy LULC, raster exports]
    P[Per-cell raster reductions]
    L --> M --> N --> O --> P
  end
  subgraph LOCAL[Local Python and PostGIS]
    Q[Ward and OSM vector preparation]
    R[500 m clipped grid]
    S[Cell statistics and spatial analyses]
    T[PostGIS, figures, tables, report]
    Q --> R --> S --> T
  end
  O --> P --> S
```

## 4. Datasets: what each one is for

| Dataset | What it contributes | Where/how it is used | Important limitation |
|---|---|---|---|
| **Landsat Collection 2 Level-2**: Landsat 5 for 1995/2005; Landsat 8 for 2015; Landsat 8 and 9 for 2025 | Surface reflectance and the thermal surface-temperature band | GEE cloud/shadow/snow/saturation masks; common band names; NDVI, NDBI, MNDWI; median composites; LST maps and summaries | Sensors and acquisition dates differ across epochs. Surface temperature is not air temperature. |
| **JRC GHSL built-surface history** | Epoch-specific built-surface amount | Deadline fallback marks a native 100 m GHSL cell built when built surface exceeds 5,000 m²; then it is placed on the project’s exported grid | Coarser than 30 m Landsat, and the threshold is a proxy rule. No independent accuracy assessment was done. |
| **NDVI and MNDWI from Landsat** | Spectral evidence for vegetation and water-like pixels | Rules identify water, trees, and other vegetation in the proxy LULC maps | Index thresholds do not replace ground truth; crop, grass, tree, and mixed pixels can be confused. |
| **ESA WorldCover and Dynamic World** | Stable agreement areas that can help prepare 2025 automatic training samples | `points_2025_train_auto.csv` contains 300 auto-label samples per class | These samples were not used to create the submitted fallback maps and are not independent validation labels. |
| **SRTM elevation** | Terrain height | GEE ancillary asset; cell elevation and elevation-matched comparison context | One terrain surface does not capture all urban microclimates. |
| **Slope derived from SRTM** | Terrain steepness | Cell-level predictor and suitability input | Coarse relative to street-scale heat processes. |
| **WorldPop 100 m population** | Gridded population context | Cell population density for driver analysis and ward sensitivity in HVI; nearest available source year is used for each configured target year | It is a modeled population surface, not a census count for every cell; population is not a direct heat-health outcome. |
| **MODIS MOD11A2 daytime LST, 1 km** | Coarse cross-sensor comparison for 2005, 2015, 2025 | Season-matched Jan–Apr medians compared with aggregated Landsat LST | Different resolution, overpass time, and sensor; this is a diagnostic comparison, not ground truth. MODIS has no 1995 comparison here. |
| **OpenStreetMap roads, parks/recreation, and water** | Street-network density and distances to parks/water | Downloaded and processed in Python; line-only road length is used for road density; features also go to PostGIS | Coverage and tagging completeness vary. OSM buildings were omitted after the full-area request exceeded laptop memory. |
| **2025 GBA ward boundaries, 369 wards** | Common administrative geography for ward reporting | Downloaded and processed locally; the same 2025 boundaries are applied to all epochs | Historical results describe today’s ward footprints, not historical ward boundaries. |

The exact collection IDs and year windows are in [`config/config.yaml`](../config/config.yaml). Source attribution and redistribution conditions are summarized in [`release/README_dataset.md`](../release/README_dataset.md).

## 5. What happens to the satellite data?

### 5.1 The time window and season

Every epoch uses **January through April**, selected as a dry-season window for Bengaluru. The nominal year is represented by a three-calendar-year window:

| Nominal epoch | Years of scenes included | Sensor collection |
|---:|---:|---|
| 1995 | 1994–1996, January–April in each year | Landsat 5 |
| 2005 | 2004–2006, January–April in each year | Landsat 5 |
| 2015 | 2014–2016, January–April in each year | Landsat 8 |
| 2025 | 2024–2026, January–April in each year | Landsat 8 and 9 |

So **we are not deliberately comparing January in one epoch with monsoon imagery in another**. The month window is held constant. However, each result is not an observation from one exact year or one exact date: it pools clear scenes from three years around the label year. Scene counts, actual acquisition dates, weather before each overpass, sensor generation, and the 2025 mix of Landsat 8/9 can still differ.

### 5.2 Masking, scaling, and compositing

The GEE helper applies Landsat quality masks for cloud, cirrus, shadow, snow, and saturated pixels. It scales surface reflectance and converts the thermal surface-temperature band to Celsius using the Collection 2 Level-2 scale and offset configured in the project. It then harmonizes the optical band names and calculates:

- **NDVI:** vegetation-related reflectance contrast.
- **NDBI:** built-surface-related reflectance contrast.
- **MNDWI:** water-related reflectance contrast.

For each location/pixel, Earth Engine takes the **median of the valid January–April scenes across that epoch’s three-year window**. This is a temporal median at each pixel, not an average of monthly temperatures. Then the project calculates a spatial mean and spatial 5th/95th percentiles across pixels in the **analysis area**. That analysis area is the ward union plus the 8 km buffer, not only the 369 wards.

```mermaid
flowchart LR
  A[Clear Landsat scenes
  Jan-Apr in a 3-year window] --> B[Pixel-wise temporal median]
  B --> C[One composite image per epoch]
  C --> D[Spatial mean and p5/p95
  across buffered study area]
  D --> E[Comparable-season summary,
  but not an annual climate trend]
```

The 30 m raster assets are exported to the project’s common snapped grid and remain in Earth Engine. They are not all downloaded to the laptop.

### 5.3 Land-cover maps: an important deadline change

The original plan was to train and independently validate a Random Forest land-cover classifier. Because manual reference labels were not collected before the deadline, that workflow was **not completed**. The maps used in the current outputs are instead produced by `scripts/20_lulc_rule_fallback.py`:

1. Built-up: GHSL built surface above the configured 5,000 m² threshold in a 100 m cell.
2. Water: MNDWI and NDVI thresholds.
3. Tree: high NDVI, excluding the water mask.
4. Other vegetation: lower NDVI threshold, excluding water.
5. Barren/other: residual class.

These are useful for a prototype and for demonstrating the workflow, but they are **proxy classes, not validated land-cover classifications**. The local checks validate structure and alignment; they do not tell us classification accuracy. The reported class areas and any analysis that depends on built/tree/water classes inherit this uncertainty.

## 6. What is done natively in Python?

1. **Prepare boundaries and vectors.** Read the ward boundaries and OSM roads, parks, and water. Repair/normalize geometries, assign coordinate systems, and preserve the large roads source in bounded-memory chunks. Road density counts line geometries only.
2. **Build the analysis grid.** Make 500 m cells, clip them to the core ward area, and calculate actual clipped cell areas. The final grid has **3,046 cells**. This is the analysis unit; it does not mean the original imagery is 500 m.
3. **Ask GEE for zonal summaries.** For groups of cells, Python requests means/fractions for LST, NDVI/NDBI/MNDWI, and proxy class masks. Python also attaches terrain, population, OSM road density, and distance-to-water/park values. The results are **12,184 cell-year rows**: 3,046 cells × four epochs.
4. **Calculate spatial statistics.** Global Moran’s I measures whether similar LST values cluster across neighboring cells. Local Getis–Ord Gi* marks cells with statistically high or low neighboring values. A “chronic hotspot” requires hot95+ in all four epochs.
5. **Fit driver models.** OLS and Random Forest models predict 2025 cell LST from available spectral, land-cover, terrain, population, and OSM attributes. Five-kilometre spatial blocks are held out during cross-validation. SHAP describes which features the fitted model used; it does not prove causes.
6. **Calculate ward HVI.** Area-weight 500 m cells into wards, scale exposure, population sensitivity, and inverse green/blue capacity to relative 0–1 components, combine with equal baseline weights, and test alternative weights. It is a ranking index, not a clinical or health-risk score.
7. **Run database work.** Load ward/grid/annual/OSM data to local PostGIS, run spatial SQL, and compare queries with and without GiST indexes. At this small scale, the timing differences are workload-specific.
8. **Create deliverables.** Generate CSV tables, GeoPackages, figures, report files, and a release ZIP. The release ZIP is prepared locally; a Zenodo DOI has not been assigned.

## 7. What the dataset and dashboard contain

### Derived release package

The locally prepared release has **50 payload files** (about 24.8 MB) and a Zenodo-ready ZIP. It contains selected tables, vectors, figures, project documentation, and a training-point sample. In broad terms:

- **Tables:** class areas/transitions; LST, correlations, and MODIS comparisons; hotspot/model summaries; ward HVI and sensitivity; scenario/back-test; database timings; 500 m cell-year features.
- **Vectors:** 500 m grid with attributes, ward HVI, back-test and scenario cells, and the chronic-hotspot layer (empty under the strict all-four-epoch definition).
- **Figures and documentation:** generated maps/charts, final report, claim/evidence register, and dataset notes.
- **Not included:** full original 30 m raster imagery, raw OSM geometries, or all GEE assets. Those stay in GEE or in local project paths, so the release is a derived-data package rather than a complete archive of every input.

The 2025 auto-label CSV is a sample created using WorldCover/Dynamic World agreement. It is not manual ground truth. The independent manual historical and 2025 validation sets are absent.

### Earth Engine dashboard

The Earth Engine App is a visual interface to the shared GEE raster assets and the ward HVI table. It supports layer selection, year selection, a swipe comparison, legends, clicked-location LST profiles, and a ranked HVI list. Its job is exploration and communication; it does not rerun the full analysis each time someone opens it. Scenario chart values are precomputed summaries embedded in the App source, so the App must be republished after its source changes.

The map’s LST colors use a **fixed visualization range of 22–48 °C**. A color at the red end means “at/near the upper end of this display stretch,” not that the whole city is 48 °C. Check the chart/table values for actual spatial means and percentiles. Values outside a display range can be saturated to the end color.

## 8. Results: what we found and how much to trust it

| Result | Project output | What it supports | Confidence / caveat |
|---|---|---|---|
| Mean Landsat LST by epoch | 1995 **32.81 °C**; 2005 **37.04 °C**; 2015 **38.19 °C**; 2025 **37.64 °C** | Describes the spatial mean of each processed buffered-area composite | **Exploratory comparison.** Same Jan–Apr window, but three-year pooling, sensor/acquisition differences, and a worrying MODIS bias trend mean this is not a validated long-term warming series. |
| 2015 to 2025 mean difference | **−0.55 °C** in the processed summaries | The 2025 composite’s buffered-area mean is lower than the 2015 composite’s mean | **Do not call this proof the city cooled.** It is a real difference in these outputs, but its cause and cross-epoch comparability are unresolved. |
| Spatial distribution of LST | 2015 p5–p95: **34.06–41.69 °C**; 2025: **34.06–41.19 °C** | Shows the spread across pixels in each median composite | These are spatial percentiles, not uncertainty bounds on the true citywide temperature. |
| Landsat vs MODIS | 2005 bias **+2.27 °C**; 2015 **+3.68 °C**; 2025 **+6.64 °C**; each n=1,830 | The two products are spatially correlated (r=0.64–0.77) but differ in absolute values | **Important QA warning.** Sensor, timing, and resolution differences can explain some discrepancy, but a rising bias—especially 2025—needs investigation before making temperature-trend claims. |
| Proxy built class area | **68.43 km²** (1995) to **161.84 km²** (2025) | Demonstrates how the current GHSL/index rules map built-like surfaces | **Not an accuracy-validated built-up change estimate.** Proxy tree area also varies sharply (35.11, 15.73, 80.48, 95.43 km²), a signal to treat class transitions cautiously. |
| Proxy built-minus-tree LST gap | +2.87, +5.46, +3.43, +3.10 °C by epoch | In each map, proxy built pixels are warmer on average than proxy tree pixels | Suggestive, not causal; both class labels and their areas are unvalidated. |
| LST and NDVI association | Pearson r about **−0.31 to −0.23** across epochs | Higher NDVI tends to coincide with lower LST in sampled pixels | Bivariate association; spatial structure and other covariates are not controlled here. |
| Global spatial clustering | Moran’s I **0.538–0.669**, permutation p=0.001 | Similar LST values cluster in the 500 m grid | Strong spatial structure in these processed values; does not tell us why the pattern exists. |
| Local hot95+ cells | 0, 2, 6, 16 in 1995, 2005, 2015, 2025 | Flags candidate clusters for follow-up | Local multiple testing and input comparability matter. No cell was hot95+ in all four epochs, so strict chronic-hot count is zero. |
| 2025 LST driver RF | Spatial CV R² **0.782**, RMSE **0.72 °C**; top SHAP fields include NDBI, NDVI, built fraction, population density, road density | Available features predict some spatial differences in held-out 2025 blocks | Predictive association, not causation. The land-cover predictors are provisional; RF improves only modestly over OLS. |
| Ward HVI | Top relative ranks include D.V. Gundappa, Hongasandra, Govindapura, Nagavara, and Swatantra Palya | Helps identify wards for closer study using heat, population, and green/blue cover inputs | **Relative screening only.** No health outcomes were used to validate the index or its weights. |
| Built-growth back-test | 53 expected/allocated vs 41 observed new built cells; 4 hits, 37 misses, 49 false alarms; FoM=0.044 | Shows the workflow can attempt a historical spatial back-test | Location performance is modest. High κ=0.864 is dominated by the many unchanged cells and should not be presented alone. LULC source labels are themselves proxies. |
| Updated 2035 ML scenario | BAU allocates **98** new built cells. Green 20 changes **5.99 km²** of built cover to tree cover in selected hot, low-tree cells; mean modelled change from the 2025 grid is **−0.023 °C** | Demonstrates how historical proxy land-cover changes and the 2025 LST model can be combined into a land-cover what-if | Back-test allocated 121 cells against 41 observed (13 hits, 28 misses, 108 false alarms; FoM **0.087**). The temperature shift is far below the RF's **0.72 °C** spatial-CV RMSE. This is illustrative, not a reliable 2035 temperature forecast. |
| PostGIS index benchmark | Millisecond-level differences, mixed across queries | Demonstrates spatial SQL and how an index can be benchmarked | This small laptop/database benchmark does not establish a general performance improvement. |

## 9. Is the 2015–2025 LST decrease true? Are seasons mixed up?

### The direct answer

The **processed summary does show** the mean falling from 38.19 °C in the 2015 composite to 37.64 °C in the 2025 composite: a difference of about **−0.55 °C**. It is not an annual-average series and should not be interpreted as “Bengaluru cooled by 0.55 °C over ten years.”

The month window is not intentionally different: both use January–April. But they pool different years and scenes, use different sensor mixes (2015 Landsat 8; 2025 Landsat 8/9), and the absolute Landsat–MODIS bias grows substantially by 2025. The current evidence therefore cannot distinguish real surface-condition differences from acquisition/sensor/compositing effects with enough confidence to make a climate trend claim.

### Why the map can say 48 °C while the mean is much lower

The map uses a fixed **22–48 °C display palette** so maps can be compared with the same colors. The number 48 on its legend is the palette’s upper limit; it is not the mean. The spatial mean is about 32.81 °C for 1995 and 37.64 °C for 2025. The 1995 p95 is 36.94 °C, while the 2025 p95 is 41.19 °C. A few hot pixels can exceed a percentile, and pixels near 48 can use the top display color, but most pixels are not 48 °C.

### What is averaged?

There are two different operations:

1. **Through time at a pixel:** median of valid scenes in that epoch’s Jan–Apr, three-year window.
2. **Across space:** mean, standard deviation, and spatial p5/p95 of that resulting image over the buffered analysis area.

It is not an average of every day in a year, and the p5/p95 range is not a confidence interval. LST is the satellite-derived **surface skin temperature at overpass**, not the 2 m air temperature reported by weather services.

### Does anything look off?

Some outputs deserve a closer QA pass. We should say so plainly:

- **MODIS cross-check bias:** Landsat is warmer than season-matched MODIS by +2.27 °C in 2005, +3.68 °C in 2015, and +6.64 °C in 2025. Differences between sensors are expected, but the increase is large enough that we should inspect actual dates, masks, valid-pixel coverage, and aggregation before treating cross-year absolute LST values as reliable.
- **Negative SUHI:** the chosen “urban” mask is cooler than its reference ring in every epoch (−2.00, −2.08, −1.91, −0.98 °C). This is anomalous for the intended interpretation. The code’s ring composition, current/proxy masks, and buffer geography need review; we do not conclude that Bengaluru’s core is cooler.
- **LULC areas:** built and tree proxy areas both rise, while tree area changes sharply between epochs. Since the classifier fallback is a coarse GHSL threshold plus spectral rules with no independent reference labels, this is not safe to interpret as validated ecological change.
- **2035 scenario:** the new scenario uses historical proxy LULC transitions to allocate future built cells and the 2025 LST Random Forest to estimate changes from altered land-cover features. It does not model future weather, climate, population, or other changes. The citywide mean shift is far smaller than model error, and the growth-location back-test is weak. Treat the map as a what-if visualization, not a reliable temperature prediction.
- **Possible display misunderstanding:** 48 °C is the map visualization cap. It does not contradict a mean of 32–38 °C.

None of these facts alone proves every raster is wrong. They do mean that **the seasonal summaries and land-cover-dependent conclusions are exploratory**, and the MODIS discrepancy and negative SUHI should be described as unresolved quality concerns. The project’s automatic checks test reproducibility, grid alignment, value ranges, and output structure; they do not substitute for ground truth or sensor-level validation.

## 10. So what is significant about the project?

The significance is primarily **method and decision-support integration**, not a claim that we discovered a new physical law or produced a definitive city temperature forecast. In one inspectable workflow, the project connects:

- cloud-scale satellite processing,
- open ward, terrain, population, and OSM data,
- a common grid for spatial comparison,
- formal clustering statistics,
- spatially held-out prediction and feature attribution,
- a transparent, sensitivity-tested ward screening index,
- PostGIS spatial queries,
- a public visual dashboard, and
- a documented, reusable derived-data package.

This can help a planning or research team **prioritize where to inspect first**: wards with higher relative modeled exposure/population and lower modeled green/blue capacity, and cells flagged as hot clusters. It can also expose where data and assumptions need improvement. The maps are a starting point for targeted field checks, local heat-health data, canopy inventories, or a better designed intervention study. They are not a substitute for those studies, and our current figures do not justify claiming a quantified cooling benefit.

## 11. Results that are okay to say—and claims to avoid

### Defensible statements

- “We produced Jan–Apr Landsat median composites for four nominal epochs using three-year windows and summarized them over a fixed study geography.”
- “In those processed composites, the buffered-area mean is 38.19 °C in 2015 and 37.64 °C in 2025; that difference is not yet a validated climate trend.”
- “The 2025 driver model predicts spatial LST variation with spatial-CV RMSE around 0.72 °C; this is association and prediction, not causation.”
- “The HVI is a relative ward screening rank based on selected heat, population, and green/blue indicators; it is not a health-risk probability.”
- “Land-cover maps are GHSL/index-rule proxies because independent manual validation was skipped.”
- “The 2035 output combines past proxy land-cover transitions with the 2025 LST model for an illustrative land-cover what-if. Its back-test is weak, and it is not a physical forecast.”

### Claims to avoid

- “The city warmed by exactly 4.82 °C from 1995 to 2025” or “cooled by 0.55 °C from 2015 to 2025.”
- “We proved trees reduce Bengaluru’s temperature by X degrees.”
- “These are validated Random Forest LULC maps with known accuracy.”
- “The top HVI wards have the highest heat illness risk.”
- “Greening 20% of Bengaluru will change 2035 temperature by the value in the chart.”
- “The 48 °C map legend is Bengaluru’s average temperature.”

## 12. Likely questions from your instructor

**What did you actually measure?**

Landsat land-surface skin temperature at satellite overpass, summarized from Jan–Apr median composites. Not weather-station air temperature.

**Why use January–April?**

To focus on a consistent dry-season window and avoid comparing one epoch’s monsoon season with another epoch’s dry season. It still does not remove weather, date, and sensor differences.

**Why use three years for each epoch?**

To collect more clear scenes and reduce cloud gaps. It creates a smoother period composite, but it is not a single-year observation; 2025 includes 2024 and 2026 scenes.

**Did you train and validate LULC?**

No. We prepared some automatic 2025 samples, but the final maps use GHSL and spectral rules. Manual reference labels and independent accuracy assessment were skipped for time. LULC-dependent conclusions are provisional.

**Why does 2015-to-2025 temperature go down?**

That is the difference between two processed composite means. Both use Jan–Apr, but the scene years/sensors differ. The MODIS comparison shows a growing absolute bias, so we cannot confidently call it real cooling.

**What does “48 °C” on the map mean?**

It is the upper bound of the map’s color stretch. The mean is a separate statistic; the displayed color is not the mean and may saturate near the limit.

**What did the machine-learning model establish?**

It learned spatial associations that predict 2025 LST in held-out 5 km blocks with about 0.72 °C RMSE. SHAP describes how the model used predictors. Neither result establishes a causal effect.

**What does the HVI say?**

It ranks wards relative to one another based on our selected exposure, population, and green/blue capacity indicators. It is a screening index, not a medical risk score.

**How is the new 2035 scenario made?**

In simple terms: we look at how proxy land-cover classes changed in the three past 10-year periods. A spatial Random Forest learns which current cells resemble places that changed to built-up before, and those scores help choose where a similar number of new built cells could appear by 2035. Then we make several what-if maps: a business-as-usual map and maps that turn some built cover into tree cover in the hottest places with less tree cover. The existing 2025 LST Random Forest estimates how those land-cover changes could shift each cell's surface temperature, while other present-day factors stay fixed.

This is not a dependable prediction of Bengaluru's 2035 temperature. In a historical check, the model found only 13 of 41 observed new built cells and marked 108 unchanged cells as growth. Its citywide temperature differences are also much smaller than its validation error. The maps show model output, not confidence or guaranteed outcomes.

The Earth Engine dashboard uses a table asset with the 2035 scenario cell values. The upload file is generated as `data/processed/vectors/scenario_ml_2035_gee.zip`; in the owner's upload dialog the nested `heatscape` folder was unavailable, so the asset was uploaded at `projects/headscape-bengaluru/assets/scenario_ml_2035_gee`. The dashboard source points to that actual location. Once shared with App viewers, choose **2035 ML scenario** to see estimated cell temperatures or **2035 modelled ΔLST** to see modelled change from each cell's 2025 value. The fixed diverging color scale makes small changes visible, so compare the legend and caveat text.

**What is the contribution if some results are provisional?**

The integrated, reproducible pipeline and decision-support prototype. The honest identification of limitations is part of the result: it tells a future team which inputs need validation before policy use.

## 13. Highest-priority improvements if the work continues

1. **Audit the LST comparison first:** export per-epoch scene counts and acquisition dates; check QA masks and valid fractions; verify every scale/offset and band choice; inspect temperature histograms and representative locations; recompute the MODIS comparison with exact paired dates or clearly matched temporal windows; compare only a common spatial footprint.
2. **Complete independent LULC validation:** collect stratified manual reference samples for each epoch, split by spatial blocks, report confusion matrices and per-class precision/recall/F1, and then regenerate every class-dependent output.
3. **Review SUHI definition:** define the urban core and reference zone with validated masks, comparable elevation and land-cover composition, and check how ring width and urban fringe growth change the result.
4. **Improve the scenario before treating it as predictive:** validate historical land-cover labels, improve growth-location back-tests, define intervention area against a clearly named geography, and include future climate and urbanization assumptions. The current 2025 cross-sectional LST model is only a response model for a land-cover what-if.
5. **Make decision layers more operational:** connect HVI/hotspots to validated canopy, health, or population data; treat current rankings as candidate screening areas until then.

## 14. Short presentation summary

> HeatScape Bengaluru is an open-data decision-support prototype that combines Earth Engine satellite processing with Python spatial analysis and PostGIS. It creates four dry-season Landsat composite epochs, summarizes them on a 500 m grid, maps spatial clustering and driver associations, ranks wards with a relative vulnerability index, and presents the outputs in a dashboard. The land-cover maps are unvalidated GHSL/spectral proxies, and the apparent 2015–2025 LST decrease is not established as real cooling: the products use different scenes/sensor mixes and the Landsat–MODIS bias rises by 2025. Our main contribution is a reproducible integrated workflow and a clear screening interface; stronger temperature, land-cover, health, and future-scenario conclusions require additional validation.

## 15. Project references inside this repository

- [`project_idea.md`](../project_idea.md): original scope and intended methodology.
- [`config/config.yaml`](../config/config.yaml): study window, datasets, thresholds, and analysis settings.
- [`src/heatscape/gee_utils.py`](../src/heatscape/gee_utils.py): Landsat scaling, masking, indices, and composite helper.
- [`scripts/20_lulc_rule_fallback.py`](../scripts/20_lulc_rule_fallback.py): provisional land-cover rules.
- [`scripts/30_lst_uhi.py`](../scripts/30_lst_uhi.py), [`scripts/31_class_lst_corr.py`](../scripts/31_class_lst_corr.py), [`scripts/32_modis_check.py`](../scripts/32_modis_check.py): LST, SUHI, correlations, and MODIS diagnostic.
- [`scripts/40_build_grid_features.py`](../scripts/40_build_grid_features.py), [`scripts/41_hotspots.py`](../scripts/41_hotspots.py), [`scripts/42_drivers_rf_shap.py`](../scripts/42_drivers_rf_shap.py), [`scripts/43_hvi.py`](../scripts/43_hvi.py): analysis grid, clustering, drivers, and HVI.
- [`scripts/54_ml_scenario_2035.py`](../scripts/54_ml_scenario_2035.py): updated historical-transition growth allocation, ML LST what-if, and growth back-test. The earlier `scripts/52_scenario_2035.py` remains as the original coarse-cell Markov scenario.
- [`reports/final_report.md`](final_report.md): formal project report.
- [`release/README_dataset.md`](../release/README_dataset.md): derived release contents and reuse limits.
- `results/tables/`: generated numerical results cited in this guide.
