# 01 Baseline (leave one year out)

Date: 2026-11-30 (2026 forecast added 2026-12-02). Phases 6-8. Commits 247a818, 2a9178c, 427fca7.

## What it is
The first baseline. District wheat yield (t/ha) for 36 Punjab districts, 2008-2025.
- Models: trend reference (own linear trend per district), linear, random forest, XGBoost. The ML models predict how far a year falls above or below the district trend.
- Inputs (12, all up to 31 March): last year's yield; Nov-Mar rain, dry spells, March max temp, March heat days over 35 C, Feb-Mar mean temp; NDVI Nov-Mar by month and peak.
- Testing: each year held out in turn; the model trains on all other years.
- Ranges: 80% conformal ranges, calibrated by holding out each training year once more.

## What changed from the previous run
Nothing; this is the first run.

## Weakness
The test lets the model learn from later years (2019 is forecast with 2020-2025 in training). Numbers are about 1 point too good. Run 02 fixes this.

## How to make it
```
python -m src.models.train      # about 6 minutes
python -m src.models.report     # failure chart
python -m src.models.forecast   # 2026 forecast
```

## Results
- Error 2008-2025: XGBoost 7.0%, trend 7.1%. On 2015-2025: XGBoost 6.8%, trend 6.9%.
- 80% range coverage 80%, width about 21%.
- Worst year 2019 (12.9%, 47% of districts inside range).
- 2026 forecast: Punjab 3.39 t/ha, 80% range 3.03-3.74.

## Files
- `loyo_predictions.csv`: one row per district, year and model.
- `loyo_by_year.csv`: error per year and model; coverage and width for XGBoost.
- `summary.csv`: normal years against 2022.
- `error_by_year.png`, `failure_by_year.png`, `ranges_2022.png`: charts.
- `forecast_2026.csv`, `forecast_2026_season.csv`, `forecast_2026.meta.json`: dated 2026 forecast.
