# Crop yield baseline

A simple, open baseline that forecasts district-level wheat yield in Punjab, Pakistan, from satellite and weather data. It tests how well the forecasts and their uncertainty ranges hold up in unusual years, such as the 2022 heatwave.

Status: data collection. The wheat yield table, boundaries and cropland mask are done. NDVI and weather data are being downloaded. Models come next. See [PLAN.md](PLAN.md) and [CHANGELOG.md](CHANGELOG.md).

## Scope

- 36 Punjab districts, harvest years 2008–2025.
- Target: wheat yield in t/ha.
- Inputs: NDVI, rainfall and temperature for November–March, averaged over cropland only. Only data up to 31 March of each season is used.

## Structure

```
data/district_mapping.csv   district names in all sources -> 36 fixed districts
data/raw/                   downloaded files (not in git)
data/processed/             clean tables and masks (small ones are in git)
src/download/               one script per data source
src/process/                wheat yield table, cropland mask
src/features/               weather and NDVI features, model table
.github/workflows/          cloud download and build jobs
notebooks/                  exploration and charts
results/                    charts and metrics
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
