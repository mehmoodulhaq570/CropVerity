# 05 Flag-based ranges

Date: 2026-12-04. Phase 11. Commit 7dfe502.

## What it is
Ranges that get wider when the season is flagged as unusual (04), so they still hold in odd seasons.

## What changed from 04
- Forecasts: unchanged (same model as 02).
- Ranges: two new methods next to the run-02 range, all calibrated on earlier seasons only.
  - A: range grows in a straight line with the score (normalized conformal).
  - B: one 80% range size for green seasons and a separate one for flagged (amber/red) seasons.

## How to make it
```
python -m src.models.shocks        # writes 04, 05 and 06
```

## Results (2015-2025)
| | Run 02 range | A | B |
|---|---|---|---|
| Coverage, all | 79% | 75% | 78% |
| Coverage, green | 82% | 76% | 80% |
| Coverage, amber | 75% | 75% | 77% |
| Coverage, red | 65% | 67% | 65% |
| Width, green | 23% | 21% | 22% |
| Width, red | 21% | 26% | 24% |

- A is worse. B gives slightly narrower green ranges that still hold 80%.
- Neither fixes red seasons. In bad seasons the whole season shifts one way (2015: almost all districts below forecast), so a wider range around the wrong centre does not help. There are also too few past red seasons to learn how wide to go.

## Files
- `coverage_width.csv`: coverage and width for each method, overall, by period and by flag.
- `predictions.csv`: per district-season, forecast, flag and all three ranges.
- `forecast_2026_flags.csv`: 2026 forecast with flags and ranges (all green).
- `coverage_width_by_flag.png`: chart.
