# Phase 2 reference-point protocol

## What to label

Create a point only where the 30 m Landsat pixel and its surrounding 3 × 3 patch
are clearly one class. Spread points over both the 369-ward core and the 8 km
analysis buffer; do not cluster them around a few familiar parks or lakes.

| Code | Class | Label when the pixel is mainly… | Avoid / boundary rule |
|---:|---|---|---|
| 1 | Built-up | Dense buildings, paved urban fabric or other impervious surface | Do not label a narrow road by itself at 30 m; avoid construction soil unless built structures dominate. |
| 2 | Tree / dense vegetation | Tree canopy or dense, persistent vegetation | Do not use lawns, crop fields or sparse scrub. |
| 3 | Cropland / grass / shrub | Crops, grassland, pasture, scrub or other vegetated open land | Use for flooded vegetation/wetland vegetation unless open water dominates. |
| 4 | Water | Lake, reservoir, river or other open water | Avoid shoreline/mixed pixels and vegetated wetlands. |
| 5 | Barren / open | Exposed soil, rock, quarry or bare construction land | Do not use ordinary harvested fields if the land is clearly cropland. |

For 1995, 2005 and 2015, interpret the matching Phase 1 false-colour composite
with historical imagery where available. These are reference interpretations,
not field-verified ground truth. For 2025 validation, interpret 2025 imagery
manually; do not copy the 2025 auto-labels or WorldCover/Dynamic World classes.

## Spatial and class balance rules

- Keep points at least 90 m apart and at least 90 m from class boundaries,
  shorelines, cloud edges and other mixed pixels.
- Aim for 100 points per class per historical year. The minimum is 80 per class:
  at least 60 training and 20 validation points after the spatial split, spread
  across multiple 5 km blocks. In practice, collect more than 80 because the
  whole-block split may not divide every class evenly.
- For 2025, the script makes up to 300 auto-training points per class from
  stable WorldCover/Dynamic World agreement. Add at least 50 independent manual
  validation points per class in separate 5 km blocks.
- Divide the map into four roughly equal sectors among teammates. Within each
  sector, distribute points over the full analysis AOI. Record the actual
  annotator and any years for which a location was separately re-verified.

## CSV format

Copy `points_TEMPLATE.csv` to `points_1995.csv`, `points_2005.csv`,
`points_2015.csv`, or `points_2025_validation.csv`. Keep this exact header:

```csv
id,year,class,lon,lat,split,source,annotator,verified_years
```

- `id`: unique within the year, for example `2005_0001`.
- `year`: one of `1995`, `2005`, `2015`, `2025`.
- `class`: integer code 1–5 from the table above.
- `lon,lat`: decimal degrees, WGS 84 / EPSG:4326. Do not enter UTM coordinates.
- `split`: leave blank; `scripts/10_split_points.py` fills it.
- `source`: use `manual_landsat` or `manual_historical` for hand-labelled
  points; 2025 validation must use a manual source.
- `annotator`: initials or team member name.
- `verified_years`: semicolon-separated years independently checked at this
  location, e.g. `1995;2005;2015`.

Do not commit empty templates as data or invent labels to fill quotas. The split
script reports missing/insufficient classes before Phase 2 classification.

## Files and workflow

1. Run `python scripts/20_classify_lulc.py --prepare-2025-auto` to write
   `points_2025_train_auto.csv`.
2. Digitize historical reference points and 2025 manual validation points using
   the template above. Keep the CSVs in this directory; they contain derived
   project labels and are intended to be version controlled after review.
3. Run `python scripts/10_split_points.py` (or specify available years with
   `--year`). It writes `points_{year}_split.csv` and reports per-class counts.
4. Do not hand-edit split assignments. If the splitter reports leakage or low
   class counts, add points across more 5 km blocks and rerun it.
