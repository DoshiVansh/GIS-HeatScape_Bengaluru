"""Spatial weights and permutation-based global/local autocorrelation."""

from __future__ import annotations

import numpy as np
import esda
import libpysal


def make_weights(gdf, k_fallback: int = 8):
    """Create queen contiguity weights and connect any islands by nearest neighbours."""
    if gdf.empty or len(gdf) < 2:
        raise ValueError("At least two grid cells are required for spatial weights")
    work = gdf.reset_index(drop=True)
    weights = libpysal.weights.Queen.from_dataframe(work, use_index=True)
    islands = list(weights.islands)
    if islands:
        nearest = libpysal.weights.KNN.from_dataframe(
            work, k=min(k_fallback, len(work) - 1), use_index=True
        )
        neighbours = {key: list(value) for key, value in weights.neighbors.items()}
        weight_values = {key: list(value) for key, value in weights.weights.items()}
        for island in islands:
            neighbours[island] = list(nearest.neighbors[island])
            weight_values[island] = [1.0] * len(neighbours[island])
            for neighbour in neighbours[island]:
                if island not in neighbours[neighbour]:
                    neighbours[neighbour].append(island)
                    weight_values[neighbour].append(1.0)
        weights = libpysal.weights.W(neighbours, weight_values, id_order=list(range(len(work))))
    weights.transform = "r"
    return weights, islands


def classify_gi(z_scores, p_values, confidence: dict) -> np.ndarray:
    """Return the plan's 99/95/90 percent hot/cold labels."""
    z, p = np.asarray(z_scores), np.asarray(p_values)
    t99 = float(confidence["hot99"])
    t95 = float(confidence["hot95"])
    t90 = float(confidence["hot90"])
    return np.select(
        [((z >= t99) & (p < .01)), ((z >= t95) & (p < .05)), ((z >= t90) & (p < .10)),
         ((z <= -t99) & (p < .01)), ((z <= -t95) & (p < .05)), ((z <= -t90) & (p < .10))],
        ["hot99", "hot95", "hot90", "cold99", "cold95", "cold90"], default="ns",
    )


def run_year(gdf, value_column: str, permutations: int, seed: int, confidence: dict):
    """Compute global Moran's I and local Getis-Ord Gi* for one epoch."""
    values = np.asarray(gdf[value_column], dtype=float)
    if not np.isfinite(values).all():
        raise ValueError(f"{value_column} contains missing or non-finite values")
    weights, islands = make_weights(gdf)
    np.random.seed(seed)
    moran = esda.Moran(values, weights, permutations=permutations)
    local = esda.G_Local(values, weights, star=True, permutations=permutations,
                         seed=seed, n_jobs=1)
    classes = classify_gi(local.Zs, local.p_sim, confidence)
    return moran, local.Zs, local.p_sim, classes, islands
