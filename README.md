# Crop yield baseline

A simple, open baseline that forecasts district-level wheat yield in Punjab, Pakistan, from satellite and weather data. It tests how well the forecasts and their uncertainty ranges hold up in unusual years, such as the 2022 heatwave.

Status: first results done (December 2026). See [PLAN.md](PLAN.md) and [CHANGELOG.md](CHANGELOG.md).

## Scope

- 36 Punjab districts, harvest years 2008–2025 (644 district-years).
- Target: wheat yield in t/ha.
- Inputs: NDVI, rainfall and temperature for November–March, averaged over cropland only. Only data up to 31 March of each season is used, so the forecast comes about a month before harvest.

## Results

Each year is held out in turn. The trend, the model and the uncertainty range are all fitted on the other years only.

### Error

Mean absolute % error per district:

| Model | Normal years | 2022 |
|---|---|---|
| Trend reference (district average + trend, no weather, no satellite) | 7.2 | 5.0 |
| Linear | 7.5 | 5.3 |
| Random forest | 7.1 | 4.7 |
| XGBoost | 7.1 | 5.2 |

Weather and satellite data barely improve on the district trend. This matches earlier Punjab studies (see PLAN.md, section 11b).

### Uncertainty ranges

XGBoost gets an 80% range from cross-conformal prediction by year. Overall, 79% of true yields fall inside their range, and a range is about ±21% wide. So the ranges are honest on average, but not in every year.

![Error and range coverage by year](results/failure_by_year.png)

### Where it fails

- **2022 was not a bad year at district level.** March 2022 had the most heat days in the data (about 9 days over 35 °C per district), but the official mean yield was 3.01 t/ha, against 3.05 in 2021. The models did well (about 5% error, 97% coverage).
- **2019 is the worst year** (12.9% error, only 47% of districts inside their range). The model over-predicted 35 of 36 districts. November–March 2019 was the wettest, coolest and greenest season in the data up to then, so the model expected a record crop, but Punjab yield fell 3% from 2018. The largest misses were in the north and the rice–wheat zone (Gujrat +30%, Gujranwala, Mandi Baha-ud-Din, Chakwal, Mianwali).
  - Hail and rain on 14–17 April 2019 damaged wheat that was ready for harvest. This came after the 31 March cutoff, so the model could not see it. Official estimates put the loss at about 150,000 t, under 1% of Punjab output, mostly in southern districts. So it explains only part of the miss.
  - The rest looks like extrapolation: the model learned that "wet, cool and green" means a good crop, and 2019 was outside the range of its training seasons. Rust, waterlogging or late sowing after rice may have played a part. We have not checked these.
- **2010 and 2015** are the next worst years, with coverage below 80%.

The lesson: the ranges fail when a season is unlike the training years, and when damage comes after the forecast date. A useful forecast should say when a season is unusual, not only give a range.

### Caveat: data source change in 2021

Yields for 2008–2020 come from PBS and for 2021–2025 from Punjab Agriculture Statistics (PAS). Errors are lower after 2021 (4–5%). Year-to-year changes at district level are also smaller in PAS (SD 9% against 15% in PBS). But PBS 2018–2020 alone is about as calm as PAS, and the two sources do not share any years. So we cannot tell whether recent years are calmer or the newer source is smoother. Treat the low recent errors with care.

## Structure

```
data/district_mapping.csv   district names in all sources -> 36 fixed districts
data/raw/                   downloaded files (not in git)
data/processed/             clean tables and masks (small ones are in git)
src/download/               one script per data source
src/process/                wheat yield table, cropland mask
src/features/               weather and NDVI features, model table
src/models/                 models, ranges, charts
.github/workflows/          cloud download and build jobs
results/                    predictions, metrics and charts
```

## Setup

```
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Raw data goes to `data/raw/`. Set the `CROP_DATA_DIR` environment variable to use another folder. Run all scripts from the repo root as modules.

Logins needed for downloads:
- NASA Earthdata (NDVI): `~/_netrc` with `machine urs.earthdata.nasa.gov`.
- Copernicus CDS (ERA5-Land): `~/.cdsapirc`, and accept the ERA5-Land licence on the CDS website.

## Run locally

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

python -m src.models.train      # about 6 minutes, writes results/
python -m src.models.report     # failure chart from saved results
```

Download scripts skip files that already exist, so they can be run again after an interruption.

## Run in the cloud

Two GitHub Actions workflows do the downloads and the feature build on GitHub's servers and store the data in Google Drive (`crop-yield-data/`), so no local machine or fast connection is needed.

- `download-data` runs every hour. It downloads only files that are not yet in Drive and uploads them.
- `build-features` runs after each download. Once all raw data is in Drive, it builds `data/processed/model_table.csv`, uploads it to Drive, commits it to the repo and turns off the hourly downloads.

Repository secrets: `EARTHDATA_USER`, `EARTHDATA_PASSWORD`, `CDSAPI_KEY`, and `RCLONE_CONFIG` (an rclone config with a Google Drive remote named `gdrive`).

## Data sources

Full details (time steps, years, features, data notes): [DATA.md](DATA.md).

| Data | Source | Licence |
|---|---|---|
| Wheat area and production | Pakistan Bureau of Statistics (2008–2020), Punjab Agriculture Statistics (2021–2025), Crop Reporting Service Punjab (cross-check) | public statistics |
| NDVI | NASA MODIS MOD13Q1 v061, via AppEEARS | public domain |
| Temperature | ERA5-Land hourly, Copernicus Climate Change Service | CC BY 4.0 |
| Rainfall | CHIRPS v2.0 daily (UCSB Climate Hazards Center), via IRI Data Library | public domain |
| Cropland | ESA WorldCover 2021 v200, via Microsoft Planetary Computer | CC BY 4.0 |
| District boundaries | OCHA / World Food Programme, 2022, via HDX | CC BY-IGO |

By 14labs, Lahore.
