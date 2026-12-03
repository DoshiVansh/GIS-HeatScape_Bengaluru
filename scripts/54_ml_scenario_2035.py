"""Create an illustrative 2035 LST scenario using historical LULC change + the 2025 RF.

This is a land-cover what-if, not a climate forecast. Historical majority-class
transitions (1995-2005, 2005-2015, 2015-2025) set the expected growth count and
the suitability model's candidate ranking. The Phase 4 2025 LST random forest
estimates the temperature response to those feature changes. Future climate,
weather, population, and urban form beyond the LULC intervention are held fixed.
"""

from __future__ import annotations

import argparse
import tempfile
import zipfile
from pathlib import Path

import geopandas as gpd
import joblib
import numpy as np
import pandas as pd
from scipy.ndimage import distance_transform_edt
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold

from heatscape.config import ROOT, load_config
from heatscape.scenario import allocate_built, expected_built_gain, transition_matrix


TABLES = ROOT / "results/tables"
VECTORS = ROOT / "data/processed/vectors"
YEARS = (1995, 2005, 2015, 2025)
CLASS_FRACS = ["pct_built", "pct_tree", "pct_vegetation", "pct_water", "pct_barren"]
SUITABILITY_FEATURES = ["slope_mean", "dist_to_built_m", "road_density", "dist_water_m", "ndvi_mean"]
GREEN_FRACTIONS = (0.05, 0.10, 0.20)


def _read_inputs():
    grid = gpd.read_file(VECTORS / "grid_500m.gpkg", layer="grid")
    grid = grid.sort_values("cell_id").reset_index(drop=True)
    annual = pd.read_csv(TABLES / "grid_features_long.csv")
    epochs = {
        year: annual.loc[annual["year"].astype(int) == year]
        .sort_values("cell_id").reset_index(drop=True)
        for year in YEARS
    }
    for year, frame in epochs.items():
        if frame["cell_id"].tolist() != grid["cell_id"].tolist():
            raise ValueError(f"Cell IDs do not align for {year}")
    required = set(CLASS_FRACS + ["lst_mean", "ndvi_mean", "ndbi_mean", "mndwi_mean"])
    missing = sorted(required - set(epochs[2025].columns))
    if missing:
        raise ValueError(f"Missing scenario fields: {missing}")
    return grid, epochs


def _classes(frame: pd.DataFrame) -> np.ndarray:
    values = frame[CLASS_FRACS].to_numpy(dtype=float)
    if not np.isfinite(values).all():
        raise ValueError("Class fractions contain missing/non-finite values")
    return values.argmax(axis=1) + 1


def _dist_to_built(grid: gpd.GeoDataFrame, classes: np.ndarray) -> np.ndarray:
    rows = grid["grid_row"].astype(int).to_numpy()
    cols = grid["grid_col"].astype(int).to_numpy()
    built = np.zeros((rows.max() + 1, cols.max() + 1), dtype=bool)
    built[rows, cols] = classes == 1
    if not built.any():
        return np.full(len(grid), float(max(built.shape)) * 500.0)
    return distance_transform_edt(~built)[rows, cols] * 500.0


def _suitability_x(grid: gpd.GeoDataFrame, frame: pd.DataFrame,
                   classes: np.ndarray) -> pd.DataFrame:
    result = frame[["slope_mean", "road_density", "dist_water_m", "ndvi_mean"]].copy()
    result["dist_to_built_m"] = _dist_to_built(grid, classes)
    return result[SUITABILITY_FEATURES].astype(float)


def _spatial_groups(frame: pd.DataFrame) -> np.ndarray:
    x = np.floor(frame["centroid_x"].to_numpy(dtype=float) / 5000).astype(int)
    y = np.floor(frame["centroid_y"].to_numpy(dtype=float) / 5000).astype(int)
    return np.asarray([f"{a}_{b}" for a, b in zip(x, y)])


