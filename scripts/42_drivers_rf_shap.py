"""Fit VIF-screened OLS and spatially cross-validated RF models for 2025 LST."""

from __future__ import annotations

import argparse

import joblib
import numpy as np
import pandas as pd
import shap
from sklearn.ensemble import RandomForestRegressor
from statsmodels.api import OLS, add_constant

from heatscape.config import ROOT, load_config
from heatscape.drivers import cross_validate, reduce_vif, spatial_groups
from heatscape.metrics import log_metric

PREDICTORS = ["ndvi_mean", "ndbi_mean", "mndwi_mean", "pct_built", "pct_tree",
              "pct_water", "elev_mean", "slope_mean", "road_density",
              "dist_water_m", "dist_park_m", "pop_density"]
TABLES = ROOT / "results/tables"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, help="Response epoch; defaults to drivers.response_year")
    args = parser.parse_args()
    cfg = load_config()
    year = int(args.year or cfg["drivers"]["response_year"])
    path = TABLES / "grid_features_long.csv"
    if not path.is_file():
        raise SystemExit("Missing grid_features_long.csv; run scripts/40_build_grid_features.py first")
    frame = pd.read_csv(path)
    frame = frame.loc[frame["year"] == year].copy()
    response = "lst_mean"
    response_predictors = [name for name in PREDICTORS if name in frame.columns]
    missing = sorted(set(PREDICTORS) - set(response_predictors))
    if missing:
        raise SystemExit(f"Missing driver fields: {missing}")
    required = [response, "centroid_x", "centroid_y", *PREDICTORS]
    missing_rows = int(frame[required].isna().any(axis=1).sum())
    frame = frame.dropna(subset=required).copy()
    # Land-cover fields named pct_* are proportions on [0, 1]; omit mostly-water cells.
    if "pct_water" in frame:
        frame = frame.loc[frame["pct_water"] <= 0.5].copy()
    if len(frame) < 30:
        raise SystemExit(f"Only {len(frame)} complete non-water-dominated cells remain for modelling")

    predictors = frame[PREDICTORS].astype(float)
    # Impute no data silently: rows with missing values were removed above.
    selected, vif = reduce_vif(predictors, float(cfg["drivers"]["vif_threshold"]))
    TABLES.mkdir(parents=True, exist_ok=True)
    vif.to_csv(TABLES / "vif.csv", index=False)
    groups = spatial_groups(frame["centroid_x"].to_numpy(), frame["centroid_y"].to_numpy())
    y = frame[response].astype(float).reset_index(drop=True)
    predictors = predictors.reset_index(drop=True)

    def ols_factory():
        return _OLSRegressor()

    ols_cv, _ = cross_validate(ols_factory, predictors[selected], y, groups,
                               int(cfg["drivers"]["cv_folds"]))
    ols_cv.insert(0, "model", "OLS")
    ols_model = OLS(y, add_constant(predictors[selected], has_constant="add")).fit()

    def rf_factory():
        return RandomForestRegressor(
            n_estimators=int(cfg["drivers"]["rf_trees"]), random_state=int(cfg["seed"]),
            n_jobs=-1, min_samples_leaf=2,
        )

    rf_cv, _ = cross_validate(rf_factory, predictors, y, groups,
                              int(cfg["drivers"]["cv_folds"]))
    rf_cv.insert(0, "model", "RandomForest")
    pd.concat([ols_cv, rf_cv], ignore_index=True).to_csv(TABLES / "driver_cv.csv", index=False)

    final_rf = rf_factory().fit(predictors, y)
    sample_n = min(int(cfg["drivers"]["shap_sample"]), len(predictors))
    sample = predictors.sample(n=sample_n, random_state=int(cfg["seed"]))
    explainer = shap.TreeExplainer(final_rf)
    shap_values = explainer(sample)
    values = np.asarray(shap_values.values)
    importance = pd.DataFrame({"feature": predictors.columns,
                               "mean_abs_shap": np.abs(values).mean(axis=0)})
    importance = importance.sort_values("mean_abs_shap", ascending=False)
    importance.to_csv(TABLES / "shap_importance.csv", index=False)
    joblib.dump(final_rf, ROOT / "results/models/rf_lst_driver.joblib")

    ols_r2 = float(ols_cv["r2"].mean())
    ols_rmse = float(ols_cv["rmse_c"].mean())
    rf_r2 = float(rf_cv["r2"].mean())
    rf_rmse = float(rf_cv["rmse_c"].mean())
    ols_adjusted = float(ols_model.rsquared_adj)
    for key, value, note in (
        ("ols.cv_r2", ols_r2, "GroupKFold by 5 km blocks"),
        ("ols.cv_rmse_c", ols_rmse, "Mean fold RMSE in degrees Celsius"),
        ("ols.adjusted_r2", ols_adjusted, f"VIF-reduced predictors: {selected}"),
        ("rf.cv_r2", rf_r2, "GroupKFold by 5 km blocks; non-water-dominated 2025 cells"),
        ("rf.cv_rmse_c", rf_rmse, "Mean fold RMSE in degrees Celsius"),
        ("shap.top5", importance.head(5)["feature"].tolist(), "Mean absolute TreeSHAP; associations, not causal effects"),
        ("drivers.n_cells", len(frame), f"Dropped {missing_rows} rows for missing inputs before water filter"),
    ):
        log_metric(key, value, note)
    print(f"OLS spatial CV: R2={ols_r2:.3f}, RMSE={ols_rmse:.2f} °C; adjusted R2={ols_adjusted:.3f}")
    print(f"RF spatial CV: R2={rf_r2:.3f}, RMSE={rf_rmse:.2f} °C")
    print("Top SHAP features: " + ", ".join(importance.head(5)["feature"].tolist()))
    print(f"Saved VIF, CV and SHAP tables plus {ROOT / 'results/models/rf_lst_driver.joblib'}")


class _OLSRegressor:
    """Small sklearn-compatible adapter for statsmodels OLS cross-validation."""

    def fit(self, x, y):
        self.model = OLS(y, add_constant(x, has_constant="add")).fit()
        self.columns = list(x.columns)
        return self

    def predict(self, x):
        return self.model.predict(add_constant(x[self.columns], has_constant="add"))


if __name__ == "__main__":
    main()
