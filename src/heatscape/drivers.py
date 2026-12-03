"""Spatially blocked model evaluation and VIF reduction helpers."""

from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm
from sklearn.model_selection import GroupKFold
from sklearn.metrics import mean_squared_error, r2_score


def reduce_vif(frame: pd.DataFrame, threshold: float = 10.0):
    """Iteratively remove the highest-VIF predictor until all remaining are stable."""
    active = list(frame.columns)
    history = []
    while len(active) > 1:
        x = frame[active].astype(float)
        design = sm.add_constant(x, has_constant="add")
        values = {}
        for index, name in enumerate(design.columns):
            if name == "const":
                continue
            try:
                from statsmodels.stats.outliers_influence import variance_inflation_factor
                values[name] = float(variance_inflation_factor(design.to_numpy(), index))
            except Exception:
                values[name] = float("inf")
        worst = max(values, key=values.get)
        for name, vif in values.items():
            history.append({"predictor": name, "vif": vif, "dropped": name == worst and vif > threshold})
        if values[worst] <= threshold:
            break
        if len(active) == 1:
            break
        active.remove(worst)
    return active, pd.DataFrame(history)


def spatial_groups(x: np.ndarray, y: np.ndarray, block_m: int = 5000) -> np.ndarray:
    """Assign cells to deterministic projected-coordinate blocks."""
    return np.asarray([f"{int(a // block_m)}_{int(b // block_m)}" for a, b in zip(x, y)])


def cross_validate(estimator, x: pd.DataFrame, y: pd.Series, groups: np.ndarray,
                   folds: int = 5):
    """Evaluate with GroupKFold; return fold metrics and out-of-fold predictions."""
    n_groups = len(np.unique(groups))
    n_splits = min(int(folds), n_groups)
    if n_splits < 2:
        raise ValueError("Spatial cross-validation requires at least two 5 km blocks")
    splitter = GroupKFold(n_splits=n_splits)
    predictions = np.full(len(y), np.nan)
    rows = []
    for fold, (train, test) in enumerate(splitter.split(x, y, groups), start=1):
        model = estimator()
        model.fit(x.iloc[train], y.iloc[train])
        pred = model.predict(x.iloc[test])
        predictions[test] = pred
        rows.append({"fold": fold, "n_train": len(train), "n_test": len(test),
                     "r2": float(r2_score(y.iloc[test], pred)),
                     "rmse_c": float(np.sqrt(mean_squared_error(y.iloc[test], pred)))})
    return pd.DataFrame(rows), predictions
