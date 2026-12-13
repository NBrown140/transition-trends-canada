# transition-trends-canada

# Dev

`poetry run python make_ghg_plots.py`

`poetry run python make_emissions_plots.py`

`poetry run python make_ev_registration_plots.py` (or pass a local copy of the StatCan zip as an argument if the download is blocked)

`poetry run python make_ev_registration_plots_europe.py`

`poetry run python make_ev_registration_plots_california.py` (or pass local copies of the CEC `LDV_Sales_and_Shares` and `New_ZEV_Sales` workbooks)

`poetry run python make_demographic_plots.py` (or pass local copies of the WPP `PopulationByAge5GroupSex_Medium.csv.gz` and `Demographic_Indicators_Medium.csv.gz` files)


# Global Greenhouse Gases

How fast is each gas accumulating in the atmosphere? Emission cuts show up here as a falling growth rate.
- Grey dots: change vs. the same month a year earlier (updated monthly, noisy).
- Coloured line: 12-month running mean of those dots.
- Black bars: average growth rate per decade, the long-term signal.
- Bottom strip: El Niño (red) / La Niña (blue). El Niño years raise CO<sub>2</sub> growth for a few months to a year (less uptake by tropical forests, more fires), so spikes lined up with red are mostly natural, not emissions.

## CO<sub>2</sub>
![co2](plots/co2.png)
![co2 concentration](plots/co2_concentration.png)

## CH<sub>4</sub>
![ch4](plots/ch4.png)
![ch4 concentration](plots/ch4_concentration.png)

## N<sub>2</sub>O
![n2o](plots/n2o.png)
![n2o concentration](plots/n2o_concentration.png)

# Greenhouse Gas Emissions

Emissions measured at the source rather than in the atmosphere.
- Top: yearly fossil CO<sub>2</sub> and all greenhouse gases (CO<sub>2</sub>-equivalent, excluding land use), from the Global Carbon Budget via Our World in Data. Updated once a year, roughly 1-2 years behind.
- Bottom: yearly % change (bars), plus a monthly-updated trailing-12-month % change from Carbon Monitor (~2 months behind; not available for Canada). The dashed line is the ~7.5%/yr global cut needed for 1.5°C (UNEP Emissions Gap Report 2024).

## World
![world](plots/emissions/world.png)

Per-country plots: [United States](plots/emissions/usa.png) · [China](plots/emissions/china.png) · [France](plots/emissions/france.png) · [Canada](plots/emissions/canada.png)

# Canadian New Vehicle Registrations

How fast are electric vehicles replacing gasoline in new vehicle sales?
- Top: share of new registrations by fuel type each quarter. The black line is the plug-in share (BEV + PHEV); the latest plug-in and BEV shares are labelled on the right.
- Bottom: number of new registrations by fuel type, showing the seasonal swings and market cycles. The latest quarter's numbers are labelled on the right.

## Canada
![canada](plots/new_vehicle_registrations/canada.png)

Per-province plots: [Quebec](plots/new_vehicle_registrations/quebec.png) · [Ontario](plots/new_vehicle_registrations/ontario.png) · [British Columbia](plots/new_vehicle_registrations/britishcolumbia.png) · [Manitoba](plots/new_vehicle_registrations/manitoba.png) · [Saskatchewan](plots/new_vehicle_registrations/saskatchewan.png) · [New Brunswick](plots/new_vehicle_registrations/newbrunswick.png) · [Nova Scotia](plots/new_vehicle_registrations/novascotia.png) · [Prince Edward Island](plots/new_vehicle_registrations/princeedwardisland.png)

# European New Car Registrations

