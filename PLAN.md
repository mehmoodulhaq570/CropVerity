# Plan: Punjab wheat yield baseline

Status: draft for review. No code yet. Each item marked **Decide** needs an answer before coding starts.

## 1. Goal

Build a simple, open baseline that predicts district-level wheat yield in Punjab, Pakistan. Measure how much it fails in an unusual year (the 2022 heatwave), and whether its uncertainty ranges catch that failure.

This is step one of a larger idea: honest crop forecasts for extreme seasons in Pakistan. It is also the "progress so far" for the Mozilla Fellowship letter of intent (due 17 Dec 2026).

## 2. Research questions

1. How accurate is a simple satellite and weather model for Punjab wheat yield in normal years?
2. How much worse is it in 2022?
3. Do the uncertainty ranges widen or still contain the true yield in 2022?
4. Which inputs matter most (NDVI, heat, rain, last year's yield)?

## 3. Scope

**In scope:**
- Wheat (rabi season)
- Punjab districts
- About 2008–2025 (based on data found)
- End-of-season forecast using data up to March

**Out of scope for now:**
- Other crops and provinces
- Field-level prediction
- Deep learning
- Farmer-facing app
- Mid-season forecasts at several dates (phase 2)

## 4. Pipeline

```mermaid
flowchart LR
    A[Yield stats] --> D[Feature table]
    B[Satellite NDVI] --> D
    C[Weather data] --> D
    D --> E[Train models]
    E --> F[Test and chart]
```

## 5. Data

| # | Data | Source | Use | Risk |
|---|---|---|---|---|
| 1 | Wheat yield by district and year | Crop Reporting Service Punjab, or Pakistan Bureau of Statistics *Agricultural Statistics of Pakistan* | Target | High. May be PDF only, with gaps, or district names that changed |
| 2 | District boundaries (admin level 2) | geoBoundaries or FAO GAUL | Average pixels per district | Medium. Boundaries changed when new districts were created |
| 3 | Cropland mask | ESA WorldCover 10 m | Keep farmland pixels only | Low |
| 4 | NDVI | MODIS MOD13Q1, 250 m, 16-day | Crop greenness Nov–Mar | Low |
| 5 | Temperature | ERA5-Land daily | Heat days, mean temp Feb–Mar | Low |
| 6 | Rainfall | CHIRPS daily | Season rainfall, dry spells | Low |

**Decide:** Earth Engine or direct downloads. Earth Engine is easier, but it is free only for non-commercial and research use. Check whether 14labs use qualifies, or register under the UET student affiliation. Direct downloads from NASA, Copernicus and UCSB are free for all.

**Decide:** how to handle districts that split over the years. Options:
- merge them back to the old boundaries
- drop the affected years

## 6. Features (per district, per season)

- NDVI: monthly mean for Nov, Dec, Jan, Feb, Mar, plus the season peak
- Heat: number of days above 35°C in March, and mean max temperature in March
- Rain: total rainfall Nov–Mar, and the longest dry spell
- History: last year's yield, and the district's 3-year average
- District ID: as a category, or left out

Only data up to 31 March is used, so no information from after harvest leaks in.

## 7. Models

| Model | Why |
|---|---|
| Reference: district average + linear trend | Strongest simple baseline in earlier Punjab work. Must beat it |
| Linear regression | Simple, explainable check |
| Random forest | Strong on small tabular data |
| XGBoost | Main baseline |

**Uncertainty:** conformal prediction (MAPIE) around XGBoost, with an 80% range. Quantile XGBoost is the backup option.

## 8. Evaluation

- **Leave-one-year-out:** train on all other years, predict the held-out year, and repeat for every year.
- **Metrics:**
  - mean absolute % error per year
  - coverage: share of districts where the true yield falls inside the range
  - average range width
- **Main comparison:** normal years against 2022.
- **Output:**
  - one chart of error per year, with 2022 highlighted
  - one chart of predicted range against true yield for 2022
  - one results table

**Done means:** a sentence like "Normal-year error X%, 2022 error Y%, coverage Z%", backed by code and charts in a public repo.

## 9. Setup

- Python 3.11, virtual environment
- Libraries: pandas, numpy, geopandas, earthengine-api, scikit-learn, xgboost, mapie, matplotlib (see `requirements.txt`)
- A laptop is enough. No GPU needed.
- Raw data is not committed. Download scripts rebuild it.

## 10. Timeline

| Day | Task |
|---|---|
| 1–2 | Get and clean the wheat yield table |
| 3 | Set up data access, download NDVI, weather, boundaries |
| 4 | Build the feature table |
| 5 | Reference, linear, RF and XGBoost with leave-one-year-out |
| 6 | Uncertainty ranges, 2022 charts |
| 7 | README, results, push to GitHub |
| Added 2026-12-02 | Forecast 2026 before official district yields; compare when CRS/PAS publish them |

## 11. Risks

| Risk | Plan |
|---|---|
| Yield data hard to get or messy | Start with it. Fall back to national tables or fewer districts |
| Few rows (~700) | Keep models simple, use leave-one-year-out testing |
| District boundary changes | Merge to a fixed set of districts |
| 2022 drop is small at district level | Report honestly. Also test other low-yield years |
| Earth Engine licence | Switch to direct downloads |

## 11b. Related work and what we add (found 2026-11-26)

Three public GitHub projects (2026, 0 stars, student work) already model Punjab district wheat yield:
- aabiakhan170/punjab-wheat-yield-prediction
- pakeezaafzaal/wheat-yield-punjab
- Kasa-e-Fatima/Crop-yield-prediction-Punjab

All three use:
- PBS yield data for 2008–2020, 36 districts
- NASA POWER weather taken at point locations
- no satellite data

Two of them use leave-one-year-out testing with conformal intervals.

Their findings:
- "District average + trend" is a hard baseline to beat.
- Weather cut error by only about 4%.
- Random splits badly overstate accuracy.

What we add:
1. **Satellite NDVI over cropland.** This measures the crop itself, not just the weather.
2. **Recent years: 2021–2025, including the 2022 heatwave.** None of them cover this.
3. **Gridded ERA5-Land and CHIRPS averaged over cropland,** instead of one point per district.
4. **Focus on extreme years:** does error and interval coverage hold when it matters?

**Model change:** add "district average + linear trend" as the main reference model. Our models must beat it.

## 12. Decisions

Made (2026-11-26):
- **GitHub:** public repo on the personal account (mehmoodulhaq570).
- **Licence:** MIT.
- **Target:** wheat yield in t/ha, not total production. Production can be derived later as yield × area.
- **Level:** individual Punjab districts.
- **Objective:** both accuracy and extreme-weather behaviour. The main emphasis is how predictions fail in extreme years.
- **Data access:** direct downloads (NASA AppEEARS, Copernicus CDS API, CHIRPS from UCSB). No Earth Engine.
  - NASA AppEEARS for MODIS NDVI.
  - Copernicus CDS API for ERA5-Land.
  - CHIRPS files from UCSB.

Yield sources found (2026-11-26). Proposed range: 2008–2025.

| Source | Years | Format | Notes |
|---|---|---|---|
| PBS via Open Data Pakistan, from *Social Indicators of Punjab* | 2007-08 to 2019-20 | CSV, 3 KB | 36 districts + divisions. Contains area only; production and yield are in other files or the PDF. No licence. Outliers: Kasur 2009-10, Lahore 2009-10 |
| Ministry of National Food Security, *Wheat Policy Analysis 2023-24* (API Series 287) | 2012-13 to 2022-23 | PDF annex | District area, yield (kg/ha) and production. Covers 2022 |
| Crop Reporting Service Punjab, historical district wheat | 2022-23 to 2024-25 | PDF | Includes new districts (e.g. Murree). CRS often uses acres and maunds |
| CRS final Rabi estimate PDFs (per year) | Various | PDF | Fallback to fill gaps and cross-check |

2003–2007 would need older yearbooks. Dropped for the baseline.

- **Yield source:** combine the three sources above for 2008–2025, cross-checking the years where they overlap.
- **District splits:**
  - Use a fixed set of 36 districts (as in PBS 2008–2020).
  - Merge new districts (Murree, Talagang, Wazirabad, Kot Addu, Taunsa) into their parent district by summing area and production, then recalculating yield.
  - Keep Chiniot as its own district, and drop 2008–09 for Chiniot and Jhang.
  - Satellite and weather data use the same 36 boundaries.
  - The mapping lives in `data/district_mapping.csv`.

## Part 2: forecasting under climate shocks (agreed 2026-12-04)

Working title: *Uncertainty-Aware Wheat Yield Forecasting Under Climate Shocks in Punjab, Pakistan.*

Goal: by 31 March, forecast district yield, flag unusual seasons (green / amber / red) and widen the range when the season is unusual.

Two kinds of failure:
- **Unusual inputs.** The season is unlike the training years (2019: record wet, cool, green). Can be seen in the inputs.
- **Hidden damage.** Damage the inputs do not show (April hail, flood-damaged land, disease). Needs outside data (flood history) or a later forecast.

| Phase | What | Days |
|---|---|---|
| 9 | Past-only testing: test 2015-2025, train on earlier years only, ranges calibrated on earlier years only | 1 |
| 10 | Unusual-season score per district-year against past values; green/amber/red; test if score goes with error | 1.5 |
| 11 | Ranges that widen with the score (normalized conformal); rerun 2026 with flags | 1 |
| 12 | Flood table (2010, 2014, 2022, 2023, 2025 floods, next wheat season) and NDVI green-up date | 3 |
| 13 | Small model changes (only if time) | 1-2 |
| 14 | Write-up for the LOI | 1 |

Results: one folder per run in `results/` (`01_baseline_loyo/`, `02_past_only/`, ...), listed in `results/README.md`.
Leave-one-year-out stays as a secondary check.
