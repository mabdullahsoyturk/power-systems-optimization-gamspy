"""Capacity expansion with cheap storage, 10 days (extra_labs/Lab2/Lab2.jl, function solve_cap_expansion).

Differences from notebook 7: Lab2_code.jl sets the energy investment cost of storage to 400 $/MWh-yr and charges it on
the new power capacity (MW) instead of the new energy capacity (MWh). Both are kept.
"""

from _capacity_expansion import load_lab2_inputs, solve_expansion


def solve():
    return solve_expansion(load_lab2_inputs(), lab2_storage_cost=True)


if __name__ == "__main__":
    print(solve())
