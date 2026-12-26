"""Capacity expansion for 10 days, 4 and 8 weeks of data, without and with a carbon tax (Homework-05.ipynb, part 1).

The homework uses the model of Lab 2. The carbon tax is $50/t. The 16 weeks case of the homework is left out because
its two linear programs take several minutes; add "16_weeks" to SAMPLES to run it.
"""

from _capacity_expansion import load_lab2_inputs, solve_expansion

SAMPLES = ["10_days", "4_weeks", "8_weeks"]


def solve():
    results = {}
    for name in SAMPLES:
        data = load_lab2_inputs(name)
        results[name] = solve_expansion(data, lab2_storage_cost=True)
        results[f"{name}_co2"] = solve_expansion(data, lab2_storage_cost=True, co2_price=50)
    return results


if __name__ == "__main__":
    print(solve())
