<div align="center">

<img src="docs/logo.svg" alt="Logo: wheat ear with an uncertainty range" width="120">

# CropVerity

### Open wheat yield estimates for Punjab, Pakistan

An independent, open second opinion on district wheat yields,<br>with honest uncertainty ranges and a warning when a season is unusual.

[![Licence: MIT](https://img.shields.io/badge/licence-MIT-blue.svg)](LICENSE)
![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)
![Status: working prototype](https://img.shields.io/badge/status-working%20prototype-orange.svg)
![Coverage: 36 districts, 2008–2026](https://img.shields.io/badge/coverage-36%20districts%2C%202008--2026-green.svg)

[Why](#why-this-exists) · [Results](#results) · [2026 forecast](#2026-forecast-made-before-the-official-numbers) · [Roadmap](#roadmap) · [Get involved](#get-involved) · [Reproduce](#reproduce-it) · [Data](#data-sources)

By [Mehmood Ul Haq](https://github.com/mehmoodulhaq570) · 14labs, Lahore

<br>

<table>
  <tr>
    <td align="center" width="150"><h2>36</h2>districts of Punjab</td>
    <td align="center" width="150"><h2>18</h2>seasons tested<br>(2008–2025)</td>
    <td align="center" width="150"><h2>7.7%</h2>honest error<br>per district</td>
    <td align="center" width="150"><h2>79%</h2>of true yields<br>inside the 80% range</td>
  </tr>
</table>

</div>

---

## Why this exists

In Punjab, official district yield estimates feed decisions that move money: area-yield crop insurance, flood and loss relief, and planning. Most farmers, and many of the groups that work with them, cannot see how these numbers are made and have no independent way to check them. This hits tenant and contract farmers hardest.

This project builds that independent check. From open satellite and weather data alone, it estimates wheat yield for every Punjab district before harvest. Each estimate comes with:

- **an 80% range**, tested on past seasons, so users know how far to trust it;
- **a traffic-light flag** (green, amber, red) that says when a season is unlike past seasons and the estimate is weaker;
- **a public record of where it failed**, year by year.

Everything is open: code, processed data, results and the full test history. Anyone can rerun it and get the same numbers.

> [!IMPORTANT]
> CropVerity does not replace official statistics, and it does not claim they are wrong. It gives a second, independent number with an honest range, so that differences can be seen, asked about and checked.

## At a glance

| | |
|---|---|
| Area | 36 districts of Punjab, Pakistan |
| Crop | Wheat (about 16 million acres a year) |
| Seasons | 2008–2025 tested, 2026 forecast |
| Forecast date | 31 March, about a month before harvest |
| Inputs | Satellite greenness (NASA MODIS), rainfall (CHIRPS), temperature (ERA5-Land), cropland map (ESA WorldCover) |
| Model | District trend + XGBoost correction, conformal 80% ranges |
| Honest test error | 7.7% per district, 2015–2025, using only earlier years to train |
| Range coverage | 79% of true yields inside the 80% range |
| Licence | MIT (code), source licences for data (see below) |

## How it works

```mermaid
flowchart LR
    A[Open satellite<br/>and weather data] -->|cropland only,<br/>Nov–Mar| B[District<br/>features]
    B --> C[Trend +<br/>XGBoost]
    C -->|conformal| D[Estimate +<br/>80% range]
    B -->|compare with<br/>past seasons| E[Unusual-season<br/>flag]
    D --> F[Open district<br/>table]
    E --> F
    classDef data fill:#eef5f0,stroke:#1f5f3a,color:#1b2a22
    classDef model fill:#1f5f3a,stroke:#1f5f3a,color:#ffffff
    classDef out fill:#f6e3b0,stroke:#e8b23a,color:#1b2a22
    class A,B data
    class C model
    class D,E,F out
```

1. Download open data and keep only cropland pixels in each district.
2. Summarise each season up to 31 March: greenness, rain, dry spells, heat days, temperatures.
3. Forecast yield as the district trend plus a machine-learning correction.
4. Build the 80% range from the model's real past errors (cross-conformal prediction).
5. Score how unusual the season is against the district's own history and set a flag.

## Results

All tests below are **past-only**: the forecast for each year uses only earlier years, the way the system would have worked at the time.

| Measure (2015–2025) | Result |
|---|---|
| Mean error per district, model | 7.7% |
| Mean error per district, trend only | 7.8% |
| Share of true yields inside the 80% range | 79% |
| Average range width | ±23% |
| Worst years | 2015 (12.3% error), 2019 (11.5%) |

![Error and range coverage by year](results/02_past_only/failure_by_year.png)

**What this says, plainly:**

- Weather and satellite data barely beat the district trend. Earlier Punjab studies found the same. This project reports it instead of hiding it.
- The ranges are honest on average (79% against a target of 80%), but not in every year.
- They fail when a season is unlike the training years (2019 was the wettest, coolest, greenest season in the data up to then, and the model expected a record crop that did not come), and when damage comes after the forecast date (hail on 14–17 April 2019).

### The unusual-season flag

Because the ranges fail in unusual seasons, each district-season gets a flag based on how far its inputs are from that district's past seasons.

| Flag | Seasons | Mean error | Inside the 80% range |
|---|---|---|---|
| Green (normal) | 280 | 7.0% | 82% |
| Amber (somewhat unusual) | 73 | 8.1% | 75% |
| Red (very unusual) | 43 | 9.1% | 65% |

The flag works as a warning: red seasons are clearly less reliable. It does not yet predict the size of each district's error, and red seasons cannot simply be fixed with wider ranges, because in a bad season the whole province shifts one way. That is the main open problem.

### 2026 forecast, made before the official numbers

> [!NOTE]
> **Forecast first, official numbers later.** The 2026 forecast was made on 2 December 2026 and committed to this repo on **4 December 2026** (commit `28fb199`), before Punjab published its 2026 district yields. The commit date is the public record. It will be scored against the official figures when they appear, whether it does well or not.

| | t/ha |
|---|---|
| Forecast, Punjab average | 3.39 |
| 80% range | 3.03–3.74 |
| Trend only | 3.35 |
| 2025 official yield | 3.36 |
| Rough check from published provincial totals | about 3.26–3.30 |

All 36 districts are flagged green, but the February–March mean temperature was the highest since 2008. Per-district numbers: [`results/01_baseline_loyo/forecast_2026.csv`](results/01_baseline_loyo/forecast_2026.csv).

### What we tried, and what did not help

Every experiment is kept, with its own folder and write-up, including the ones that failed. Full table: [`results/README.md`](results/README.md).

| Run | Idea | Outcome |
|---|---|---|
| 01 | First baseline, leave one year out | 7.0% error; too optimistic, it saw later years |
| 02 | Past-only testing | **The benchmark:** 7.7% error, 79% coverage |
| 03 | Eight model variants | No gain that holds on the check years |
| 04 | Unusual-season flag | Works as a warning (coverage 82% → 65%) |
| 05 | Wider ranges in flagged seasons | Slightly better green ranges; red seasons still missed |
| 06 | Floods and green-up date | Late green-up goes with lower yield (p = 0.0002), not yet usable |
| 07 | Second forecast on 15 April | No gain |
| 08 | Satellite flood maps | Match the official flood list; no gain as input |
| 09 | Sentinel-2 green-up at 30 m | Agrees with MODIS; no gain at district level |

## Working with farmers

A forecast about farmers is not enough. It has to be useful to them. We have started by speaking directly with farmers in Punjab (5 so far) about crop insurance, flood relief, and whether a forecast that says "we are not sure" would be useful to them. Next, we are approaching farmer networks and research partners to check estimates against field reports.

## Roadmap

| Step | What |
|---|---|
| Now | Score the 2026 forecast against official district yields |
| Next | Check estimates against farmer and field reports with partner networks |
| Next | Public district dashboard and an Urdu summary for each season |
| Later | Rice and cotton; damage estimates after floods |
| Later | A method that other data-poor regions can reuse |

## Get involved

| If you are | You can help by |
|---|---|
| A farmer group or NGO in Punjab | Sharing field reports of yield or damage, so estimates can be checked on the ground |
| A researcher | Testing new inputs or methods against the benchmark (run 02); every result, good or bad, gets its own run folder |
| A journalist or policy worker | Using the district tables and ranges, and asking about any number that looks wrong |
| A developer | Helping with the public dashboard and Urdu summaries |

Open an [issue](https://github.com/mehmoodulhaq570/CropVerity/issues) to start a conversation.

## Reproduce it

<details>
<summary>Setup</summary>

```
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Raw data goes to `data/raw/`. Set the `CROP_DATA_DIR` environment variable to use another folder. Run all scripts from the repo root as modules.

Logins needed for downloads:
- NASA Earthdata (NDVI): `~/_netrc` with `machine urs.earthdata.nasa.gov`.
- Copernicus CDS (ERA5-Land): `~/.cdsapirc`, and accept the ERA5-Land licence on the CDS website.

</details>

<details>
<summary>Run locally</summary>

```
python -m src.download.wheat_yield
python -m src.process.extract_crs
python -m src.process.extract_pas
python -m src.process.build_wheat_table

python -m src.download.boundaries
python -m src.download.worldcover
python -m src.process.cropland_mask

python -m src.download.chirps
python -m src.download.era5_land
python -m src.download.ndvi_appeears submit     # then: status, download

python -m src.features.weather
python -m src.features.ndvi
python -m src.features.build_table

python -m src.models.train      # about 6 minutes, writes results/01_baseline_loyo/
python -m src.models.train --scheme past   # past-only testing, about 2 minutes, writes results/02_past_only/
python -m src.models.report     # failure chart from saved results
```

Forecast a new season (here 2026). Its data goes to separate folders (`data/raw/ndvi_2026/`, `data/processed/forecast_2026/`), so the 2008–2025 tables do not change:

```
python -m src.download.chirps 2026
python -m src.download.era5_land 2026
python -m src.download.ndvi_appeears submit 2026   # then: status 2026, download 2026
python -m src.features.weather --year 2026
python -m src.features.ndvi --year 2026
python -m src.models.forecast --year 2026
```

Download scripts skip files that already exist, so they can be run again after an interruption.

</details>

<details>
<summary>Run in the cloud</summary>

GitHub Actions workflows do the downloads and the feature build on GitHub's servers and store the data in Google Drive (`crop-yield-data/`), so no local machine or fast connection is needed.

- `download-data` runs every hour. It downloads only files that are not yet in Drive and uploads them.
- `build-features` runs after each download. Once all raw data is in Drive, it builds `data/processed/model_table.csv`, uploads it to Drive, commits it to the repo and turns off the hourly downloads.

Repository secrets: `EARTHDATA_USER`, `EARTHDATA_PASSWORD`, `CDSAPI_KEY`, and `RCLONE_CONFIG` (an rclone config with a Google Drive remote named `gdrive`).

</details>

### Repository layout

```
data/district_mapping.csv   district names in all sources -> 36 fixed districts
data/raw/                   downloaded files (not in git)
data/processed/             clean tables and masks (small ones are in git)
src/download/               one script per data source
src/process/                wheat yield table, cropland mask
src/features/               weather and NDVI features, model table
src/models/                 models, ranges, flags, charts
.github/workflows/          cloud download and build jobs
results/                    one folder per run (see results/README.md)
```

More detail: [PLAN.md](PLAN.md) (plan and method), [DATA.md](DATA.md) (every data source and feature), [CHANGELOG.md](CHANGELOG.md).

## Data sources

| Data | Source | Licence |
|---|---|---|
| Wheat area and production | Pakistan Bureau of Statistics (2008–2020), Punjab Agriculture Statistics (2021–2025), Crop Reporting Service Punjab (cross-check) | public statistics |
| NDVI | NASA MODIS MOD13Q1 v061, via AppEEARS | public domain |
| Temperature | ERA5-Land hourly, Copernicus Climate Change Service | CC BY 4.0 |
| Rainfall | CHIRPS v2.0 daily (UCSB Climate Hazards Center), via IRI Data Library | public domain |
| Cropland | ESA WorldCover 2021 v200, via Microsoft Planetary Computer | CC BY 4.0 |
| District boundaries | OCHA / World Food Programme, 2022, via HDX | CC BY-IGO |

**Known data caveat.** Official yields come from PBS up to 2020 and from Punjab Agriculture Statistics from 2021. The newer source varies less from year to year, and the two do not overlap, so the lower errors after 2021 should be read with care.

## Licence and citation

Code is released under the [MIT Licence](LICENSE). Data keeps the licence of its source.

If you use this work, please cite:

> Mehmood Ul Haq (2026). *CropVerity: open wheat yield estimates for Punjab, Pakistan*. 14labs. https://github.com/mehmoodulhaq570/CropVerity

Questions, corrections and field reports are welcome: please [open an issue](https://github.com/mehmoodulhaq570/CropVerity/issues).
