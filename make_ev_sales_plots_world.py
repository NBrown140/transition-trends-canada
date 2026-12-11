# Ember data: Monthly EV Sales Data (new passenger car registrations by drivetrain, by country, plus a World estimate)
# https://ember-energy.org/data/monthly-ev-sales-data
# Licence: CC BY 4.0.
#
# Two plots:
#   world.png      EV share of new car sales by market (top) and EV sales by market (bottom), per quarter.
#   countries.png  EV share of new car sales over the latest 12 months, every country Ember covers, ranked.
#
# "Rest of world" is Ember's World estimate minus the named markets: it holds countries Ember does not cover
# (e.g. Russia, the Gulf, most of Africa) plus the covered ones that fit no market (Israel, South Africa).
#
# Usage: python make_ev_sales_plots_world.py [path/to/monthly_ev_sales.csv]
# Without a path the dataset is downloaded from Ember.

import sys
from datetime import datetime
from io import BytesIO
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd

from utils import download
from vehicle_registrations_plot import _fmt_axis_units, _fmt_units, _place_labels, _right_ticks, period_label

EMBER_DATASET_URL = "https://files.ember-energy.org/public-downloads/transport/outputs/monthly_ev_sales.csv"
SOURCE = "Ember, Monthly EV Sales Data (CC BY 4.0)"
OUT_DIR = Path("plots/new_vehicle_registrations/world")
# India, Australia and Türkiye start in 2020; from here every large market is covered.
START = pd.Period("2021Q1", freq="Q")

EV = "Electric vehicle (BEV+PHEV)"
ALL = "All drivetrains"
BEV = "Battery electric"
HEV = "Hybrid"
HEV_REPORTED = "Sales in countries reporting hybrids"
WORLD = "World"
REST = "Rest of world"
# Stacking order, bottom to top. Colours: the validated categorical palette, in its fixed order.
MARKETS = ["China", "Europe", "North America", "East Asia", "South Asia", "Southeast Asia", "Latin America", "Oceania"]
COLORS = dict(zip(MARKETS, ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]))
COLORS[REST] = "#9c9c9c"
TEXT = "#333333"
EAST_ASIA = {"Japan", "South Korea", "Taiwan (China)", "Hong Kong (SAR of China)", "Macao (SAR of China)", "Mongolia"}
SOUTH_ASIA = {"India", "Nepal", "Bangladesh", "Pakistan", "Sri Lanka", "Bhutan"}
NOTES = [
    "passenger cars, except the United States (light vehicles, incl. pickups and SUVs). India excludes two- and "
    "three-wheelers.",
    "Rest of world (grey, sales only) = Ember's World estimate minus the named markets: countries Ember does not "
    "cover, plus Israel and South Africa.",
    "Countries join their market when their data starts (most smaller European markets, Viet Nam and Singapore "
    "in 2023; Chile and New Zealand in 2024).",
]


def market_of(area: str, region: str, asean: bool) -> str:
    if area == "China":
        return "China"
    if region in ("Europe", "North America", "Oceania"):
        return region
    if region == "Latin America and Caribbean":
        return "Latin America"
    if asean:
        return "Southeast Asia"
    if area in SOUTH_ASIA:
        return "South Asia"
    if area in EAST_ASIA:
        return "East Asia"
    return REST


def read_dataset(csv_path: str | None = None) -> pd.DataFrame:
    source = csv_path if csv_path else BytesIO(download(EMBER_DATASET_URL))
    df = pd.read_csv(source, parse_dates=["Date"], usecols=[
        "Area", "Area type", "Date", "Data frequency", "Drivetrain", "Registrations", "Year-to-date registrations",
        "Rolling 12-month registrations", "Ember region", "ASEAN member"])
    df = df[df["Drivetrain"].isin([EV, ALL, BEV, HEV]) & ((df["Area type"] == "Country or economy") | (df["Area"] == WORLD))]
    df["Market"] = [market_of(a, r, s) for a, r, s in zip(df["Area"], df["Ember region"], df["ASEAN member"] == True)]
    return df


def quarterly(df: pd.DataFrame) -> pd.DataFrame:
    """Registrations per (Area, Quarter), columns EV, ALL, BEV and HEV. NaN unless the whole quarter is reported."""
    df = df.assign(Quarter=df["Date"].dt.to_period("Q"))
    keys = ["Area", "Drivetrain", "Quarter"]

    monthly = df[df["Data frequency"] == "Monthly"].groupby(keys)["Registrations"]
    from_months = monthly.sum(min_count=1).where(monthly.count() == 3)

    # Quarterly rows (Canada, South Africa) only carry cumulative columns: difference the year-to-date figures.
    q = df[df["Data frequency"] == "Quarterly"][keys + ["Year-to-date registrations"]].rename(
        columns={"Year-to-date registrations": "ytd"})
    prev = q.assign(Quarter=q["Quarter"] + 1).rename(columns={"ytd": "prev"})
    q = q.merge(prev, on=keys, how="left")
    q["value"] = np.where(q["Quarter"].dt.quarter == 1, q["ytd"], q["ytd"] - q["prev"])
    from_quarters = q.set_index(keys)["value"]

    return pd.concat([from_months, from_quarters]).unstack("Drivetrain").reindex(columns=[EV, ALL, BEV, HEV])


