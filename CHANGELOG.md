# Changelog

## [Unreleased]
- Project structure, README, plan and MIT licence.
- Raw data now stored in `data/raw/` by default. Set `CROP_DATA_DIR` to change it.
- Download script: curl fallback now fails on HTTP errors instead of saving an error page.
- Extract district wheat area, production and yield from the CRS 2022-25 PDF.
- Extract district wheat tables from Punjab Agriculture Statistics 2022-2025.
- District name mapping to 36 fixed districts (`data/district_mapping.csv`).
- District x year wheat yield table, 2008-2025 (`data/processed/wheat_yield_district_year.csv`).
- Punjab district boundaries, 36 districts, from OCHA/WFP (`data/processed/punjab_districts_36.gpkg`).
- Cropland fraction grid at about 250 m from ESA WorldCover 2021 (`data/processed/cropland_frac_250m.tif`).
- MODIS NDVI download script using NASA AppEEARS (`src/download/ndvi_appeears.py`).
- CHIRPS daily rainfall and ERA5-Land hourly temperature download scripts.
- Cloud download job (GitHub Actions, hourly) that copies all raw data to Google Drive and skips files already there.
- Weather features (Nov-Mar rain, longest dry spell, March heat) and NDVI features per district, over cropland only.
- Model table that joins yield, weather and NDVI features (`data/processed/model_table.csv`).
- Cloud build job that makes the model table once all data is in Drive, commits it and stops the hourly downloads.
- README updated: current status, how to run locally and in the cloud, data sources with licences.
- Fix: cloud NDVI download failed because its output folder did not exist.
- Models with leave-one-year-out testing: trend reference, linear, random forest, XGBoost (`src/models/train.py`).
- 80% conformal ranges around XGBoost, error and coverage for normal years against 2022, two charts.
- Synthetic test table for the model code (`src/models/synthetic.py`).
- `DATA.md`: all data sources, model features and data notes in one place.
- README results section: error table, range coverage, why 2019 failed, and the 2021 data source caveat.
- Failure chart: error and range coverage by year (`results/failure_by_year.png`, `src/models/report.py`).
- Removed the empty `notebooks/` folder.
