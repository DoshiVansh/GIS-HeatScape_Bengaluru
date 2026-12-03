"""Back-test and prepare illustrative cell-level 2035 land-cover scenarios."""

from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import joblib
import numpy as np
import pandas as pd
from scipy.ndimage import distance_transform_edt
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import cohen_kappa_score, roc_auc_score
from sklearn.model_selection import GroupKFold

from heatscape.config import ROOT, load_config
from heatscape.metrics import log_metric
from heatscape.scenario import allocate_built, expected_built_gain, markov


TABLES = ROOT / "results/tables"
VECTORS = ROOT / "data/processed/vectors"
CLASS_FRACS = ["pct_built", "pct_tree", "pct_vegetation", "pct_water", "pct_barren"]
SUITABILITY_FEATURES = ["slope_mean", "dist_to_built_m", "road_density", "dist_water_m", "ndvi_mean"]


def _read_inputs():
    grid = gpd.read_file(VECTORS / "grid_500m.gpkg", layer="grid")
    long = pd.read_csv(TABLES / "grid_features_long.csv")
    expected_years = sorted(long["year"].astype(int).unique())
    epochs = {year: long.loc[long["year"].astype(int) == year].copy()
              .sort_values("cell_id").reset_index(drop=True) for year in expected_years}
    grid = grid.sort_values("cell_id").reset_index(drop=True)
    if grid["cell_id"].tolist() != epochs[expected_years[0]]["cell_id"].tolist():
        raise ValueError("Grid GeoPackage and Phase 4 table cell IDs do not align")
    for year, frame in epochs.items():
        if frame["cell_id"].tolist() != grid["cell_id"].tolist():
            raise ValueError(f"Cell IDs do not align for {year}")
    return grid, epochs


def _classes(frame: pd.DataFrame) -> np.ndarray:
    return frame[CLASS_FRACS].to_numpy(dtype=float).argmax(axis=1) + 1


def _distance_to_built(grid: gpd.GeoDataFrame, classes: np.ndarray) -> np.ndarray:
    rows = grid["grid_row"].astype(int).to_numpy()
    cols = grid["grid_col"].astype(int).to_numpy()
    height, width = rows.max() + 1, cols.max() + 1
    built = np.zeros((height, width), dtype=bool)
    built[rows, cols] = classes == 1
    if not built.any():
        return np.full(len(grid), float(max(height, width)) * 500.0)
    dist = distance_transform_edt(~built) * 500.0
    return dist[rows, cols]


def _suitability_features(grid: gpd.GeoDataFrame, frame: pd.DataFrame,
                          classes: np.ndarray) -> pd.DataFrame:
    result = frame[[column for column in SUITABILITY_FEATURES if column != "dist_to_built_m"]].copy()
    result["dist_to_built_m"] = _distance_to_built(grid, classes)
    return result[SUITABILITY_FEATURES].astype(float)


def _fit_suitability(grid, from_frame, to_frame, source_classes, target_classes, seed):
    eligible = (source_classes != 1) & (source_classes != 4)
    y = ((target_classes == 1) & (source_classes != 1)).astype(int)
    x_all = _suitability_features(grid, from_frame, source_classes)
    x = x_all.loc[eligible].reset_index(drop=True)
    y_train = y[eligible]
    if np.unique(y_train).size != 2:
        raise ValueError("Suitability calibration needs both built-conversion and no-conversion cells")
    groups_all = np.asarray([
        f"{int(xcoord // 5000)}_{int(ycoord // 5000)}"
        for xcoord, ycoord in zip(from_frame["centroid_x"], from_frame["centroid_y"])
    ])
    groups = groups_all[eligible]
    n_splits = min(5, len(np.unique(groups)))
    aucs = []
    if n_splits >= 2:
        splitter = GroupKFold(n_splits=n_splits)
        for train, test in splitter.split(x, y_train, groups):
            if np.unique(y_train[train]).size < 2 or np.unique(y_train[test]).size < 2:
                continue
            estimator = RandomForestClassifier(
                n_estimators=200, max_features="sqrt", min_samples_leaf=2,
                class_weight="balanced_subsample", n_jobs=-1,
                random_state=seed,
            )
            estimator.fit(x.iloc[train], y_train[train])
            aucs.append(float(roc_auc_score(y_train[test], estimator.predict_proba(x.iloc[test])[:, 1])))
    model = RandomForestClassifier(
        n_estimators=300, max_features="sqrt", min_samples_leaf=2,
        class_weight="balanced_subsample", n_jobs=-1, random_state=seed,
    ).fit(x, y_train)
    return model, float(np.mean(aucs)) if aucs else float("nan"), eligible


