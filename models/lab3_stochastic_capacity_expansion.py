"""Two-stage stochastic capacity expansion with demand scenarios (extra_labs/Lab3/Lab3__stochastic.ipynb).

The capacities are common to all scenarios. The notebook also scales the gas price in every scenario, but its model
reads the variable costs from the base inputs, so only the demand differs; this is kept.
"""

from _capacity_expansion import load_inputs, solve_expansion

DEMAND = {1: 0.90, 3: 1.00, 5: 1.10}  # demand multiplier of the scenarios used in the lab


def solve():
    data = load_inputs("10_days")
    storage = data.gens["STOR"] >= 1
    data.gens.loc[storage, ["Inv_cost_per_MWhyr", "Fixed_OM_cost_per_MWhyr"]] /= 1000
    data.gens.loc[storage, ["Eff_up", "Eff_down"]] = 1.0
    scale = list(DEMAND.values())
    return {
        "stochastic": solve_expansion(data, demand_scale=scale, probability=[1 / 3] * 3),
        "deterministic": {f"scenario{k}": solve_expansion(data, demand_scale=[v]) for k, v in DEMAND.items()},
        "worst_case_weighted": solve_expansion(data, demand_scale=scale, probability=[0.2, 0.2, 0.6]),
    }


if __name__ == "__main__":
    print(solve())
