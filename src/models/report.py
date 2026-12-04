"""Phase 8: failure chart from saved results (no re-training).

Reads <results>/<scheme>_by_year.csv (written by src.models.train) and draws
<results>/failure_by_year.png: XGBoost error against the trend reference (top) and
80% range coverage (bottom) for each held-out year. The worst years are marked.

Run from the repo root:
    python -m src.models.report                    # results/01_baseline_loyo
    python -m src.models.report --scheme past      # results/02_past_only
"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from src.models.train import BAD, COLORS, COVERAGE, LEGEND, RESULTS, TEXT, TEXT2, XLABEL, style

NOTES = {2010: "2010", 2015: "2015", 2019: "2019: wet, green season,\nyield still fell"}


def plot_failure(by_year: pd.DataFrame, path: Path, xlabel: str = XLABEL["loyo"]) -> None:
    x = by_year[by_year.model == "xgboost"].sort_values("year").set_index("year")
    ref = by_year[by_year.model == "reference"].sort_values("year").set_index("year")
    years = x.index.to_list()

    fig, (a1, a2) = plt.subplots(2, 1, figsize=(12, 10), sharex=True,
                                 gridspec_kw={"height_ratios": [1.15, 1]})
    style(a1, title="(a) Yield Error by Year", ylabel="Mean absolute error (%)")
    style(a2, title=f"(b) Coverage of the {COVERAGE:.0%} Range", xlabel=xlabel,
          ylabel="Districts inside range (%)")
    for ax in (a1, a2):
        for yr in (y for y in NOTES if y in years):
            ax.axvspan(yr - 0.4, yr + 0.4, color="#eeeeee", zorder=0)

    a1.plot(ref.index, ref.mape, "--", color=COLORS["reference"], lw=1.8, marker="o",
            ms=5, label="Trend reference (no weather, no satellite)")
    a1.plot(x.index, x.mape, "-", color=COLORS["xgboost"], lw=1.8, marker="o",
            ms=5, label="XGBoost (weather + NDVI)")
    for yr, txt in NOTES.items():
        if yr == 2019 and yr in x.index:
            a1.annotate(txt, (yr, x.mape[yr]), xytext=(10, -2), textcoords="offset points",
                        fontsize=12, color=TEXT2, va="top")
        elif yr in x.index:
            a1.text(yr, 0.02, txt, transform=a1.get_xaxis_transform(), ha="center",
                    va="bottom", fontsize=12, color=TEXT2)
    a1.set_ylim(0, max(x.mape.max(), ref.mape.max()) * 1.18)
    a1.legend(fontsize=LEGEND, loc="upper left")

    cov = x.coverage
    colors = [BAD if c < 60 else COLORS["xgboost"] for c in cov]
    a2.bar(x.index, cov, width=0.6, color=colors, edgecolor="black", linewidth=0.8)
    a2.axhline(COVERAGE * 100, color=TEXT, linewidth=1.2, linestyle="--")
    a2.set_ylim(0, 110)
    a2.set_xticks(years[::2])
    fig.text(0.5, -0.01, f"Dashed line: target {COVERAGE:.0%}. "
             "Red bars: under 60% of districts inside their range.",
             ha="center", fontsize=12)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scheme", choices=["loyo", "past"], default="loyo")
    ap.add_argument("--results", type=Path, default=None)
    a = ap.parse_args()
    a.results = a.results or RESULTS[a.scheme]
    by_year = pd.read_csv(a.results / f"{a.scheme}_by_year.csv")
    out = a.results / "failure_by_year.png"
    plot_failure(by_year, out, XLABEL[a.scheme])
    x = by_year[by_year.model == "xgboost"].set_index("year")
    print(f"wrote {out}")
    print(x[["mape", "coverage", "width_pct"]].round(1).to_string())


if __name__ == "__main__":
    main()