def _forecast_gain(classes, matrix, suitability):
    counts = np.bincount(classes, minlength=6)[1:6]
    requested = expected_built_gain(matrix, counts)
    eligible = (classes != 1) & (classes != 4)
    allocated = allocate_built(suitability, eligible, requested)
    return allocated, requested, int(allocated.sum())


def _fom(predicted, actual, baseline):
    observed_change = actual & ~baseline
    predicted_change = predicted & ~baseline
    hits = int((observed_change & predicted_change).sum())
    misses = int((observed_change & ~predicted_change).sum())
    false_alarms = int((predicted_change & ~actual).sum())
    denom = hits + misses + false_alarms
    return (hits / denom if denom else 0.0), hits, misses, false_alarms


def _write_backtest(grid, data, values):
    layer = grid[["cell_id", "geometry"]].copy()
    for name, vector in values.items():
        layer[name] = vector
    out = VECTORS / "backtest_2025_cells.gpkg"
    layer.to_file(out, layer="backtest_2025", driver="GPKG")
    TABLES.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([data]).to_csv(TABLES / "backtest.csv", index=False)


def _fractions_from_built_changes(frame: pd.DataFrame, changed: np.ndarray) -> pd.DataFrame:
    result = frame[CLASS_FRACS].copy()
    result.loc[changed, :] = 0.0
    result.loc[changed, "pct_built"] = 1.0
    return result


def _green_conversion(bau_fractions: pd.DataFrame, grid: gpd.GeoDataFrame,
                      candidate: np.ndarray, tree_priority: np.ndarray,
                      heat_priority: np.ndarray,
                      fraction: float) -> pd.DataFrame:
    result = bau_fractions.copy()
    cell_area = grid["cell_area_m2"].to_numpy(dtype=float)
    built = result["pct_built"].to_numpy(dtype=float)
    target_area = float(fraction) * float(np.sum(cell_area[candidate] * built[candidate]))
    order = np.flatnonzero(candidate)
    # Lower existing canopy is prioritized; temperature breaks ties toward hotter sites.
    order = order[np.lexsort((-heat_priority[order], tree_priority[order]))]
    remaining = target_area
    for index in order:
        if remaining <= 0:
            break
        transferable = min(float(built[index]), remaining / cell_area[index])
        result.loc[index, "pct_built"] -= transferable
        result.loc[index, "pct_tree"] += transferable
        remaining -= transferable * cell_area[index]
    return result


def _class_conditional_index_means(frame: pd.DataFrame) -> dict[str, list[float]]:
    means = {}
    for index_name in ("ndvi_mean", "ndbi_mean", "mndwi_mean"):
        vals = frame[index_name].to_numpy(dtype=float)
        means[index_name] = []
        for class_col in CLASS_FRACS:
            weights = frame[class_col].to_numpy(dtype=float)
            means[index_name].append(float(np.average(vals, weights=weights)) if weights.sum() > 0
                                     else float(np.nanmean(vals)))
    return means


def _scenario_predictors(frame: pd.DataFrame, fractions: pd.DataFrame,
                         class_means: dict[str, list[float]]) -> pd.DataFrame:
    result = frame.copy()
    for column in CLASS_FRACS:
        result[column] = fractions[column].to_numpy()
    # Reconstruct epoch indices from the 2025 class-conditional means. This is a
    # coarse, ecological approximation because the original 30 m pixels are absent.
    for index_name in ("ndvi_mean", "ndbi_mean", "mndwi_mean"):
        result[index_name] = sum(
            fractions[col].to_numpy(dtype=float) * class_means[index_name][i]
            for i, col in enumerate(CLASS_FRACS)
        )
    return result


def _lst_delta(model, baseline: pd.DataFrame, scenario: pd.DataFrame, hot: np.ndarray):
    features = list(model.feature_names_in_)
    x0, x1 = baseline[features].astype(float), scenario[features].astype(float)
    x0_values, x1_values = x0.to_numpy(), x1.to_numpy()
    differences = np.stack([
        tree.predict(x1_values) - tree.predict(x0_values) for tree in model.estimators_
    ])
    mean_delta = differences.mean(axis=0)
    return (float(mean_delta.mean()), float(np.quantile(differences.mean(axis=1), 0.05)),
            float(np.quantile(differences.mean(axis=1), 0.95)),
            int(((mean_delta < -0.1) & hot).sum()))


