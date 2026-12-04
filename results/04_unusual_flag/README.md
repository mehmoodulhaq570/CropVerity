# 04 Unusual-season flag

Date: 2026-12-04. Phase 10. Commit 90f652b.

## What it is
A traffic light for each district-season: green = normal, amber = somewhat unusual, red = very unusual. It tells the user when the forecast is less reliable.

## What changed from 02
- Forecasts and ranges: unchanged (same model as 02).
- New: an unusual-season score. For each input (rain, dry spells, March max temp, March heat days, Feb-Mar temp, NDVI peak, NDVI Nov-Mar), how many standard deviations this season is from the district's own earlier seasons. Score = the most unusual input. Green under 2, amber 2-3, red 3 or more. Uses earlier seasons only.
- First try (average of all inputs, cut-offs from past percentiles) showed no link and almost never flagged later years. Replaced for two design reasons: averaging hides one extreme input, and percentile cut-offs drift as history grows. Both versions are in `summary.json`.

## How to make it
```
python -m src.features.greenup     # needed by the script (Phase 12 input)
python -m src.models.shocks        # about 3 minutes, writes 04, 05 and 06
```

## Results (2015-2025)
| Flag | Seasons | Mean error | Inside run-02 range |
|---|---|---|---|
| Green | 280 | 7.0% | 82% |
| Amber | 73 | 8.1% | 75% |
| Red | 43 | 9.1% | 65% |

- The light works as a warning: red seasons are less reliable.
- But the score hardly predicts each district's error (Spearman rho 0.05, p 0.32). Many 2022 red flags (heat days) had small errors.
- 2019: 5 red, 16 amber. 2015: 14 red, 9 amber. 2026: all green (Feb-Mar temp about 1.9 SD above normal).

## Files
- `scores.csv`: score, most unusual input, its z and flag per district-season (2011-2026).
- `error_by_flag.csv`, `error_by_year.csv`: errors by flag and by year.
- `summary.json`: correlations (both score versions), errors by flag, what drives red flags.
- `score_vs_error.png`: chart.
