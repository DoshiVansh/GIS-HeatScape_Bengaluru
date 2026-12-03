"""Cell-level Markov allocation and scenario helper functions."""

from __future__ import annotations

import numpy as np


def transition_matrix(a, b, n: int = 5) -> np.ndarray:
    """Count transitions between integer classes 1..n (rows=from, cols=to)."""
    a, b = np.asarray(a, dtype=int), np.asarray(b, dtype=int)
    if a.shape != b.shape or a.ndim != 1:
        raise ValueError("Transition inputs must be same-length one-dimensional arrays")
    valid = (a >= 1) & (a <= n) & (b >= 1) & (b <= n)
    matrix = np.zeros((n, n), dtype=np.int64)
    np.add.at(matrix, (a[valid] - 1, b[valid] - 1), 1)
    return matrix


def markov(a, b, n: int = 5) -> np.ndarray:
    """Return row-normalized P(to | from); unseen source rows stay unchanged."""
    counts = transition_matrix(a, b, n).astype(float)
    totals = counts.sum(axis=1, keepdims=True)
    probabilities = np.divide(counts, totals, out=np.zeros_like(counts), where=totals > 0)
    empty = np.flatnonzero(totals[:, 0] == 0)
    probabilities[empty, empty] = 1.0
    return probabilities


def expected_built_gain(probabilities: np.ndarray, class_counts) -> int:
    """Expected count of non-built cells transitioning to built (class 1)."""
    probabilities = np.asarray(probabilities, dtype=float)
    counts = np.asarray(class_counts, dtype=float)
    if probabilities.shape != (5, 5) or counts.shape != (5,):
        raise ValueError("Expected a 5×5 transition matrix and five class counts")
    if (probabilities < 0).any() or not np.allclose(probabilities.sum(axis=1), 1):
        raise ValueError("Transition matrix rows must be probabilities summing to one")
    return int(round(float(np.dot(counts[1:], probabilities[1:, 0]))))


def allocate_built(probabilities, eligible, n_convert: int) -> np.ndarray:
    """Choose the highest-ranked eligible cells without a per-cell Python loop."""
    score = np.asarray(probabilities, dtype=float)
    eligible = np.asarray(eligible, dtype=bool)
    if score.shape != eligible.shape:
        raise ValueError("Suitability and eligibility vectors must have equal shape")
    result = np.zeros(len(score), dtype=bool)
    indices = np.flatnonzero(eligible)
    n = min(max(int(n_convert), 0), len(indices))
    if n:
        chosen = indices[np.argpartition(score[indices], -n)[-n:]]
        result[chosen] = True
    return result
