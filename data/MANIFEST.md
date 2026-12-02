# Data manifest

| file | source | date | CRS | checksum |
|---|---|---|---|---|
| data/raw/gba_wards_2025.geojson | GBA final ward delimitation 2025 (369 wards) (https://data.opencity.in/dataset/gba-wards-delimitation-2025; mirror: https://bharatlas.com/view/wards_bengaluru_gba; CC0 snapshot) | 2026-12-02 | EPSG:4326 | 53733db2674e9e1283dcc57172945b3b1963d2c25d84e57f571e49d3880af11e |
| data/processed/vectors/osm_roads.gpkg | OpenStreetMap contributors via OSMnx/Overpass ({'highway': True}; ODbL) | 2026-12-02 | EPSG:32643 | 524df3cc445254c73a5c057bedd05281ae1180698f12a6d408c1be4f017f92a6 |
| data/processed/vectors/osm_parks.gpkg | OpenStreetMap contributors via OSMnx/Overpass ({'leisure': ['park', 'garden'], 'landuse': ['recreation_ground', 'forest']}; ODbL) | 2026-12-02 | EPSG:32643 | ca57bc85bb4d4456298ab64fdb295c2da9f233616f42ec5d8dd254ce83fe06ae |
| data/processed/vectors/osm_water.gpkg | OpenStreetMap contributors via OSMnx/Overpass ({'natural': 'water', 'waterway': True}; ODbL) | 2026-12-02 | EPSG:32643 | b5c7ba1f55037fb91823af6d93d1c2c7d6d040d49e63686fef363ce8cdfe3773 |