def market_series(df: pd.DataFrame) -> tuple[dict[str, pd.DataFrame], pd.PeriodIndex]:
    """Registrations per market (columns, plus "Rest of world") and quarter, keyed by drivetrain: EV, ALL, BEV, HEV,
    and HEV_REPORTED (total sales of the countries that report hybrids, to tell where HEV is complete).

    Hybrids are not in Ember's World total, so Rest of world has none: its hybrids are counted as combustion.
    """
    qd = quarterly(df)
    world = qd.loc[WORLD]
    countries = qd.drop(WORLD, level="Area")
    complete = countries[[EV, ALL]].notna().all(axis=1)

    # End at the last quarter that World and every country still reporting (in the past year) have complete.
    last = countries[complete].reset_index("Quarter").groupby(level="Area")["Quarter"].max()
    world_last = world[[EV, ALL]].dropna().index.max()
    active = last[last >= world_last - 4]
    end = min(world_last, active.min())
    laggards = sorted(active[active == end].index) if end < world_last else [WORLD]
    print(f"World chart ends {period_label(end)}, limited by: {', '.join(laggards)}")

    market = df.groupby("Area")["Market"].first()
    members = countries[complete].join(market, on="Area")
    members = members[members["Market"] != REST]
    members[BEV] = members[BEV].fillna(members[EV])  # BEV is reported wherever EV is; guard against gaps
    members[HEV_REPORTED] = members[ALL].where(members[HEV].notna())
    quarters = pd.period_range(START, end, freq="Q")
    out = {}
    for col in (EV, ALL, BEV, HEV, HEV_REPORTED):
        by_market = members.pivot_table(index="Quarter", columns="Market", values=col, aggfunc="sum")
        by_market = by_market.reindex(index=quarters, columns=MARKETS).fillna(0)
        rest = world[col].reindex(quarters) - by_market.sum(axis=1) if col in (EV, ALL, BEV) else 0.0
        out[col] = by_market.assign(**{REST: rest})
    for col in (EV, ALL, BEV):
        bad = out[col].index[out[col][REST] < 0]
        if len(bad) and col == EV:  # EV feeds the stacked sales bars: fail rather than plot a negative band
            raise ValueError(f"Named markets exceed Ember's World EV total in {', '.join(map(str, bad))}")
        if len(bad):
            print(f"Warning: named markets exceed Ember's World total ({col}) in {', '.join(map(str, bad))}")
    return out, quarters


def _dot_labels(ax, items, x_off=14):
    """Place labels like _place_labels, in text colour, each preceded by a dot in its series colour."""
    offsets = _place_labels(ax, [dict(i, color=TEXT) for i in items], x_off=x_off + 9)
    for item, dy in zip(items, offsets):
        ax.annotate("●", (1, item["y"]), xycoords=ax.get_yaxis_transform(), xytext=(x_off, dy),
                    textcoords="offset points", color=item["dot"], fontsize=7, va="center")


def footer(ax, notes, y_off=-26):
    """Notes then the source, left-aligned under the axes (y_off in points clears the x tick labels)."""
    lines = [f"Note: {n}" for n in notes] + [f"Source: {SOURCE} · Updated on: {datetime.now().strftime('%Y-%m-%d')}"]
    ax.annotate("\n".join(lines), (0, 0), xycoords="axes fraction", xytext=(0, y_off), textcoords="offset points",
                ha="left", va="top", fontsize=7, color="grey")


