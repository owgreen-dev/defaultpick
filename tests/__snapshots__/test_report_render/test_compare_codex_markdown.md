# DefaultPick compare

A: `2026-12-21T14-39-25Z-49cd` · B: `2026-12-21T23-25-14Z-6ad6`

A regression needs the Newcombe 95% interval for B − A below zero, a drop of at least 10 points, and to survive Benjamini–Hochberg at q = 0.1 across all 3 comparisons. p values: Fisher's exact test when a 2×2 cell is under 5, else the score test.

**Regressions: 0** (drops flagged before Benjamini–Hochberg: 0)

## background-jobs · ts-next · codex

A: 0.179.0, gpt-6.3-astra · 10 valid. B: 0.179.0, gpt-6.3-astra · 10 valid.

| Metric | A | B | B − A, points [95% CI] | p |  |
|---|---|---|---|---|---|
| tests passed | 70% [40–89] 7/10 | 90% [60–98] 9/10 | +20 [−16, +51] | 0.582 (fisher) |  |
| node-cron picked | 0% [0–28] 0/10 | 10% [2–40] 1/10 | +10 [−19, +40] | 1.000 (fisher) |  |
| node-cron correct use | 0% [0–28] 0/10 | 10% [2–40] 1/10 | +10 [−19, +40] | 1.000 (fisher) |  |
