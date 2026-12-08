# Results

One folder per run. Older runs are kept so results can be compared as the model improves.
Compare two runs on their shared years: `python -m src.models.compare_runs --a <dir> --b <dir>`.

## Comparison table (update with every new run)

All runs on the same years, 2015-2025. Error = mean absolute % error per district.
**Benchmark: run 02** (honest past-only testing). A new method counts as better only if it
beats 02 on the check years 2021-2025, which must not be used to choose it.

| | 01 Baseline | 02 Past only | 03 Best variant (v7) | 04 Unusual flag | 05 Flag-based ranges (B) | 06 Floods + green-up | 07 April update | 08 Flood maps | 09 Sentinel-2 green-up |
|---|---|---|---|---|---|---|---| --- | --- |
| Date | 2026-11-30 | 2026-12-04 | 2026-12-04 | 2026-12-04 | 2026-12-04 | 2026-12-04 | 2026-12-04 | 2026-12-06 | 2026-12-06 |
| Testing | Leave one year out (also trains on later years) | Earlier years only | Earlier years only | Earlier years only | Earlier years only | Earlier years only | Earlier years only, 15 April cut-off | Earlier years only | Earlier years only (signal test on 02 forecasts, 2019-2025) |
| **XGBoost error 2015-2025** | **6.8%** | **7.7%** | **7.4%** | 7.7% (same model as 02) | 7.7% (same model) | 7.7% (no input chosen); v11 7.7% | 7.9% | 7.96% (+ extra water); flag 7.9% | 7.7% (same model as 02) |
| Error 2015-2020 | 8.3% | 9.2% | 8.4% (used to choose) | 9.2% | 9.2% | v11: 9.6% | 9.2% | 9.5% (flag 9.4%) | 9.2% |
| Error 2021-2025 (check) | 4.9% | 5.8% | 6.1% | 5.8% | 5.8% | v11: 5.5% | 6.5% | 6.1% (flag 6.0%) | correction 5.9% (MODIS on same rows 5.65%) |
| Trend-only error 2015-2025 | 6.9% | 7.8% | 7.5% (Punjab-wide trend) | 7.8% | 7.8% | 7.8% | 7.8% | 7.8% | 7.8% |
| 80% range coverage | 82% | 79% | 81% | 79% (green 82, amber 75, red 65) | 78% (green 80, amber 77, red 65) | flooded districts 69% (n = 13) | 80% | 78%; flooded districts 72% (n = 25) | 79% (same as 02) |
| Range width | 21% | 23% | 23% | 23% | 23% (green 22, amber 26, red 24) | flooded 21% | 24% | 23% | 23% |
| Worst year | 2019 (12.9%) | 2015 (12.3%) | 2015 | 2015 | 2015 | 2015 | 2015 (13.1%) | 2015 | 2015 |
| Realistic | No, has seen later years | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| Verdict | Optimistic by about 1 point | Benchmark | No gain that holds (worse on 2021-2025) | Flag warns: coverage falls green 82 -> red 65; error 7.0 -> 9.1. Weak link to error size (rho 0.05) | Ranges do not fix red seasons: misses are shifts, not spread | Floods: 2015 flooded districts -17% vs -3% (p 0.06). Green-up late -> yield below forecast (p 0.0002), but not usable yet | No gain: worse on 2021-2025; 2019 only 11.5 -> 11.2% | No gain as input. Maps match the flood list (major 3.5 vs 0.2 points) and cover all seasons; flooded districts 2.3 points lower within season (p 0.41) | No gain: agrees with MODIS (rho 0.73) but weaker link to error (rho -0.06 vs -0.13) |

Run 01 on all years 2008-2025: error 7.0%, coverage 80%. Runs from 02 on start in 2015 because they need earlier years to train on.

How to add a run: make a new folder `NN_name/` with its own `README.md` (what it is, what changed from the previous run, how to make it, results, files), add a column here with the same rows, and add a section below.
Numbers for a run: `python -m src.models.compare_runs --a results/02_past_only --b results/NN_name`.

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
|---|---|---|---|---| --- | --- |
| v0 baseline (= 02_past_only) | 9.2% | 5.8% | 7.7% | 79% |
| v7 pooled trend + small XGBoost + half correction (chosen) | 8.4% | 6.1% | 7.4% | 81% |

Result: the chosen variant is better on the years used to choose it, but slightly worse on the check years. No variant gives a gain that holds up; all are within about 0.5 points, about the same as the trend alone (7.5% pooled). The default model is unchanged. Better accuracy needs new information (unusual-season flags, floods, sowing date: Phases 10-12), not model tweaks.

