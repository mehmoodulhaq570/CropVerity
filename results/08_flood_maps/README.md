# 08 Flood maps

Date: 2026-12-06. Next steps, step B.

## What it is
Flood water seen from satellite, for every district and monsoon 2007-2025, instead of the hand-made flood list used in run 06. Tested as a damage signal and as a model input.

## What changed from 06
- Data: MODIS MOD09A1 (500 m, 8-day), Aug-Sep of each monsoon, NASA AppEEARS task `3c53a5ce-9e93-4ae5-a2a8-9f5bcc8c5534`. Downloaded and processed in the cloud (`appeears-to-drive` workflow), raw files in Drive.
- `src/features/flood.py`: a cropland pixel counts as water if MNDWI > 0 and NIR < 0.15 in any clear composite. `excess_water` = cropland water share minus the district's median over earlier monsoons (% points; past-only). Table: `data/processed/flood_district_monsoon.csv`.
- Flooded = `excess_water` of at least 2 points. This cut-off was fixed before looking at yields.
- Model: as 02, plus `excess_water` (main) or a flooded 0/1 flag (alt). Past-only, 2015-2025. Choose on 2015-2020, check on 2021-2025.

## How to make it
```
# cloud: GitHub workflow appeears-to-drive (task flood) builds the flood table
python -m src.features.flood        # only if the raw files are on this PC
python -m src.models.flood_maps     # about 8 minutes
```

## Results
Check against the hand-made list (seasons 2011-2026):

| Flood list | n | Mean extra water | Flooded by satellite |
|---|---|---|---|
| major | 24 | 3.5 points | 50% |
| minor | 24 | 2.7 points | 42% |
| not on list | 528 | 0.2 points | 6% |

- The satellite maps agree with the list, and cover every district and season. Half of the listed "major" floods show little extra cropland water: those reports may name a district where the water stayed near the river.
- Effect, all seasons 2011-2025 pooled (37 flooded district-seasons): yield against trend, compared within the same season, is 2.3 points lower in flooded districts (-2.1% vs +0.2%). Permutation test within seasons p = 0.41: not clear. More water goes with lower yield (rho -0.11, p 0.01), carried by the largest floods (above 5 points: mostly -5 to -20%).
- Run 02 forecasts for flooded districts, 2015-2025 (n = 25): error 6.3% (others 7.8%), coverage 72% (others 79%).
- As input:

| | 02 | 08 main (extra water) | 08 alt (flooded flag) |
|---|---|---|---|
| Error 2015-2025 | 7.7% | 8.0% | 7.9% |
| Error 2015-2020 (choose) | 9.2% | 9.5% | 9.4% |
| Error 2021-2025 (check) | 5.8% | 6.1% | 6.0% |
| Coverage | 79% | 78% | 78% |
| Width | 23% | 23% | 23% |

- Verdict: no gain as a model input (02 is chosen). Flooded seasons are too few (37 rows in 15 years) for the model to learn from. The maps are useful as a check and as a warning for large floods.
- 2026: 15 districts flooded in the 2025 monsoon (Multan, Bahawalpur, Pakpattan, Muzaffargarh, Rajanpur, Jhang, Khanewal, Okara, Vehari, Rahim Yar Khan, Kasur, Nankana Sahib, Hafizabad, Lahore, T.T.Singh). The 31 March forecast for them is +1.2% against trend (others +1.7%), so the forecast does not lower them. Multan (14.7 points) and Bahawalpur (9.0) are the cases to watch.

## Files
- `summary.json`: all numbers above.
- `check_against_list.csv`: satellite water by flood-list level.
- `flood_vs_yield.csv`: extra water and yield against trend per district-season.
- `flooded_2026.csv`: 2026 forecast against trend, with extra water.
- `past_predictions.csv`, `past_by_year.csv`, `summary.csv`: main version, as in 02.
- `flood_maps.png`: chart.
