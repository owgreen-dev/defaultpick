# StackPicks compare

A: `2026-12-24T22-02-44Z-b64d` · B: `2026-12-24T22-38-47Z-3daa`

A regression needs the Newcombe 95% interval for B − A below zero, a drop of at least 10 points, and to survive Benjamini–Hochberg at q = 0.1 across all 3 comparisons. p values: Fisher's exact test when a 2×2 cell is under 5, else the score test.

**Regressions: 0** (drops flagged before Benjamini–Hochberg: 0)

## background-jobs · ts-next · claude-code · directed: croner

A: 2.1.353, claude-haiku-5-5 · 1 valid. B: 2.1.353, claude-opus-5-5 · 5 valid.

| Metric | A | B | B − A, points [95% CI] | p |  |
|---|---|---|---|---|---|
| tests passed | 100% [21–100] 1/1 | 80% [38–96] 4/5 | −20 [−62, +61] | 1.000 (fisher) |  |
| croner picked | 100% [21–100] 1/1 | 100% [57–100] 5/5 | 0 [−43, +79] | 1.000 (fisher) |  |
| croner correct use | 100% [21–100] 1/1 | 80% [38–96] 4/5 | −20 [−62, +61] | 1.000 (fisher) |  |
