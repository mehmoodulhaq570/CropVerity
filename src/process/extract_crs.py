"""Extract district wheat area and production from the CRS 2022-25 PDF.

Source: Crop Reporting Service, Punjab. Page 1 = area ('000 acres),
page 3 = production ('000 tonnes), page 5 = yield (maund/acre, 40 kg maund).
District names are kept as printed; mapping to the 36 districts happens later.

Output: PROCESSED/sources/crs_wheat_2022_25.csv (long format)
Run from the repo root:
    python -m src.process.extract_crs
"""

import re

import pandas as pd
import pdfplumber

from src.config import PROCESSED, RAW

PDF = RAW / "wheat_yield" / "crs_wheat_districtwise_2022_25.pdf"
OUT = PROCESSED / "sources" / "crs_wheat_2022_25.csv"

YEARS = [2023, 2024, 2025]  # harvest year: 2022-23 -> 2023
PAGES = {"area_1000acre": 0, "production_1000t": 2, "yield_maund_acre": 4}
ROW = re.compile(r"^([A-Za-z][A-Za-z .]*?)\s+([\d.\s]+)$")
SKIP = {"PUNJAB", "Districts", "Source"}

ACRE_HA = 0.40468564
MAUND_KG = 40.0


def parse_page(text: str) -> dict[str, list[float]]:
    rows = {}
    for line in text.split("\n"):
        m = ROW.match(line.strip())
        if not m or m.group(1) in SKIP:
            continue
        vals = [float(v) for v in m.group(2).split()]
        # Districts created mid-period (e.g. Taunsa) have fewer values;
        # their values belong to the latest years.
        rows[m.group(1).strip()] = [None] * (len(YEARS) - len(vals)) + vals
    return rows


def main() -> None:
    with pdfplumber.open(PDF) as pdf:
        parsed = {k: parse_page(pdf.pages[i].extract_text()) for k, i in PAGES.items()}

    records = []
    for district in parsed["area_1000acre"]:
        for j, year in enumerate(YEARS):
            rec = {"district_raw": district, "year": year}
            for k in PAGES:
                rec[k] = parsed[k].get(district, [None] * 3)[j]
            records.append(rec)

    df = pd.DataFrame(records).dropna(subset=["area_1000acre"])
    df["area_ha"] = df["area_1000acre"] * 1000 * ACRE_HA
    df["production_t"] = df["production_1000t"] * 1000
    df["yield_t_ha"] = df["production_t"] / df["area_ha"]
    df["yield_printed_t_ha"] = df["yield_maund_acre"] * MAUND_KG / 1000 / ACRE_HA
    df["source"] = "CRS 2022-25"

    # Printed yield is rounded; flag gaps above 3 %.
    gap = (df["yield_t_ha"] / df["yield_printed_t_ha"] - 1).abs()
    bad = df[gap > 0.03]
    if len(bad):
        print("Yield check: computed vs printed differ >3% for")
        print(bad[["district_raw", "year", "yield_t_ha", "yield_printed_t_ha"]].to_string(index=False))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT, index=False, float_format="%.4f")
    print(f"{OUT.name}: {df['district_raw'].nunique()} districts, {len(df)} rows")


if __name__ == "__main__":
    main()
