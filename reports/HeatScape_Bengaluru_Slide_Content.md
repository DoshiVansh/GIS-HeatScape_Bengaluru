# HeatScape Bengaluru — slide-wise presentation content

**Requested structure; 16 slides total (within the 15–17 slide limit).**

**Before presenting:** replace the group number, member names, and roll numbers below exactly as entered in the course Google Doc. Those details were not available in the repository or connected document sessions.

---

## Slide 1 — Title

# HeatScape Bengaluru
### Mapping land-cover change and satellite surface heat for ward-level screening

- **Group number:** [Enter from Google Doc]
- **Group members and roll numbers:**
  - [Name exactly as listed] — [Roll number]
  - [Name exactly as listed] — [Roll number]
  - [Name exactly as listed] — [Roll number]
  - [Name exactly as listed] — [Roll number]
- Greater Bengaluru · 1995–2025

---

## Slide 2 — Background and literature review

- Satellite remote sensing makes it possible to compare land-cover patterns and surface temperature across a large city and multiple years.
- Earlier Bengaluru studies have examined urban growth, land cover, and land-surface temperature. HeatScape builds on this topic with an integrated workflow linking satellite processing, spatial statistics, ward screening, a scenario demonstration, and an interactive dashboard. It does **not** claim to be the first Bengaluru urban-heat study.
- The project’s methods draw on research about cloud-based geospatial analysis, Landsat temperature, land-cover change, spatial clustering, and interpretable machine learning.

| Papers referred to | Relevance |
|---|---|
| Gorelick et al. (2017), *Remote Sensing of Environment* | Google Earth Engine for large-scale geospatial analysis |
| Sidhu et al. (2018), *European Journal of Remote Sensing* | Land-cover change analysis using Earth Engine |
| Ermida et al. (2020), *Remote Sensing* | Landsat land-surface temperature estimation |
| “Understanding the Linkage between Urban Growth and Land Surface Temperature: A Case Study of Bangalore City, India” (2022), *Remote Sensing* | Closely related Bengaluru urban-growth and temperature study |
| Mandal & Gnanasambandam (2025), *Environment and Planning B* | Bengaluru-region land-cover indicators and surface temperature |
| Ord & Getis (1995), *Geographical Analysis*; Lundberg & Lee (2017), NeurIPS | Local spatial clustering and model interpretation |

*Full citations are on Slide 16.*

---

## Slide 3 — Problem definition and objectives

### Problem

Land cover and satellite-measured surface heat vary across Bengaluru. Planners need a way to compare these patterns, identify places for closer review, and understand how reliable the evidence is.

### Objectives

1. Map proxy land cover and Landsat surface temperature for 1995, 2005, 2015, and 2025.
2. Measure spatial patterns and associations with vegetation, built cover, population, terrain, and selected OpenStreetMap features.
3. Locate statistically clustered hot cells and create a relative heat-vulnerability screening index for wards.
4. Demonstrate an illustrative 2035 land-cover what-if and make selected results available in an interactive dashboard.

---

## Slide 4 — Study area and time design

- **Study geography:** union of 369 current Greater Bengaluru Authority wards, plus an 8 km buffer for satellite processing.
- The same current ward boundaries are used in all historical epochs. Past results therefore refer to today’s ward footprints.

| Epoch | Landsat scene years | Sensor |
|---:|---|---|
| 1995 | 1994–1996 | Landsat 5 |
| 2005 | 2004–2006 | Landsat 5 |
| 2015 | 2014–2016 | Landsat 8 |
| 2025 | 2024–2026 | Landsat 8 and 9 |

- All epochs use **January–April** scenes, pooled across a three-year window; these are not annual averages for one exact year.
- **Analysis grid:** 3,046 clipped 500 m cells for spatial summaries and models.

---

## Slide 5 — Data used and why

| Dataset | Use | Limitation |
|---|---|---|
| Landsat Collection 2 Level-2 | Optical reflectance, spectral indices, and land-surface temperature | Sensor and scene dates differ; thermal source is coarser than the 30 m output grid |
| JRC GHSL built-surface history | Historical built-up proxy | Native 100 m; threshold is a project rule, not ground truth |
| Landsat NDVI and MNDWI | Spectral rules for vegetation and water-like classes | Similar classes and mixed pixels can be confused |
| WorldPop, 100 m | Population-density context for models and ward screening | Modeled grid, not an exact cell-level census |
| SRTM elevation and derived slope | Terrain context and model inputs | Does not capture street-scale microclimate |
| OpenStreetMap roads, parks, water | Road density and distances to selected features | Coverage and tagging vary; OSM buildings were omitted |
| MODIS daytime LST, 1 km | Cross-sensor diagnostic for 2005, 2015, 2025 | Different resolution and observation characteristics; not ground truth |

---

## Slide 6 — Methodology: cloud processing to dashboard

