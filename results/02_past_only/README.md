# 02 Past only (benchmark)

Date: 2026-12-04. Phase 9. Commit 88fd685.

## What it is
The same model as 01, tested the honest way: each season is forecast using only the seasons before it, as a real forecaster would. **This is the benchmark every later method must beat.**

## What changed from 01
- Testing: year y is trained on years before y only (expanding window). Test years 2015-2025.
- Ranges: calibrated on true one-year-ahead errors (each season from 2013 on forecast from the seasons before it), not on held-out years in the middle.
- Model, inputs and settings: unchanged.

## How to make it
```
python -m src.models.train --scheme past     # about 2 minutes
python -m src.models.report --scheme past
python -m src.models.compare_runs            # 01 vs 02 on 2015-2025
```

## Results (2015-2025)
- XGBoost error 7.7% (01 on the same years: 6.8%). Trend 7.8%.
- Error 2015-2020: 9.2%. Error 2021-2025: 5.8%.
- 80% range coverage 79%, width 23%.
- Worst years: 2015 (12.3%, 50% inside range) and 2019 (11.5%, 64%).
- 2015 is the first test year (7 training years) and the season after the 2014 floods.

## Files
- `past_predictions.csv`: one row per district, year and model.
- `past_by_year.csv`: error per year and model; coverage and width for XGBoost.
- `summary.csv`: normal years against 2022.
- `compare_01_baseline_loyo.csv`: 01 and 02 side by side, overall and per year.
- `error_by_year.png`, `failure_by_year.png`, `ranges_2022.png`: charts.