The same view for Europe, from [Ember's Monthly EV Sales Data](https://ember-energy.org/data/monthly-ev-sales-data) (CC BY 4.0), which compiles national registration sources.
- Passenger cars only (the Canadian data also includes pickups, vans and other light vehicles).
- Monthly, unlike the quarterly Canadian data, so seasonal swings are larger (e.g. the UK's March and September plate-change peaks).
- Hybrid (HEV) coverage varies: Denmark does not report hybrids separately, and the Netherlands only from 2024, when they move out of petrol (noted on those plots).
- The EU-wide series starts in 2023 and the UK in mid-2018.

## European Union
![eu](plots/new_vehicle_registrations/europe/eu.png)

Per-country plots: [Germany](plots/new_vehicle_registrations/europe/germany.png) · [France](plots/new_vehicle_registrations/europe/france.png) · [United Kingdom](plots/new_vehicle_registrations/europe/unitedkingdom.png) · [Spain](plots/new_vehicle_registrations/europe/spain.png) · [Netherlands](plots/new_vehicle_registrations/europe/netherlands.png) · [Denmark](plots/new_vehicle_registrations/europe/denmark.png) · [Norway](plots/new_vehicle_registrations/europe/norway.png)

# California New Vehicle Sales

The same view for California, from the [California Energy Commission's ZEV statistics](https://www.energy.ca.gov/zevstats), which infer new light-duty sales from DMV registrations.
- Only plug-in vehicles are broken down: BEV and PHEV. Gasoline, hybrids, diesel and hydrogen fuel cell vehicles are all shown together as non-plug-in.
- Quarterly, like the Canadian data. The current year's quarters are preliminary and are revised until the year's last update.

![california](plots/new_vehicle_registrations/usa/california.png)

# World Electric Car Sales

Electric car sales (BEV + PHEV) by market, from [Ember's Monthly EV Sales Data](https://ember-energy.org/data/monthly-ev-sales-data) (CC BY 4.0), which covers about 60 countries and estimates a world total. In 2025 the covered countries made up about 91% of global car sales and 96% of EV sales.
- Top: EV share of new car sales per market each quarter; the black line is the world. Bottom: EVs sold per quarter, stacked by market.
- Markets: China; Europe (incl. the UK, Türkiye and Ukraine); North America (US, Canada); East Asia (Japan, South Korea, Taiwan, Hong Kong); South Asia (India, Nepal); Southeast Asia (Indonesia, Thailand, Malaysia, Viet Nam, Singapore); Latin America (Brazil, Mexico, Chile, Colombia, Peru, Ecuador, Uruguay); Oceania (Australia, New Zealand).
- "Rest of world" is Ember's world estimate minus those markets: countries Ember does not cover (e.g. Russia, the Gulf states, most of Africa) plus Israel and South Africa. It is shown in the sales bars only, since its make-up changes as countries' data starts.
- Countries join their market when their data starts (most smaller European markets, Viet Nam and Singapore in 2023; Chile and New Zealand in 2024).
- Passenger cars, except the United States (light vehicles, incl. pickups and SUVs). India's figures exclude two- and three-wheelers, where most of its electrification is.
- The chart ends at the last quarter every covered country has reported, so a few late reporters (currently Canada, Taiwan, Ukraine and Bulgaria) hold it back a quarter or so.

![world](plots/new_vehicle_registrations/world/world.png)

Market size and drivetrain mix in one view, over the latest four quarters: each column's width is a market's total new car sales and its height is split by drivetrain, so each coloured area is that drivetrain's sales. Hybrids are only shown where countries report them. China does not, so its hybrids sit in combustion; most combustion in the US, Mexico and a few others is reported without a petrol/diesel split.

![size vs mix](plots/new_vehicle_registrations/world/size_vs_mix.png)

EV share over the latest 12 months for every country Ember covers:

![countries](plots/new_vehicle_registrations/world/countries.png)

# Population Pyramids

How old are populations, and how fast are they ageing? From the UN [World Population Prospects](https://population.un.org/wpp/) (CC BY 3.0 IGO), medium variant.
- Bars: this year's population by 5-year age group, men on the left and women on the right, as a share of the total population (so countries and years of different sizes compare by shape).
- Grey outline: 1975. Dashed outline: the UN's 2050 projection.
- Per-country plots add two panels under the pyramid: total population and the fertility rate (children per woman) from 1950 to 2100, solid for UN estimates and dashed for projections. The dotted line is the replacement level of 2.1 children per woman, below which a population eventually shrinks without immigration.
- The UN publishes a new edition every two years or so; years after the edition's base year (including the current year) are projections, so these change only when a new edition comes out.

![overview](plots/population/overview.png)

Per-country plots: [World](plots/population/world.png) · [Canada](plots/population/canada.png) · [United States](plots/population/usa.png) · [China](plots/population/china.png) · [Russia](plots/population/russia.png) · [France](plots/population/france.png) · [Japan](plots/population/japan.png) · [India](plots/population/india.png) · [Nigeria](plots/population/nigeria.png)
