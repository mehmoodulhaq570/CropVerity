"""Phase 8: failure chart from saved results (no re-training).

Reads results/loyo_by_year.csv (written by src.models.train) and draws
results/failure_by_year.png: XGBoost error against the trend reference (top) and
80% range coverage (bottom) for each held-out year. The worst years are marked.

Run from the repo root:
    python -m src.models.report
"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from src.config import REPO
from src.models.train import COLORS, COVERAGE, GRID, TEXT, TEXT2, style

NOTES = {2010: "2010", 2015: "2015", 2019: "2019: wet, green season,\nyield still fell"}
BAD = "#d63b3b"


def plot_failure(by_year: pd.DataFrame, path: Path) -> None:
    x = by_year[by_year.model == "xgboost"].sort_values("year").set_index("year")
    ref = by_year[by_year.model == "reference"].sort_values("year").set_index("year")
    years = x.index.to_list()

    fig, (a1, a2) = plt.subplots(2, 1, figsize=(8, 6.4), dpi=150, sharex=True,
                                 gridspec_kw={"height_ratios": [1.15, 1]})
    for ax in (a1, a2):
        style(ax)
        for yr in NOTES:
            ax.axvspan(yr - 0.4, yr + 0.4, color="#f2f2f2", zorder=0)

    a1.plot(ref.index, ref.mape, "--", color=COLORS["reference"], linewidth=2, marker="o",
            markersize=4, label="Trend reference (no weather, no satellite)")
    a1.plot(x.index, x.mape, "-", color=COLORS["xgboost"], linewidth=2, marker="o",
            markersize=4, label="XGBoost (weather + NDVI)")
    for yr, txt in NOTES.items():
        if yr == 2019 and yr in x.index:
            a1.annotate(txt, (yr, x.mape[yr]), xytext=(8, -2), textcoords="offset points",
                        fontsize=8.5, color=TEXT2, va="top")
        elif yr in x.index:
            a1.text(yr, 0.02, txt, transform=a1.get_xaxis_transform(), ha="center",
                    va="bottom", fontsize=8.5, color=TEXT2)
    a1.set_ylim(0, max(x.mape.max(), ref.mape.max()) * 1.18)
    a1.set_ylabel("Mean absolute % error", color=TEXT, fontsize=10)
    a1.set_title("Where the Punjab wheat baseline fails (each year held out in turn)",
                 loc="left", color=TEXT, fontsize=11)
    a1.legend(frameon=False, fontsize=8.5, loc="upper left", labelcolor=TEXT)

    cov = x.coverage
    colors = [BAD if c < 60 else COLORS["xgboost"] for c in cov]
    a2.bar(x.index, cov, width=0.6, color=colors)
    a2.axhline(COVERAGE * 100, color=TEXT, linewidth=1, linestyle=":")
    a2.text(0, 1.02, f"Dotted line: target {COVERAGE:.0%}", transform=a2.transAxes,
            fontsize=8.5, color=TEXT2, va="bottom")
    a2.set_ylim(0, 105)
    a2.set_ylabel(f"% of districts inside\n{COVERAGE:.0%} range", color=TEXT, fontsize=10)
    a2.set_xticks(years[::2])
    a2.text(1.0, -0.2, "Red: under 60% of districts inside their range.",
            transform=a2.transAxes, ha="right", fontsize=8, color=TEXT2)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", type=Path, default=REPO / "results")
    a = ap.parse_args()
    by_year = pd.read_csv(a.results / "loyo_by_year.csv")
    out = a.results / "failure_by_year.png"
    plot_failure(by_year, out)
    x = by_year[by_year.model == "xgboost"].set_index("year")
    print(f"wrote {out}")
    print(x[["mape", "coverage", "width_pct"]].round(1).to_string())


if __name__ == "__main__":
    main()
