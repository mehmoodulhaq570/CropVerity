"""Build the district x year wheat yield table, 2008-2025, 36 districts.

Sources, by harvest year (2007-08 -> 2008):
  2008-2020  PBS CSVs (area '000 ha, production '000 t)
  2021-2025  PAS tables (latest issue for each year)
  2023-2025  CRS PDF, used only as a cross-check
New districts are merged into their parents via data/district_mapping.csv.
Run extract_crs and extract_pas first.

Output: PROCESSED/wheat_yield_district_year.csv
Run from the repo root:
    python -m src.process.build_wheat_table
"""

import pandas as pd

from src.config import PROCESSED, RAW, REPO

PBS = RAW / "wheat_yield"
SRC = PROCESSED / "sources"
OUT = PROCESSED / "wheat_yield_district_year.csv"
MAP = pd.read_csv(REPO / "data" / "district_mapping.csv", keep_default_na=False)
NAME = dict(zip(MAP.raw_name, MAP.district))


def to_district(raw: pd.Series) -> pd.Series:
    missing = set(raw) - set(NAME)
    if missing:
        raise ValueError(f"names not in district_mapping.csv: {sorted(missing)}")
    return raw.map(NAME)


def read_pbs(fname: str, value: str) -> pd.DataFrame:
    df = pd.read_csv(PBS / fname, thousands=",", na_values=["**"], encoding="utf-8-sig")
    df = df.rename(columns={df.columns[0]: "district_raw"})
    df = df[df.district_raw.isin(NAME)]  # drops PUNJAB and division rows
    df = df.melt("district_raw", var_name="season", value_name=value)
    df["year"] = df.season.str[:4].astype(int) + 1
    df[value] = pd.to_numeric(df[value])
    return df.drop(columns="season").dropna(subset=[value])


def load_pbs() -> pd.DataFrame:
    df = read_pbs("pbs_area_1000ha.csv", "area_ha").merge(
        read_pbs("pbs_production_1000t.csv", "production_t"), on=["district_raw", "year"])
    df[["area_ha", "production_t"]] *= 1000
    df["qc_note"] = ""
    # 2009-10: Kasur and Lahore areas are swapped in the source
    # (Kasur 64, Lahore 210 vs ~185 and ~60 in other years).
    swap = (df.year == 2010) & df.district_raw.isin(["Kasur", "Lahore"])
    area = df.loc[swap].set_index("district_raw").area_ha
    df.loc[swap & (df.district_raw == "Kasur"), "area_ha"] = area["Lahore"]
    df.loc[swap & (df.district_raw == "Lahore"), "area_ha"] = area["Kasur"]
    df.loc[swap, "qc_note"] = "area swapped Kasur/Lahore in source, corrected"
    df["source"] = "PBS"
    return df


def load_pas() -> pd.DataFrame:
    df = pd.read_csv(SRC / "pas_wheat_2021_25.csv")
    df = df[df.level == "district"]
    df["issue"] = df.source.str[-4:].astype(int)
    df = df.sort_values("issue").drop_duplicates(["district_raw", "year"], keep="last")
    df["qc_note"] = ""
    return df


def to_36(df: pd.DataFrame) -> pd.DataFrame:
    df = df.assign(district=to_district(df.district_raw))
    df = df[df.district != ""]
    return (df.groupby(["district", "year", "source"], as_index=False)
              .agg(area_ha=("area_ha", "sum"), production_t=("production_t", "sum"),
                   qc_note=("qc_note", "first")))


def main() -> None:
    pbs, pas = to_36(load_pbs()), to_36(load_pas())
    crs = to_36(pd.read_csv(SRC / "crs_wheat_2022_25.csv").assign(qc_note=""))

    df = pd.concat([pbs, pas[pas.year >= 2021]], ignore_index=True)
    df["source"] = df.source.where(df.source == "PBS", "PAS")
    df["yield_t_ha"] = df.production_t / df.area_ha

    # Chiniot split from Jhang in 2009-10; before that ("**" in PBS) Jhang
    # includes Chiniot, so drop Jhang for those years.
    chiniot = set(df.loc[df.district == "Chiniot", "year"])
    df = df[~((df.district == "Jhang") & ~df.year.isin(chiniot))]

    # Cross-check PAS against CRS after merging new districts.
    chk = pas.merge(crs, on=["district", "year"], suffixes=("_pas", "_crs"))
    gap = (chk.production_t_pas / chk.production_t_crs - 1).abs() * 100
    print(f"PAS vs CRS, {len(chk)} district-years: max production gap {gap.max():.2f}%")
    if (gap > 1).any():
        print(chk[gap > 1][["district", "year", "production_t_pas", "production_t_crs"]].to_string(index=False))

    # Flag yields far from the district's own median (for review, not removed).
    med = df.groupby("district").yield_t_ha.transform("median")
    far = (df.yield_t_ha / med - 1).abs() > 0.35
    df.loc[far, "qc_note"] = (df.loc[far, "qc_note"] + "; yield >35% from district median").str.strip("; ")

    df = df.sort_values(["district", "year"])
    n = df.groupby("district").size()
    print(f"{df.district.nunique()} districts, years {df.year.min()}-{df.year.max()}, "
          f"{len(df)} rows (per district: {n.min()}-{n.max()})")
    print("Flagged:\n" + df[df.qc_note != ""][["district", "year", "yield_t_ha", "qc_note"]].to_string(index=False))

    cols = ["district", "year", "area_ha", "production_t", "yield_t_ha", "source", "qc_note"]
    df[cols].to_csv(OUT, index=False, float_format="%.4f")
    print(f"-> {OUT}")


if __name__ == "__main__":
    main()
