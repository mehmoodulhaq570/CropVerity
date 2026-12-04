# Results

One folder per run. Older runs are kept so results can be compared as the model improves.
Compare two runs on their shared years: `python -m src.models.compare_runs --a <dir> --b <dir>`.

| Run | Date | Testing | Years tested | XGBoost error | Trend error | 80% range coverage | Range width |
|---|---|---|---|---|---|---|---|
| `01_baseline_loyo/` | 2026-11-30 | Leave one year out (also trains on later years) | 2008-2025 | 7.1% normal years | 7.2% | 79% | about 21% |
| `02_past_only/` | 2026-12-04 | Past only: each year forecast from earlier years | 2015-2025 | 7.7% | 7.8% | 79% | 23% |
| `03_model_variants/` | 2026-12-04 | Past only, 8 model variants | 2015-2025 | 7.4% (chosen v7) | 7.5% (pooled) | 81% | 23% |

Errors are the mean absolute % error per district. On the same years (2015-2025) leave-one-year-out gives 6.7% for XGBoost, so past-only testing adds about 1 point.

## 01_baseline_loyo
First baseline (Phases 6-8). Also holds the dated 2026 forecast (`forecast_2026*`), made 2026-12-02 with this setup.
Made by `python -m src.models.train` and `python -m src.models.report`.

## 02_past_only
Phase 9. The forecast for year y uses only years before y, and the 80% range is calibrated on true one-year-ahead errors from 2013 on. This is how the system would have worked at the time.
Made by `python -m src.models.train --scheme past`, `python -m src.models.report --scheme past` and `python -m src.models.compare_runs`.
- `compare_01_baseline_loyo.csv`: both runs side by side, overall and per year.
- Worst years: 2015 (error 12.3%, 50% of districts inside the range) and 2019 (11.5%, 64%).
- 2015 is the first test year (only 7 training years, narrow range q = 7%), and the season after the 2014 Chenab floods. Which of the two matters is checked in Phase 12.

## 03_model_variants
Phase 13 (done early, 2026-12-04). Eight model variants under past-only testing: pooled trend, inputs as anomalies, last year's yield as gap from trend, smaller XGBoost, damped ML correction.
Rule fixed in advance: pick the lowest XGBoost error on 2015-2020 with coverage at least 75%, then check on 2021-2025, which played no part in the choice.
Made by `python -m src.models.select_variants`. All variants in `variants.csv`.

| Variant | Error 2015-20 (choice) | Error 2021-25 (check) | Error 2015-25 | Coverage 2015-25 |
|---|---|---|---|---|
| v0 baseline (= 02_past_only) | 9.2% | 5.8% | 7.7% | 79% |
| v7 pooled trend + small XGBoost + half correction (chosen) | 8.4% | 6.1% | 7.4% | 81% |

Result: the chosen variant is better on the years used to choose it, but slightly worse on the check years. No variant gives a gain that holds up; all are within about 0.5 points, about the same as the trend alone (7.5% pooled). The default model is unchanged. Better accuracy needs new information (unusual-season flags, floods, sowing date: Phases 10-12), not model tweaks.
