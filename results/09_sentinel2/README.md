# 09 Sentinel-2 green-up

Date: 2026-12-06. Next steps, step C.

## What it is
A sharper green-up date from Sentinel-2 (30 m) instead of MODIS (250 m), to see if it explains the forecast errors better than the MODIS green-up in run 06.

## What changed from 06
- Data: HLS Sentinel-2 (HLSS30 v2.0) NDVI and Fmask cloud mask at 900 sample points, 25 per district, cells that are at least 90% cropland. Seasons 2017-2026, dates up to 31 March. NASA AppEEARS point task `8028b00c-439d-4aa6-98d9-956d10cccc2b`.
- Green-up per point: same half-way-to-peak rule as `src/features/greenup.py`, on clear dates (Fmask bits 1-5 zero), smoothed with a running median over 3 dates. Points with peak - low < 0.15 are skipped. District value = median over points (at least 5).
- Gap = green-up day minus the district's mean over earlier seasons (at least 2, so from 2019). MODIS gap as in run 06.
- No new model input: before 2019 the gap is missing, so a past-only model would train mostly on empty rows. The test uses the run 02 forecasts instead.

## How to make it
```
python -m src.download.hls_appeears download
python -m src.features.greenup_s2      # about 1 minute
python -m src.models.sentinel2         # a few seconds
```

## Results
- 7,355 of 8,988 point-seasons usable; median 22 clear dates per point and season.
- Sentinel-2 and MODIS agree: rho 0.73 on the green-up day (0.68 within season), Sentinel-2 on average 1.7 days later.
- Signal, 2019-2025, same 242 district-seasons:

| Gap against yield vs 31 March forecast (run 02) | Sentinel-2 | MODIS |
|---|---|---|
| All seasons | rho -0.06 (p 0.38) | rho -0.13 (p 0.05) |
| Within season | rho 0.06 (p 0.33) | rho 0.04 (p 0.51) |
| Linear correction, error 2021-2025 (02: 5.85%) | 5.89% | 5.65% |

- Sentinel-2 is not a sharper signal. It is weaker than MODIS on the same rows, and neither works within a season, so what MODIS picks up is mostly whole-season timing, not which district does worse.
- More than 10 days late: 11 district-seasons by Sentinel-2, yield 3.4% above forecast (others +2.1%). Not a warning sign.
- Green-up has moved earlier over the years (Punjab mean day 96 in 2018, 71 in 2023), so most gaps against the past mean are negative. A short series (from 2017) makes the district normal weak.
- 2026: mean gap -6.3 days; only Lahore more than 10 days late.
- Verdict: no gain. The MODIS green-up from run 06 stays the better of the two. A finer image of the same signal does not add information at district level; it may still help at field level (FieldProof).

## Files
- `summary.json`: all numbers above.
- `greenup_s2_vs_modis.csv`: district-season green-up days, gaps and run 02 errors.
- `signal_by_year.csv`: rho per season for both sources.
- `greenup_2026.csv`: 2026 Sentinel-2 green-up per district.
- `sentinel2_greenup.png`: chart.
- Point values: `data/processed/greenup_s2_points.csv`; district table: `data/processed/greenup_s2_district_season.csv`.
