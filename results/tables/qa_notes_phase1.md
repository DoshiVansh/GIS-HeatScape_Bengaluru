# Phase 1 visual QA

Open `gee/01_phase1_visual_qa.js` in the Earth Engine Code Editor, select the `headscape-bengaluru` project, and click **Run**. The script centers on Bengaluru and adds toggleable true-colour, false-colour, NDVI, NDBI, MNDWI and LST layers for all epochs. Local GeoTIFF copies are not needed.

Automated checks passed: all composite missing fractions are below 0.001%, all epoch LST p2–p98 ranges are within 20–50 °C, and the owner verified 13 aligned assets plus 3 native-grid WorldPop assets.

| Epoch | Coverage / cloud gaps | Vegetation / water / urban contrast | LST range plausible (20–50 °C p2–p98) | Notes / reviewer |
|---|---|---|---|---|
| 1995 | Owner reports coverage similar to 2025 | Owner reports similar index patterns | Pass: 26.7–37.9 °C; missing 0.0008% | Year-specific screenshot not retained; owner reviewed. |
| 2005 | Owner reports coverage similar to 2025 | Owner reports similar index patterns | Pass: 30.2–42.7 °C; missing 0.0001% | Year-specific screenshot not retained; owner reviewed. |
| 2015 | Owner reports coverage similar to 2025 | Owner reports similar index patterns | Pass: 32.4–42.4 °C; missing 0.0000% | Year-specific screenshot not retained; owner reviewed. |
| 2025 | Pass at city scale: no obvious large gaps or shifts in the supplied false-colour view | Pass at city scale: NDVI vegetation patches, MNDWI water bodies and NDBI urban texture are distinguishable; park detail is limited at this zoom | Pass: 32.4–42.1 °C; missing 0.0000% | Screenshots reviewed; true-colour view not separately captured. |

Review conclusion: the supplied 2025 layers show plausible city-scale spatial patterns and no obvious broad mask gaps or misalignment. The owner reports comparable map appearance for the other epochs. Quantitative LST/mask checks and the Earth Engine grid check pass. No second reviewer is required.