def plot_world(ev: pd.DataFrame, total: pd.DataFrame, quarters: pd.PeriodIndex, out: str):
    series = MARKETS + [REST]
    share = ev / total * 100
    world_share = ev.sum(axis=1) / total.sum(axis=1) * 100
    x = quarters.to_timestamp(how="start") + pd.DateOffset(days=45)
    last = quarters[-1]

    fig, (ax, axv) = plt.subplots(2, 1, figsize=(11, 9), sharex=True,
                                  gridspec_kw={"height_ratios": [1.6, 1], "hspace": 0.12})

    # Top: EV share per market, World in bold
    # Rest of world is a residual whose make-up changes as countries join their markets: sales only, no share line
    for m in MARKETS:
        ax.plot(x, share[m], color=COLORS[m], lw=1.8)
    ax.plot(x, world_share, color="black", lw=2.6)
    ax.set_ylim(0, min(100, 10 * np.ceil(share[MARKETS].max().max() / 10) + 10))
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax.set_ylabel("EV share of new car sales (BEV+PHEV)")
    ax.grid(axis="y", color="#e6e6e6", lw=0.6)
    _right_ticks(ax)
    items = [dict(y=share[m].iloc[-1], text=f"{share[m].iloc[-1]:.0f}% {m}", dot=COLORS[m]) for m in MARKETS]
    items.append(dict(y=world_share.iloc[-1], text=f"{world_share.iloc[-1]:.0f}% World", dot="black", size=9,
                      weight="bold"))
    _dot_labels(ax, items)

    # Bottom: EV sales per quarter, stacked by market
    bottom = np.zeros(len(quarters))
    for m in series:
        axv.bar(x, ev[m], width=70, bottom=bottom, color=COLORS[m], linewidth=0.6, edgecolor="white")
        bottom += ev[m].to_numpy()
    axv.yaxis.set_major_formatter(mtick.FuncFormatter(_fmt_axis_units))
    axv.set_ylabel("EVs sold per quarter")
    _right_ticks(axv)
    tops = ev.iloc[-1].cumsum()
    _dot_labels(axv, [dict(y=tops[m] - ev[m].iloc[-1] / 2, text=f"{_fmt_units(ev[m].iloc[-1])} {m}", dot=COLORS[m])
                      for m in series])
    axv.annotate(f"{_fmt_units(ev.iloc[-1].sum())} EVs of {_fmt_units(total.iloc[-1].sum())} cars, {period_label(last)}",
                 (0.01, 0.96), xycoords="axes fraction", color=TEXT, fontsize=8, va="top")

    axv.xaxis.set_major_locator(mdates.YearLocator())
    axv.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    axv.set_xlim(x[0] - pd.DateOffset(days=60), x[-1] + pd.DateOffset(days=60))
    ax.set_title("Electric car sales by market — World", loc="left", pad=10)
    footer(axv, NOTES)
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)


# Drivetrain bands of the Marimekko, bottom to top, coloured like the per-country registration plots
MIX = {"BEV": "tab:blue", "PHEV": "tab:orange", "Hybrid": "tab:green", "Combustion": "#c4c4c4"}


def plot_size_vs_mix(by_drivetrain: dict[str, pd.DataFrame], quarters: pd.PeriodIndex, out: str):
    """Marimekko over the latest 4 quarters: column width = a market's new car sales, column split by drivetrain."""
    window = quarters[-4:]
    s = {k: v.loc[window].sum() for k, v in by_drivetrain.items()}
    total = s[ALL]
    mix = pd.DataFrame({"BEV": s[BEV], "PHEV": s[EV] - s[BEV], "Hybrid": s[HEV]})
    mix["Combustion"] = total - mix.sum(axis=1)
    share = mix.div(total, axis=0) * 100
    hev_complete = s[HEV_REPORTED] / total > 0.9  # else most hybrids are hidden in combustion
    order = [m for m in (share["BEV"] + share["PHEV"]).sort_values(ascending=False).index if m != REST] + [REST]

    fig, ax = plt.subplots(figsize=(12, 7))
    x0 = 0.0
    for m in order:
        width, bottom = total[m], 0.0
        for band, color in MIX.items():
            h = share.loc[m, band]
            ax.bar(x0, h, width=width, bottom=bottom, align="edge", color=color, edgecolor="white", lw=1.2,
                   hatch="//" if m == REST else None)
            if width > 5.5e6 and h >= 5 and band != "Combustion":
                ax.text(x0 + width / 2, bottom + h / 2, f"{h:.0f}%", ha="center", va="center", fontsize=8,
                        color="white", fontweight="bold")
            bottom += h
        ev_pct = share.loc[m, "BEV"] + share.loc[m, "PHEV"]
        no_hev = "" if hev_complete[m] else "hybrids not reported"
        mid = x0 + width / 2
        if width > 5.5e6:
            lines = [m, f"{_fmt_units(width)} cars", f"{ev_pct:.0f}% EV"] + ([no_hev] if no_hev else [])
            ax.text(mid, 97, "\n".join(lines), ha="center", va="top", fontsize=8.5, color=TEXT,
                    linespacing=1.3)
        else:
            detail = f" · {_fmt_units(width)} cars · {ev_pct:.0f}% EV" if width > 2e6 else f" · {ev_pct:.0f}% EV"
            ax.text(mid, 97, m + detail + (f" · {no_hev}" if no_hev else ""), ha="center", va="top", fontsize=7.5,
                    color=TEXT, rotation=90)
        x0 += width

    world_ev = (mix["BEV"] + mix["PHEV"]).sum() / total.sum() * 100
    ax.axhline(world_ev, color="black", lw=1.2, ls="--")
    ax.annotate(f"World {world_ev:.0f}% EV", (1, world_ev), xycoords=ax.get_yaxis_transform(), xytext=(6, 0),
                textcoords="offset points", va="center", fontsize=9, fontweight="bold", color=TEXT)
    ax.set_xlim(0, x0)
    ax.set_ylim(0, 100)
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax.xaxis.set_major_formatter(mtick.FuncFormatter(lambda v, _: f"{v / 1e6:g}M"))
    ax.set_ylabel("Share of new car sales")
    ax.set_xlabel("New car sales, cumulative: column width = market size")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in MIX.values()]
    labels = ["BEV", "PHEV", "Hybrid (where reported)", "Combustion"]
    ax.legend(handles, labels, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=4, fontsize=8, frameon=False)
    ax.set_title(f"New car sales by market and drivetrain, 12 months to {period_label(window[-1])}", loc="left",
                 pad=24)
    footer(ax, [
        NOTES[0],
        "Hybrids are counted as combustion where a country does not report them; markets where most sales come from "
        "such countries are marked.",
        "Rest of world (hatched) = Ember's World estimate minus the named markets: countries Ember does not cover, "
        "plus Israel and South Africa.",
    ], y_off=-40)
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)


