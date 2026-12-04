# 06 Floods and green-up

Date: 2026-12-04. Phase 12. Commit 90f652b.

## What it is
Two kinds of damage the weather and NDVI inputs do not show: floods in the monsoon before the wheat season, and late sowing.

## What changed from 05
- New data: `data/floods_district.csv`, flooded districts for the 2010, 2014, 2022, 2023 and 2025 floods, matched to the next wheat season (major/minor, source, confidence). The 2010 list and part of 2014 are still marked "to verify".
- New input: green-up day per district-season from the 16-day NDVI (`src/features/greenup.py`): when the field reaches half its seasonal green-up. Used as the gap from the district's earlier seasons. Later = probably late sowing.
- Tests: flooded against other districts in the same season; green-up gap against error; four new variants with the run-03 rule (choose on 2015-2020, check on 2021-2025); flood as a reason to widen the range (method B from 05).

## How to make it
```
python -m src.features.greenup
python -m src.models.shocks        # writes 04, 05 and 06
```

## Results
Yield against trend in the season after a flood (major-flooded districts against the rest):

| Season | Flooded | Others | p | Flooded districts |
|---|---|---|---|---|
| 2011 | 0% | +17% | 0.20 | 4 |
| 2015 | -17% | -3% | 0.06 | 5 |
| 2023 | +2% | +8% | 0.20 | 3 |
| 2024 | +9% | +9% | 0.92 | 5 |

- Flooded districts did worse in 3 of 4 seasons; only 2015 is close to significant. Too few cases to prove it.
- Model error in major-flooded districts: 12.2% against 7.7% overall. Widening their ranges did not help (coverage 69%, 13 cases).
- Green-up: later than usual goes with yield below forecast (rho -0.19, p 0.0002). This is the strongest signal so far. Floods did not show as later green-up in MODIS.
- As model inputs: none beats the benchmark.

| Variant | Error 2015-20 (choice) | Error 2021-25 (check) | Error 2015-25 |
|---|---|---|---|
| v0 baseline (= 02) | 9.2% | 5.8% | 7.7% |
| v8 + green-up gap | 9.3% | 6.1% | 7.9% |
| v9 + flood last monsoon | 9.3% | 6.0% | 7.8% |
| v10 + both | 9.3% | 6.1% | 7.8% |
| v11 linear green-up correction | 9.6% | 5.5% | 7.7% |

v11 is better on the check years but worse on the choice years, so it is not adopted. Retest it when more seasons are in.

## Files
- `flood_effect.csv`: flooded against others per season, for yield against trend and model error; 2026 forecast against trend.
- `variants.csv`: the five variants above.
- `summary.json`: green-up correlations, green-up gap by flood, coverage of flooded districts.
- `coverage_width_score_plus_flood.csv`: method B ranges with floods counted as flagged.
- `flood_effect.png`: chart.
