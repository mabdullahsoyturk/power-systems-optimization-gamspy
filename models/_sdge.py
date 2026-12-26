"""Input data of the San Diego dispatch and unit commitment models."""

from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "data"
VARIABLE = ["onshore_wind_turbine", "small_hydroelectric", "solar_photovoltaic"]


def load_system(folder, local_time=False):
    """Generators (by r_id), hourly demand and hourly capacity factors (hour x r_id).

    The files are in GMT; unless `local_time` is set, hours are shifted to GMT-8 as in the notebooks.
    """
    gens = pd.read_csv(DATA / folder / "Generators_data.csv", keep_default_na=False, na_values=[""])
    gens.columns = gens.columns.str.lower()
    fuels = pd.read_csv(DATA / folder / "Fuels_data.csv", keep_default_na=False)
    demand = pd.read_csv(DATA / folder / "Demand.csv")
    factors = pd.read_csv(DATA / folder / "Generators_variability.csv")

    gens["variable"] = gens["resource"].isin(VARIABLE)
    gens["fuel_cost"] = gens["fuel"].map(fuels.set_index("Fuel")["Cost_per_MMBtu"]).fillna(0)
    gens["var_cost"] = gens["var_om_cost_per_mwh"] + gens["heat_rate_mmbtu_per_mwh"] * gens["fuel_cost"]
    gens["profile"] = (gens["region"] + "_" + gens["resource"] + "_" + gens["cluster"].astype(str) + ".0").str.lower()
    gens = gens[gens["existing_cap_mw"] > 0].set_index("r_id")

    factors.columns = factors.columns.str.lower()
    if not local_time:
        demand["Hour"] = (demand["Hour"] - 9) % 8760 + 1
        factors["hour"] = (factors["hour"] - 9) % 8760 + 1
    demand = demand.set_index("Hour")["Demand"].sort_index()
    factors = factors.set_index("hour").sort_index()
    profiles = gens.loc[gens["variable"], "profile"]
    factors = factors[list(profiles)].set_axis(profiles.index, axis=1)
    return gens, demand, factors


def max_output(gens, factors, hours):
    """Available capacity (r_id x hour) of every generator that is not committed."""
    available = pd.DataFrame({h: gens["existing_cap_mw"] for h in hours})
    available.loc[factors.columns] = factors.loc[hours].T.mul(gens.loc[factors.columns, "existing_cap_mw"], axis=0)
    return available
