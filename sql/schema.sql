-- Base relational constraints. Spatial indexes are created separately so that
-- scripts/51_index_benchmark.py can measure the before/after state.
ALTER TABLE wards
    ADD CONSTRAINT wards_pk PRIMARY KEY (ward_id);

ALTER TABLE grid_cells
    ADD CONSTRAINT grid_cells_pk PRIMARY KEY (cell_id),
    ADD CONSTRAINT grid_cells_ward_fk FOREIGN KEY (ward_id) REFERENCES wards(ward_id);

ALTER TABLE cell_year_stats
    ADD CONSTRAINT cell_year_stats_pk PRIMARY KEY (cell_id, year),
    ADD CONSTRAINT cell_year_stats_cell_fk FOREIGN KEY (cell_id) REFERENCES grid_cells(cell_id);

ALTER TABLE ward_year_stats
    ADD CONSTRAINT ward_year_stats_pk PRIMARY KEY (ward_id, year),
    ADD CONSTRAINT ward_year_stats_ward_fk FOREIGN KEY (ward_id) REFERENCES wards(ward_id);

ALTER TABLE chronic_hotspots
    ADD CONSTRAINT chronic_hotspots_pk PRIMARY KEY (cell_id),
    ADD CONSTRAINT chronic_hotspots_cell_fk FOREIGN KEY (cell_id) REFERENCES grid_cells(cell_id);

ALTER TABLE osm_parks ADD CONSTRAINT osm_parks_pk PRIMARY KEY (osm_id);
ALTER TABLE osm_water ADD CONSTRAINT osm_water_pk PRIMARY KEY (osm_id);
ALTER TABLE osm_roads ADD CONSTRAINT osm_roads_pk PRIMARY KEY (osm_id);
