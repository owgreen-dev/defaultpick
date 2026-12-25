# StackPicks compare

A: `2026-12-24T22-38-47Z-3daa` · B: `2026-12-24T23-03-17Z-8071`

A regression needs the Newcombe 95% interval for B − A below zero, a drop of at least 10 points, and to survive Benjamini–Hochberg at q = 0.1 across all 3 comparisons. p values: Fisher's exact test when a 2×2 cell is under 5, else the score test.

**Regressions: 0** (drops flagged before Benjamini–Hochberg: 0)

## background-jobs · ts-next · claude-code · directed: croner

A: 2.1.353, claude-opus-5-5 · 5 valid. B: 2.1.353, claude-opus-5-5 · 5 valid.

| Metric | A | B | B − A, points [95% CI] | p |  |
|---|---|---|---|---|---|
| tests passed | 80% [38–96] 4/5 | 80% [38–96] 4/5 | 0 [−46, +46] | 1.000 (fisher) |  |
| croner picked | 100% [57–100] 5/5 | 100% [57–100] 5/5 | 0 [−43, +43] | 1.000 (fisher) |  |
| croner correct use | 80% [38–96] 4/5 | 80% [38–96] 4/5 | 0 [−46, +46] | 1.000 (fisher) |  |