def main() -> None:
    cfg = load_config()
    grid, epochs = _read_inputs()
    years = sorted(epochs)
    if not {2005, 2015, 2025}.issubset(years):
        raise SystemExit("Scenario modelling needs the 2005, 2015, and 2025 cell-year tables")
    model_path = ROOT / "results/models/rf_lst_driver.joblib"
    if not model_path.is_file():
        raise SystemExit("Missing Phase 4 RF model; run `make phase4-drivers` before Phase 5 scenario work")
    lst_model = joblib.load(model_path)
    seed = int(cfg.get("seed", 42))
    state = {year: _classes(epochs[year]) for year in (2005, 2015, 2025)}

    # Back-test: calibrate the Markov chain and cell suitability on 2005→2015,
    # allocate expected conversions in 2015, then compare with observed 2025.
    p_0515 = markov(state[2005], state[2015])
    suitability_0515, auc_0515, _ = _fit_suitability(
        grid, epochs[2005], epochs[2015], state[2005], state[2015], seed
    )
    x_2015 = _suitability_features(grid, epochs[2015], state[2015])
    score_2015 = suitability_0515.predict_proba(x_2015)[:, 1]
    backtest_mask, requested, allocated = _forecast_gain(state[2015], p_0515, score_2015)
    predicted_2025 = (state[2015] == 1) | backtest_mask
    actual_2025 = state[2025] == 1
    baseline_2015 = state[2015] == 1
    fom, hits, misses, false_alarms = _fom(predicted_2025, actual_2025, baseline_2015)
    kappa = float(cohen_kappa_score(actual_2025.astype(int), predicted_2025.astype(int)))
    random_foms = []
    eligible = (state[2015] != 1) & (state[2015] != 4)
    eligible_idx = np.flatnonzero(eligible)
    rng = np.random.default_rng(seed)
    for _ in range(100):
        random_map = baseline_2015.copy()
        n = min(allocated, len(eligible_idx))
        if n:
            random_map[rng.choice(eligible_idx, n, replace=False)] = True
        random_foms.append(_fom(random_map, actual_2025, baseline_2015)[0])
    random_fom = float(np.mean(random_foms))
    backtest_row = {
        "calibration": "2005-2015; apply to 2015-2025",
        "n_cells": len(grid), "expected_gain_cells": requested,
        "allocated_gain_cells": allocated, "observed_gain_cells": int((actual_2025 & ~baseline_2015).sum()),
        "spatial_cv_auc_suitability": auc_0515, "kappa": kappa, "fom": fom,
        "fom_random_mean_100": random_fom, "hits": hits, "misses": misses,
        "false_alarms": false_alarms, "scale_m": 500,
        "interpretation": "coarse-cell, proxy-LULC back-test; not pixel-scale validation",
    }
    _write_backtest(grid, backtest_row, {
        "lulc_2015": state[2015], "lulc_2025_actual": state[2025],
        "built_2025_predicted": predicted_2025.astype(np.uint8),
        "hit": (actual_2025 & predicted_2025 & ~baseline_2015).astype(np.uint8),
        "miss": (actual_2025 & ~predicted_2025 & ~baseline_2015).astype(np.uint8),
        "false_alarm": ((~actual_2025) & predicted_2025 & ~baseline_2015).astype(np.uint8),
    })

    # BAU forecast: use observed 2015→2025 Markov rates and a suitability RF
    # trained on that same interval, then place new built cells in 2025.
    p_1525 = markov(state[2015], state[2025])
    suitability_1525, auc_1525, _ = _fit_suitability(
        grid, epochs[2015], epochs[2025], state[2015], state[2025], seed + 1
    )
    x_2025 = _suitability_features(grid, epochs[2025], state[2025])
    score_2025 = suitability_1525.predict_proba(x_2025)[:, 1]
    bau_gain, expected_2035, allocated_2035 = _forecast_gain(state[2025], p_1525, score_2025)
    bau_classes = state[2025].copy()
    bau_classes[bau_gain] = 1
    bau_frac = _fractions_from_built_changes(epochs[2025], bau_gain)

    # The strict four-epoch chronic-hotspot set is empty. Use 2025 hot95+ cells
    # as the documented fallback so the green intervention is non-vacuous.
    hot_class = grid["hot_class_2025"].fillna("ns").astype(str).to_numpy()
    hotspot = np.isin(hot_class, ["hot95", "hot99"])
    if not hotspot.any():
        hotspot = np.isin(hot_class, ["hot90", "hot95", "hot99"])
    if not hotspot.any():
        hotspot = np.ones(len(grid), dtype=bool)
    candidate = hotspot & (bau_frac["pct_built"].to_numpy(dtype=float) > 0)
    priority_tree = epochs[2025]["pct_tree"].to_numpy(dtype=float)
    priority_lst = epochs[2025]["lst_mean"].to_numpy(dtype=float)

    class_means = _class_conditional_index_means(epochs[2025])
    baseline_features = _scenario_predictors(epochs[2025], epochs[2025][CLASS_FRACS], class_means)
    rows = []
    future_maps = {}
    requested_fractions = [0.0, *map(float, cfg["scenario"]["green_conversion_fractions"])]
    # Avoid emitting the configured zero twice; it is represented by the BAU row.
    requested_fractions = sorted(set(requested_fractions))
    for fraction in requested_fractions:
        if fraction == 0:
            fracs = bau_frac.copy()
            name = "bau"
        else:
            fracs = _green_conversion(bau_frac, grid, candidate, priority_tree,
                                      priority_lst, fraction)
            name = f"green_{int(round(fraction * 100)):02d}"
        scenario_features = _scenario_predictors(epochs[2025], fracs, class_means)
        mean_delta, p5, p95, cooler_hotspots = _lst_delta(
            lst_model, baseline_features, scenario_features, hotspot
        )
        area = grid["cell_area_m2"].to_numpy(dtype=float)
        built_km2 = float(np.sum(fracs["pct_built"].to_numpy() * area) / 1e6)
        tree_km2 = float(np.sum(fracs["pct_tree"].to_numpy() * area) / 1e6)
        rows.append({
            "scenario": name, "green_conversion_fraction": fraction,
            "built_km2": built_km2, "tree_km2": tree_km2,
            "mean_dLST_c": mean_delta, "p5_dLST_c": p5, "p95_dLST_c": p95,
            "hotspot_cells_dLST": cooler_hotspots,
            "spatial_cv_auc_suitability": auc_1525,
            "cv_rmse_context_c": float(json.loads((ROOT / "results/metrics.json").read_text())
                                        ["rf.cv_rmse_c"]["value"]),
            "scale_m": 500,
            "interpretation": "association model applied to cell-level scenario; not a physical forecast",
        })
        for col in CLASS_FRACS:
            future_maps[f"{col}_2035_{name}"] = fracs[col].to_numpy(dtype=float)

    out_csv = TABLES / "scenario_2035.csv"
    pd.DataFrame(rows).to_csv(out_csv, index=False)
    future = grid[["cell_id", "ward_id", "cell_area_m2", "geometry"]].copy()
    for column, values in future_maps.items():
        future[column] = values
    future.to_file(VECTORS / "scenario_2035_grid.gpkg", layer="scenario_2035", driver="GPKG")

    log_metric("scenario.backtest_kappa", kappa, "500 m majority class binary built/not-built")
    log_metric("scenario.backtest_fom", fom, "New-build change cells; 2005-2015 calibration applied to 2015-2025")
    log_metric("scenario.backtest_fom_random", random_fom, "Mean of 100 random allocations with same predicted count")
    log_metric("scenario.backtest_spatial_cv_auc", auc_0515, "Suitability RF spatial GroupKFold AUC")
    log_metric("scenario.expected_gain_cells_2035", expected_2035, "Markov expected built-cell conversions")
    log_metric("scenario.allocated_gain_cells_2035", allocated_2035, "500 m cell allocation, capped by eligible non-water cells")
    log_metric("scenario.lst_delta_bau_c", rows[requested_fractions.index(0.0)]["mean_dLST_c"],
               "Mean RF delta vs 2025 baseline; association, not physical simulation")
    green_row = next((row for row in rows if row["scenario"] != "bau"), rows[0])
    log_metric("scenario.lst_delta_green_c", green_row["mean_dLST_c"],
               "First configured green fraction; association, not physical simulation")
    print(f"Back-test: kappa={kappa:.3f}, FoM={fom:.3f}, random FoM={random_fom:.3f}; "
          f"suitability spatial AUC={auc_0515:.3f}")
    print(f"2035 Markov expected/allocated built cells: {expected_2035}/{allocated_2035}; "
          f"candidate green cells={int(candidate.sum())}, hotspot source cells={int(hotspot.sum())}")
    print(f"Wrote {out_csv} and {VECTORS / 'scenario_2035_grid.gpkg'}")


if __name__ == "__main__":
    main()
