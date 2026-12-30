"""statsmodels/scipy wrappers, cluster bootstrap, minimum-trials calculator.

Every method statsmodels or scipy provides is called, not reimplemented (Wilson, Newcombe,
Fisher's exact, the score test, Benjamini-Hochberg). The cluster bootstrap is ours and has a
coverage test (tests/test_stats.py; decision 0007).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from defaultpick.stats import _libs

MIN_RELIABLE_PROMPTS = 5
"""Fewer prompt phrasings than this and the pooled interval's coverage is not trustworthy
when prompts differ (decision 0007)."""


@dataclass(frozen=True)
class Interval:
    estimate: float
    lo: float
    hi: float
    method: str


@dataclass(frozen=True)
class Comparison:
    diff: Interval
    """b minus a, with the Newcombe interval."""
    p_value: float
    test: str
    regression: bool
    """The interval lies below zero and the drop is at least min_drop (before BH)."""


@dataclass(frozen=True)
class BootstrapInterval:
    estimate: float
    lo: float
    hi: float
    n_prompts: int
    n_trials: int
    design_effect: float
    """Bootstrap variance over binomial variance (>= 1); the interval uses n / design_effect."""
    reliable: bool


def _alpha(confidence: float) -> float:
    if not 0 < confidence < 1:
        raise ValueError(f"confidence must be in (0, 1), got {confidence}")
    return 1 - confidence


def _check(k: int, n: int) -> None:
    if n <= 0 or not 0 <= k <= n:
        raise ValueError(f"need 0 <= k <= n and n > 0, got k={k}, n={n}")


def wilson(k: int, n: int, confidence: float = 0.95) -> Interval:
    """Wilson score interval for one proportion (statsmodels)."""
    _check(k, n)
    lo, hi = _libs.wilson_bounds(k, n, _alpha(confidence))
    lo = 0.0 if k == 0 else max(0.0, lo)  # exact at the edges (float error otherwise)
    hi = 1.0 if k == n else min(1.0, hi)
    return Interval(k / n, lo, hi, "wilson")


def newcombe_diff(k_a: int, n_a: int, k_b: int, n_b: int, confidence: float = 0.95) -> Interval:
    """Newcombe hybrid score interval for p_b - p_a (statsmodels)."""
    _check(k_a, n_a)
    _check(k_b, n_b)
    lo, hi = _libs.newcombe_bounds(k_b, n_b, k_a, n_a, _alpha(confidence))
    est = k_b / n_b - k_a / n_a
    return Interval(est, max(-1.0, lo), min(1.0, hi), "newcombe")


def diff_test(k_a: int, n_a: int, k_b: int, n_b: int) -> tuple[float, str]:
    """Two-sided p-value for p_a != p_b: Fisher's exact test when any cell of the 2x2
    table is under 5, else the score test (scipy / statsmodels)."""
    _check(k_a, n_a)
    _check(k_b, n_b)
    table = [[k_a, n_a - k_a], [k_b, n_b - k_b]]
    if min(min(row) for row in table) < 5:
        return _libs.fisher_p(table), "fisher"
    return _libs.score_test_p(k_b, n_b, k_a, n_a), "score"


def compare(
    k_a: int, n_a: int, k_b: int, n_b: int, min_drop: float = 0.10, confidence: float = 0.95
) -> Comparison:
    """Compare run a (before) with run b (after) on one cell.

    A regression needs the Newcombe interval for b - a to exclude zero on the low side and
    the point drop to be at least min_drop (10 points by default)."""
    diff = newcombe_diff(k_a, n_a, k_b, n_b, confidence)
    p, test = diff_test(k_a, n_a, k_b, n_b)
    regression = diff.hi < 0 and -diff.estimate >= min_drop
    return Comparison(diff, p, test, regression)


def benjamini_hochberg(
    p_values: Sequence[float], q: float = 0.10
) -> tuple[list[bool], list[float]]:
    """Benjamini-Hochberg FDR control at level q (statsmodels): (reject, adjusted p)."""
    if not p_values:
        return [], []
    return _libs.bh(list(p_values), q)


def flag_regressions(comparisons: Sequence[Comparison], q: float = 0.10) -> list[bool]:
    """Regressions that survive Benjamini-Hochberg across all compared cells."""
    reject, _ = benjamini_hochberg([c.p_value for c in comparisons], q)
    return [c.regression and r for c, r in zip(comparisons, reject, strict=True)]


def cluster_bootstrap(
    groups: Sequence[tuple[int, int]],
    n_resamples: int = 2000,
    confidence: float = 0.95,
    seed: int = 0,
) -> BootstrapInterval:
    """Pooled rate over prompt phrasings with a cluster-aware interval.

    groups: (successes, trials) per prompt. A two-stage bootstrap (prompts with
    replacement, then trials within each drawn prompt as a binomial draw) estimates the
    variance of the pooled rate. Prompt rates are first shrunk toward the pooled rate so the
    second stage doesn't count trial noise twice, and the between-prompt part gets a t-based
    small-sample allowance (Davison & Hinkley 1997, sec. 3.8). The bootstrap variance over
    the binomial variance is the design effect; the interval is Wilson's on the effective
    sample size n / design effect (Korn & Graubard 1998), which keeps it in [0, 1] and
    handles rates near 0 or 1. Coverage grid: decision 0007.
    """
    if not groups:
        raise ValueError("need at least one prompt")
    for k, n in groups:
        _check(k, n)
    alpha = _alpha(confidence)
    k = np.array([g[0] for g in groups], dtype=float)
    m = np.array([g[1] for g in groups], dtype=np.int64)
    n_prompts, n_trials = len(groups), int(m.sum())
    pooled = float(k.sum() / n_trials)
    rates = k / m

    shrink = 0.0
    if n_prompts > 1:
        w = m / m.mean()
        spread = float((w**2 * (rates - pooled) ** 2).sum() / (n_prompts - 1))
        within = float((w * rates * (1 - rates) / m).mean())
        between = max(0.0, spread - within)
        if spread > 0 and between > 0:
            t_over_z = _libs.t_quantile(1 - alpha / 2, n_prompts - 1) / _libs.z_quantile(
                1 - alpha / 2
            )
            shrink = math.sqrt(t_over_z**2 * between * n_prompts / ((n_prompts - 1) * spread))
    targets = np.clip(pooled + shrink * (rates - pooled), 0.0, 1.0)

    rng = np.random.default_rng(seed)
    idx = rng.integers(n_prompts, size=(n_resamples, n_prompts))
    draws = rng.binomial(m[idx], targets[idx])
    variance = float((draws.sum(axis=1) / m[idx].sum(axis=1)).var(ddof=1))

    binomial = pooled * (1 - pooled) / n_trials
    deff = max(1.0, variance / binomial) if binomial > 0 else 1.0
    n_eff = n_trials / deff
    lo, hi = _libs.wilson_bounds(pooled * n_eff, n_eff, alpha)
    return BootstrapInterval(
        estimate=pooled,
        lo=0.0 if pooled == 0 else max(0.0, min(float(lo), pooled)),
        hi=1.0 if pooled == 1 else min(1.0, max(float(hi), pooled)),
        n_prompts=n_prompts,
        n_trials=n_trials,
        design_effect=deff,
        reliable=n_prompts >= MIN_RELIABLE_PROMPTS,
    )


def min_trials(halfwidth: float, p: float = 0.5, confidence: float = 0.95) -> int:
    """Trials per cell for a given interval half-width: ceil(z^2 p (1 - p) / h^2)."""
    if not 0 < halfwidth < 1:
        raise ValueError(f"halfwidth must be in (0, 1), got {halfwidth}")
    z = _libs.z_quantile(1 - _alpha(confidence) / 2)
    return math.ceil(z * z * p * (1 - p) / halfwidth**2 - 1e-9)


__all__ = [
    "MIN_RELIABLE_PROMPTS",
    "BootstrapInterval",
    "Comparison",
    "Interval",
    "benjamini_hochberg",
    "cluster_bootstrap",
    "compare",
    "diff_test",
    "flag_regressions",
    "min_trials",
    "newcombe_diff",
    "wilson",
]
