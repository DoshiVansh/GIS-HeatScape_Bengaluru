"""Phase 5 scenario-helper and generated-output checks."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from heatscape.scenario import (
    allocate_built,
    expected_built_gain,
    markov,
    transition_matrix,
)

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "results/tables"


def test_transition_matrix_counts_valid_class_changes():
    matrix = transition_matrix([1, 2, 2, 5, 0], [2, 1, 3, 5, 1])

    assert matrix.shape == (5, 5)
    assert matrix.sum() == 4
    assert matrix[0, 1] == 1
    assert matrix[1, 0] == 1
    assert matrix[1, 2] == 1
    assert matrix[4, 4] == 1


def test_transition_matrix_rejects_misaligned_inputs():
    with pytest.raises(ValueError, match="same-length"):
        transition_matrix([1, 2], [1])
    with pytest.raises(ValueError, match="one-dimensional"):
        transition_matrix([[1, 2]], [[1, 2]])


def test_markov_normalizes_observed_rows_and_keeps_empty_classes_static():
    probabilities = markov([1, 1, 2, 2, 3], [1, 2, 1, 2, 3])

    np.testing.assert_allclose(probabilities.sum(axis=1), np.ones(5))
    np.testing.assert_allclose(probabilities[0], [0.5, 0.5, 0, 0, 0])
    np.testing.assert_allclose(probabilities[1], [0.5, 0.5, 0, 0, 0])
    np.testing.assert_allclose(probabilities[2], [0, 0, 1, 0, 0])
    np.testing.assert_allclose(probabilities[3], [0, 0, 0, 1, 0])
    np.testing.assert_allclose(probabilities[4], [0, 0, 0, 0, 1])


def test_expected_built_gain_and_probability_validation():
    probabilities = np.eye(5)
    probabilities[1] = [0.2, 0.8, 0, 0, 0]
    probabilities[2] = [0.1, 0, 0.9, 0, 0]
    counts = [10, 10, 10, 0, 0]

    assert expected_built_gain(probabilities, counts) == 3
    with pytest.raises(ValueError, match="5×5"):
        expected_built_gain(np.eye(4), counts)
    invalid = probabilities.copy()
    invalid[1] = [0.2, 0.2, 0, 0, 0]
    with pytest.raises(ValueError, match="summing to one"):
        expected_built_gain(invalid, counts)


def test_allocate_built_selects_only_highest_scoring_eligible_cells():
    score = np.array([0.99, 0.2, 0.8, 0.95, 0.7])
    eligible = np.array([False, True, True, True, False])

    selected = allocate_built(score, eligible, 2)
    np.testing.assert_array_equal(selected, [False, False, True, True, False])
    assert selected.dtype == bool
    assert allocate_built(score, eligible, -2).sum() == 0
    assert allocate_built(score, eligible, 20).sum() == eligible.sum()
    with pytest.raises(ValueError, match="equal shape"):
        allocate_built(score, eligible[:-1], 1)


def test_backtest_scenario_and_database_benchmark_outputs_are_complete():
    backtest_path = TABLES / "backtest.csv"
    scenarios_path = TABLES / "scenario_2035.csv"
    timing_path = TABLES / "db_timing.csv"
    assert backtest_path.is_file()
    assert scenarios_path.is_file()
    assert timing_path.is_file()

    backtest = pd.read_csv(backtest_path)
    required_backtest = {
        "calibration", "n_cells", "expected_gain_cells", "allocated_gain_cells",
        "observed_gain_cells", "spatial_cv_auc_suitability", "kappa", "fom",
        "fom_random_mean_100", "hits", "misses", "false_alarms", "scale_m",
        "interpretation",
    }
    assert len(backtest) == 1
    assert required_backtest.issubset(backtest.columns)
    row = backtest.iloc[0]
    assert 0 <= row["kappa"] <= 1
    assert 0 <= row["fom"] <= 1
    assert 0 <= row["fom_random_mean_100"] <= 1
    assert row["scale_m"] == 500
    assert "proxy" in row["interpretation"].lower()

    scenarios = pd.read_csv(scenarios_path)
    assert set(scenarios["scenario"]) == {"bau", "green_05", "green_10", "green_20"}
    required_scenario = {
        "built_km2", "tree_km2", "mean_dLST_c", "p5_dLST_c", "p95_dLST_c",
        "spatial_cv_auc_suitability", "cv_rmse_context_c", "scale_m", "interpretation",
    }
    assert required_scenario.issubset(scenarios.columns)
    assert np.isfinite(scenarios[list(required_scenario - {"interpretation"})]
                       .to_numpy(dtype=float)).all()
    assert (scenarios["scale_m"] == 500).all()
    assert scenarios["interpretation"].str.contains("not a physical forecast").all()

    timing = pd.read_csv(timing_path)
    assert set(timing["query_id"]) == {"Q1", "Q2", "Q3", "Q4"}
    assert set(timing["indexed"].astype(bool)) == {False, True}
    assert timing.groupby("query_id")["indexed"].nunique().eq(2).all()
    assert timing.groupby(["query_id", "indexed"]).size().eq(1).all()
    assert (timing["median_ms"] >= 0).all()