def _transition_counts(states: dict[int, np.ndarray], pairs) -> np.ndarray:
    counts = np.zeros((5, 5), dtype=np.int64)
    for first, second in pairs:
        counts += transition_matrix(states[first], states[second])
    return counts


def _expected_gain(counts: np.ndarray, state: np.ndarray) -> int:
    row_totals = counts.sum(axis=1, keepdims=True)
    probs = np.divide(counts, row_totals, out=np.zeros_like(counts, dtype=float),
                      where=row_totals > 0)
    empty = np.flatnonzero(row_totals[:, 0] == 0)
    probs[empty, empty] = 1.0
    class_counts = np.bincount(state, minlength=6)[1:6]
    return expected_built_gain(probs, class_counts)


def _fit_growth_model(grid: gpd.GeoDataFrame, epochs: dict[int, pd.DataFrame],
                      states: dict[int, np.ndarray], pairs, seed: int):
    xs, ys, groups = [], [], []
    for source, target in pairs:
        x = _suitability_x(grid, epochs[source], states[source])
        eligible = (states[source] != 1) & (states[source] != 4)
        y = ((states[target] == 1) & (states[source] != 1)).astype(np.uint8)
        xs.append(x.loc[eligible].reset_index(drop=True))
        ys.append(y[eligible])
        groups.append(_spatial_groups(epochs[source]).astype(object)[eligible])
    x = pd.concat(xs, ignore_index=True)
    y = np.concatenate(ys)
    group = np.concatenate(groups)
    if np.unique(y).size < 2:
        raise ValueError("Historical transitions do not contain both change classes")

    splitter = GroupKFold(n_splits=min(5, len(np.unique(group))))
    fold_auc = []
    for train, test in splitter.split(x, y, group):
        if np.unique(y[train]).size < 2 or np.unique(y[test]).size < 2:
            continue
        model = RandomForestClassifier(
            n_estimators=200, max_features="sqrt", min_samples_leaf=2,
            class_weight="balanced_subsample", n_jobs=-1, random_state=seed,
        ).fit(x.iloc[train], y[train])
        fold_auc.append(float(roc_auc_score(y[test], model.predict_proba(x.iloc[test])[:, 1])))
    final_model = RandomForestClassifier(
        n_estimators=300, max_features="sqrt", min_samples_leaf=2,
        class_weight="balanced_subsample", n_jobs=-1, random_state=seed,
    ).fit(x, y)
    return final_model, float(np.mean(fold_auc)) if fold_auc else float("nan")


def _allocate_built(state: np.ndarray, expected: int, scores: np.ndarray) -> np.ndarray:
    eligible = (state != 1) & (state != 4)
    return allocate_built(scores, eligible, expected)


def _built_fractions(frame: pd.DataFrame, changed: np.ndarray) -> pd.DataFrame:
    fractions = frame[CLASS_FRACS].copy().reset_index(drop=True)
    fractions.loc[changed, :] = 0.0
    fractions.loc[changed, "pct_built"] = 1.0
    return fractions


def _area_weighted_mean(values: np.ndarray, area: np.ndarray, valid: np.ndarray) -> float:
    keep = valid & np.isfinite(values) & np.isfinite(area) & (area > 0)
    return float(np.average(values[keep], weights=area[keep]))


def _class_index_means(frame: pd.DataFrame) -> dict[str, list[float]]:
    means = {}
    for feature in ("ndvi_mean", "ndbi_mean", "mndwi_mean"):
        vals = frame[feature].to_numpy(dtype=float)
        means[feature] = []
        for column in CLASS_FRACS:
            weights = frame[column].to_numpy(dtype=float)
            means[feature].append(float(np.average(vals, weights=weights)) if weights.sum() else 0.0)
    return means


def _scenario_features(base: pd.DataFrame, fractions: pd.DataFrame,
                       class_means: dict[str, list[float]]) -> pd.DataFrame:
    result = base.copy()
    for column in CLASS_FRACS:
        result[column] = fractions[column].to_numpy(dtype=float)
    for feature, means in class_means.items():
        result[feature] = sum(
            fractions[column].to_numpy(dtype=float) * means[index]
            for index, column in enumerate(CLASS_FRACS)
        )
    return result


