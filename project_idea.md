# HeatScape Bengaluru
### Mapping Urban Growth, Vegetation Loss and Surface Urban Heat Islands (1995–2025) with Google Earth Engine, Machine Learning, PostGIS and a Decision-Support Dashboard

> **One-line pitch:** *We use 30 years of free satellite data to show where Bengaluru lost its green/blue cover, where that made the city hotter, which wards are most heat-vulnerable, and where planting trees would help most, and we ship it as an open dataset plus a live web dashboard.*

**How to view this file:** the diagrams are written in Mermaid. They render automatically on GitHub, in VS Code (Markdown Preview Mermaid Support extension), or by pasting the code into <https://mermaid.live>.

---

## Table of Contents
1. [Why this project (and why not the others)](#1-why-this-project-and-why-not-the-others)
2. [Project idea in plain words](#2-project-idea-in-plain-words)
3. [Fit with what the professor asked for](#3-fit-with-what-the-professor-asked-for)
4. [System overview (diagrams)](#4-system-overview)
5. [Datasets (with GEE IDs, resolution, how to get them)](#5-datasets)
6. [Methodology in detail](#6-methodology-in-detail)
7. [Phase-wise implementation plan](#7-phase-wise-implementation-plan)
8. [Team roles (for 4 people)](#8-team-roles-for-4-people)
9. [Tech stack and repository layout](#9-tech-stack-and-repository-layout)
10. [Validation and quality checks](#10-validation-and-quality-checks)
11. [Risks and fallbacks](#11-risks-and-fallbacks)
12. [Deliverables, demo script and resume value](#12-deliverables-demo-script-and-resume-value)
13. [Stretch goals](#13-stretch-goals)
14. [References](#14-references)

---

## 1. Why this project (and why not the others)

You have 3–4 weeks, four people (probably), and the project is worth 40 marks. I scored the realistic candidates from the lecture on what matters for you:

| Candidate (from lecture) | Data availability | Difficulty | Resume impact | Fits lecture themes | Verdict |
|---|---|---|---|---|---|
| **Urban LULC change + Urban Heat Island + vulnerability (this project)** | Excellent: Landsat, Sentinel-2, WorldCover, OSM, all free and cloud-hosted in GEE | Low–medium; GEE snippets exist for every step | **High**: full RS → ML → spatial stats → spatial DB → web app pipeline | LULC (the #1 theme), climate (temperature vs vegetation, mentioned explicitly), GEE (recommended), spatial autocorrelation, DSS, web services | **Chosen** |
| Rooftop solar potential | Good: building footprints (OSM / Google Open Buildings) | Medium: needs irradiance data and panel assumptions | Medium–high | Energy theme | Good runner-up, but less ML/remote-sensing content |
| Landslide / flood susceptibility with ML | Good, but needs labelled event inventories that are patchy and area-specific | Medium–high | High | Natural hazards | Risky: labelled data quality can sink the project |
| BMTC bus arrival-time prediction | Real-time bus position data is not openly available as far as I could tell (please verify) | High | High | Mobility | Too dependent on data you may not get |
| Green / eco route navigation app | OSM road network + NDVI available | Medium | Medium–high | Route optimisation | Nice, but a smaller analytical story; could be a **stretch add-on** (Section 13) |

**Why HeatScape wins:** every dataset is free, global and already on the cloud (nothing huge to download), a 3-week timeline is realistic, and it naturally demonstrates *many* skills at once, which is what makes a project stand out on a resume.

**Is it novel enough?** Studies on Bengaluru's urban growth and temperature already exist, so we must not present this as a first. For example, a 2022 *Remote Sensing* technical note links 2001–2021 urban growth with LST in Bangalore using SVM on Landsat and MODIS, and a 2025 *Environment and Planning B* paper studies how land-cover groups, built-up density and pervious surface fraction affect LST in the Bengaluru region. *Our contribution is the **integrated, reproducible, ward-level pipeline**: four epochs on a consistent method, formal hotspot statistics, driver modelling with explainability, a vulnerability index, a scenario forecast validated by back-testing, a spatial database, and a public dashboard and dataset. This is a legitimate and honest framing: "a reproducible open-data decision-support system", not "a new discovery".*

---

## 2. Project idea in plain words

**Problem.** Cities replace vegetation, lakes and open soil with concrete, asphalt and rooftops. These surfaces store and re-emit heat, so built-up areas are hotter than their surroundings (the **surface urban heat island**, SUHI). Heat raises energy demand and health risk. Planners need to know *where* the problem is concentrated, *what drives it*, and *what to do about it*.

**Idea.** Build a pipeline that, for Bengaluru (swap in your own hometown if you prefer; nothing below is Bengaluru-specific):

1. Classifies land cover for **1995, 2005, 2015, 2025** and measures change.
2. Retrieves **land surface temperature (LST)** for the same years and computes UHI (Urban Head Island) metrics.
3. Finds **statistically significant hotspots** (not just "red areas on a map").
4. Explains LST (Land Surface Temperature) using **machine learning** and ranks the drivers (vegetation, built-up, water proximity, elevation, building density, population).
5. Builds a **Heat Vulnerability Index** per ward and a **2035 scenario** (business-as-usual vs. greening).
6. Stores results in **PostGIS** (spatial SQL, indexing) and serves them through a **web dashboard**.
7. Publishes the derived layers as an **open dataset** (the professor specifically encouraged creating new datasets).

**Key relationship we test** (the professor mentioned it in the lecture): *more vegetation → lower temperature.* We quantify it with correlation and regression for each year and show whether it has strengthened or weakened.

---

## 3. Fit with what the professor asked for

| Lecture point | How this project covers it |
|---|---|
| "Land use land cover change for any city" | Phase 2: four-epoch LULC + transition matrices |
| "Climate change: temperature, rainfall, green vegetation" | Phase 3: LST vs NDVI/NDBI; optional ERA5 rainfall/air-temperature context |
| "Use Google Earth Engine, no need to download data" | Entire remote-sensing part runs in GEE |
| "Spatial autocorrelation" | Phase 4: Moran's I and Getis-Ord Gi* |
| "Machine learning / deep learning for spatial data" | Random Forest classification and regression, SHAP explainability |
| "Time-series spatial data analysis, data-driven decisions" | 30-year epochs, trend, scenario forecast |
| "Decision Support System, geospatial web services" | Ward vulnerability ranking + dashboard |
| "Create your own data (Scientific Data / IEEE DataPort idea)" | Release derived LULC/LST/hotspot layers on Zenodo with a DOI |
| Spatial databases topics (query processing, indexing, optimisation) | Phase 5: PostGIS, GiST indexes, `EXPLAIN ANALYZE` before/after |
| Open-source tools (QGIS, GeoServer, etc.) | QGIS for QA and cartography, PostGIS, optional GeoServer |

---

## 4. System overview

### 4.1 End-to-end pipeline

```mermaid
flowchart LR
    subgraph IN["Inputs (all free)"]
        A1["Landsat 5/7/8/9\nC2 Level-2 SR + ST"]
        A2["ESA WorldCover\nDynamic World"]
        A3["SRTM DEM\nWorldPop\nERA5-Land"]
        A4["OpenStreetMap\nroads, buildings,\nparks, water"]
        A5["Ward boundaries"]
    end

    subgraph GEE["Google Earth Engine"]
        B1["Cloud mask +\nseasonal median composites"]
        B2["Indices: NDVI, NDBI, MNDWI"]
        B3["Random Forest\nLULC classification"]
        B4["LST from ST band\n+ UHI metrics"]
    end

    subgraph PY["Python analysis"]
        C1["Change detection\ntransition matrices"]
        C2["Moran's I and\nGetis-Ord Gi*"]
        C3["RF regression +\nSHAP drivers"]
        C4["Heat Vulnerability Index"]
        C5["Markov/CA scenario\n2035"]
    end

    subgraph DB["Spatial database"]
        D1[("PostGIS\nGiST indexes")]
    end

    subgraph OUT["Outputs"]
        E1["Web dashboard"]
        E2["Open dataset\n(Zenodo DOI)"]
        E3["Report + demo"]
    end

    A1 --> B1 --> B2 --> B3 --> C1
    A2 --> B3
    B2 --> B4
    A1 --> B4
    B4 --> C2 --> C4
    A3 --> C3
    A4 --> C3
    B3 --> C3
    B4 --> C3
    C3 --> C4
    C1 --> C5
    C3 --> C5
    A5 --> C4
    C1 --> D1
    C2 --> D1
    C4 --> D1
    C5 --> D1
    A4 --> D1
    D1 --> E1
    D1 --> E2
    E1 --> E3
```

### 4.2 Quick text version (for viewers without Mermaid)

```
 Landsat / S2 / WorldCover / OSM / SRTM / WorldPop / wards
                        |
                        v
   [GEE] cloud mask -> composites -> indices -> RF LULC + LST
                        |
                        v
   [Python] change stats -> Moran/Gi* -> RF+SHAP -> HVI -> 2035 scenario
                        |
                        v
        [PostGIS] spatial tables + GiST indexes + SQL queries
                        |
                        v
      Dashboard  |  Open dataset (Zenodo)  |  Report + demo
```

### 4.3 Spatial database schema (PostGIS)

```mermaid
erDiagram
    WARDS ||--o{ GRID_CELLS : contains
    WARDS ||--o{ WARD_YEAR_STATS : has
    GRID_CELLS ||--o{ CELL_YEAR_STATS : has
    WARDS {
        int ward_id PK
        text ward_name
        geometry geom "MultiPolygon 4326"
        float pop_2020
    }
    GRID_CELLS {
        int cell_id PK
        int ward_id FK
        geometry geom "Polygon 4326"
        geometry centroid "Point 4326"
    }
    CELL_YEAR_STATS {
        int cell_id FK
        int year
        float mean_lst_c
        float mean_ndvi
        int lulc_majority
        float gi_z
        float gi_p
        text hotspot_class
    }
    WARD_YEAR_STATS {
        int ward_id FK
        int year
        float built_pct
        float veg_pct
        float water_pct
        float mean_lst_c
        float hotspot_pct
        float hvi
    }
    OSM_PARKS {
        int osm_id PK
        text name
        geometry geom
    }
    OSM_WATER {
        int osm_id PK
        text name
        geometry geom
    }
```

### 4.4 Analysis logic: from pixels to decisions

```mermaid
flowchart TD
    P["Pixels (30 m)"] --> L["Land cover class\nper pixel per year"]
    P --> T["LST per pixel per year"]
    L --> G["Aggregate to 500 m grid and wards"]
    T --> G
    G --> H["Are hot cells clustered?\nMoran's I, Gi*"]
    G --> M["What explains heat?\nRF + SHAP"]
    H --> V["Ward Heat Vulnerability Index"]
    M --> V
    M --> S["What if we add green cover?\nScenario model"]
    V --> R["Priority wards for greening\n(decision support)"]
    S --> R
```

---

## 5. Datasets

All are free. Earth Engine (GEE) IDs are given so you can paste them directly.

| # | Dataset | Use | GEE ID / source | Resolution | Notes |
|---|---|---|---|---|---|
| 1 | Landsat 5 TM Collection 2 Level 2 | 1995, 2005 optical + thermal | `LANDSAT/LT05/C02/T1_L2` | 30 m | Thermal band `ST_B6` |
| 2 | Landsat 7 ETM+ Collection 2 Level 2 | Gap filling (note scan-line gaps after May 2003) | `LANDSAT/LE07/C02/T1_L2` | 30 m | Thermal band `ST_B6` |
| 3 | Landsat 8 OLI/TIRS Collection 2 Level 2 | 2015, 2025 | `LANDSAT/LC08/C02/T1_L2` | 30 m | Thermal band `ST_B10` |
| 4 | Landsat 9 OLI-2/TIRS-2 Collection 2 Level 2 | 2025 (from late 2021) | `LANDSAT/LC09/C02/T1_L2` | 30 m | Thermal band `ST_B10` |
| 5 | Sentinel-2 SR Harmonized | Optional 10 m refinement for 2025 | `COPERNICUS/S2_SR_HARMONIZED` | 10 m | Reliable global L2A from about 2019 |
| 6 | ESA WorldCover (2020 v100, 2021 v200) | Auto-generated training labels + validation reference | `ESA/WorldCover/v100`, `ESA/WorldCover/v200` | 10 m | Use for 2020s sampling |
| 7 | Dynamic World | Cross-check of built-up/vegetation/water, and per-pixel probabilities | `GOOGLE/DYNAMICWORLD/V1` | 10 m | From mid-2015 |
| 8 | MODIS Land Surface Temperature | Independent cross-check of Landsat LST | `MODIS/061/MOD11A2` | 1 km, 8-day | Confirm the current version in the GEE catalog |
| 9 | SRTM DEM | Elevation and slope as LST drivers | `USGS/SRTMGL1_003` | 30 m | |
| 10 | WorldPop population | Exposure/sensitivity in HVI | `WorldPop/GP/100m/pop` | 100 m | Check which years are available |
| 11 | ERA5-Land | Air temperature / rainfall context (optional) | `ECMWF/ERA5_LAND/DAILY_AGGR` | ~9 km | Context only, too coarse for UHI |
| 12 | OpenStreetMap | Roads, buildings, parks, lakes | Geofabrik extract for Karnataka, or Overpass API (OSMnx in Python) | vector | Gives distance-to-park, road/building density |
| 13 | Ward boundaries | Unit of analysis for decisions | DataMeet / OpenCity (search "Bangalore ward boundaries shapefile") | vector | If unavailable or outdated, fall back to a 1 km fishnet grid |
| 14 | Historical high-res imagery | Manual training/validation points for 1995 and 2005 | Google Earth Pro "historical imagery" slider | varies | Needed because no ready-made 1995/2005 land-cover product has the same classes at 30 m |

**Registration to do on Day 1:** sign up for Google Earth Engine (free for non-commercial/research use) *now*, since approval can take some time. Also install Google Earth Pro.

**Data caveats to state in the report (this is what gets you credit for rigour):**
- Landsat 5 coverage over India in the 1990s can be sparse. Use a **multi-year, dry-season (Jan–Apr) median composite** (e.g. 1994–1996) to get cloud-free coverage.
- Landsat 7 has scan-line gaps after 2003, so use it only to fill gaps.
- Landsat Collection 2 surface temperature can have missing pixels where the emissivity input is unavailable. Check the mask.
- LST is a *skin* (surface) temperature, not air temperature.
- Surface temperature differs by overpass time and season, so always compare the **same season** across years.

---

## 6. Methodology in detail

### 6.1 Study area and time epochs
- **AOI:** Bengaluru urban extent plus a rural buffer (the buffer is needed as the reference for UHI intensity). A rough bounding box is about lon 77.40–77.80, lat 12.80–13.18; replace it with your ward boundary plus buffer.
- **Epochs:** 1995, 2005, 2015, 2025. A 10-year step is a good trade-off between detail and workload. If 1995 data is too poor, start at 2000.
- **Season:** January–April (dry season, fewer clouds, hot period) for every epoch.

### 6.2 Pre-processing in GEE

Scale factors for Landsat Collection 2 Level 2: surface reflectance = `DN × 0.0000275 − 0.2`; surface temperature (Kelvin) = `DN × 0.00341802 + 149.0`.

Harmonised band names make the same code work for all Landsat generations:

```javascript
// ---------- Study area (replace with ward boundary + buffer) ----------
var aoi = ee.Geometry.Rectangle([77.40, 12.80, 77.80, 13.18]);

// ---------- Cloud mask for Collection 2 Level 2 (QA_PIXEL bits) ----------
function maskL2(img) {
  var qa = img.select('QA_PIXEL');
  var clear = qa.bitwiseAnd(1 << 1).eq(0)   // dilated cloud
      .and(qa.bitwiseAnd(1 << 2).eq(0))     // cirrus
      .and(qa.bitwiseAnd(1 << 3).eq(0))     // cloud
      .and(qa.bitwiseAnd(1 << 4).eq(0));    // cloud shadow
  return img.updateMask(clear);
}

// ---------- Scale + rename so L5/7 and L8/9 look identical ----------
function prepL57(img) {
  var sr = img.select(['SR_B1','SR_B2','SR_B3','SR_B4','SR_B5','SR_B7'])
              .multiply(0.0000275).add(-0.2)
              .rename(['blue','green','red','nir','swir1','swir2']);
  var lst = img.select('ST_B6').multiply(0.00341802).add(149.0)
              .subtract(273.15).rename('lst');          // Celsius
  return maskL2(img).addBands(sr, null, true).addBands(lst, null, true)
                    .select(['blue','green','red','nir','swir1','swir2','lst']);
}
function prepL89(img) {
  var sr = img.select(['SR_B2','SR_B3','SR_B4','SR_B5','SR_B6','SR_B7'])
              .multiply(0.0000275).add(-0.2)
              .rename(['blue','green','red','nir','swir1','swir2']);
  var lst = img.select('ST_B10').multiply(0.00341802).add(149.0)
              .subtract(273.15).rename('lst');
  return maskL2(img).addBands(sr, null, true).addBands(lst, null, true)
                    .select(['blue','green','red','nir','swir1','swir2','lst']);
}

// ---------- Dry-season composite for an epoch ----------
function composite(coll, startYear, endYear, prep) {
  return coll.filterBounds(aoi)
    .filter(ee.Filter.calendarRange(startYear, endYear, 'year'))
    .filter(ee.Filter.calendarRange(1, 4, 'month'))
    .map(prep).median().clip(aoi);
}

var c1995 = composite(ee.ImageCollection('LANDSAT/LT05/C02/T1_L2'), 1994, 1996, prepL57);
var c2005 = composite(ee.ImageCollection('LANDSAT/LT05/C02/T1_L2'), 2004, 2006, prepL57);
var l8 = ee.ImageCollection('LANDSAT/LC08/C02/T1_L2');
var l9 = ee.ImageCollection('LANDSAT/LC09/C02/T1_L2');
var c2015 = composite(l8, 2014, 2016, prepL89);
var c2025 = composite(l8.merge(l9), 2024, 2025, prepL89);   // adjust to latest complete season

// ---------- Spectral indices ----------
function addIndices(img) {
  var ndvi  = img.normalizedDifference(['nir','red']).rename('ndvi');
  var ndbi  = img.normalizedDifference(['swir1','nir']).rename('ndbi');
  var mndwi = img.normalizedDifference(['green','swir1']).rename('mndwi');
  return img.addBands([ndvi, ndbi, mndwi]);
}
```

> Sanity check before trusting anything: view each composite in the Code Editor, confirm the `lst` range is physically reasonable for Bengaluru's dry season, and confirm no large unmasked-cloud blotches remain.

### 6.3 LULC classification (Random Forest)

**Classes (5):** Built-up, Tree/dense vegetation, Cropland/grass/shrub, Water, Barren/open land. Keep it to 5; more classes means more confusion and more labelling work.

**Training labels (the practical trick):**
- **2025 and the 2020s:** auto-sample points from ESA WorldCover (stable pixels only, e.g. where WorldCover and Dynamic World agree) and remap its classes to your 5.
- **1995, 2005, 2015:** digitise **at least ~100 points per class per year** by eye using Google Earth historical imagery (split among teammates), keeping to areas that are clearly one class. Use a stratified spread across the city.
- Split **70% training / 30% validation**, and prefer **spatially separated** (block) splits so validation points are not neighbours of training points, which would inflate accuracy.

**Classifier:**

```javascript
var bands = ['blue','green','red','nir','swir1','swir2','ndvi','ndbi','mndwi'];
var img = addIndices(c2015).select(bands);

// 'samples' = FeatureCollection with integer property 'class' (1..5)
var training = img.sampleRegions({collection: trainPts, properties: ['class'], scale: 30});
var rf = ee.Classifier.smileRandomForest({numberOfTrees: 150, seed: 42})
           .train({features: training, classProperty: 'class', inputProperties: bands});
var lulc2015 = img.classify(rf).rename('lulc');

// Accuracy on held-out points
var val = img.sampleRegions({collection: valPts, properties: ['class'], scale: 30})
             .classify(rf);
var cm = val.errorMatrix('class', 'classification');
print('OA', cm.accuracy(), 'Kappa', cm.kappa(), 'Producer', cm.producersAccuracy(), 'User', cm.consumersAccuracy());
```

Do **not** include the `lst` band as a classifier input, because it would leak the thing we later correlate with land cover.

**Targets:** overall accuracy ≥ 85% and per-class F1 reported for each year. Report honestly if an earlier year is lower.

### 6.4 Change detection
Post-classification comparison between consecutive epochs.
- Encode each pixel as `from × 10 + to` and count pixels to build the **transition matrix** (e.g. Tree → Built-up).
- Convert counts to km² using `ee.Image.pixelArea()`.
- Report: net change per class, annual rate of change, the **top three transitions** and a "what became built-up" breakdown (how much was vegetation, cropland, barren, water).
- Map: a change map layer for each pair of epochs (e.g. 1995→2005→2015→2025) and one 1995→2025 composite.

### 6.5 Land surface temperature and UHI metrics
- **LST** comes directly from the Level-2 `ST_B6` / `ST_B10` band after scaling (no need to implement the radiative-transfer or split-window algorithm by hand; mention this in the report). For methodological background on Landsat LST in GEE, see Ermida et al. (2020).
- **Mean LST by land-cover class** per year, which is a simple, powerful chart (water < vegetation < cropland < barren < built-up is the typical pattern; verify it for your data rather than assuming it).
- **SUHI intensity:** `SUHII = mean LST (built-up) − mean LST (rural reference)`, where the rural reference is non-built-up, non-water pixels in the outer buffer.
- **UTFVI (Urban Thermal Field Variance Index):** `UTFVI = (Ts − Tm) / Ts`, with `Ts` the pixel LST and `Tm` the mean LST of the area, both in Kelvin. The conventional six ecological-evaluation levels are: none (< 0), weak (0–0.005), middle (0.005–0.010), strong (0.010–0.015), stronger (0.015–0.020), strongest (> 0.020).
- **Relationship with vegetation/built-up:** Pearson and Spearman correlation of LST against NDVI, NDBI, MNDWI per year (use a random sample of a few thousand pixels, or the 500 m grid). Present the scatterplot with a trend line, and show how the slope changes across years.

### 6.6 Spatial statistics: are hot areas clustered?
Aggregate LST to a **500 m fishnet grid** (or wards), export, and use Python's PySAL:

```python
import geopandas as gpd, libpysal, esda

grid = gpd.read_file("data/processed/grid_2025.gpkg")       # columns: lst_mean, geometry
w = libpysal.weights.Queen.from_dataframe(grid)
w.transform = "r"

# Global: is LST spatially autocorrelated overall?
mi = esda.Moran(grid["lst_mean"], w, permutations=999)
print("Moran's I:", mi.I, "p:", mi.p_sim)

# Local: where are the statistically significant hot / cold spots?
g = esda.G_Local(grid["lst_mean"], w, star=True, permutations=999, seed=42)
grid["gi_z"] = g.Zs
grid["gi_p"] = g.p_sim
grid["hotspot"] = (grid["gi_z"] > 1.96) & (grid["gi_p"] < 0.05)     # ~95% confidence
```

Classify cells into hotspot (99/95/90% confidence), not significant, and coldspot. Then ask: **are hotspots persistent across years?** (a cell that is a hotspot in all four epochs is a *chronic* hotspot; this makes a great planning map). Isolated lakes and parks will appear as coldspots.

### 6.7 Driver analysis: what explains the heat?
**Response:** grid-cell mean LST (2025, and optionally 2015).
**Predictors** (all derived from free data):

| Group | Variable |
|---|---|
| Spectral | mean NDVI, NDBI, MNDWI |
| Land cover | % built-up, % tree cover, % water |
| Terrain | elevation, slope |
| Morphology (OSM) | building density / footprint area fraction, road density |
| Proximity (OSM) | distance to nearest water body, distance to nearest park |
| Social | population density (WorldPop) |

**Models:**
1. **OLS baseline** with VIF check (NDVI, NDBI and %built-up are strongly collinear; drop or combine to keep coefficients interpretable).
2. **Random Forest regression** with **spatial block cross-validation** (random splits overstate accuracy for spatial data). Report R² and RMSE.
3. **SHAP** values for explainability: a ranked importance bar chart and a few dependence plots ("how much does LST fall as NDVI rises?").
4. *(Optional)* **Geographically Weighted Regression** (`mgwr`) to show that the NDVI–LST relationship varies across the city, which is a direct use of spatial non-stationarity.

### 6.8 Ward-level Heat Vulnerability Index (decision support)
Min–max normalise each component to 0–1, then combine:

```
HVI = ( Exposure + Sensitivity + (1 − AdaptiveCapacity) ) / 3

Exposure          = mean 2025 LST  (or % of ward area in hotspot cells)
Sensitivity       = population density (WorldPop)
AdaptiveCapacity  = green + blue cover per person (or % tree cover + distance to nearest park, inverted)
```

Equal weights are the transparent baseline. Weighting is a modelling choice, so run a **sensitivity analysis** (e.g. exposure-heavy and sensitivity-heavy weights) and report how stable the top-10 ward ranking is. Map the HVI, list the top-10 wards, and explain *why* each ranks high (hot, dense, and short of green space).

### 6.9 Scenario forecasting (2035)
Keep this simple and defensible:
1. Compute the Markov **transition-probability matrix** from 2005→2015.
2. **Back-test:** project 2015→2025 with that matrix (optionally with a Random Forest "suitability" layer built from slope, distance to roads, and distance to existing built-up to place new built-up spatially, i.e. a CA-Markov style approach). Compare the projected 2025 map against your *actual* 2025 map and report kappa/agreement. Models that are back-tested are far more credible than ones that are not.
3. Project 2035 under two scenarios:
   - **Business-as-usual:** continue observed trends.
   - **Green-intervention:** a fixed share of the hottest, greenest-deficit built-up cells converted to tree cover/open green.
4. Estimate the LST effect using your RF/regression model from 6.7 (hold other variables constant, change NDVI/land-cover fractions) and report the **range** of change, with the explicit caveat that this is a statistical relationship, not a physical simulation.

*QGIS fallback:* the MOLUSCE plugin does Markov/ANN/CA land-change forecasting if the Python version takes too long.

### 6.10 Spatial database layer (PostGIS)
Load wards, grid cells, hotspot results, OSM parks/water and per-year stats into PostGIS. This gives you something most GIS class projects lack and ties directly to the lecture's spatial-database topics (indexing, query optimisation).

```sql
-- Spatial indexes
CREATE INDEX idx_wards_geom     ON wards      USING GIST (geom);
CREATE INDEX idx_cells_centroid ON grid_cells USING GIST (centroid);
CREATE INDEX idx_parks_geom     ON osm_parks  USING GIST (geom);

-- Q1: which wards have the largest share of 99%-confidence hotspot cells in 2025?
SELECT w.ward_name,
       100.0 * COUNT(*) FILTER (WHERE s.hotspot_class = 'hot99') / COUNT(*) AS pct_hot
FROM wards w
JOIN grid_cells g       ON ST_Contains(w.geom, g.centroid)
JOIN cell_year_stats s  ON s.cell_id = g.cell_id AND s.year = 2025
GROUP BY w.ward_name
ORDER BY pct_hot DESC
LIMIT 10;

-- Q2: hotspot cells more than 1 km from any park (candidate sites for new green space)
SELECT g.cell_id
FROM grid_cells g
JOIN cell_year_stats s ON s.cell_id = g.cell_id AND s.year = 2025
WHERE s.hotspot_class = 'hot99'
  AND NOT EXISTS (
      SELECT 1 FROM osm_parks p
      WHERE ST_DWithin(g.centroid::geography, p.geom::geography, 1000));

-- Q3: nearest park to a clicked point (KNN operator uses the GiST index)
SELECT name FROM osm_parks
ORDER BY geom <-> ST_SetSRID(ST_MakePoint(77.5946, 12.9716), 4326) LIMIT 1;
```

Run `EXPLAIN ANALYZE` on Q1/Q2 **with and without** the indexes and put the timing comparison in the report; it is cheap to do and demonstrates real understanding of spatial indexing.

### 6.11 Dashboard (web service)
Pick one tier; do the first, and only continue if time allows.

| Tier | What | Effort | Hosting |
|---|---|---|---|
| **MVP (must do)** | **Earth Engine App** (JavaScript in the Code Editor): year selector, LULC and LST layers, split-panel swipe between 1995 and 2025, click-a-point chart of LST/NDVI over years | 1–2 days | Free, shareable link from GEE |
| Good | **Streamlit + folium/leafmap** app reading exported GeoJSON/CSV: ward HVI choropleth, top-10 table, hotspot map, driver chart, scenario slider | 2–3 days | Streamlit Community Cloud (free) |
| Stretch | Serve PostGIS layers via **GeoServer** (WMS/WFS) into a Leaflet page | 3+ days | Local or Docker |

### 6.12 What the final "decision-support" outputs look like
- A map of **chronic hotspots** (hot in all four epochs).
- A **ward ranking** (HVI) with a short reason for each of the top 10.
- A **greening priority list**: hotspot cells with low green cover that are far from parks (from SQL Q2).
- A **scenario chart**: projected mean LST 2035 under BAU vs green intervention (with ranges).

---

## 7. Phase-wise implementation plan

Dates assume you start on **Sat 14 Nov 2026** and the demo is in the **first week of December** (as the professor said). Core work is finished by about 1 Dec, leaving a buffer to rehearse. If your demo date is later, use the extra time for stretch goals, not for starting late.

```mermaid
gantt
    title HeatScape: 3.5-week plan
    dateFormat  YYYY-MM-DD
    axisFormat  %d %b
    section Phase 0 Setup
    Accounts, repo, scope, proposal      :p0, 2026-11-14, 2d
    section Phase 1 Data
    GEE composites + indices             :p1, 2026-11-16, 4d
    OSM, wards, WorldPop, DEM            :p1b, 2026-11-16, 4d
    section Phase 2 LULC
    Training points + classification     :p2, 2026-11-18, 5d
    Accuracy + change detection          :p2b, after p2, 2d
    section Phase 3 LST
    LST, UHI, UTFVI, correlations        :p3, 2026-11-21, 5d
    section Phase 4 Spatial stats + ML
    Moran, Gi*, chronic hotspots         :p4, 2026-11-25, 3d
    RF + SHAP drivers, HVI               :p4b, 2026-11-26, 4d
    section Phase 5 Integration
    PostGIS + SQL + indexing test        :p5, 2026-11-27, 4d
    Scenario 2035 + back-test            :p5b, 2026-11-28, 4d
    Dashboard MVP                        :p5c, 2026-11-28, 4d
    section Phase 6 Wrap-up
    Report, README, dataset release      :p6, 2026-12-01, 3d
    Demo rehearsal and buffer            :p6b, 2026-12-03, 2d
```

### Phase 0: Setup and scoping (Sat 14 – Sun 15 Nov)
**Goal:** everyone can run the basics and the scope is frozen.
- Sign up for GEE; install QGIS, Google Earth Pro, Python env, Git; create a GitHub repo.
- Submit the proposal (see `proposal.pdf` / `proposal.txt`).
- Decide city (Bengaluru by default), boundary source and epochs.
- **Definition of done:** a GEE script that displays a Landsat 8 true-colour composite over your AOI, and a repo with a README.

### Phase 1: Data acquisition and pre-processing (16–19 Nov)
**Goal:** clean, comparable composites for the four epochs.
- Implement the code in Section 6.2; produce `c1995, c2005, c2015, c2025`.
- Visual QA for clouds and gaps; check LST ranges.
- Download ward boundaries; extract OSM roads/buildings/parks/water (OSMnx or Geofabrik); get WorldPop, SRTM (from GEE).
- **Deliverables:** composites saved as GEE assets (or exported GeoTIFFs), a one-page data inventory, a cleaned ward layer in EPSG:4326 (use a projected CRS such as UTM 43N, EPSG:32643, for area and distance computations).
- **Done when:** four composites look sensible and the ward layer matches basemap geometry.

### Phase 2: LULC mapping and change detection (18–25 Nov)
**Goal:** four accurate land-cover maps and change statistics.
- Create training/validation points (split the digitising work: ~1–2 hours each).
- Train RF per epoch; compute confusion matrices; iterate (add indices, fix mislabelled points).
- Build transition matrices and change maps.
- **Deliverables:** four classified rasters, accuracy table, change-area table, 3 change maps, one chart ("built-up area 1995→2025").
- **Done when:** OA ≥ ~85% for each year (or documented reason why not) and the change table sums to the AOI area.

### Phase 3: LST, UHI and relationships (21–26 Nov)
**Goal:** quantify the heat signal.
- LST per epoch; mean LST by class; SUHI intensity; UTFVI classes.
- LST vs NDVI/NDBI/MNDWI scatter and correlations per year.
- Cross-check against MODIS MOD11A2 (aggregate Landsat LST to ~1 km, correlate; expect agreement in pattern but not exact values because of resolution and overpass-time differences).
- **Deliverables:** LST maps, class-wise LST bar chart, SUHI table, correlation table, MODIS validation scatter.
- **Done when:** you can state, with numbers, "built-up is X °C hotter than vegetation, and the gap has changed from A to B."

### Phase 4: Spatial statistics, drivers and vulnerability (25–30 Nov)
**Goal:** go beyond maps to inference.
- Build 500 m grid; aggregate LST, NDVI, class fractions, OSM variables.
- Moran's I; Gi* per epoch; chronic hotspot layer.
- OLS (VIF check) and RF with spatial block CV; SHAP plots; optional GWR.
- Normalise and combine HVI; sensitivity analysis; top-10 wards.
- **Deliverables:** hotspot maps, importance chart, model metrics, HVI map and table.
- **Done when:** Moran's I is reported with significance, and the HVI ranking is reproducible from a script.

### Phase 5: Database, scenario and dashboard (27 Nov – 1 Dec)
**Goal:** turn analysis into a system.
- Load data to PostGIS; create indexes; run Q1–Q3; record `EXPLAIN ANALYZE` timings.
- Markov (+ optional suitability) model with 2015→2025 back-test, then 2035 scenarios.
- Build the Earth Engine App MVP; if time allows, the Streamlit app.
- **Deliverables:** SQL file, timing table, scenario figure, dashboard link.
- **Done when:** a stranger can open the dashboard link and answer "which are the five hottest wards?" without help.

### Phase 6: Documentation, release and demo (1–5 Dec)
**Goal:** polish and present.
- Final report (intro, data, methods, results, limitations, conclusions, references).
- GitHub README with run instructions, `requirements.txt`, and a figure gallery.
- Publish derived layers to Zenodo (CC-BY) for a citable DOI (stretch but strong).
- Rehearse a 7–10 minute demo (script in Section 12). Freeze code two days before the demo.

---

## 8. Team roles (for 4 people)

Everyone should understand the whole pipeline; roles are for ownership, not silos.

| Member | Primary ownership | Also helps with |
|---|---|---|
| **A: Remote sensing lead** | Phase 1–2: composites, training data, RF classification, accuracy, change detection | LST validation |
| **B: LST and statistics lead** | Phase 3–4: LST/UHI, correlations, Moran/Gi*, MODIS validation | Report figures |
| **C: ML and database lead** | Phase 4–5: driver models (RF/SHAP/GWR), HVI, PostGIS schema and SQL, index timing | Scenario model |
| **D: Product and integration lead** | Phase 5–6: scenario model, dashboard, Zenodo release, README, report editing, demo | Training-point digitising |

Everybody digitises training points (it is the most tedious task and splits evenly). With 3 people, merge D into B and C. If you are 2 people, drop GWR, GeoServer, and the Streamlit tier.

---

## 9. Tech stack and repository layout

**Tools:** Google Earth Engine (JavaScript Code Editor and `geemap`/`earthengine-api` in Python), QGIS (QA and cartography), Python, PostgreSQL + PostGIS (Docker image `postgis/postgis` is the easiest install), Git/GitHub, Streamlit (optional).

**Python packages:** `earthengine-api`, `geemap`, `geopandas`, `rasterio`, `numpy`, `pandas`, `scikit-learn`, `libpysal`, `esda`, `mgwr` (optional), `shap`, `matplotlib`, `osmnx`, `sqlalchemy`, `psycopg2-binary`, `streamlit`, `folium`/`leafmap`.

```
heatscape/
├── README.md                  # what, why, how to run, figures
├── requirements.txt
├── gee/
│   ├── 01_composites.js       # cloud mask, composites, indices
│   ├── 02_lulc_rf.js          # training, classification, accuracy
│   ├── 03_lst_uhi.js          # LST, SUHI, UTFVI
│   └── 04_dashboard_app.js    # Earth Engine App
├── notebooks/
│   ├── 01_change_detection.ipynb
│   ├── 02_hotspots_moran_gi.ipynb
│   ├── 03_drivers_rf_shap.ipynb
│   ├── 04_hvi_wards.ipynb
│   └── 05_scenario_2035.ipynb
├── sql/
│   ├── schema.sql
│   ├── load_data.md
│   └── queries.sql            # Q1–Q3 + EXPLAIN ANALYZE logs
├── data/
│   ├── raw/                   # small inputs only (gitignored if large)
│   ├── training_points/       # CSV/GeoJSON with year + class
│   └── processed/             # grid, ward stats, hotspots (GeoPackage)
├── app/
│   └── streamlit_app.py       # optional
├── reports/
│   ├── final_report.pdf
│   └── figures/
└── LICENSE
```

Commit the **training points** and the scripts. A reviewer's confidence jumps when they can see exactly how your labels were made.

---

## 10. Validation and quality checks

| What | How | Target / what to report |
|---|---|---|
| LULC accuracy | Confusion matrix on held-out, spatially separated points | OA, Kappa, per-class precision/recall/F1 for every year |
| Label consistency | Compare 2020s RF map to WorldCover and Dynamic World | % agreement, plus a short explanation of disagreements |
| LST plausibility | Compare to MODIS MOD11A2 over the same season | Correlation and bias at ~1 km; state expected differences |
| Spatial significance | Permutation-based p-values for Moran's I and Gi* | Report I, z, p; only call hotspots at ≥ 95% confidence |
| Model generalisation | Spatial block CV for RF regression | R², RMSE; compare with OLS baseline |
| Scenario credibility | Back-test 2015→2025 | Kappa/agreement vs actual 2025 |
| Reproducibility | Fixed random seeds, scripts in repo, `requirements.txt` | Someone else can re-run it |

---

## 11. Risks and fallbacks

| Risk | Likelihood | Mitigation / fallback |
|---|---|---|
| GEE access approval delayed | Low–medium | Apply Day 1. Fallback: download Landsat from USGS EarthExplorer and process in QGIS (Semi-Automatic Classification Plugin) |
| Poor 1995 imagery (clouds, sparse coverage) | Medium | Use 3-year dry-season composites; if still poor, use 2000 as the first epoch and say so |
| Landsat 7 gaps and missing ST pixels | Medium | Use L7 only for gap filling; check masks; document |
| Training-label effort too large | Medium | Fewer classes (4), ~60–80 points/class, or share digitising across the team |
| Low accuracy for built-up vs barren confusion | High (classic problem) | Add NDBI/MNDWI, add SWIR bands, use texture or more samples; report honestly |
| Ward boundaries unavailable or inconsistent | Medium | Use a 1 km fishnet as the decision unit |
| PostGIS install trouble | Low–medium | Use Docker; or SpatiaLite/GeoPackage with spatial indexes (R-tree) |
| Scenario model becomes a time sink | Medium | Use plain Markov + back-test only, or MOLUSCE in QGIS; label the output clearly as an illustrative scenario |
| Team members not syncing | Medium | Daily 15-minute stand-up (the professor suggested ~1 hour/day total); GitHub issues board |
| Over-claiming | Medium | Phrase results as associations, not causation, and always state LST ≠ air temperature |

---

## 12. Deliverables, demo script and resume value

### Final deliverables
1. **Report** (PDF) with methods, results, limitations.
2. **Code repository** (GitHub) with README and reproducible scripts.
3. **Earth Engine App** (and optional Streamlit app) link.
4. **PostGIS dump / SQL files** with indexing experiment.
5. **Open dataset** (LULC rasters, LST rasters, hotspot and HVI layers) with a metadata sheet; Zenodo DOI as a stretch.
6. **Demo** (7–10 minutes).

### Demo script (suggested)
1. **Hook (30 s):** "Bengaluru lost X% of vegetation in 30 years; here's what that did to temperature." (use your real numbers)
2. **Pipeline slide (45 s):** the flowchart from Section 4.1.
3. **Live dashboard (3 min):** swipe 1995↔2025, click a hot spot, show chronic hotspots, open the ward ranking.
4. **Evidence (2 min):** accuracy table, correlation chart, SHAP chart, Moran's I.
5. **Database (1 min):** one SQL query and the index timing comparison.
6. **Scenario and recommendations (1 min):** priority wards, 2035 BAU vs green.
7. **Limitations and future work (30 s).**

### Resume bullets (fill with your real numbers)
- *Built an end-to-end geospatial pipeline in Google Earth Engine and Python that classified 30 years (1995–2025) of Landsat imagery into land cover with a Random Forest (overall accuracy __%) and quantified __ km² of vegetation-to-built-up conversion in Bengaluru.*
- *Identified statistically significant urban heat hotspots (Getis-Ord Gi*, Moran's I) and explained land-surface-temperature variation with Random Forest + SHAP (spatial-CV R² = __), ranking __ wards by a custom Heat Vulnerability Index.*
- *Designed a PostGIS spatial database (GiST indexing, KNN/proximity queries; __× speed-up) and deployed an interactive web dashboard; released derived layers as an open dataset with a DOI.*

**Skills signalled:** remote sensing, cloud geospatial computing, supervised ML, spatial statistics, explainable ML, spatial SQL, web GIS, reproducible research, open data.

---

## 13. Stretch goals
Pick only if the core is finished and tested.
1. **Green-corridor routing:** use OSMnx to build the road graph, weight edges by distance and by mean LST/NDVI along each road, and compute a *coolest-route* versus *shortest-route* with Dijkstra/A*. This directly echoes the lecture's "smartest/green route" idea and gives a visual demo.
2. **Sentinel-2 10 m refinement** of the 2025 map for finer tree-cover mapping.
3. **Deep-learning segmentation** (e.g. U-Net on Sentinel-2) compared with RF.
4. **Lake analysis:** extract Bengaluru's water bodies (MNDWI) over time and their cooling effect with distance (a buffer-ring analysis of LST around each lake).
5. **Ecosystem-service valuation:** assign a monetary value to lost tree cover (the oxygen/cost idea from the lecture).
6. **Air quality overlay** (CPCB/Sentinel-5P) for a combined environmental-health indicator.
7. **Submit the data descriptor idea** to a data journal as future work (the professor mentioned *Scientific Data*-type venues).

---

## 14. References

Papers marked ★ come from the lecture slides. Please open and read at least the abstract and methods of each paper you cite; I could verify titles and venues but you should check page numbers and DOIs yourselves.

**Core GEE and methods**
1. ★ Gorelick, N., Hancher, M., Dixon, M., Ilyushchenko, S., Thau, D., Moore, R. (2017). *Google Earth Engine: Planetary-scale geospatial analysis for everyone.* Remote Sensing of Environment, 202, 18–27.
2. ★ Sidhu, N., Pebesma, E., Câmara, G. (2018). *Using Google Earth Engine to detect land cover change: Singapore as a use case.* European Journal of Remote Sensing, 51(1), 486–500.
3. ★ Kumar, L., Mutanga, O. (2018). *Google Earth Engine applications since inception: Usage, trends, and potential.* Remote Sensing, 10(10), 1509.
4. Ermida, S. L., Soares, P., Mantas, V., Göttsche, F.-M., Trigo, I. F. (2020). *Google Earth Engine open-source code for land surface temperature estimation from the Landsat series.* Remote Sensing, 12(9), 1471.
5. Brown, C. F., et al. (2022). *Dynamic World, Near real-time global 10 m land use land cover mapping.* Scientific Data, 9, 251.
6. Zanaga, D., et al. (2021). *ESA WorldCover 10 m 2020 v100.* Zenodo dataset.

**Bengaluru / urban heat (closest prior work, to position your contribution)**
7. *Understanding the Linkage between Urban Growth and Land Surface Temperature: A Case Study of Bangalore City, India.* Remote Sensing, 2022, 14(17), 4241. doi:10.3390/rs14174241.
8. Mandal, G., Gnanasambandam, S. (2025). *Temporal impact of urban indicators of land surface cover on land surface temperature: Case study of an Indian metropolitan city.* Environment and Planning B: Urban Analytics and City Science, 52(2), 286–302.

**Statistics and ML background**
9. Ord, J. K., Getis, A. (1995). *Local spatial autocorrelation statistics: Distributional issues and an application.* Geographical Analysis, 27(4), 286–306.
10. Breiman, L. (2001). *Random Forests.* Machine Learning, 45, 5–32.
11. Lundberg, S. M., Lee, S.-I. (2017). *A unified approach to interpreting model predictions.* NeurIPS (SHAP).
12. Peng, S., et al. (2012). *Surface urban heat island across 419 global big cities.* Environmental Science & Technology, 46(2), 696–703.

**Journals to browse for more ideas (from the lecture slide):** Remote Sensing (MDPI), IEEE TGRS, IEEE GRSL, IEEE JSTARS, Remote Sensing of Environment, ISPRS Journal of Photogrammetry and Remote Sensing, GeoInformatica; conferences: ACM SIGSPATIAL, CVPR, KDD, CODS-COMAD.

---

### Final advice
- **Do the MVP first** (Phases 1–3 + the Earth Engine App). That alone is a solid project; everything after is added value.
- **Be honest about limitations** (LST ≠ air temperature, label noise, comparability across sensors). Graders and interviewers reward this.
- **Keep numbers in the report tied to scripts in the repo.** If a figure can't be regenerated, it will not survive a question in the viva.
