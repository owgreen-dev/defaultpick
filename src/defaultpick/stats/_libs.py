# pyright: basic
"""Typed wrappers around the scipy and statsmodels calls the stats engine uses.

Neither library ships type stubs, so this module is checked in basic mode and everything
else in defaultpick.stats stays strict. Each wrapper is a direct call with no logic.
"""

from __future__ import annotations

from typing import Any, cast

from scipy.stats import fisher_exact, norm
from scipy.stats import t as student_t
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.proportion import (
    confint_proportions_2indep,
    proportion_confint,
    test_proportions_2indep,
)


def wilson_bounds(count: float, nobs: float, alpha: float) -> tuple[float, float]:
    lo, hi = cast(tuple[Any, Any], proportion_confint(count, nobs, alpha=alpha, method="wilson"))
    return float(lo), float(hi)


def newcombe_bounds(k_b: int, n_b: int, k_a: int, n_a: int, alpha: float) -> tuple[float, float]:
    lo, hi = confint_proportions_2indep(
        k_b, n_b, k_a, n_a, method="newcomb", compare="diff", alpha=alpha
    )
    return float(lo), float(hi)


def fisher_p(table: list[list[int]]) -> float:
    return float(cast(Any, fisher_exact(table)).pvalue)


def score_test_p(k_b: int, n_b: int, k_a: int, n_a: int) -> float:
    res = cast(Any, test_proportions_2indep(k_b, n_b, k_a, n_a, method="score", compare="diff"))
    return float(res.pvalue)


def bh(p_values: list[float], q: float) -> tuple[list[bool], list[float]]:
    reject, adjusted, _, _ = multipletests(p_values, alpha=q, method="fdr_bh")
    return [bool(r) for r in reject], [float(a) for a in adjusted]


def z_quantile(prob: float) -> float:
    return float(norm.ppf(prob))


def t_quantile(prob: float, df: float) -> float:
    return float(student_t.ppf(prob, df))
