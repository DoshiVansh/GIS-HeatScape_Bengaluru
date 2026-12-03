"""Validate generated Phase 4 tables and GeoPackages before closing Gate 4."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

from heatscape.config import ROOT, load_config


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"Phase 4 output validation failed: {message}")


def _has_layer(path: Path, layer: str) -> bool:
    if not path.is_file():
        return False
    with sqlite3.connect(path) as connection:
        return connection.execute(
            "SELECT 1 FROM gpkg_contents WHERE table_name = ?", (layer,)
        ).fetchone() is not None


def main() -> None:
    cfg = load_config()
    years = [int(year) for year in cfg["epochs"]]
    vectors = ROOT / "data/processed/vectors"
    tables = ROOT / "results/tables"
    features_path = tables / "grid_features_long.csv"
    require(features_path.is_file(), "missing grid_features_long.csv")
    features = pd.read_csv(features_path)
    require(len(features) > 0, "grid feature table is empty")
    require(set(features["year"].astype(int)) == set(years), "grid feature epochs do not match config")
    require(not features.duplicated(["cell_id", "year"]).any(), "duplicate cell/year rows")
    cell_counts = features.groupby("year")["cell_id"].nunique()
    require(cell_counts.nunique() == 1, "epoch grids have different cell counts")
    expected_cells = int(cell_counts.iloc[0])
    required_grid_columns = {
        "lst_mean", "lst_std", "valid_frac", "ndvi_mean", "ndbi_mean", "mndwi_mean",
        "pct_built", "pct_tree", "pct_vegetation", "pct_water", "pct_barren",
        "elev_mean", "slope_mean", "pop_density", "road_density", "dist_water_m",
        "dist_park_m", "ward_id", "centroid_x", "centroid_y",
    }
    require(required_grid_columns.issubset(features.columns), "grid feature table is missing required fields")
    require(features["lst_mean"].between(0, 70).all(), "LST means outside 0–70 °C")
    require(features["valid_frac"].between(float(cfg["lst"]["min_valid_fraction_cell"]), 1).all(),
            "valid fractions outside configured range")
    class_columns = ["pct_built", "pct_tree", "pct_vegetation", "pct_water", "pct_barren"]
    class_sum = features[class_columns].sum(axis=1)
    require(np.isfinite(class_sum).all() and (class_sum.sub(1).abs() <= 0.01).all(),
            "land-cover class fractions do not sum to one")
    require(features[["road_density", "dist_water_m", "dist_park_m"]].notna().all().all(),
            "OSM feature values are missing")

    grid_path = vectors / "grid_500m.gpkg"
    require(_has_layer(grid_path, "grid"), "grid_500m.gpkg layer is missing")
    grid = gpd.read_file(grid_path, layer="grid")
    require(len(grid) == expected_cells and grid["cell_id"].is_unique, "grid GeoPackage count/IDs mismatch")
    require(grid.crs is not None and grid.crs.to_epsg() == 32643, "grid GeoPackage is not EPSG:32643")

    hotspot_path = tables / "hotspot_summary.csv"
    require(hotspot_path.is_file(), "hotspot_summary.csv is missing")
    hotspots = pd.read_csv(hotspot_path)
    require(set(hotspots["year"].astype(int)) == set(years), "hotspot summary epoch mismatch")
    require(hotspots["moran_p_sim"].between(0, 0.05).all(), "Moran's I is not significant in every epoch")
    require(_has_layer(vectors / "chronic_hotspots.gpkg", "chronic_hotspots"),
            "chronic hotspot GeoPackage layer is missing")

    driver_cv_path = tables / "driver_cv.csv"
    vif_path = tables / "vif.csv"
    shap_path = tables / "shap_importance.csv"
    model_path = ROOT / "results/models/rf_lst_driver.joblib"
    require(all(path.is_file() for path in (driver_cv_path, vif_path, shap_path, model_path)),
            "driver model output is incomplete")
    driver_cv = pd.read_csv(driver_cv_path)
    require(set(driver_cv["model"]) == {"OLS", "RandomForest"}, "driver CV must report OLS and RF")
    require(driver_cv.groupby("model").size().min() >= 2, "too few spatial CV folds")
    require(np.isfinite(driver_cv[["r2", "rmse_c"]].to_numpy()).all(), "non-finite CV metrics")
    require(len(pd.read_csv(shap_path)) > 0, "SHAP importance table is empty")

    hvi_path = vectors / "wards_hvi.gpkg"
    require(_has_layer(hvi_path, "wards_hvi"), "wards_hvi.gpkg layer is missing")
    wards = gpd.read_file(hvi_path, layer="wards_hvi")
    expected_wards = int(cfg["wards"]["expected_count"])
    require(len(wards) == expected_wards and wards["ward_id"].is_unique,
            f"expected {expected_wards} unique ward rows")
    require(wards["hvi"].between(0, 1).all(), "HVI values outside [0,1]")
    require(sorted(wards["rank"].astype(int)) == list(range(1, expected_wards + 1)),
            "baseline HVI ranks are not a complete unique sequence")
    top10_path, sensitivity_path = tables / "hvi_top10.csv", tables / "hvi_sensitivity.csv"
    require(top10_path.is_file() and sensitivity_path.is_file(), "HVI tables are missing")
    top10, sensitivity = pd.read_csv(top10_path), pd.read_csv(sensitivity_path)
    require(len(top10) == 10 and top10["ward_id"].is_unique, "HVI top-10 table is invalid")
    require(len(sensitivity) == 3 and sensitivity["spearman_rho"].between(-1, 1).all(),
            "HVI sensitivity table is invalid")

    metrics = json.loads((ROOT / "results/metrics.json").read_text(encoding="utf-8"))
    required_metrics = [*(f"moran.I.{year}" for year in years), "ols.cv_r2", "rf.cv_r2",
                        "hvi.top10_wards", "hvi.n_wards"]
    require(all(key in metrics for key in required_metrics), "required Phase 4 metrics are missing")
    notes = (tables / "phase4_notes.md").read_text(encoding="utf-8").lower()
    require("provisional" in notes and "causal" in notes,
            "Phase 4 notes must retain proxy/causality caveats")
    print(f"Phase 4 output validation passed: {len(features)} cell-year rows, "
          f"{expected_cells} grid cells, {expected_wards} wards; metrics and caveats present.")


if __name__ == "__main__":
    main()