```mermaid
flowchart LR
 A["Landsat, GHSL and ancillary data"] --> B["Google Earth Engine: mask and scale scenes"]
 B --> C["Seasonal composites, indices and LST"]
 C --> D["Python GIS: vectors and 500 m summaries"]
 D --> E["Spatial statistics, ML, HVI and scenarios"]
 D --> F["PostGIS spatial tables and queries"]
 E --> G["Tables, maps and figures"]
 F --> G
 G --> H["Earth Engine dashboard and release"]
```

- **Earth Engine:** processes satellite imagery and creates raster layers and reductions in the cloud.
- **Python/GIS:** prepares boundaries and grid cells; calculates statistics, models, figures, and reports.
- **PostGIS:** stores spatial tables and supports spatial SQL queries.
- **Dashboard:** lets users compare map layers and inspect selected outputs.

---

## Slide 7 — Land-cover method

- The planned supervised land-cover classifier and independent manual validation were not completed before the deadline.
- Submitted maps are **proxy classes** made with a fallback method:
  - GHSL cell is marked built-up when built surface is at least 5,000 m² in a native 100 m cell.
  - Landsat NDVI/MNDWI rules assign tree, crop/grass, water, and barren/other classes.
- The results are aligned to the project raster grid and summarized as class fractions on 500 m cells.
- **Interpretation:** these are approximate rule-based maps, not accuracy-validated land-cover classifications.

---

## Slide 8 — Landsat temperature method

1. Select January–April scenes in each three-year epoch window.
2. Mask cloud, shadow, snow, and saturated pixels; apply scale factors and convert surface temperature to °C.
3. At each image location, take the **pixel-wise temporal median** across valid scenes. This creates one composite per epoch and reduces the influence of unusually high or low observations.
4. Summarize the composite over the study area and within each 500 m cell.

- A **composite** is one image made by combining observations from multiple dates.
- LST is satellite-estimated **surface skin temperature at overpass**, not air temperature or a full-year average.
- Landsat thermal measurements are coarser than 30 m and resampled to the 30 m output grid. Resampling does not add thermal detail.

---

## Slide 9 — Results: land cover and temperature

| Result | Project output | Interpretation and caveat |
|---|---|---|
| Mean Landsat LST | 1995 **32.81°C**; 2005 **37.04°C**; 2015 **38.19°C**; 2025 **37.64°C** | Means of processed seasonal composites, not an annual climate trend |
| 2015–2025 LST difference | **−0.55°C** | Present in the outputs, but does not prove Bengaluru cooled; comparability is unresolved |
| LST spatial range | p5–p95: 2015 **34.06–41.69°C**; 2025 **34.06–41.19°C** | Spatial percentiles, not confidence bounds |
| Built-up proxy area | **68.43 km²** (1995) to **161.84 km²** (2025) | Areas assigned by fallback rules; not validated built-up change |
| Tree proxy area | **35.11, 15.73, 80.48, 95.43 km²** across the four epochs | Large swings are a warning to treat transitions cautiously |
| Built-proxy minus tree-proxy LST | **+2.87, +5.46, +3.43, +3.10°C** by epoch | Built proxy is warmer in these outputs; unvalidated classes make this suggestive, not causal |

---

## Slide 10 — Results: clustering, models, wards, scenario

| Result | Project output | Interpretation and caveat |
|---|---|---|
| LST–NDVI association | Pearson r about **−0.31 to −0.23** | Higher NDVI tends to coincide with lower LST; bivariate association only |
| Global spatial clustering | Moran’s I **0.538–0.669**, permutation p=0.001 | Neighboring cells tend to have similar LST; this does not explain why |
| Local hot95+ cells | **0, 2, 6, 16** by epoch; **0 chronic** under all-four-epochs rule | Candidate clusters; multiple testing and input comparability matter |
| 2025 LST driver RF | Spatial CV **R²=0.782**, **RMSE=0.72°C**; leading features: NDBI, NDVI, built fraction, population, roads | Predictive association, not causes; land-cover inputs are provisional |
| Ward HVI | High relative ranks include D.V. Gundappa, Hongasandra, Govindapura, Nagavara, Swatantra Palya | Relative screening; not validated against health outcomes |
| 2035 Green 20 what-if | Converts about **5.99 km²** of built proxy to tree cover in selected hot, low-tree cells; mean modelled LST change **−0.023°C** | Illustrative; change is far below model error and is not a physical forecast |

---

## Slide 11 — Accuracy assessment and validation status

