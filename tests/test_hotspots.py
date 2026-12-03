"""Unit checks for Gi* classes and queen-weight island repair."""

import geopandas as gpd
import numpy as np
import pytest
from shapely.geometry import box

from heatscape.spatial_stats import classify_gi, make_weights


def test_gi_classification_uses_z_and_permutation_thresholds():
    confidence = {"hot99": 2.576, "hot95": 1.960, "hot90": 1.645}
    observed = classify_gi(
        [2.8, 2.0, 1.7, -2.8, -2.0, 0.1],
        [0.001, 0.01, 0.08, 0.001, 0.02, 0.8],
        confidence,
    )
    assert observed.tolist() == ["hot99", "hot95", "hot90", "cold99", "cold95", "ns"]


def test_queen_weights_repair_island_with_nearest_neighbours():
    cells = gpd.GeoDataFrame(
        {"geometry": [box(0, 0, 1, 1), box(1, 0, 2, 1), box(0, 1, 1, 2),
                      box(1, 1, 2, 2), box(10, 10, 11, 11)]},
        crs="EPSG:32643",
    )
    with pytest.warns(UserWarning, match="island"):
        weights, original_islands = make_weights(cells, k_fallback=2)
    assert original_islands == [4]
    assert not weights.islands
    assert weights.transform == "R"
    assert all(np.isclose(sum(values), 1.0) for values in weights.weights.values())
