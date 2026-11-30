"""Synthetic model table for testing src.models.train before the real data arrives.

Uses the real districts, years and yields, and adds fake weather and NDVI columns.
Planted signal: yield falls with March heat, rises with NDVI. 2022 gets a strong
March heat shock and its yields are cut, so the test can show the 2022 effect.

Not real data. Do not commit the output.
Run from the repo root:
    python -m src.models.synthetic <out.csv>
"""

import sys

import numpy as np
import pandas as pd

from src.config import PROCESSED


def main() -> None:
    out = sys.argv[1]
    rng = np.random.default_rng(0)
    y = pd.read_csv(PROCESSED / "wheat_yield_district_year.csv")[["district", "year", "yield_t_ha"]]
    n = len(y)
    heat = rng.normal(31, 1.5, n) + np.where(y.year == 2022, 4.0, 0.0)
    ndvi = rng.normal(0.55, 0.06, n)
    rain = rng.gamma(2.0, 50.0, n)
    # cut yield where it is hot and lift it where NDVI is high
    y["yield_t_ha"] = y.yield_t_ha * (1 - 0.03 * (heat - 31)) * (1 + 0.8 * (ndvi - 0.55)) \
        * rng.normal(1, 0.03, n)
    lag = y.assign(year=y.year + 1).rename(columns={"yield_t_ha": "yield_lag1"})
    df = y.merge(lag, on=["district", "year"], how="left").assign(
        rain_novmar_mm=rain,
        dry_spell_days=rng.integers(10, 60, n),
        tmax_mar_c=heat,
        heat_days_mar_35=np.clip(np.round((heat - 31) * 3 + rng.normal(0, 1, n)), 0, 31),
        tmean_febmar_c=heat - 9 + rng.normal(0, 0.5, n),
        ndvi_nov=ndvi * 0.4, ndvi_dec=ndvi * 0.6, ndvi_jan=ndvi * 0.85, ndvi_feb=ndvi,
        ndvi_mar=ndvi * 0.95 + rng.normal(0, 0.02, n), ndvi_peak=ndvi * 1.02,
    )
    df.to_csv(out, index=False, float_format="%.4f")
    print(f"{out}: {len(df)} rows (synthetic)")


if __name__ == "__main__":
    main()
