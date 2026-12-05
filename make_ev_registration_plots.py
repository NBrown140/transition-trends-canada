# StatsCAN data
# https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=2010002401
# Citation: Statistics Canada. Table 20-10-0025-01  New motor vehicle registrations, quarterly, by geographic level
#
# Usage: python make_ev_registration_plots.py [path/to/20100025-eng.zip]
# Without a path the dataset is downloaded from StatCan. Pass a local copy when StatCan blocks the download.

import sys
from datetime import datetime
from zipfile import ZipFile
from io import BytesIO

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd

from utils import download


STATCAN_REGISTRATIONS_DATASET_URL = "https://www150.statcan.gc.ca/n1/tbl/csv/20100025-eng.zip"
STACAN_REGISTRATIONS_CSV_NAME = "20100025.csv"
# The table has a total row plus one row per vehicle type; use only the total to avoid double counting.
TOTAL_VEHICLE_TYPE = "Total, vehicle type"

# Stacking order, bottom to top: electrified first so their growth reads from the baseline.
FUEL_TYPES = ["Battery electric", "Plug-in hybrid electric", "Hybrid electric", "Diesel", "Other fuel types", "Gasoline"]
COLORS = {
    "Battery electric": "tab:blue",
    "Plug-in hybrid electric": "tab:orange",
    "Hybrid electric": "tab:green",
    "Diesel": "tab:purple",
    "Other fuel types": "tab:brown",
    "Gasoline": "tab:red",
}
SHORT_NAMES = {
    "Battery electric": "BEV",
    "Plug-in hybrid electric": "PHEV",
    "Hybrid electric": "HEV",
    "Diesel": "Diesel",
    "Other fuel types": "Other",
    "Gasoline": "Gasoline",
}
# Softer tints for the latest-quarter unit labels
SOFT_COLORS = {
    "Battery electric": "#5b8fc7",
    "Plug-in hybrid electric": "#e08a3c",
    "Hybrid electric": "#4f9a4f",
    "Diesel": "#9479bd",
    "Gasoline": "#d9605f",
}
UNIT_LABELS = {"Battery electric": "BEV", "Plug-in hybrid electric": "PHEV", "Hybrid electric": "HEV",
               "Diesel": "diesel", "Gasoline": "gasoline"}


def read_and_clean_dataset(zip_path: str | None = None) -> pd.DataFrame:
    """Registrations by quarter, region and fuel type (one column per fuel type, plus "All fuel types")."""
    dtypes = {
        "REF_DATE": "string",
        "GEO": "category",
        "Fuel type": "category",
        "Vehicle type": "category",
        "VALUE": "float32",  # Can't use int because nans
    }
    source = zip_path if zip_path else BytesIO(download(STATCAN_REGISTRATIONS_DATASET_URL))
    with ZipFile(source) as z:
        registrations = pd.read_csv(z.open(STACAN_REGISTRATIONS_CSV_NAME), dtype=dtypes,
                                    usecols=list(dtypes), low_memory=False)

    registrations = registrations[registrations["Vehicle type"] == TOTAL_VEHICLE_TYPE].copy()
    registrations["Quarter"] = pd.PeriodIndex(pd.to_datetime(registrations["REF_DATE"]), freq="Q")
    return registrations.pivot_table(index=["GEO", "Quarter"], columns="Fuel type", values="VALUE",
                                     aggfunc="sum", observed=True)


def _fmt_units(v: float) -> str:
    """1234 -> '1.2k', 987 -> '987'."""
    return f"{v/1000:.1f}k" if abs(v) >= 1000 else f"{v:.0f}"


def _right_ticks(ax):
    """Unlabelled ticks on the right spine, styled like the left ones, as a scale for the labels placed there."""
    ax.tick_params(axis="y", right=True, labelright=False)


def _place_labels(ax, items, gap=11, x_off=14):
    """Labels to the right of the axes, each at the y of the band edge it belongs to.

    Labels are nudged apart (keeping the highest one exact) so they never overlap, and kept above the
    bottom of the axes. A short leader line joins each label to its edge. Returns the vertical offset
    (in points) used for each item, in input order.
    """
    fig = ax.figure
    ax.get_ylim()  # force autoscaling so transData is final
    to_pt = lambda y: ax.transData.transform((0, y))[1] * 72 / fig.dpi
    order = sorted(range(len(items)), key=lambda i: -items[i]["y"])
    pos, prev = {}, None
    for i in order:  # top-down: push lower labels down
        p = to_pt(items[i]["y"])
        pos[i] = prev = p if prev is None else min(p, prev - gap)
    floor = ax.transAxes.transform((0, 0))[1] * 72 / fig.dpi + gap / 2
    for i in reversed(order):  # bottom-up: keep everything inside the axes
        pos[i] = max(pos[i], floor)
        floor = pos[i] + gap
    offsets = []
    for i, item in enumerate(items):
        dy = pos[i] - to_pt(item["y"])
        offsets.append(dy)
        ax.annotate(item["text"], (1, item["y"]), xycoords=ax.get_yaxis_transform(), xytext=(x_off, dy),
                    textcoords="offset points", color=item["color"], fontsize=item.get("size", 8),
                    fontweight=item.get("weight", "normal"), va="center",
                    arrowprops=dict(arrowstyle="-", color="#c8c8c8", lw=0.6, shrinkA=1, shrinkB=5))
    return offsets


