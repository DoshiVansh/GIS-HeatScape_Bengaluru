# Data manifest

| file | source | date | CRS | checksum |
|---|---|---|---|---|
| data/raw/gba_wards_2025.geojson | GBA final ward delimitation 2025 (369 wards) (https://data.opencity.in/dataset/gba-wards-delimitation-2025; mirror: https://bharatlas.com/view/wards_bengaluru_gba; CC0 snapshot) | 2026-12-02 | EPSG:4326 | 53733db2674e9e1283dcc57172945b3b1963d2c25d84e57f571e49d3880af11e |
| data/processed/vectors/osm_roads.gpkg | OpenStreetMap contributors via OSMnx/Overpass ({'highway': True}; ODbL) | 2026-12-02 | EPSG:32643 | 524df3cc445254c73a5c057bedd05281ae1180698f12a6d408c1be4f017f92a6 |
| data/processed/vectors/osm_parks.gpkg | OpenStreetMap contributors via OSMnx/Overpass ({'leisure': ['park', 'garden'], 'landuse': ['recreation_ground', 'forest']}; ODbL) | 2026-12-02 | EPSG:32643 | ca57bc85bb4d4456298ab64fdb295c2da9f233616f42ec5d8dd254ce83fe06ae |
| data/processed/vectors/osm_water.gpkg | OpenStreetMap contributors via OSMnx/Overpass ({'natural': 'water', 'waterway': True}; ODbL) | 2026-12-02 | EPSG:32643 | b5c7ba1f55037fb91823af6d93d1c2c7d6d040d49e63686fef363ce8cdfe3773 |
| data/processed/vectors/grid_500m.gpkg | Phase 4 clipped 500 m fishnet derived from project core AOI | 2026-12-03 | EPSG:32643 | b308c0df438620cf24fe6ae2c63a583c3b90e2d6abf62e7106a09c350a470e49 |
| data/processed/vectors/chronic_hotspots.gpkg | Phase 4 Gi* results from project grid features and provisional LULC inputs | 2026-12-03 | EPSG:32643 | c49286abdd011fabe26fad4f2bb41f711e583b4d0a8771b7a363a7cd28629307 |
| data/processed/vectors/wards_hvi.gpkg | Phase 4 ward HVI; 500 m grid/ward intersection-area weighting | 2026-12-03 | EPSG:32643 | 4599f2860ec1d853edb259b5007630057f483303e1af124e8b3f22e8efe4449c |
| results/tables/grid_features_long.csv | Phase 4 GEE raster summaries and OSM-derived features | 2026-12-03 | EPSG:32643 coordinates | 34b3c82436c17ba5e03bbef7128b4d1b574693a403e1ceb1f15282ed6601f81b |
| results/tables/hotspot_summary.csv | Phase 4 Moran's I and Gi* summaries | 2026-12-03 | N/A | 99d5066c8066e67034eb06f9886325a4c43f19e86dc06daf24cf1ab560d25d7a |
| results/tables/driver_cv.csv | Phase 4 OLS and Random Forest spatial cross-validation metrics | 2026-12-03 | N/A | 990768efd6ae4ce42d6c8c6e6fab3932448f793cb333e8dc17e5d8eab8fc189f |
| results/tables/vif.csv | Phase 4 predictor VIF diagnostics | 2026-12-03 | N/A | d9e9d3c446ea276fff41d89da189838d4e9460e9fd1ca718d8e4f4a90d4c2fb8 |
| results/tables/shap_importance.csv | Phase 4 mean absolute TreeSHAP importance | 2026-12-03 | N/A | 793ff04b639049ad11bbc191bada396b0c4815eb3b502fc9b33b1ec92e52e732 |
| results/tables/hvi_top10.csv | Phase 4 baseline top-ten ward HVI ranking | 2026-12-03 | N/A | 9d0bdbfa03f6a094abae039963cf98a0d9e021b39f1c371f33d57a5652c89284 |
| results/tables/hvi_sensitivity.csv | Phase 4 HVI ranking sensitivity scenarios | 2026-12-03 | N/A | 89046e6a002fe5e135ac1117e271982169d99c10c6e448f70fbb787a49f4d1aa |
