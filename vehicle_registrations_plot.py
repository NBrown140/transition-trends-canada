"""Shared plot for new vehicle registrations by fuel type, used by the Canadian and European scripts.

Input: a DataFrame indexed by quarterly or monthly pandas Periods, with one column per fuel type in FUEL_TYPES
(missing columns count as zero) and optionally "All fuel types" (otherwise the sum of the fuel types).
"""

import math
from datetime import datetime

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd

# Stacking order, bottom to top: electrified first so their growth reads from the baseline.
FUEL_TYPES = ["Battery electric", "Plug-in hybrid electric", "Hybrid electric", "Diesel", "Other fuel types", "Gasoline"]
TOTAL = "All fuel types"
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
# Softer tints for the latest-period unit labels
SOFT_COLORS = {
    "Battery electric": "#5b8fc7",
    "Plug-in hybrid electric": "#e08a3c",
    "Hybrid electric": "#4f9a4f",
    "Diesel": "#9479bd",
    "Other fuel types": "#a0785e",
    "Gasoline": "#d9605f",
}
# "Other" is hidden from the legend and labels unless it ever reaches this share (%)
OTHER_MIN_SHARE = 0.5
# Per period length, in days: (offset from period start to bar centre, bar width, x-axis padding)
PERIOD_LAYOUT = {"Q": (45, 70, 60), "M": (15, 24, 20)}


def period_label(p: pd.Period) -> str:
    """'2026 Q3' for quarters, 'Oct 2026' for months."""
    return f"{p.year} Q{p.quarter}" if p.freqstr.startswith("Q") else p.strftime("%b %Y")


def _fmt_units(v: float) -> str:
    """2647900 -> '2.65M', 1950 -> '2.0k', 987 -> '987'. Halves round up (avoids 1.95 -> '1.9k')."""
    if abs(v) >= 1e6:
        return f"{math.floor(v / 1e4 + 0.5) / 100:.2f}M"
    if abs(v) >= 1000:
        return f"{math.floor(v / 100 + 0.5) / 10:.1f}k"
    return f"{math.floor(v + 0.5):.0f}"


def _fmt_axis_units(v: float, _pos=None) -> str:
    """Axis ticks: 0, 500, 2.5k, 150k, 1.5M."""
    if abs(v) >= 1e6:
        return f"{v/1e6:g}M"
    return f"{v/1000:g}k" if v else "0"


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


def plot_registrations(data: pd.DataFrame, region: str, out: str, *, source: str,
                       title: str = "New vehicle registrations", gasoline_label: str = "Gasoline",
                       notes: list[str] | None = None):
    """Fuel-type share of new registrations (top) over units by fuel type (bottom), latest period labelled.

    data is indexed by quarterly or monthly Periods.

    source: attribution shown in the footer. gasoline_label: "Gasoline" or "Petrol".
    notes: optional data caveats shown in the bottom-left corner.
    """
    df = data.reindex(columns=FUEL_TYPES + [TOTAL]).astype(float)
    units = df[FUEL_TYPES].fillna(0)
    total = df[TOTAL].fillna(units.sum(axis=1)).replace(0, np.nan)
    keep_rows = total.notna()  # periods with no data for this region
    units, total = units[keep_rows], total[keep_rows]
    share = units.div(total, axis=0) * 100
    plugin_share = share["Battery electric"] + share["Plug-in hybrid electric"]
    centre, bar_width, x_pad = PERIOD_LAYOUT[units.index.freqstr[0]]
    x = units.index.to_timestamp(how="start") + pd.DateOffset(days=centre)  # centre of each period
    last = units.index[-1]

    names = {**SHORT_NAMES, "Gasoline": gasoline_label}
    # Unit labels keep acronyms upper case and lower-case the plain words ("12.3k diesel")
    unit_names = {f: n if n.isupper() else n.lower() for f, n in names.items()}
    # Fuel types shown in the legend and labels: skip ones never reported (all zero), and "Other" when tiny
    shown = {f for f in FUEL_TYPES if units[f].max() > 0}
    if share["Other fuel types"].max() < OTHER_MIN_SHARE:
        shown.discard("Other fuel types")

    fig, (ax, axv) = plt.subplots(2, 1, figsize=(11, 8), sharex=True,
                                  gridspec_kw={"height_ratios": [2.4, 1], "hspace": 0.12})

    # Top: 100% stacked share by fuel type
    ax.stackplot(x, [share[f] for f in FUEL_TYPES], colors=[COLORS[f] for f in FUEL_TYPES],
                 labels=[names[f] for f in FUEL_TYPES], alpha=0.9)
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
    shown_names = {names[f] for f in shown} | {"BEV+PHEV"}
    keep = [(h, l) for h, l in zip(handles, labels) if l in shown_names]
    ax.legend(*zip(*keep), loc="lower left", ncol=len(keep), fontsize=8, frameon=False,
              bbox_to_anchor=(0, 1.01), handlelength=1.5, columnspacing=1.2)

    # Bottom: units by fuel type, same order and colours
    bottom = np.zeros(len(units))
    for f in FUEL_TYPES:
        axv.bar(x, units[f], width=bar_width, bottom=bottom, color=COLORS[f], alpha=0.9, linewidth=0)
        bottom += units[f].to_numpy()
    axv.yaxis.set_major_formatter(mtick.FuncFormatter(_fmt_axis_units))
    axv.set_ylabel("Units")
    _right_ticks(axv)

    # Latest-period units, each at the top edge of its segment of the last bar (gasoline is on top)
    latest = units.iloc[-1]
    segment_top = latest.cumsum()
    labelled = [f for f in ["Gasoline", "Other fuel types", "Diesel", "Hybrid electric", "Plug-in hybrid electric",
                            "Battery electric"] if f in shown and (latest[f] > 0 or f == "Gasoline")]
    offsets = _place_labels(axv, [
        dict(y=segment_top[f], text=f"{_fmt_units(latest[f])} {unit_names[f]}", color=SOFT_COLORS[f])
        for f in labelled
    ])
    for k, (text, color) in enumerate([(f"{_fmt_units(total.iloc[-1])} total", "#777777"),
                                       (period_label(last), "#999999")]):
        axv.annotate(text, (1, segment_top["Gasoline"]), xycoords=axv.get_yaxis_transform(),
                     xytext=(14, offsets[0] + 11 * (k + 1)), textcoords="offset points", color=color,
                     fontsize=8, va="center")

    axv.xaxis.set_major_locator(mdates.YearLocator())
    axv.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    axv.set_xlim(x[0] - pd.DateOffset(days=x_pad), x[-1] + pd.DateOffset(days=x_pad))

    ax.set_title(f"{title} by fuel type — {region}", loc="left", pad=20)
    fig.text(0.99, 0.005, f"Source: {source} · Updated on: {datetime.now().strftime('%Y-%m-%d')}",
             ha="right", fontsize=7, color="grey")
    if notes:
        fig.text(0.01, 0.005, "\n".join(f"Note: {n}" for n in notes), ha="left", va="bottom", fontsize=7,
                 color="grey")
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
