"""Economic dispatch of one day with ramp limits, for 500 and 3500 MW of solar (04-Economic-Dispatch.ipynb, section 3).

The marginal value of the ramp-up limit is the steepest one over all generators and hours.
"""

from _economic_dispatch import dispatch
from _sdge import load_system

HOURS = range(2401, 2425)  # day 101


def solve():
    gens, demand, factors = load_system("ed_data")
    base, _ = dispatch(gens, demand, factors, HOURS, ramps=True)
    gens.loc[gens["resource"] == "solar_photovoltaic", "existing_cap_mw"] = 3500
    model, gen = dispatch(gens, demand, factors, HOURS, ramps=True)
    marginals = gen.container["ramp_up"].records["marginal"]
    return {
        "objective_base": base.objective_value,
        "objective": model.objective_value,
        "steepest_ramp_up_marginal": marginals.min(),
    }


if __name__ == "__main__":
    print(solve())
