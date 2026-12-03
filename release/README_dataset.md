# HeatScape Bengaluru derived data release

## Scope and interpretation

This package contains derived outputs for the 1995, 2005, 2015, and 2025 Bengaluru analysis. Tabular summaries and cell/ward GeoPackages use the methods and caveats in the included report. The project grid is 500 m, clipped to the 2025 GBA ward union. Projected vector products use EPSG:32643 unless noted in the GeoPackage metadata. LST values are degrees Celsius and represent Landsat land-surface skin temperature, not air temperature. Class areas and transitions are provisional GHSL / NDVI / MNDWI proxy outputs; independent LULC accuracy assessment was not conducted.

The original 30 m Landsat, LULC, DEM, slope, and UTFVI rasters remain in Google Earth Engine and are not redistributed here. No raw OSM roads/parks/water geometries are included. Some derived grid attributes, including road density and proximity, were calculated from OpenStreetMap contributors' data. © OpenStreetMap contributors; OSM is available under the Open Database License (ODbL). Attribution and licensing requirements apply to those derived OSM fields. The remaining project-created summaries are released under CC BY 4.0 to the extent the source terms allow; source dataset terms continue to apply.

## Files

- `tables/`: class areas/transitions, LST and correlations, MODIS comparison, hotspot summaries, model summaries, ward HVI ranking, original and ML-based 2035 scenario/back-test tables, database timings, and 500 m cell-year feature table.
- `vectors/`: 500 m cell grid with annual attributes and Gi* fields, chronic hotspot result (empty under the strict all-epoch definition), ward HVI layer, back-test cells, and original and ML-based scenario cells.
- `training_points/`: 2025 auto-training sample created from stable WorldCover/Dynamic World pixels. It is a training sample, not independent validation data.
- `figures/`: generated project figures.
- `documentation/`: final report and claim-to-evidence register.
- `rasters/`: intentionally empty; raster assets remain in Earth Engine.

## Class codes

1 built-up; 2 tree/dense vegetation; 3 cropland/grass/shrub (named `vegetation` in the grid table); 4 water; 5 barren/open. Do not treat the code values as accuracy-validated classes.

## Reproduction and citation

Analysis scripts and instructions are in the GitHub project repository. Start with its README and `IMPLEMENTATION_PLAN.md`. Cite as “HeatScape Bengaluru student project team (2026), HeatScape Bengaluru derived data release, version 1.0.0”; replace with the Zenodo DOI citation after the owner publishes the deposit. The DOI is not yet assigned.

## Known limitations

Manual LULC labels and independent accuracy assessment were skipped for the deadline. SUHI values under the selected reference ring are negative and anomalous. HVI is a relative screening index without health-outcome validation. The ML-based 2035 output is an illustrative land-cover what-if using proxy transitions and a 2025 cross-sectional LST model; its historical growth-location back-test is weak, and it is not a physical forecast. The OSM building layer was omitted due laptop memory limits.
