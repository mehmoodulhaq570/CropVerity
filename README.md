# Crop yield baseline

A simple, open baseline that forecasts district-level wheat yield in Punjab, Pakistan, from satellite and weather data. It tests how well the forecasts and their uncertainty ranges hold up in unusual years, such as the 2022 heatwave.

Status: planning. See [PLAN.md](PLAN.md).

## Structure

```
data/raw/         unused; raw data lives in CROP_DATA_DIR (see below)
data/processed/   clean district × year feature table
notebooks/        exploration and charts
src/download/     scripts that fetch each dataset
src/              features, training, evaluation
results/          charts and metrics
```

## Setup

```
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Data location

Raw data is large, so it is kept outside the repo. The default folder is `G:\My Drive\crop-yield-data\raw` (Google Drive for desktop). Set the `CROP_DATA_DIR` environment variable to use another folder. Processed tables stay in `data/processed/`.

Download the wheat yield sources:

```
python -m src.download.wheat_yield
```

## Data sources

- Wheat yield: Crop Reporting Service Punjab / Pakistan Bureau of Statistics
- NDVI: MODIS MOD13Q1
- Temperature: ERA5-Land
- Rainfall: CHIRPS
- Cropland: ESA WorldCover
- Boundaries: geoBoundaries / FAO GAUL

By 14labs, Lahore.