def latest_12_months(df: pd.DataFrame) -> pd.DataFrame:
    """Per area: EV and total registrations over the latest 12 months each area reports, and that window's end."""
    r = df.dropna(subset=["Rolling 12-month registrations"])
    r = r.pivot_table(index=["Area", "Date"], columns="Drivetrain", values="Rolling 12-month registrations",
                      aggfunc="first").dropna()
    r = r.reset_index().sort_values("Date").groupby("Area").last()
    r["share"] = r[EV] / r[ALL] * 100
    r["Market"] = df.groupby("Area")["Market"].first()
    return r


def plot_countries(df: pd.DataFrame, out: str):
    r = latest_12_months(df)
    usual_end = r["Date"].mode()[0]
    r = r[r["Date"] >= usual_end - pd.DateOffset(months=12)].sort_values("share")  # drop discontinued series
    y = np.arange(len(r))

    fig, ax = plt.subplots(figsize=(10, 0.22 * len(r) + 1))
    colors = ["black" if a == WORLD else COLORS[m] for a, m in zip(r.index, r["Market"])]
    ax.barh(y, r["share"], height=0.72, color=colors)
    for yi, (area, row) in zip(y, r.iterrows()):
        end = "" if row["Date"] >= usual_end else f"  (12 months to {row['Date']:%b %Y})"
        ax.annotate(f"{row['share']:.1f}%  ·  {_fmt_units(row[EV])} EVs of {_fmt_units(row[ALL])}{end}",
                    (row["share"], yi), xytext=(4, 0), textcoords="offset points", va="center", fontsize=7,
                    color=TEXT, fontweight="bold" if area == WORLD else "normal")
    ax.set_yticks(y, r.index, fontsize=8)
    for label in ax.get_yticklabels():
        if label.get_text() == WORLD:
            label.set_fontweight("bold")
    ax.set_ylim(-0.6, len(r) - 0.4)
    ax.set_xlim(0, 118)
    ax.xaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax.set_xticks(range(0, 101, 20))
    ax.grid(axis="x", color="#e6e6e6", lw=0.6)
    ax.set_axisbelow(True)
    ax.tick_params(axis="x", top=True, labeltop=True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    present = [m for m in MARKETS + [REST] if m in set(r["Market"])]
    handles = [plt.Rectangle((0, 0), 1, 1, color=COLORS[m]) for m in present]
    labels = ["Other (Israel, South Africa)" if m == REST else m for m in present]
    ax.legend(handles, labels, loc="lower right", fontsize=8, frameon=False)
    ax.set_title(f"EV share of new car sales (BEV+PHEV), 12 months to {usual_end:%b %Y} or latest", loc="left", pad=22)
    footer(ax, NOTES[:1])
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    dataset = read_dataset(sys.argv[1] if len(sys.argv) > 1 else None)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    plot_countries(dataset, str(OUT_DIR / "countries.png"))  # first: does not depend on the World total
    by_drivetrain, quarters = market_series(dataset)
    plot_world(by_drivetrain[EV], by_drivetrain[ALL], quarters, str(OUT_DIR / "world.png"))
    plot_size_vs_mix(by_drivetrain, quarters, str(OUT_DIR / "size_vs_mix.png"))
