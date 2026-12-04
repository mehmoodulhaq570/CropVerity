# 07 April update

Date: 2026-12-04. Next steps, step A.

## What it is
A second forecast on 15 April, to catch late damage (storms, hail, early-April heat) that the 31 March forecast cannot see.

## What changed from 02
- Forecast date: 15 April instead of 31 March.
- New inputs (`src/features/april.py`, data from `src/download/april.py`):
  - `rain_apr_mm`, `heavy_rain_days_apr` (days with 10 mm or more): CHIRPS, 1-15 April.
  - `tmax_apr_c`, `heat_days_apr_35`: ERA5-Land daily max temperature, 1-15 April, from the Open-Meteo archive on a 0.5 deg grid over cropland (Copernicus CDS is too slow from here).
  - `ndvi_late_mar` (composite 22 Mar - 6 Apr) and `ndvi_drop` (late-March NDVI minus season peak).
- Model, testing and ranges: as 02 (past-only, 2015-2025).
- Two versions: main (all April inputs) and alt (April weather only).

## How to make it
```
python -m src.download.april       # about 15 minutes
python -m src.features.april
python -m src.models.april         # about 4 minutes
```

## Results
| | 02 (31 March) | 07 main | 07 alt (no late NDVI) |
|---|---|---|---|
| Error 2015-2025 | 7.7% | 7.9% | 7.7% |
| Error 2015-2020 | 9.2% | 9.2% | 9.0% |
| Error 2021-2025 (check) | 5.8% | 6.5% | 6.2% |
| Error 2019 | 11.5% | 11.2% | 11.2% |
| Coverage 2015-2025 | 79% | 80% | 79% |
| Width | 23% | 24% | 23% |

- The April update does not beat the March forecast. It is worse on the check years 2021-2025 and only slightly better in 2019.
- Likely reasons: the 2019 hail fell on 14-17 April, mostly after this cut-off; hail is local and does not show in district rain; and six more inputs on about 10 training years mostly add noise.
- 2022 had the hottest early April (38 C average max, 14 days over 35 C) but was not a bad year, so April heat alone is not a loss signal here.
- 2026, 15 April forecast: Punjab 3.43 t/ha (31 March forecast 3.39).

## Files
- `past_predictions.csv`, `past_by_year.csv`, `summary.csv`: main version, as in 02.
- `summary.json`: main, alt and 02 side by side; 2026 Punjab values.
- `forecast_2026_april.csv`: 2026 forecast per district, April and March.
- `error_by_year.png`: chart.
