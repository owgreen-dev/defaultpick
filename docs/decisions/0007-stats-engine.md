# 0007: Stats engine methods and the pooled-interval bootstrap

Date: 2026-12-21 · Milestone: M3 · Status: accepted (method A chosen by OG)

## Library methods (called, not reimplemented)
- One proportion: Wilson score interval, 95% (statsmodels `proportion_confint`). Bounds are
  set to exactly 0 at k = 0 and 1 at k = n; statsmodels returns 0.9999999999999999 there.
- Difference b − a: Newcombe hybrid score interval (statsmodels
  `confint_proportions_2indep(method="newcomb")`).
- p-value for a difference: Fisher's exact test (scipy) when any cell of the 2×2 table is
  under 5, as the spec says; otherwise the score test (statsmodels
  `test_proportions_2indep(method="score")`), which matches the score-based interval.
- Regression: the Newcombe interval lies below zero and the drop is at least 10 points
  (`min_drop`, configurable). Across many cells, only regressions that also survive
  Benjamini–Hochberg at q = 0.10 (statsmodels `multipletests(method="fdr_bh")`) are flagged.

## Minimum trials
`min_trials(h) = ceil(z² p(1−p) / h²)` with z = 1.95996 and p = 0.5 by default. That gives
**25** for ±20 points (24.01 rounded up; the spec's "24" rounds down and misses the target), 43
for ±15 and 97 for ±10. The default 30 trials gives ±17.9 points at worst.
`stackpicks plan --target-halfwidth 0.10` uses it.

## Pooled interval across prompt phrasings
The spec asks for a cluster bootstrap that resamples prompts, then trials within prompts. In
the coverage probes (docs/prior-art/M3.md) neither plain design reached 93–97%:
resampling prompts only gave 84–92%, and both stages with replacement gave 95–99%, because it
counts trial noise twice.

**Chosen method (A):**
1. Two-stage bootstrap (2,000 resamples): prompts with replacement, then a binomial draw of
   each drawn prompt's trials.
2. Before resampling, prompt rates are shrunk toward the pooled rate. The bootstrap variance
   then matches the unbiased between-prompt variance plus a small-sample allowance. Only
   the between-prompt part is widened, by (t₍K−1₎ / z)² (Davison & Hinkley 1997, §3.8).
3. Design effect = bootstrap variance ÷ binomial variance, floored at 1.
4. Interval = Wilson on the effective sample size n ÷ design effect (Korn & Graubard 1998).
   Wilson handles rates near 0 or 1, where a percentile interval was lopsided (misses
   were 7% on one side and 0.7% on the other at p = 0.2).

OG chose A over B, which widened all prompt-level variance by (t/z)². B never under-covered
but was too wide (97.6–98.6%) when prompts barely differ, including the default cell. A
Satterthwaite-df variant was worse than both (91–92% where prompts differ).

**Coverage of method A** (2,000 simulated datasets per row; prompt rates drawn from a Beta
distribution with mean p and the given spread; Monte Carlo error about ±0.5 points):

| p | prompts × trials | prompt spread (sd) | coverage | too low / too high |
|---|---|---|---|---|
| 0.5 | 5 × 6 | 0.1 | 96.0% | 1.8% / 2.2% |
| 0.2 | 10 × 6 | 0.2 | 93.4% | 4.9% / 1.7% |
| 0.2 | 5 × 20 | 0.1 | **92.8%** | 4.1% / 3.2% |
| 0.5 | 5 × 20 | 0.2 | 93.4% | 3.3% / 3.4% |
| 0.5 | 10 × 6 | 0.2 | 95.3% | 1.8% / 2.9% |
| 0.8 | 5 × 6 | 0.1 | 95.2% | 2.5% / 2.4% |
| 0.5 | 5 × 6 | 0 | **97.3%** | 1.5% / 1.3% |
| 0.2 | 5 × 6 | 0 | **97.6%** | 1.1% / 1.3% |
| 0.05 | 5 × 6 | 0 | **97.4%** | 0.0% / 2.6% |
| 0.05 | 10 × 6 | 0.05 | 97.0% | 0.0% / 3.0% |
| 0.2 | 4 × 8 | 0.1 | 94.1% | 2.6% / 3.3% |
| 0.5 | 2 × 15 | 0.1 | 94.5% | 2.5% / 3.0% |

Bold rows are outside 93–97%. Over-coverage is on the safe side: the floor of 1 on the
design effect, plus Wilson's own discreteness at n = 30 (about 95.7% on its own). The one
under-covering row has few prompts with many trials each, where the between-prompt variance
estimate has only 4 degrees of freedom.

## Few prompts
`BootstrapInterval.reliable` is false below 5 prompt phrasings. With 2 prompts × 15 trials,
method A covers 94.5% at sd = 0.1 but only 87.4% (p = 0.5) and 87.8% (p = 0.2) at sd = 0.2. background-jobs/ts-next has 2 prompts, so its pooled intervals will carry that flag.
**Recommendation for M5:** about 5 phrasings per scenario, as Amplifying used.

## Acceptance test
`tests/test_stats.py::test_bootstrap_coverage` runs three settings chosen before any results:
the default cell (5 × 6, sd 0.1) and 10 × 6 at sd 0.2 must land in 93–97%. The 5 × 20 row at
p = 0.2 is a known limit with a 92–97% band, accepted by OG on 2026-12-21, so a change that
makes it worse still fails.