| Product/check | Assessment | What can be concluded |
|---|---|---|
| Proxy land-cover maps | **No independent reference labels or confusion matrix**; manual labeling was skipped | Classification accuracy is unknown; do not report overall or per-class accuracy |
| 2025 LST driver model | Five-kilometre spatial-block cross-validation; **R²=0.782, RMSE=0.72°C** | Validates prediction on held-out spatial blocks, not the satellite temperature product itself |
| Landsat–MODIS comparison | r=**0.64–0.77**; Landsat-minus-MODIS bias **+2.27°C (2005), +3.68°C (2015), +6.64°C (2025)** | Cross-sensor diagnostic, not ground truth; rising bias is an unresolved QA concern |
| 2035 growth back-test | **121** cells allocated vs **41** observed: **13 hits, 28 misses, 108 false alarms; FoM=0.087** | Weak location agreement; scenario is a what-if, not a reliable prediction |
| Technical checks | Grid alignment and output-structure checks passed | Confirms technical consistency, not thematic accuracy |

**Key point:** processing and model checks were completed, but independent land-cover accuracy assessment was not.

---

## Slide 12 — Discussion: interpreting the findings

- All epochs use **January–April**, but pool different scenes over different three-year windows and use different sensor mixes.
- The **−0.55°C** 2015–2025 difference is real in the processed composites. Current evidence cannot tell whether it reflects surface conditions or scene/sensor/compositing differences.
- Landsat–MODIS bias rises over time; SUHI is negative in all epochs (**−2.00, −2.08, −1.91, −0.98°C**). Both require follow-up before strong trend or urban-core claims.
- A pixel near **48°C** may be a high-temperature pixel or at the map’s display cap; it is not the city’s mean temperature.
- Proxy class area changes and model associations need cautious interpretation. Correlation and feature importance do not prove causes.

---

## Slide 13 — Decision-support value

- Compare seasonal map patterns across four epochs in one interface.
- Use hotspot maps to identify candidate clusters for closer local review.
- Use the relative ward HVI to guide field checks or collection of better local data.
- Explore a stated greening assumption and inspect its modelled effect.
- Combine these outputs with local planning knowledge before prioritizing real interventions.

**The dashboard supports exploration and screening; it does not prescribe interventions or establish health risk.**

---

## Slide 14 — Limitations and future work

### Limitations

- Proxy land-cover classes have no independent accuracy assessment.
- Cross-epoch LST comparability needs further sensor, date, mask, and valid-pixel checks.
- The current SUHI reference-ring result is negative and unresolved.
- HVI is not validated against health outcomes.
- 2035 growth-location back-test is weak; the temperature signal is smaller than model error.

### Future work

1. Collect independent stratified reference samples; calculate confusion matrices, precision, recall, and F1 by class.
2. Recheck Landsat scene dates, valid-pixel coverage, masks, thermal scaling, MODIS aggregation, and SUHI masks/reference ring.
3. Validate ward screening with suitable local exposure, demographic, and health information where available.
4. Improve historical growth validation and specify climate/urbanization assumptions before treating scenarios as predictive.

---

## Slide 15 — Conclusion

- HeatScape connects satellite processing, Python GIS, spatial statistics, machine learning, PostGIS, and an interactive dashboard.
- It provides a reproducible way to inspect four epochs of land-cover proxies and surface-temperature composites and to screen spatial patterns.
- The contribution is the integrated decision-support workflow—not a claim that every output is validated or a new discovery by itself.
- Use the current outputs to identify questions and places for better follow-up data.

**Takeaway:** a useful prototype; land-cover, temperature-trend, health, and 2035 claims remain exploratory until stronger validation is completed.

---

## Slide 16 — Selected references

1. Gorelick, N. et al. (2017). “Google Earth Engine: Planetary-scale geospatial analysis for everyone.” *Remote Sensing of Environment*, 202, 18–27.
2. Sidhu, N., Pebesma, E., & Câmara, G. (2018). “Using Google Earth Engine to detect land cover change: Singapore as a use case.” *European Journal of Remote Sensing*, 51(1), 486–500.
3. Ermida, S. L. et al. (2020). “Google Earth Engine open-source code for land surface temperature estimation from the Landsat series.” *Remote Sensing*, 12(9), 1471.
4. “Understanding the Linkage between Urban Growth and Land Surface Temperature: A Case Study of Bangalore City, India.” (2022). *Remote Sensing*, 14(17), 4241. DOI: 10.3390/rs14174241.
5. Mandal, G., & Gnanasambandam, S. (2025). “Temporal impact of urban indicators of land surface cover on land surface temperature: Case study of an Indian metropolitan city.” *Environment and Planning B: Urban Analytics and City Science*, 52(2), 286–302.
6. Ord, J. K., & Getis, A. (1995). “Local spatial autocorrelation statistics: Distributional issues and an application.” *Geographical Analysis*, 27(4), 286–306.
7. Breiman, L. (2001). “Random Forests.” *Machine Learning*, 45, 5–32.
8. Lundberg, S. M., & Lee, S.-I. (2017). “A unified approach to interpreting model predictions.” *Advances in Neural Information Processing Systems* (NeurIPS).

*Project methods/results: `reports/HeatScape_Bengaluru_Project_Guide.md`, `reports/final_report.md`, `project_idea.md`, and `results/tables/phase3_notes.md`–`phase5_notes.md`.*
