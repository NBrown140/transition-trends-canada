# Population pyramids from the UN World Population Prospects (WPP), medium variant:
# population by 5-year age group and sex, 1950-2100 (estimates, then projections).
# https://population.un.org/wpp/downloads (CC BY 3.0 IGO)
#
# Total population and total fertility rate per year come from the same edition's demographic indicators.
#
# Usage: python make_demographic_plots.py [local WPP..._PopulationByAge5GroupSex_Medium.csv.gz WPP..._Demographic_Indicators_Medium.csv.gz]

import re
import sys
from datetime import datetime
from io import BytesIO
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import pandas as pd

from utils import download

WPP_URL = "https://population.un.org/wpp/assets/Excel%20Files/1_Indicator%20(Standard)/CSV_FILES/WPP{edition}_{name}.csv.gz"
# Newest first: the UN publishes a new edition every ~2 years; pick up the next one automatically.
EDITIONS = [2028, 2026, 2024]
OUT_DIR = Path("plots/population")

# (WPP LocID, title, output file stem)
REGIONS = [
    (900, "World", "world"),
    (124, "Canada", "canada"),
    (840, "United States", "usa"),
    (156, "China", "china"),
    (643, "Russia", "russia"),
    (250, "France", "france"),
    (392, "Japan", "japan"),
    (356, "India", "india"),
    (566, "Nigeria", "nigeria"),
]
PAST_YEAR = 1975
FUTURE_YEAR = 2050

INK = "#2b2b2b"
MUTED = "#6b6b6b"
MALE_COLOR = "#5b8db8"
FEMALE_COLOR = "#d9825b"
PAST_COLOR = "#9a9a9a"
FUTURE_COLOR = INK
TREND_COLOR = "#4a7a5c"
REPLACEMENT_TFR = 2.1  # children per woman needed to keep a population stable in the long run (without migration)


def read_wpp_file(name: str, cols: list[str], local_path: str | None = None, editions: list[int] = EDITIONS) -> tuple[pd.DataFrame, int]:
    """Rows of a WPP CSV file for the regions we plot, from the newest edition available (or a local copy)."""
    if local_path:
        match = re.search(r"WPP(\d{4})", Path(local_path).name)
        source, edition = local_path, int(match.group(1)) if match else editions[-1]
    else:
        for edition in editions:
            try:
                source = BytesIO(download(WPP_URL.format(edition=edition, name=name), attempts=1 if edition != editions[-1] else 5))
                break
            except Exception as e:
                print(f"WPP {edition} {name} not available ({e})")
        else:
            raise RuntimeError(f"No WPP edition of {name} could be downloaded")
    loc_ids = {loc_id for loc_id, _, _ in REGIONS}
    chunks = pd.read_csv(source, compression="gzip", usecols=["LocID", "Time", *cols], chunksize=500_000)
    return pd.concat(chunk[chunk["LocID"].isin(loc_ids)] for chunk in chunks), edition


def read_wpp(age_path: str | None = None, indicators_path: str | None = None) -> tuple[pd.DataFrame, pd.DataFrame, int]:
    """Population (thousands) by age group and sex, and yearly total population (thousands) and fertility rate."""
    ages, edition = read_wpp_file("PopulationByAge5GroupSex_Medium", ["AgeGrp", "AgeGrpStart", "PopMale", "PopFemale"], age_path)
    # Both files must come from the same edition
    indicators, _ = read_wpp_file("Demographic_Indicators_Medium", ["TPopulation1July", "TFR"], indicators_path, [edition])
    return ages.sort_values(["LocID", "Time", "AgeGrpStart"]), indicators.sort_values(["LocID", "Time"]), edition


def pyramid(df: pd.DataFrame, year: int) -> pd.DataFrame:
    """Males and females per age group as % of the total population that year, youngest first."""
    p = df[df["Time"] == year].set_index("AgeGrp")[["AgeGrpStart", "PopMale", "PopFemale"]].sort_values("AgeGrpStart")
    total = p["PopMale"].sum() + p["PopFemale"].sum()
    return pd.DataFrame({
        "male": p["PopMale"] / total * 100,
        "female": p["PopFemale"] / total * 100,
        "start": p["AgeGrpStart"],
        "total": total,
    })


def share(p: pd.DataFrame, lo: int, hi: int | None = None) -> float:
    rows = p[(p["start"] >= lo) & ((p["start"] < hi) if hi is not None else True)]
    return (rows["male"] + rows["female"]).sum()


def fmt_pop(thousands: float) -> str:
    return f"{thousands / 1e6:.2f} B" if thousands >= 1e6 else f"{thousands / 1e3:.1f} M"


