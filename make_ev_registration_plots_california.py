# California Energy Commission data: Zero Emission Vehicle and Infrastructure Statistics
# https://www.energy.ca.gov/zevstats
# Citation: California Energy Commission, Zero Emission Vehicle and Infrastructure Statistics.
#
# CEC derives new light-duty sales from the DMV registration database, quarterly, by county. Two workbooks are used:
# - LDV_Sales_and_Shares: ZEV and total light-duty sales (only ZEV vs non-ZEV, no gasoline/hybrid/diesel split).
# - New_ZEV_Sales: ZEV sales by fuel type (Electric, PHEV, Hydrogen).
#
# Usage: python make_ev_registration_plots_california.py [path/to/LDV_Sales_and_Shares.xlsx path/to/New_ZEV_Sales.xlsx]
# Without paths the workbooks are downloaded from CEC. Their file names and download ids change with every
# quarterly update, so the links are looked up on the CEC download page.

import re
import sys
from io import BytesIO
from pathlib import Path

import pandas as pd

from utils import download
from vehicle_registrations_plot import TOTAL, plot_registrations


CEC_BASE_URL = "https://www.energy.ca.gov"
CEC_DOWNLOADS_PAGE = f"{CEC_BASE_URL}/files/zev-and-infrastructure-stats-data"
LDV_SALES_PREFIX = "LDV_Sales_and_Shares"
ZEV_SALES_PREFIX = "New_ZEV_Sales"
SOURCE = "California Energy Commission, ZEV and Infrastructure Statistics"
OUT = Path("plots/new_vehicle_registrations/usa/california.png")
START = pd.Period("2017Q1", freq="Q")  # same start as the Canadian plots
# CEC fuel type -> fuel type used by the plot. Hydrogen fuel cell stays in "Non-plug-in" (see below).
FUEL_TYPES = {"Electric": "Battery electric", "PHEV": "Plug-in hybrid electric"}
# Everything that isn't plug-in (gasoline, hybrids, diesel, hydrogen) goes in the plot's gasoline band
NON_PLUGIN = "Gasoline"
NON_PLUGIN_LABEL = "Non-plug-in"
NOTES = [
    "CEC does not split out gasoline, hybrids (HEV), diesel or hydrogen; "
    "they are all shown as non-plug-in.",
    "sales are inferred from DMV registrations; the current year's quarters are preliminary.",
]


def find_workbook_urls() -> dict[str, str]:
    """Current download URL of each workbook, keyed by file name prefix, from the CEC download page."""
    page = download(CEC_DOWNLOADS_PAGE).decode("utf-8", errors="replace")
    links = re.findall(r'href="(/filebrowser/download/\d+)[^"]*"[^>]*>\s*([^<]+?\.xlsx)', page)
    urls = {}
    for prefix in (LDV_SALES_PREFIX, ZEV_SALES_PREFIX):
        matches = [href for href, name in links if name.startswith(prefix)]
        if not matches:
            sys.exit(f"No {prefix}*.xlsx link found on {CEC_DOWNLOADS_PAGE}; the page layout may have changed.")
        urls[prefix] = CEC_BASE_URL + matches[0]
    return urls


def quarterly(df: pd.DataFrame) -> pd.PeriodIndex:
    """Quarter of each row, from CEC's "Data Year" and "Quarter" columns."""
    return pd.PeriodIndex(df["Data Year"].astype(str) + "Q" + df["Quarter"].astype(str), freq="Q")


def read_and_clean_dataset(ldv_path: str | BytesIO | None = None,
                           zev_path: str | BytesIO | None = None) -> pd.DataFrame:
    """Statewide sales by quarter, one column per fuel type plus "All fuel types".

    County rows (including CEC's "Out Of State" row, which its statewide shares also include) are summed.
    """
    if ldv_path is None or zev_path is None:
        urls = find_workbook_urls()
        ldv_path = BytesIO(download(urls[LDV_SALES_PREFIX]))
        zev_path = BytesIO(download(urls[ZEV_SALES_PREFIX]))

    ldv = pd.read_excel(ldv_path, sheet_name="Data", usecols=["Data Year", "Quarter", "Total LDV Sales"])
    total = ldv.groupby(quarterly(ldv))["Total LDV Sales"].sum().rename(TOTAL)

    zev = pd.read_excel(zev_path, sheet_name="County", usecols=["Data Year", "Quarter", "FUEL_TYPE",
                                                                 "Number of Vehicles"])
    zev = zev[zev["FUEL_TYPE"].isin(FUEL_TYPES)]
    plugins = zev.pivot_table(index=quarterly(zev), columns=zev["FUEL_TYPE"].map(FUEL_TYPES),
                              values="Number of Vehicles", aggfunc="sum")

    sales = pd.concat([plugins, total], axis=1).sort_index()
    sales[list(FUEL_TYPES.values())] = sales[list(FUEL_TYPES.values())].fillna(0)
    sales[NON_PLUGIN] = sales[TOTAL] - sales[list(FUEL_TYPES.values())].sum(axis=1)
    return sales[sales.index >= START]


if __name__ == "__main__":
    if len(sys.argv) not in (1, 3):
        sys.exit("Usage: python make_ev_registration_plots_california.py [LDV_Sales_and_Shares.xlsx New_ZEV_Sales.xlsx]")
    clean_dataset = read_and_clean_dataset(*sys.argv[1:3])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    plot_registrations(clean_dataset, "California", str(OUT), source=SOURCE,
                       title="New light-duty vehicle sales", gasoline_label=NON_PLUGIN_LABEL, notes=NOTES)
