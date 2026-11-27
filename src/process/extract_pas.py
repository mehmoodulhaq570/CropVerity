"""Extract district wheat area and production from Punjab Agriculture Statistics.

Each PAS issue has one table comparing two seasons, newer season first:
name, area_new, area_old ('000 ha), prod_new, prod_old ('000 t), 2 x % change.
Only PAS 2022-2025 are used: they fill harvest years 2021-2022 (missing from
PBS and CRS) and overlap CRS for cross-checks. PAS 2019-2021 have a broken
text layout and their years are covered by PBS.

Output: PROCESSED/sources/pas_wheat_2021_25.csv (long format, one row per
district, season and issue, so overlaps between issues stay visible).
Run from the repo root:
    python -m src.process.extract_pas
"""

import re

import pandas as pd
import pdfplumber

from src.config import PROCESSED, RAW

PAS = RAW / "wheat_yield" / "pas"
OUT = PROCESSED / "sources" / "pas_wheat_2021_25.csv"

# file, 1-based page, harvest year of the newer season
TABLES = [
    ("PAS-2022 (final Pdf).pdf", 54, 2022),
    ("PAS 2023 (finsl pdf).pdf", 55, 2023),
    ("PAS 2024.pdf", 69, 2024),
    ("PAS 2025.pdf", 65, 2025),
]
NUM = r"(-?[\d,]+\.?\d*)"
ROW = re.compile(rf"^([A-Za-z][A-Za-z .()-]*?)\s+{NUM}\s+{NUM}\s+{NUM}\s+{NUM}\s+{NUM}\s+{NUM}$")


def to_float(s: str) -> float:
    return float(s.replace(",", ""))


def parse_table(path, page: int, year_new: int) -> list[dict]:
    with pdfplumber.open(path) as pdf:
        text = pdf.pages[page - 1].extract_text() or ""
    out = []
    for line in text.split("\n"):
        m = ROW.match(line.strip())
        if not m:
            continue
        name = m.group(1).strip()
        a_new, a_old, p_new, p_old = (to_float(m.group(i)) for i in range(2, 6))
        level = "province" if "Punjab" in name else "division" if "Divn" in name else "district"
        for year, area, prod in ((year_new, a_new, p_new), (year_new - 1, a_old, p_old)):
            out.append({
                "district_raw": name, "level": level, "year": year,
                "area_ha": area * 1000, "production_t": prod * 1000,
                "source": f"PAS {year_new}",
            })
    return out


def main() -> None:
    rows = []
    for fname, page, year_new in TABLES:
        recs = parse_table(PAS / fname, page, year_new)
        n = sum(r["level"] == "district" for r in recs) // 2
        print(f"PAS {year_new}: {n} districts")
        rows += recs

    df = pd.DataFrame(rows)
    df["yield_t_ha"] = df["production_t"] / df["area_ha"]

    # Check: districts should add up to the Punjab total.
    tot = df[df.level == "province"].set_index(["source", "year"])["production_t"]
    dsum = df[df.level == "district"].groupby(["source", "year"])["production_t"].sum()
    chk = pd.DataFrame({"punjab": tot, "district_sum": dsum})
    chk["gap_pct"] = (chk.district_sum / chk.punjab - 1) * 100
    print("\nProduction: district sum vs Punjab total")
    print(chk.round(1).to_string())

    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT, index=False, float_format="%.4f")
    print(f"\n{OUT.name}: {len(df)} rows")


if __name__ == "__main__":
    main()