def draw_pyramid(ax, df: pd.DataFrame, year: int, compact: bool = False):
    now, past, future = pyramid(df, year), pyramid(df, PAST_YEAR), pyramid(df, FUTURE_YEAR)
    y = range(len(now))
    edges = [i - 0.5 for i in range(len(now) + 1)]

    ax.barh(y, -now["male"], height=0.9, color=MALE_COLOR, label=f"{year} men")
    ax.barh(y, now["female"], height=0.9, color=FEMALE_COLOR, label=f"{year} women")
    for p, label_year, color, style in ((past, PAST_YEAR, PAST_COLOR, "-"), (future, FUTURE_YEAR, FUTURE_COLOR, "--")):
        width = 1.2 if compact else 1.5
        ax.stairs(-p["male"].values, edges, orientation="horizontal", baseline=None, color=color, linewidth=width, linestyle=style,
                  label=f"{label_year}" + (" projection" if label_year > year else "") + ("" if compact else f" ({fmt_pop(p['total'].iloc[0])})"))
        ax.stairs(p["female"].values, edges, orientation="horizontal", baseline=None, color=color, linewidth=width, linestyle=style)

    limit = max(now[["male", "female"]].max().max(), past[["male", "female"]].max().max(), future[["male", "female"]].max().max()) * 1.08
    ax.set_xlim(-limit, limit)
    ax.set_ylim(-0.6, len(now) - 0.4)
    ax.axvline(0, color="white", linewidth=1)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{abs(v):g}%"))
    ax.tick_params(colors=MUTED, labelsize=7 if compact else 8)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.grid(axis="x", color="#e6e6e6", linewidth=0.8)
    ax.set_axisbelow(True)
    step = 2 if compact else 1
    ax.set_yticks(list(y)[::step], list(now.index)[::step])
    return now, past, future


def headline(now: pd.DataFrame, past: pd.DataFrame, future: pd.DataFrame, year: int) -> str:
    parts = []
    for lo, hi, name in ((0, 15, "Under 15"), (65, None, "65+")):
        parts.append(f"{name}: {share(past, lo, hi):.0f}% ({PAST_YEAR}) → {share(now, lo, hi):.0f}% ({year}) → {share(future, lo, hi):.0f}% ({FUTURE_YEAR})")
    return "   ·   ".join(parts)


def draw_trend(ax, s: pd.Series, year: int, last_estimate: int, fmt, title: str):
    """A yearly series, solid for UN estimates and dashed for projections, with the pyramid's years marked."""
    ax.plot(s.loc[:last_estimate].index, s.loc[:last_estimate], color=TREND_COLOR, linewidth=2, label="Estimate")
    ax.plot(s.loc[last_estimate:].index, s.loc[last_estimate:], color=TREND_COLOR, linewidth=2, linestyle="--", label="UN projection")
    ax.axvline(year, color="#d0d0d0", linewidth=1, zorder=0)
    for marked in (PAST_YEAR, year, FUTURE_YEAR):
        ax.scatter([marked], [s[marked]], s=22, color=TREND_COLOR, edgecolor="white", linewidth=1.2, zorder=3)
        ax.annotate(fmt(s[marked]), xy=(marked, s[marked]), xytext=(0, 7), textcoords="offset points", ha="center", fontsize=7, color=INK)
    ax.set_title(title, loc="left", fontsize=10, color=INK)
    ax.set_xlim(s.index[0], s.index[-1])
    ax.tick_params(colors=MUTED, labelsize=8)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.grid(axis="y", color="#e6e6e6", linewidth=0.8)
    ax.set_axisbelow(True)


def plot_population(ax, pop: pd.Series, year: int, last_estimate: int):
    billions = pop.max() >= 1e6
    s = pop / (1e6 if billions else 1e3)
    unit = "B" if billions else "M"
    fmt = (lambda v: f"{v:.2f} {unit}") if billions else (lambda v: f"{v:.1f} {unit}" if v < 100 else f"{v:,.0f} {unit}")
    title = f"Total population ({'billions' if billions else 'millions'})"
    peak = s.idxmax()
    if peak < s.index[-1] - 5:  # a peak within the projection horizon, not just the last year still growing
        title += f"  ·  peak {peak}: {fmt(s[peak])}"
    draw_trend(ax, s, year, last_estimate, fmt, title)
    ax.set_ylim(0, s.max() * 1.18)
    ax.legend(loc="lower right", frameon=False, fontsize=7)


