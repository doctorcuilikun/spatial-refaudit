"""Exact (finite-sample) split-conformal quantiles.

Historical tables in the manuscript used ``np.quantile(scores, 1-alpha)``,
which interpolates between order statistics and is therefore *not* the exact
split-conformal cutoff.  Under exchangeability the exact cutoff is the
k-th smallest calibration score with ``k = ceil((n + 1)(1 - alpha))``.
The coverage difference is quantified in ``method_validity_conformal.csv``.
"""
from __future__ import annotations

import math
from typing import Iterable

import numpy as np


def exact_conformal_quantile(scores: Iterable[float], alpha: float = 0.1) -> float:
    """Return the exact split-conformal quantile for nonconformity *scores*.

    Parameters
    ----------
    scores
        Calibration nonconformity scores (one per held-out unit).
    alpha
        Nominal miscoverage level, 0 < alpha < 1.

    Returns
    -------
    float
        k-th smallest score with k = ceil((n+1)(1-alpha)).  Returns ``inf`` when
        k > n, i.e. the calibration set is too small for the requested level;
        the honest interval is then unbounded rather than anti-conservative.
    """
    if not 0 < alpha < 1:
        raise ValueError("alpha must lie strictly between 0 and 1")
    s = np.sort(np.asarray(list(scores), dtype=float).ravel())
    if s.size == 0:
        raise ValueError("at least one calibration score is required")
    k = math.ceil((s.size + 1) * (1 - alpha))
    if k > s.size:
        return float("inf")
    return float(s[k - 1])


def interpolated_quantile(scores: Iterable[float], alpha: float = 0.1) -> float:
    """The historical (interpolated) quantile, kept for reproducing old tables."""
    return float(np.quantile(np.asarray(list(scores), dtype=float).ravel(), 1 - alpha))


def empirical_coverage(calibration_scores: Iterable[float],
                       test_scores: Iterable[float], alpha: float = 0.1,
                       exact: bool = True) -> float:
    """Fraction of test scores at or below the conformal cutoff."""
    fn = exact_conformal_quantile if exact else interpolated_quantile
    q = fn(calibration_scores, alpha)
    ts = np.asarray(list(test_scores), dtype=float).ravel()
    return float(np.mean(ts <= q))
