# 03 Model variants

Date: 2026-12-04. Phase 13 (done early). Commit 6d882c5.

## What it is
Eight small changes to the model, tested past-only like 02, to see if any beats the benchmark.

## What changed from 02
Model options only (new `OPTS` in `src/models/train.py`; defaults still give 02):
- v1 pooled trend: one Punjab-wide slope, own level per district.
- v2 anomaly inputs: each input minus the district's past mean.
- v3 last year's yield as its gap from the trend.
- v4 = v1 + v2 + v3.
- v5 = v4 + smaller XGBoost (150 trees, depth 2).
- v6 = v5 + only half of the ML correction added to the trend.
- v7 = pooled trend + smaller XGBoost + half correction.

Rule fixed before running: choose the lowest error on 2015-2020 (with coverage at least 75%), then check on 2021-2025, which played no part in the choice.

## How to make it
```
python -m src.models.select_variants     # about 10 minutes
```

## Results
| Variant | Error 2015-20 (choice) | Error 2021-25 (check) | Error 2015-25 | Coverage |
|---|---|---|---|---|
| v0 baseline (= 02) | 9.2% | 5.8% | 7.7% | 79% |
| v7 chosen | 8.4% | 6.1% | 7.4% | 81% |

v7 is better on the years used to choose it but worse on the check years. No variant gives a gain that holds. The default model stays as in 02.
Lesson: model tweaks do not help; better accuracy needs new information.

## Files
- `variants.csv`: all 8 variants, error, coverage and width for 2015-2020, 2021-2025 and 2015-2025.