def _priority_mask(base: pd.DataFrame, future: pd.DataFrame) -> np.ndarray:
    built_now = base["pct_built"].to_numpy(dtype=float) > 0
    built_lst = base.loc[built_now, "lst_mean"].to_numpy(dtype=float)
    built_tree = base.loc[built_now, "pct_tree"].to_numpy(dtype=float)
    heat_cut = float(np.quantile(built_lst, 0.75))
    tree_cut = float(np.quantile(built_tree, 0.50))
    return (
        (future["pct_built"].to_numpy(dtype=float) > 0)
        & (base["lst_mean"].to_numpy(dtype=float) >= heat_cut)
        & (base["pct_tree"].to_numpy(dtype=float) <= tree_cut)
    )


def _green_conversion(fractions: pd.DataFrame, grid: gpd.GeoDataFrame,
                      candidates: np.ndarray, heat: np.ndarray,
                      tree: np.ndarray, amount: float) -> tuple[pd.DataFrame, float]:
    result = fractions.copy()
    area = grid["cell_area_m2"].to_numpy(dtype=float)
    built = result["pct_built"].to_numpy(dtype=float)
    target = float(amount) * float(np.sum(area[candidates] * built[candidates]))
    eligible = np.flatnonzero(candidates)
    order = eligible[np.lexsort((-heat[eligible], tree[eligible]))]
    remaining = target
    for index in order:
        if remaining <= 1e-7:
            break
        converted = min(float(built[index]), remaining / area[index])
        result.loc[index, "pct_built"] -= converted
        result.loc[index, "pct_tree"] += converted
        remaining -= converted * area[index]
    return result, target / 1_000_000


def _spatial_stats(values: np.ndarray, area: np.ndarray, valid: np.ndarray) -> tuple[float, float, float]:
    keep = valid & np.isfinite(values) & (area > 0)
    return (
        _area_weighted_mean(values, area, keep),
        float(np.quantile(values[keep], 0.05)),
        float(np.quantile(values[keep], 0.95)),
    )


