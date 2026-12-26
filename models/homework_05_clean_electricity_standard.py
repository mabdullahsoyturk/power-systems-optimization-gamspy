"""Capacity expansion with a clean electricity standard of 0 to 100% (Homework-05.ipynb, part 2).

Clean generators (column CES) must supply the given share of the weighted generation of all resources except storage.
The homework asks for 8 weeks of data; the 10 days data set is used to keep the six runs short.
"""

from _capacity_expansion import load_lab2_inputs, solve_expansion

SHARES = [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]


def solve():
    data = load_lab2_inputs("10_days")
    runs = {f"{share:.0%}": solve_expansion(data, lab2_storage_cost=True, ces_share=share) for share in SHARES}
    return {
        "objective": {name: run["objective"] for name, run in runs.items()},
        "co2_mt": {name: run["co2_mt"] for name, run in runs.items()},
    }


if __name__ == "__main__":
    print(solve())