def plot_registrations(clean_dataset: pd.DataFrame, region: str, out: str):
    """Fuel-type share of new registrations (top) over units by fuel type (bottom), latest quarter labelled."""
    df = clean_dataset.loc[region].apply(pd.to_numeric, errors="coerce")
    df = df.reindex(columns=FUEL_TYPES + ["All fuel types"])
    total = df["All fuel types"].replace(0, np.nan)
    df = df[total.notna()]  # quarters with no data for this region
    total = total[total.notna()]
    units = df[FUEL_TYPES].fillna(0)
    share = units.div(total, axis=0) * 100
    plugin_share = share["Battery electric"] + share["Plug-in hybrid electric"]
    x = df.index.to_timestamp(how="start") + pd.DateOffset(days=45)  # centre of each quarter
    last = df.index[-1]

    fig, (ax, axv) = plt.subplots(2, 1, figsize=(11, 8), sharex=True,
                                  gridspec_kw={"height_ratios": [2.4, 1], "hspace": 0.12})

    # Top: 100% stacked share by fuel type
    ax.stackplot(x, [share[f] for f in FUEL_TYPES], colors=[COLORS[f] for f in FUEL_TYPES],
                 labels=[SHORT_NAMES[f] for f in FUEL_TYPES], alpha=0.9)
    ax.plot(x, plugin_share, color="black", lw=1.4, label="BEV+PHEV")
    ax.set_ylim(0, 100)
    ax.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax.set_ylabel("Share of new registrations")
    _right_ticks(ax)
    _place_labels(ax, [
        dict(y=plugin_share.iloc[-1], text=f"{plugin_share.iloc[-1]:.0f}% plug-in", color="black", size=9,
             weight="bold"),
        dict(y=share["Battery electric"].iloc[-1], text=f"{share['Battery electric'].iloc[-1]:.0f}% BEV",
             color="tab:blue", size=9, weight="bold"),
    ])
    handles, labels = ax.get_legend_handles_labels()
    keep = [(h, l) for h, l in zip(handles, labels) if l != "Other"]  # ~0%, not worth a legend entry
    ax.legend(*zip(*keep), loc="lower left", ncol=len(keep), fontsize=8, frameon=False,
              bbox_to_anchor=(0, 1.01), handlelength=1.5, columnspacing=1.2)

    # Bottom: units by fuel type, same order and colours
    bottom = np.zeros(len(units))
    for f in FUEL_TYPES:
        axv.bar(x, units[f], width=70, bottom=bottom, color=COLORS[f], alpha=0.9, linewidth=0)
        bottom += units[f].to_numpy()
    axv.yaxis.set_major_formatter(mtick.FuncFormatter(lambda v, _: f"{v/1000:g}k" if v else "0"))
    axv.set_ylabel("Units")
    _right_ticks(axv)

    # Latest-quarter units, each at the top edge of its segment of the last bar
    latest = units.iloc[-1]
    segment_top = latest.cumsum()
    labelled = ["Gasoline", "Diesel", "Hybrid electric", "Plug-in hybrid electric", "Battery electric"]
    offsets = _place_labels(axv, [
        dict(y=segment_top[f], text=f"{_fmt_units(latest[f])} {UNIT_LABELS[f]}", color=SOFT_COLORS[f])
        for f in labelled
    ])
    for k, (text, color) in enumerate([(f"{_fmt_units(total.iloc[-1])} total", "#777777"),
                                       (f"{last.year} Q{last.quarter}", "#999999")]):
        axv.annotate(text, (1, segment_top["Gasoline"]), xycoords=axv.get_yaxis_transform(),
                     xytext=(14, offsets[0] + 11 * (k + 1)), textcoords="offset points", color=color,
                     fontsize=8, va="center")

    axv.xaxis.set_major_locator(mdates.YearLocator())
    axv.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    axv.set_xlim(x[0] - pd.DateOffset(days=60), x[-1] + pd.DateOffset(days=60))

    ax.set_title(f"New vehicle registrations by fuel type — {region}", loc="left", pad=20)
    fig.text(0.99, 0.005, f"Source: Statistics Canada, Table 20-10-0025-01 · Updated on: "
             f"{datetime.now().strftime('%Y-%m-%d')}", ha="right", fontsize=7, color="grey")
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    clean_dataset = read_and_clean_dataset(sys.argv[1] if len(sys.argv) > 1 else None)

    regions = ["Canada", "Quebec", "Ontario", "British Columbia", "Manitoba", "Saskatchewan", "New Brunswick", "Nova Scotia", "Prince Edward Island"]  # No data: ["Alberta", "Newfoundland and Labrador"]
    available = clean_dataset.index.get_level_values("GEO")
    missing = [r for r in regions if r not in available]
    for region in regions:
        if region in missing:
            continue
        reg_name = region.replace(" ", "").lower()
        plot_registrations(clean_dataset, region, f"plots/new_vehicle_registrations/{reg_name}.png")
    if missing:  # e.g. StatCan renamed a region; the other plots are still written
        sys.exit(f"No data for: {', '.join(missing)}")
