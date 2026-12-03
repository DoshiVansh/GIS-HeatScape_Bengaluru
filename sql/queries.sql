-- Q1: wards ranked by the share of their assigned cells classed hot99 in 2025.
-- The Phase 4 outcome had no hot99 cells; zero shares are valid and visible.
-- Q1
SELECT w.ward_id, w.ward_name,
       COUNT(s.cell_id) AS n_cells,
       COUNT(*) FILTER (WHERE s.hotspot_class = 'hot99') AS hot99_cells,
       COALESCE(100.0 * COUNT(*) FILTER (WHERE s.hotspot_class = 'hot99') /
                NULLIF(COUNT(s.cell_id), 0), 0) AS pct_hot99
FROM wards AS w
LEFT JOIN grid_cells AS g ON g.ward_id = w.ward_id
LEFT JOIN cell_year_stats AS s ON s.cell_id = g.cell_id AND s.year = 2025
GROUP BY w.ward_id, w.ward_name
ORDER BY pct_hot99 DESC, w.ward_id
LIMIT 10;

-- Q2: significant 2025 heat cells with less than 10% tree cover and no park
-- within 1 km. Since the chronic-hotspot set is empty, use that year's hot95+
-- cells as the documented operational fallback.
-- Q2
SELECT g.cell_id, g.ward_id, s.mean_lst_c, s.pct_tree, s.hotspot_class,
       s.dist_park_m, ST_X(g.centroid) AS longitude,
       ST_Y(g.centroid) AS latitude
FROM grid_cells AS g
JOIN cell_year_stats AS s ON s.cell_id = g.cell_id AND s.year = 2025
WHERE s.hotspot_class IN ('hot95', 'hot99')
  AND s.pct_tree < 0.10
  AND NOT EXISTS (
      SELECT 1 FROM osm_parks AS p
      WHERE ST_DWithin(g.centroid_utm, p.geom_utm, 1000)
  )
ORDER BY s.mean_lst_c DESC, s.pct_tree, s.dist_park_m DESC;

-- Q3: nearest mapped park to a Bengaluru point; KNN ordering can use GiST.
-- Q3
SELECT osm_id, name, ST_Distance(
           geom_utm,
           ST_Transform(ST_SetSRID(ST_MakePoint(77.5946, 12.9716), 4326), 32643)
       ) AS distance_m
FROM osm_parks
ORDER BY geom_utm <-> ST_Transform(ST_SetSRID(ST_MakePoint(77.5946, 12.9716), 4326), 32643)
LIMIT 1;

-- Q4: built/tree composition within 500 m of chronic-hotspot centroids.
-- An empty result is expected for this run (strict chronic count = 0).
-- Q4
SELECT c.cell_id AS chronic_cell_id, COUNT(DISTINCT g.cell_id) AS nearby_cells,
       SUM(s.pct_built * g.cell_area_m2) / NULLIF(SUM(g.cell_area_m2), 0) AS mean_built_fraction,
       SUM(s.pct_tree * g.cell_area_m2) / NULLIF(SUM(g.cell_area_m2), 0) AS mean_tree_fraction
FROM chronic_hotspots AS c
JOIN grid_cells AS g ON ST_DWithin(c.centroid_utm, g.centroid_utm, 500)
JOIN cell_year_stats AS s ON s.cell_id = g.cell_id AND s.year = 2025
GROUP BY c.cell_id
ORDER BY nearby_cells DESC;