def plot_fertility(ax, tfr: pd.Series, year: int, last_estimate: int):
    draw_trend(ax, tfr, year, last_estimate, lambda v: f"{v:.2f}", "Fertility rate (children per woman)")
    line = ax.axhline(REPLACEMENT_TFR, color=MUTED, linewidth=1, linestyle=":")
    # Fertility was high everywhere in 1950, so the lower left corner is free
    ax.legend([line], [f"Replacement level ({REPLACEMENT_TFR})"], loc="lower left", frameon=False, fontsize=7)
    ax.set_ylim(0, max(tfr.max(), REPLACEMENT_TFR) * 1.18)


def plot_country(df: pd.DataFrame, indicators: pd.DataFrame, name: str, year: int, edition: int, out: Path):
    fig = plt.figure(figsize=(9, 11.5))
    grid = fig.add_gridspec(2, 2, height_ratios=[3, 1.05])
    ax = fig.add_subplot(grid[0, :])
    yearly = indicators.set_index("Time")
    last_estimate = edition - 1
    plot_population(fig.add_subplot(grid[1, 0]), yearly["TPopulation1July"], year, last_estimate)
    plot_fertility(fig.add_subplot(grid[1, 1]), yearly["TFR"], year, last_estimate)
    now, past, future = draw_pyramid(ax, df, year)
    ax.set_title(f"Population pyramid - {name}", loc="left", fontsize=14, color=INK, pad=48)
    ax.text(0, 1.065, f"{year} population: {fmt_pop(now['total'].iloc[0])}. Share of the population in each age group, by sex.",
            transform=ax.transAxes, fontsize=9, color=MUTED)
    ax.text(0, 1.025, headline(now, past, future, year), transform=ax.transAxes, fontsize=9, color=MUTED)
    ax.text(0.02, 0.98, "Men", transform=ax.transAxes, fontsize=11, color=MALE_COLOR, va="top", weight="bold")
    ax.text(0.98, 0.98, "Women", transform=ax.transAxes, fontsize=11, color=FEMALE_COLOR, va="top", ha="right", weight="bold")
    ax.set_xlabel("% of total population", color=MUTED)
    ax.set_ylabel("Age", color=MUTED)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.075), ncol=4, frameon=False, fontsize=8)
    fig.text(0.99, 0.01, f"Data: UN World Population Prospects {edition}, medium variant (years after {edition - 1} are projections)"
             f" · Updated on: {datetime.now():%Y-%m-%d}", ha="right", fontsize=7, color=MUTED)
    fig.tight_layout(rect=(0, 0.015, 1, 1), h_pad=2.5)
    fig.savefig(out, dpi=200)
    plt.close(fig)


def plot_overview(wpp: pd.DataFrame, year: int, edition: int, out: Path):
    fig, axes = plt.subplots(3, 3, figsize=(14, 13))
    for ax, (loc_id, name, _) in zip(axes.flat, REGIONS):
        now, _, _ = draw_pyramid(ax, wpp[wpp["LocID"] == loc_id], year, compact=True)
        ax.set_title(f"{name}  ·  65+: {share(now, 65):.0f}%", loc="left", fontsize=11, color=INK)
    # Same x scale everywhere so shapes are directly comparable between countries
    limit = max(abs(lim) for ax in axes.flat for lim in ax.get_xlim())
    for ax in axes.flat:
        ax.set_xlim(-limit, limit)
    by_label = dict(zip(*reversed(axes.flat[0].get_legend_handles_labels())))
    order = {f"{year} men": f"{year} men", f"{year} women": f"{year} women", f"{PAST_YEAR}": f"{PAST_YEAR}",
             f"{FUTURE_YEAR} projection": f"{FUTURE_YEAR} (projection)"}
    fig.legend([by_label[k] for k in order], list(order.values()), loc="upper right", ncol=4, frameon=False, fontsize=9)
    fig.suptitle(f"Population pyramids, {year}: share of each country's population by age and sex", x=0.01, ha="left",
                 fontsize=14, color=INK)
    fig.text(0.99, 0.005, f"Data: UN World Population Prospects {edition}, medium variant · Updated on: {datetime.now():%Y-%m-%d}",
             ha="right", fontsize=7, color=MUTED)
    fig.tight_layout(rect=(0, 0.015, 1, 0.97))
    fig.savefig(out, dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    wpp, indicators, edition = read_wpp(*sys.argv[1:3])
    year = datetime.now().year
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for loc_id, name, stem in REGIONS:
        plot_country(wpp[wpp["LocID"] == loc_id], indicators[indicators["LocID"] == loc_id], name, year, edition,
                     OUT_DIR / f"{stem}.png")
    plot_overview(wpp, year, edition, OUT_DIR / "overview.png")
