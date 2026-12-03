# HeatScape Bengaluru demo run sheet (9 minutes; 10-minute hard stop)

Keep the public App warmed in one browser tab, the PDF/slides in another, the PostGIS container started, and `results/metrics.json` open. Use the backup screen recording if the live Earth Engine tiles fail. Do not imply supervised LULC accuracy or a physical 2035 forecast.

| Time | Screen / presenter | Talk track and action |
|---|---|---|
| 0:00–0:40 | Fig. 3 or Fig. 6 / lead | Introduce Bengaluru, four epochs and the 500 m decision grid. Say LST means satellite surface skin temperature, not air temperature. State that LULC is provisional proxy mapping. |
| 0:40–1:30 | Fig. 1 / pipeline | Walk through Landsat and ancillary inputs → Earth Engine → Python spatial analysis → PostGIS → public App and release. |
| 1:30–4:00 | Public Earth Engine App / lead | Compare 2005 and 2025 with the swipe. Switch between LULC proxy and surface-temperature layers. Show the legend and explain the layer. Open HVI and point to the highest-ranked wards. |
| 4:00–5:30 | Figs. 8–11 / analysis presenter | Show the negative LST–NDVI association and SHAP ranking. Explain that correlations/SHAP describe associations, not causes. Show Moran/Gi* and say the strict all-four-epochs chronic set is empty. |
| 5:30–6:30 | Fig. 12 / planning presenter | Explain HVI as relative screening, with sensitivity ranks; it is not health-outcome validated. |
| 6:30–7:20 | Terminal or pgAdmin / database presenter | Run the prepared greening-priority query or show its eight candidate cells. Compare Q1/Q2 median times with and without GiST and explain the small, workload-specific differences. |
| 7:20–8:10 | Fig. 13 / lead | Explain BAU vs greening scenario and the tiny predicted difference relative to model RMSE. Say it is an illustrative statistical association, not a physical forecast. |
| 8:10–9:00 | Fig. 15 / lead | Name the main limitations: no independent LULC validation, anomalous negative SUHI under the chosen reference ring, surface temperature rather than air temperature, and the coarse scenario. Invite questions. |

## Presenter checklist

- [ ] Confirm which teammate owns each segment and rehearse hand-offs.
- [ ] Open App in incognito and confirm layer tiles load before the presentation.
- [ ] Have the PDF, report, figures, and backup video locally available.
- [ ] Keep a 9-minute timer; stop at 10 minutes.
- [ ] Record two timed rehearsals and keep the better backup video as `reports/demo_backup.mp4` (do not commit a very large video; use the course submission drive if needed).
