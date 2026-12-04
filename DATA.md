# Data sources

All data used by the Punjab wheat yield baseline. One row in the model table is one district in one harvest year (36 districts, 2008–2025). Only data up to 31 March of each season is used as model input.

## Sources

| Category | Variables | Time step | Years | Source | Area covered | Licence |
|---|---|---|---|---|---|---|
| Crop (wheat) | Yield, area, production | Yearly | 2008–2020 | Pakistan Bureau of Statistics (PBS) | 36 districts | Public statistics |
| | | Yearly | 2021–2025 | Punjab Agriculture Statistics (PAS) | 36 districts | Public statistics |
| | | Yearly | 2022–2025 | Crop Reporting Service Punjab (CRS), cross-check only | 36 districts | Public statistics |
| Satellite | NDVI (crop greenness) | Every 16 days | 2007–2025 | NASA MODIS MOD13Q1 v061, via NASA AppEEARS | 250 m pixels, averaged over cropland per district | Public domain |
| Climate (rainfall) | Daily rainfall | Daily | 2007–2025 | CHIRPS v2.0 (UCSB Climate Hazards Center), via IRI Data Library | About 5 km grid, averaged over cropland | Public domain |
| Climate (temperature) | Hourly temperature, turned into daily maximum and mean (UTC+5) | Hourly to daily | 2007–2025 | ERA5-Land, Copernicus Climate Change Service | About 9 km grid, averaged over cropland | CC BY 4.0 |
| Cropland map | Share of each cell that is cropland | One map | 2021 | ESA WorldCover v200, via Microsoft Planetary Computer | 10 m, summarised on a 0.0025° (about 250 m) grid | CC BY 4.0 |
| District boundaries | District outlines | One map | 2022 | OCHA / World Food Programme, via HDX | 36 districts | CC BY-IGO |
| Soil | None | None | None | Not included (see below) | None | None |

The cropland map and district boundaries are not model inputs. They decide which pixels count when satellite and weather data are averaged for a district: only cropland pixels inside that district.

## Model features

Built by `src/features/` and joined in `data/processed/model_table.csv`.

| Group | Feature | Meaning |
|---|---|---|
| Crop | `yield_lag1` | The district's yield in the previous year |
| NDVI | `ndvi_nov` to `ndvi_mar` | Mean NDVI per month, November to March, over cropland |
| NDVI | `ndvi_peak` | Highest NDVI in the season |
| Rainfall | `rain_novmar_mm` | Total rainfall, November to March |
| Rainfall | `dry_spell_days` | Longest run of days with less than 1 mm, November to March |
| Temperature | `tmax_mar_c` | Mean daily maximum temperature in March |
| Temperature | `heat_days_mar_35` | March days with a daily maximum above 35 °C |
| Temperature | `tmean_febmar_c` | Mean daily temperature, February to March |

The target is `yield_t_ha` (tonnes per hectare).

## Data notes

- **Yield sources:** PBS for 2008–2020. PAS for 2021–2025; the PAS 2022 and 2023 editions fill 2021–2022. CRS 2022–25 is a cross-check; the largest gap from PAS is 0.37%.
- **Districts:** 36 fixed districts, mapped in `data/district_mapping.csv`. Islamabad is dropped. Districts created later are merged back into their parent districts.
- **Corrections:** Kasur and Lahore 2009–10 areas were swapped in the PBS source; corrected and flagged in `qc_note`. Jhang 2008–2009 is dropped, because Chiniot was still part of it.
- **NDVI quality:** only pixels with MODIS pixel reliability 0–1 are kept. A district-month needs at least 30% of its cropland covered by good pixels. The composite starting 22 March is dropped, because it runs past the 31 March cutoff.
- **Temperature:** the ERA5-Land daily-statistics product was too slow to request, so hourly data is downloaded and turned into daily values in Pakistan time (UTC+5).
- **2026 forecast season:** rain (CHIRPS, Oct 2025–Mar 2026), temperature (ERA5-Land, Jan–Mar 2026) and NDVI (one AppEEARS request) were downloaded on 2 December 2026 with the same sources and steps. Features are in `data/processed/forecast_2026/`. NDVI: 12 composites, 4.2% of district values missing (cloud/QA). There is no 2026 yield yet: `yield_lag1` is the 2025 yield. For a rough Punjab check we use the April 2026 provincial production estimate (22.04 Mt) and the sown area from sowing reports (16.5–16.7 million acres). Both are press-reported figures, not CRS final estimates.
- **Temperature files:** features use only the harvest-year ERA5-Land file (Jan–Mar), because February–March in Pakistan time lies inside it.
- **Rainfall:** CHIRPS v2.0 may stop being updated after December 2026 (not checked). The baseline only uses past data, so this does not matter for now. New pipelines should use CHIRPS v3.

## Why there is no soil data

Soil does not change from year to year, so each district has one fixed soil value. The models fit a separate yield trend for each district, and that trend already absorbs everything fixed about a district, soil included. Soil could only help by changing how a district reacts to weather, for example sandy soils in heat or drought. With 644 rows that effect would be small and hard to detect. Soil will be added at field level, where it varies between fields. The open option is SoilGrids (ISRIC, 250 m, CC BY 4.0).

## Compared with the reference study

| Category | Reference study | This baseline |
|---|---|---|
| Crop | Yield and area, yearly, CRS | Same variables, yearly; PBS and PAS, with CRS as a cross-check |
| Satellite | NDVI, yearly, USGS | MODIS NDVI every 16 days (NASA–USGS LP DAAC); monthly values and season peak |
| Climate | Weather, daily, Meteorological Department | Daily gridded rainfall (CHIRPS) and temperature (ERA5-Land). Station data from the Pakistan Meteorological Department is not freely available |
| Soil | Soil type and pH, yearly, Soil Fertility Authority | Not included: fixed per district and absorbed by the district trend (see above) |

## Where the data is kept

- **Raw data** (about 4.5 GB): Google Drive, `gdrive:crop-yield-data/raw`. Downloaded by the `download-data` GitHub Actions workflow, which is now switched off. Not in git.
- **Processed tables:** `data/processed/`, tracked in git. Built by the `build-features` workflow.