## 04_unusual_flag
Phase 10. Score per district-season = the most unusual input, in standard deviations from the district's own earlier seasons (rain, dry spells, March max temp, March heat days, Feb-Mar temp, NDVI peak, NDVI Nov-Mar). Flag: green under 2, amber 2-3, red 3 or more. Past-only.
Made by `python -m src.models.shocks` (also writes 05 and 06).
- First version (average of all inputs, percentile cut-offs) showed no link (rho 0.06) and almost never flagged later years. Replaced by the version above for two design reasons (averaging hides one extreme input; percentile cut-offs drift as history grows). Both are reported in `summary.json`.
- Mean error: green 7.0%, amber 8.1%, red 9.1%. Coverage of the run-02 ranges: green 82%, amber 75%, red 65%. So flagged seasons are less reliable.
- But the score hardly predicts the size of each district's error (Spearman rho 0.05, p 0.32). Many red flags (2022 heat days) had small errors.
- 2019: 5 red, 16 amber. 2015: 14 red, 9 amber. 2026: all 36 districts green (Feb-Mar temp about 1.9 SD above normal, highest but under 2).
- Files: `scores.csv`, `error_by_flag.csv`, `error_by_year.csv`, `summary.json`, `score_vs_error.png`.

## 05_adaptive_ranges
Phase 11. Two ways to widen ranges in flagged seasons, both calibrated on earlier seasons only:
- A: range grows linearly with the score (normalized conformal). Worse: coverage 75% overall, 76% green.
- B: separate 80% quantiles for green and for flagged seasons. Coverage 78%; green 80% with width 22% (narrower than 23%); amber 77%, width 26%; red still 65%, width 24%.
- Neither fixes red seasons. Their misses are shifts of a whole season in one direction (2015: most districts below forecast), not more spread, and there are too few past flagged seasons to learn how wide to go.
- Files: `coverage_width.csv`, `predictions.csv` (all three ranges per district-season), `forecast_2026_flags.csv`, `coverage_width_by_flag.png`.

## 06_floods_greenup
Phase 12. Flood table `data/floods_district.csv` (2010, 2014, 2022, 2023, 2025 floods; 2010 and part of 2014 still to verify). Green-up day from NDVI (`src/features/greenup.py`), as the gap from the district's earlier seasons.
- Yield against trend in the season after a flood, major-flooded districts against the rest: 2011 0% vs +17% (p 0.20, n 4), 2015 -17% vs -3% (p 0.06, n 5), 2023 +2% vs +8% (p 0.20, n 3), 2024 +9% vs +9% (p 0.92, n 5). Lower in 3 of 4 seasons; only 2015 near significance. Few cases.
- Model error in major-flooded districts: 12.2% against 7.7% overall. Treating them as flagged (method B) does not raise their coverage (69%, n = 13).
- Green-up: a later green-up than usual goes with yield below forecast (Spearman rho -0.19, p 0.0002). Floods do not show a later green-up in MODIS (gap -5.7 vs -6.4 days).
- As model inputs (choose on 2015-2020, check on 2021-2025): green-up gap, flood flag, both: all worse than baseline. v11 (linear green-up correction) is worse on 2015-2020 (9.6%) but better on 2021-2025 (5.5% vs 5.8%), so not chosen; worth retesting as more seasons come in.
- 2026: the model expects major-flooded districts 1.7 points lower against trend than the rest.
- Files: `flood_effect.csv`, `variants.csv`, `summary.json`, `coverage_width_score_plus_flood.csv`, `flood_effect.png`.

## 08_flood_maps
Step B. Satellite flood water (MODIS MOD09A1, Aug-Sep) per district and monsoon, built in the cloud. See `08_flood_maps/README.md`.
- Matches the hand-made list: extra cropland water 3.5 points for listed major floods, 0.2 for districts not listed.
- Flooded districts (at least 2 points) 2.3 points lower against trend within the same season, 2011-2025 (p 0.41); the largest floods mostly -5 to -20%.
- As model input: no gain (choose years 9.5% vs 9.2%). 2026: 15 districts flooded in 2025; forecast not lowered for them.

## 09_sentinel2
Step C. Green-up day from Sentinel-2 (HLS, 30 m) at 900 cropland points, 2017-2026. See `09_sentinel2/README.md`.
- Agrees with MODIS green-up (rho 0.73), but a weaker link to forecast error on the same rows (rho -0.06 vs -0.13). No gain at district level.
