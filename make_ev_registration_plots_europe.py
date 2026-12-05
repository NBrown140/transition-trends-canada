# Ember data: Monthly EV Sales Data (new passenger car registrations by drivetrain, monthly, by country)
# https://ember-energy.org/data/monthly-ev-sales-data
# Licence: CC BY 4.0. Ember compiles national registration and industry sources (e.g. KBA, SMMT).
#
# Usage: python make_ev_registration_plots_europe.py [path/to/monthly_ev_sales.csv]
# Without a path the dataset is downloaded from Ember.

import sys
from io import BytesIO
from pathlib import Path

import pandas as pd

from utils import download
from vehicle_registrations_plot import TOTAL, period_label, plot_registrations


EMBER_DATASET_URL = "https://files.ember-energy.org/public-downloads/transport/outputs/monthly_ev_sales.csv"
SOURCE = "Ember, Monthly EV Sales Data (CC BY 4.0)"
OUT_DIR = Path("plots/new_vehicle_registrations/europe")
START = pd.Period("2017-01", freq="M")  # same start as the Canadian plots

# Ember area name -> (display name, output file name)
AREAS = {
    "EU": ("European Union", "eu"),
    "Germany": ("Germany", "germany"),
    "France": ("France", "france"),
    "United Kingdom": ("United Kingdom", "unitedkingdom"),
    "Spain": ("Spain", "spain"),
    "Netherlands": ("Netherlands", "netherlands"),
    "Denmark": ("Denmark", "denmark"),
    "Norway": ("Norway", "norway"),
}
# Ember drivetrain -> fuel type used by the plot
DRIVETRAINS = {
    "Battery electric": "Battery electric",
    "Plug-in hybrid": "Plug-in hybrid electric",
    "Hybrid": "Hybrid electric",
    "Petrol": "Gasoline",
    "Diesel": "Diesel",
    "Ethanol/petrol blend": "Other fuel types",
    "Combustion (unspecified)": "Other fuel types",
    "Other": "Other fuel types",
    "All drivetrains": TOTAL,
}


def read_and_clean_dataset(csv_path: str | None = None) -> pd.DataFrame:
    """Registrations by area and month, one column per fuel type plus "All fuel types"."""
    source = csv_path if csv_path else BytesIO(download(EMBER_DATASET_URL))
    ember = pd.read_csv(source, usecols=["Area", "Date", "Data frequency", "Drivetrain", "Registrations"],
                        parse_dates=["Date"])
    ember = ember[ember["Area"].isin(AREAS) & ember["Drivetrain"].isin(DRIVETRAINS)
                  & (ember["Data frequency"] == "Monthly")].copy()
    ember["Fuel type"] = ember["Drivetrain"].map(DRIVETRAINS)
    ember["Month"] = pd.PeriodIndex(ember["Date"], freq="M")

    monthly = ember.pivot_table(index=["Area", "Month"], columns="Fuel type", values="Registrations",
                                aggfunc="sum").sort_index()
    return monthly[monthly.index.get_level_values("Month") >= START]


def data_notes(area_data: pd.DataFrame) -> list[str]:
    """Caveats worth printing on the plot, e.g. hybrids only reported separately from some date."""
    if "Hybrid electric" in area_data:
        hybrids = area_data["Hybrid electric"].fillna(0)
    else:
        hybrids = pd.Series(0.0, index=area_data.index)
    if (hybrids == 0).all():
        return ["hybrids (HEV) are not reported separately for this country."]
    first = hybrids.ne(0).idxmax()
    if first > area_data.index[0]:
        return [f"hybrids (HEV) are only reported separately from {period_label(first)}; "
                f"before that they are counted in other categories."]
    return []


if __name__ == "__main__":
    clean_dataset = read_and_clean_dataset(sys.argv[1] if len(sys.argv) > 1 else None)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    available = clean_dataset.index.get_level_values("Area")
    missing = [a for a in AREAS if a not in available]
    for area, (name, file_name) in AREAS.items():
        if area in missing:
            continue
        area_data = clean_dataset.loc[area]
        plot_registrations(area_data, name, str(OUT_DIR / f"{file_name}.png"), source=SOURCE,
                           title="New passenger car registrations", gasoline_label="Petrol",
                           notes=data_notes(area_data))
    if missing:  # e.g. Ember renamed an area; the other plots are still written
        sys.exit(f"No data for: {', '.join(missing)}")
