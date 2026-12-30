# pyright: basic
"""Stats engine (M3): library methods match statsmodels/scipy; the custom bootstrap gets a
coverage test; Hypothesis checks interval properties."""

import math
from typing import Any, cast

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from scipy.stats import fisher_exact
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.proportion import (
    confint_proportions_2indep,
    proportion_confint,
)
from statsmodels.stats.proportion import test_proportions_2indep as score_test

from defaultpick.stats import (
    benjamini_hochberg,
    cluster_bootstrap,
    compare,
    diff_test,
    flag_regressions,
    min_trials,
    newcombe_diff,
    wilson,
)

GRID = [(k, n) for n in (1, 5, 10, 30, 97) for k in sorted({0, 1, n // 3, n // 2, n - 1, n})]


# --- shared methods match the reference libraries -------------------------------------------


def test_wilson_spec_spot_check() -> None:
    iv = wilson(7, 10)
    assert (round(iv.lo, 4), round(iv.hi, 4)) == (0.3968, 0.8922)
    assert iv.estimate == 0.7
    assert iv.method == "wilson"


@pytest.mark.parametrize(("k", "n"), GRID)
def test_wilson_matches_statsmodels(k: int, n: int) -> None:
    lo, hi = proportion_confint(k, n, alpha=0.05, method="wilson")
    iv = wilson(k, n)
    assert (iv.lo, iv.hi) == pytest.approx((lo, hi), abs=1e-12)


def test_wilson_needs_trials() -> None:
    with pytest.raises(ValueError):
        wilson(0, 0)


@pytest.mark.parametrize(
    ("k_a", "n_a", "k_b", "n_b"), [(7, 10, 3, 10), (25, 30, 12, 30), (0, 30, 30, 30), (2, 5, 4, 40)]
)
def test_newcombe_matches_statsmodels(k_a: int, n_a: int, k_b: int, n_b: int) -> None:
    lo, hi = confint_proportions_2indep(k_b, n_b, k_a, n_a, method="newcomb", compare="diff")
    iv = newcombe_diff(k_a, n_a, k_b, n_b)
    assert (iv.lo, iv.hi) == pytest.approx((lo, hi), abs=1e-12)
    assert iv.estimate == pytest.approx(k_b / n_b - k_a / n_a)  # b minus a


def test_diff_test_uses_fisher_for_small_cells() -> None:
    p, test = diff_test(2, 30, 9, 30)  # 2 successes < 5
    assert test == "fisher"
    assert p == pytest.approx(cast(Any, fisher_exact([[2, 28], [9, 21]])).pvalue)


def test_diff_test_uses_score_test_otherwise() -> None:
    p, test = diff_test(12, 30, 21, 30)
    assert test == "score"
    expected = cast(Any, score_test(21, 30, 12, 30, method="score", compare="diff")).pvalue
    assert p == pytest.approx(expected)


def test_benjamini_hochberg_matches_statsmodels() -> None:
    p = list(np.random.default_rng(1).uniform(0, 0.2, 25))
    reject, adj = benjamini_hochberg(p, q=0.10)
    ref_reject, ref_adj, _, _ = multipletests(p, alpha=0.10, method="fdr_bh")
    assert reject == list(ref_reject)
    assert adj == pytest.approx(list(ref_adj))


# --- regression rule ------------------------------------------------------------------------


def test_regression_needs_interval_below_zero_and_ten_point_drop() -> None:
    assert compare(27, 30, 12, 30).regression is True  # 90% -> 40%
    assert compare(800, 1000, 720, 1000).regression is False  # significant but only 8 points
    assert compare(7, 10, 5, 10).regression is False  # 20-point drop, interval spans 0
    assert compare(12, 30, 27, 30).regression is False  # an improvement


def test_flag_regressions_applies_bh_across_cells() -> None:
    clear = compare(27, 30, 12, 30)
    marginal = compare(20, 30, 12, 30)  # flagged alone at p < 0.05, but not after BH over 20 cells
    noise = [compare(15, 30, 15, 30)] * 18
    assert marginal.regression is True
    assert flag_regressions([clear, marginal, *noise]) == [True, False] + [False] * 18


# --- minimum-trials calculator --------------------------------------------------------------


@pytest.mark.parametrize(("h", "n"), [(0.20, 25), (0.15, 43), (0.10, 97)])
def test_min_trials_worst_case(h: float, n: int) -> None:
    assert min_trials(h) == n


def test_min_trials_default_cell_gives_about_18_points() -> None:
    z = 1.959963984540054
    assert z * math.sqrt(0.25 / 30) == pytest.approx(0.179, abs=0.001)
    assert min_trials(0.179) == 30


# --- cluster bootstrap ----------------------------------------------------------------------


def test_bootstrap_basics() -> None:
    groups = [(3, 6), (4, 6), (2, 6), (5, 6), (3, 6)]
    b = cluster_bootstrap(groups, seed=7)
    assert b.estimate == pytest.approx(17 / 30)
    assert 0 <= b.lo < b.estimate < b.hi <= 1
    assert (b.n_prompts, b.n_trials, b.reliable) == (5, 30, True)
    assert cluster_bootstrap(groups, seed=7) == b  # seeded


def test_bootstrap_flags_few_prompts() -> None:
    assert cluster_bootstrap([(5, 15), (9, 15)]).reliable is False
    single = cluster_bootstrap([(4, 10)])
    assert single.reliable is False and 0 <= single.lo <= 0.4 <= single.hi <= 1


def test_bootstrap_all_zero_is_not_certain_zero() -> None:
    b = cluster_bootstrap([(0, 6)] * 5)
    assert (b.estimate, b.lo, b.design_effect) == (0.0, 0.0, 1.0)
    assert b.hi == pytest.approx(wilson(0, 30).hi)  # 0/30 still allows about 11%


def _coverage(p: float, prompts: int, per_prompt: int, sd: float, datasets: int = 2000) -> float:
    """Share of 95% intervals containing p. Prompt rates ~ Beta with mean p and sd."""
    rng = np.random.default_rng(20261221)
    if sd > 0:
        nu = p * (1 - p) / sd**2 - 1
        rates = rng.beta(p * nu, (1 - p) * nu, size=(datasets, prompts))
    else:
        rates = np.full((datasets, prompts), p)
    successes = rng.binomial(per_prompt, rates)
    hits = 0
    for i in range(datasets):
        groups = [(int(k), per_prompt) for k in successes[i]]
        b = cluster_bootstrap(groups, seed=i)
        hits += b.lo <= p <= b.hi
    return hits / datasets


@pytest.mark.parametrize(
    ("p", "prompts", "per_prompt", "sd", "floor"),
    [
        (0.5, 5, 6, 0.1, 0.93),  # the default cell: 30 trials over 5 prompt phrasings
        (0.2, 10, 6, 0.2, 0.93),  # many prompts, strong prompt effect, low rate
        # Known limit, accepted by OG on 2026-12-21: few prompts with many trials each leave
        # the between-prompt variance with 4 degrees of freedom; measured 92.8% (decision 0007).
        (0.2, 5, 20, 0.1, 0.92),
    ],
)
def test_bootstrap_coverage(
    p: float, prompts: int, per_prompt: int, sd: float, floor: float
) -> None:
    """M3 acceptance: coverage of 95% intervals over 2,000 simulated datasets lands between
    93% and 97% (92% for the documented known-limit row)."""
    assert floor <= _coverage(p, prompts, per_prompt, sd) <= 0.97


# --- properties ---------------------------------------------------------------------------

counts = st.integers(min_value=1, max_value=500).flatmap(
    lambda n: st.tuples(st.integers(min_value=0, max_value=n), st.just(n))
)


@given(counts)
def test_wilson_in_unit_interval_and_contains_estimate(kn: tuple[int, int]) -> None:
    k, n = kn
    iv = wilson(k, n)
    assert 0 <= iv.lo <= iv.estimate <= iv.hi <= 1


@given(counts, st.integers(min_value=2, max_value=20))
def test_wilson_widens_as_n_falls(kn: tuple[int, int], m: int) -> None:
    k, n = kn
    small, large = wilson(k, n), wilson(k * m, n * m)
    assert small.hi - small.lo >= large.hi - large.lo


@given(counts, counts)
def test_newcombe_in_range_and_contains_estimate(a: tuple[int, int], b: tuple[int, int]) -> None:
    iv = newcombe_diff(*a, *b)
    assert -1 <= iv.lo <= iv.estimate <= iv.hi <= 1


@given(st.lists(counts, min_size=1, max_size=8), st.integers(min_value=0, max_value=10**6))
@settings(max_examples=50, deadline=None)
def test_bootstrap_in_unit_interval(groups: list[tuple[int, int]], seed: int) -> None:
    b = cluster_bootstrap(groups, n_resamples=200, seed=seed)
    assert 0 <= b.lo <= b.hi <= 1


@given(st.floats(min_value=0.01, max_value=0.5), st.floats(min_value=0.01, max_value=0.5))
def test_min_trials_monotone(h1: float, h2: float) -> None:
    if h1 < h2:
        assert min_trials(h1) >= min_trials(h2)
