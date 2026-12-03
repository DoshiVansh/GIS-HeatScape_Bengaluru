# Data manifest

| file | source | date | CRS | checksum |
|---|---|---|---|---|
| data/raw/gba_wards_2025.geojson | GBA final ward delimitation 2025 (369 wards) (https://data.opencity.in/dataset/gba-wards-delimitation-2025; mirror: https://bharatlas.com/view/wards_bengaluru_gba; CC0 snapshot) | 2026-12-02 | EPSG:4326 | 53733db2674e9e1283dcc57172945b3b1963d2c25d84e57f571e49d3880af11e |
| data/processed/vectors/osm_roads.gpkg | OpenStreetMap contributors via OSMnx/Overpass ({'highway': True}; ODbL) | 2026-12-02 | EPSG:32643 | 524df3cc445254c73a5c057bedd05281ae1180698f12a6d408c1be4f017f92a6 |
| data/processed/vectors/osm_parks.gpkg | OpenStreetMap contributors via OSMnx/Overpass ({'leisure': ['park', 'garden'], 'landuse': ['recreation_ground', 'forest']}; ODbL) | 2026-12-02 | EPSG:32643 | ca57bc85bb4d4456298ab64fdb295c2da9f233616f42ec5d8dd254ce83fe06ae |
| data/processed/vectors/osm_water.gpkg | OpenStreetMap contributors via OSMnx/Overpass ({'natural': 'water', 'waterway': True}; ODbL) | 2026-12-02 | EPSG:32643 | b5c7ba1f55037fb91823af6d93d1c2c7d6d040d49e63686fef363ce8cdfe3773 |
| data/processed/vectors/grid_500m.gpkg | Phase 4 clipped 500 m fishnet derived from project core AOI | 2026-12-03 | EPSG:32643 | 357c69fbf4233434ff84eea31c83ab13b8ae3e95013429eed4c82b7b9288c0dd |
| data/processed/vectors/chronic_hotspots.gpkg | Phase 4 Gi* results from project grid features and provisional LULC inputs | 2026-12-03 | EPSG:32643 | 5e38383f8f0110b9310340fd33a7ace6f4deda325aae53d89068166a202f4c69 |
| data/processed/vectors/wards_hvi.gpkg | Phase 4 ward HVI; 500 m grid/ward intersection-area weighting | 2026-12-03 | EPSG:32643 | 2c25a41987ccb9a21c2d6c67bff7759687f920b70c7284d92b7c46269ee128fa |
| results/tables/grid_features_long.csv | Phase 4 GEE raster summaries and OSM-derived features | 2026-12-03 | EPSG:32643 coordinates | 8de7df9c67c797abbe5795bebbd422059cbfadb9c143e8570b999981a19faa1d |
| results/tables/hotspot_summary.csv | Phase 4 Moran's I and Gi* summaries | 2026-12-03 | N/A | 99d5066c8066e67034eb06f9886325a4c43f19e86dc06daf24cf1ab560d25d7a |
| results/tables/driver_cv.csv | Phase 4 OLS and Random Forest spatial cross-validation metrics | 2026-12-03 | N/A | b55dac6d010ff77b14c635bfad18d978a09c2be6665f6f5a0feb900e7765aa21 |
| results/tables/vif.csv | Phase 4 predictor VIF diagnostics | 2026-12-03 | N/A | 71cb7ef66141dbe1d4e78a46cb066cb6572a8f3ec869696c074077f5ced2f936 |
| results/tables/shap_importance.csv | Phase 4 mean absolute TreeSHAP importance | 2026-12-03 | N/A | 61600d6155d0cfd0bc904bdfb0858f4f2295c794f01e62e15628b84e0532c51d |
| results/tables/hvi_top10.csv | Phase 4 baseline top-ten ward HVI ranking | 2026-12-03 | N/A | 9d0bdbfa03f6a094abae039963cf98a0d9e021b39f1c371f33d57a5652c89284 |
| results/tables/hvi_sensitivity.csv | Phase 4 HVI ranking sensitivity scenarios | 2026-12-03 | N/A | 89046e6a002fe5e135ac1117e271982169d99c10c6e448f70fbb787a49f4d1aa |
| data/processed/vectors/backtest_2025_cells.gpkg | Phase 5 500 m cell-level 2025 built-up proxy back-test | 2026-12-03 | EPSG:32643 | 4de9b3168c30fd6e8e072250f37d27d054a4b73f2cad648af7e038a38087aac4 |
| data/processed/vectors/scenario_2035_grid.gpkg | Phase 5 500 m BAU and green-intervention class-fraction scenarios | 2026-12-03 | EPSG:32643 | 0f25db74f31c3349acc5a985e3dc32f08a594f044ccf2db2fac1fe8b43b05ab1 |
| results/tables/backtest.csv | Phase 5 2005–2015 calibrated, 2015–2025 applied back-test metrics | 2026-12-03 | N/A | b635ca5899d86cc07ca5455e5d069c3685a0691f3bb012db998cbcf833a81758 |
| results/tables/scenario_2035.csv | Phase 5 BAU and green 2035 scenario summaries | 2026-12-03 | N/A | da9509629dd15d65df096527d4958fc83b70d5e9ddba1032d54a7bfb4fa77148 |
| results/tables/db_timing.csv | Phase 5 Q1–Q4 PostGIS EXPLAIN ANALYZE timing | 2026-12-03 | N/A | 441b08d8dcb4984d7c3a51dca4620fa1c369f32c6a952ad82dc9bec7f05e5313 |
| results/tables/greening_priority.csv | Phase 5 Q2 hot cells with low tree cover and no park within 1 km | 2026-12-03 | EPSG:4326 coordinates | e6f6cf7f3047af3ffe74a25f465fe19579eaf0804140f089dad99dde9fa9eed7 |
