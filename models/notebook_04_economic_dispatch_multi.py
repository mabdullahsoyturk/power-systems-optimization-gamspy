"""Economic dispatch of one day with 3500 MW of solar capacity (04-Economic-Dispatch.ipynb, section 2)."""

from _economic_dispatch import by_resource, dispatch
from _sdge import load_system

HOURS = range(2401, 2425)  # day 101


def solve():
    gens, demand, factors = load_system("ed_data")
    gens.loc[gens["resource"] == "solar_photovoltaic", "existing_cap_mw"] = 3500
    model, gen = dispatch(gens, demand, factors, HOURS)
    return {"objective": model.objective_value, "generation": by_resource(gens, gen)}


if __name__ == "__main__":
    print(solve())
