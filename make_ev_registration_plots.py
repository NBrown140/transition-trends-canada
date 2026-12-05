# StatsCAN data
# https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=2010002401
# Citation: Statistics Canada. Table 20-10-0025-01  New motor vehicle registrations, quarterly, by geographic level
#
# Usage: python make_ev_registration_plots.py [path/to/20100025-eng.zip]
# Without a path the dataset is downloaded from StatCan. Pass a local copy when StatCan blocks the download.

import sys
from zipfile import ZipFile
from io import BytesIO

import pandas as pd

from utils import download
from vehicle_registrations_plot import plot_registrations


STATCAN_REGISTRATIONS_DATASET_URL = "https://www150.statcan.gc.ca/n1/tbl/csv/20100025-eng.zip"
STACAN_REGISTRATIONS_CSV_NAME = "20100025.csv"
# The table has a total row plus one row per vehicle type; use only the total to avoid double counting.
TOTAL_VEHICLE_TYPE = "Total, vehicle type"
SOURCE = "Statistics Canada, Table 20-10-0025-01"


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


if __name__ == "__main__":
    clean_dataset = read_and_clean_dataset(sys.argv[1] if len(sys.argv) > 1 else None)

    regions = ["Canada", "Quebec", "Ontario", "British Columbia", "Manitoba", "Saskatchewan", "New Brunswick", "Nova Scotia", "Prince Edward Island"]  # No data: ["Alberta", "Newfoundland and Labrador"]
    available = clean_dataset.index.get_level_values("GEO")
    missing = [r for r in regions if r not in available]
    for region in regions:
        if region in missing:
            continue
        reg_name = region.replace(" ", "").lower()
        plot_registrations(clean_dataset.loc[region], region, f"plots/new_vehicle_registrations/{reg_name}.png",
                           source=SOURCE)
    if missing:  # e.g. StatCan renamed a region; the other plots are still written
        sys.exit(f"No data for: {', '.join(missing)}")