def _export_gee_shapefile(grid: gpd.GeoDataFrame, out_base: Path, properties: dict[str, np.ndarray]) -> Path:
    """Write a WGS84 Shapefile ZIP for the Earth Engine table uploader."""
    out_base.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="heatscape_scenario_") as tmp:
        tmp_path = Path(tmp)
        frame = grid[["cell_id", "geometry"]].to_crs("EPSG:4326").copy()
        for name, values in properties.items():
            # Shapefile field names are limited to 10 characters.
            frame[name[:10]] = np.asarray(values, dtype=float)
        shp = tmp_path / "scenario_ml_2035.shp"
        frame.to_file(shp, driver="ESRI Shapefile", index=False)
        zip_path = out_base.with_suffix(".zip")
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for sidecar in tmp_path.glob("scenario_ml_2035.*"):
                archive.write(sidecar, sidecar.name)
    return zip_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--green-fractions", type=float, nargs="+", default=list(GREEN_FRACTIONS),
                        help="Share of built cover converted in hottest low-tree built cells")
    args = parser.parse_args()
    if any(value <= 0 or value > 1 for value in args.green_fractions):
        parser.error("Green fractions must be greater than 0 and at most 1")

    cfg = load_config()
    grid, epochs = _read_inputs()
    states = {year: _classes(epochs[year]) for year in YEARS}
    pairs = list(zip(YEARS[:-1], YEARS[1:]))
    seed = int(cfg["seed"])

    model_path = ROOT / "results/models/rf_lst_driver.joblib"
    if not model_path.is_file():
        raise SystemExit("Missing 2025 LST RF; run `make phase4-drivers` first")
    lst_model = joblib.load(model_path)
    rf_features = list(lst_model.feature_names_in_)

    # First test one-decade land-cover allocation using only the two earlier
    # transitions. Existing Phase 5 back-test metrics remain the stronger
    # published location check; this adds an explicit pooled-history scenario.
    backtest_pairs = pairs[:2]
    backtest_counts = _transition_counts(states, backtest_pairs)
    backtest_growth_model, backtest_auc = _fit_growth_model(
        grid, epochs, states, backtest_pairs, seed
    )
    backtest_state = states[2015]
    backtest_n = _expected_gain(backtest_counts, backtest_state)
    backtest_scores = backtest_growth_model.predict_proba(
        _suitability_x(grid, epochs[2015], backtest_state)
    )[:, 1]
    backtest_alloc = _allocate_built(backtest_state, backtest_n, backtest_scores)
    observed_growth = (states[2025] == 1) & (backtest_state != 1)
    predicted_growth = backtest_alloc
    hits = int((observed_growth & predicted_growth).sum())
    misses = int((observed_growth & ~predicted_growth).sum())
    false_alarms = int((predicted_growth & ~observed_growth).sum())
    fom_denom = hits + misses + false_alarms
    backtest_fom = hits / fom_denom if fom_denom else 0.0

    # Final 2035 growth uses transition counts and suitability examples from all
    # three observed decades, then applies them once to the 2025 cell map.
    historical_counts = _transition_counts(states, pairs)
    growth_model, growth_auc = _fit_growth_model(grid, epochs, states, pairs, seed + 1)
    state_2025 = states[2025]
    expected_cells = _expected_gain(historical_counts, state_2025)
    growth_scores = growth_model.predict_proba(
        _suitability_x(grid, epochs[2025], state_2025)
    )[:, 1]
    new_built = _allocate_built(state_2025, expected_cells, growth_scores)
    bau_fractions = _built_fractions(epochs[2025], new_built)

    candidates = _priority_mask(epochs[2025], bau_fractions)
    if not candidates.any():
        raise ValueError("No built cells meet the high-heat/low-tree greening priority rule")
    heat = epochs[2025]["lst_mean"].to_numpy(dtype=float)
    tree = epochs[2025]["pct_tree"].to_numpy(dtype=float)
    class_means = _class_index_means(epochs[2025])
    baseline_features = _scenario_features(
        epochs[2025], epochs[2025][CLASS_FRACS], class_means
    )
    x_baseline = baseline_features[rf_features].astype(float)
    valid = (epochs[2025]["pct_water"].to_numpy(dtype=float) <= 0.5)
    baseline_prediction = lst_model.predict(x_baseline)
    area = grid["cell_area_m2"].to_numpy(dtype=float)
    observed_2025 = epochs[2025]["lst_mean"].to_numpy(dtype=float)
    base_mean = _area_weighted_mean(observed_2025, area, valid)

    scenario_fractions: dict[str, pd.DataFrame] = {"bau": bau_fractions}
    target_areas = {"bau": 0.0}
    for fraction in sorted(set(args.green_fractions)):
        suffix = f"g{int(round(fraction * 100)):02d}"
        scenario_fractions[suffix], target_areas[suffix] = _green_conversion(
            bau_fractions, grid, candidates, heat, tree, fraction
        )

    map_values: dict[str, np.ndarray] = {}
    rows = []
    valid_observed = valid & np.isfinite(observed_2025)
    for name, fractions in scenario_fractions.items():
        features = _scenario_features(epochs[2025], fractions, class_means)
        prediction = lst_model.predict(features[rf_features].astype(float))
        # Anchor the modelled change to the observed 2025 cell LST so scenario
        # maps preserve the measured baseline level while changing by RF delta.
        scenario_lst = observed_2025 + prediction - baseline_prediction
        scenario_lst[~valid_observed] = np.nan
        mean, p5, p95 = _spatial_stats(scenario_lst, area, valid_observed)
        built_km2 = float(np.sum(fractions["pct_built"].to_numpy() * area) / 1e6)
        tree_km2 = float(np.sum(fractions["pct_tree"].to_numpy() * area) / 1e6)
        delta = mean - base_mean
        map_values[f"lst2035_{name}"] = scenario_lst
        map_values[f"d2035_{name}"] = scenario_lst - observed_2025
        rows.append({
            "scenario": name,
            "year": 2035,
            "built_km2": built_km2,
            "tree_km2": tree_km2,
            "green_target_km2": target_areas[name],
            "mean_lst_c": mean,
            "delta_vs_2025_c": delta,
            "spatial_p5_lst_c": p5,
            "spatial_p95_lst_c": p95,
            "cells_mapped": int(valid_observed.sum()),
            "historical_transition_intervals": "1995-2005;2005-2015;2015-2025",
            "land_cover_growth_cells": int(expected_cells),
            "growth_spatial_cv_auc": growth_auc,
            "temperature_model": "Phase 4 2025 Random Forest; 0.72 C spatial-CV RMSE",
            "interpretation": "Illustrative LULC scenario; 2025 climate/population/static context held fixed; not a physical forecast",
        })

    summary = pd.DataFrame(rows)
    TABLES.mkdir(parents=True, exist_ok=True)
    summary_path = TABLES / "ml_scenario_2035.csv"
    summary.to_csv(summary_path, index=False)

    backtest = pd.DataFrame([{
        "calibration_intervals": "1995-2005;2005-2015",
        "prediction_interval": "2015-2025",
        "expected_new_built_cells": backtest_n,
        "observed_new_built_cells": int(observed_growth.sum()),
        "hits": hits, "misses": misses, "false_alarms": false_alarms,
        "figure_of_merit": backtest_fom,
        "pooled_suitability_spatial_cv_auc": backtest_auc,
        "interpretation": "Proxy-majority-class back-test; spatial location skill is exploratory",
    }])
    backtest_path = TABLES / "ml_scenario_backtest.csv"
    backtest.to_csv(backtest_path, index=False)

    out = grid[["cell_id", "ward_id", "cell_area_m2", "geometry"]].copy()
    for name, values in map_values.items():
        out[name] = values
    gpkg_path = VECTORS / "scenario_ml_2035_grid.gpkg"
    if gpkg_path.exists():
        gpkg_path.unlink()
    out.to_file(gpkg_path, layer="scenario_ml_2035", driver="GPKG", index=False)

    gee_properties = {
        "bau_c": map_values["lst2035_bau"],
        "green5_c": map_values["lst2035_g05"],
        "green10_c": map_values["lst2035_g10"],
        "green20_c": map_values["lst2035_g20"],
    }
    gee_zip = _export_gee_shapefile(
        grid, VECTORS / "scenario_ml_2035_gee", gee_properties
    )
    print(f"Historical-transition suitability spatial CV AUC: {growth_auc:.3f}")
    print(f"2035 Markov/suitability growth: {expected_cells} new built cells; "
          f"priority cells for greening: {int(candidates.sum())}; "
          f"candidate built area: {sum(area[candidates] * bau_fractions.loc[candidates, 'pct_built'].to_numpy()) / 1e6:.2f} km²")
    for row in summary.itertuples():
        print(f"{row.scenario}: mean {row.mean_lst_c:.2f} °C, "
              f"change vs 2025 {row.delta_vs_2025_c:+.3f} °C, "
              f"spatial p5-p95 {row.spatial_p5_lst_c:.2f}-{row.spatial_p95_lst_c:.2f} °C, "
              f"tree area {row.tree_km2:.2f} km²")
    print(f"Back-test 2015-2025 FoM={backtest_fom:.3f}; "
          f"hits/misses/false alarms={hits}/{misses}/{false_alarms}")
    print(f"Wrote {summary_path}, {backtest_path}, {gpkg_path}, and {gee_zip}")
    print("Upload the Shapefile ZIP to the Earth Engine table asset configured in the dashboard.")


if __name__ == "__main__":
    main()
