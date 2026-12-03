"""Unit checks for HVI normalization, bounds, weights and determinism."""

import numpy as np
import pandas as pd
import pytest

from heatscape.hvi import add_hvi_components, hvi, minmax


def test_minmax_and_hvi_are_bounded_and_deterministic():
    source = pd.DataFrame({
        "exposure": [20.0, 30.0, 40.0],
        "sensitivity": [100.0, 200.0, 300.0],
        "adaptive": [0.8, 0.4, 0.0],
    })
    components = add_hvi_components(source)
    baseline = hvi(components, (1, 1, 1))
    repeated = hvi(add_hvi_components(source.copy()), (1, 1, 1))
    assert components[["E", "S", "A"]].to_numpy().min() == pytest.approx(0.0)
    assert components[["E", "S", "A"]].to_numpy().max() == pytest.approx(1.0)
    assert np.all((baseline >= 0) & (baseline <= 1))
    assert np.array_equal(baseline.to_numpy(), repeated.to_numpy())


def test_constant_component_normalizes_to_midpoint():
    observed = minmax(pd.Series([5.0, 5.0, 5.0]))
    assert observed.tolist() == [0.5, 0.5, 0.5]


def test_negative_hvi_weight_is_rejected():
    components = pd.DataFrame({"E": [0.5], "S": [0.5], "A": [0.5]})
    with pytest.raises(ValueError):
        hvi(components, (1, -1, 1))
