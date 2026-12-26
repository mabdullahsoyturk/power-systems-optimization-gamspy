"""Capacity expansion with clustered unit commitment (extra_labs/Lab2/Lab2_code.jl, function solve_cap_expansion_uc).

`linear` is the linear relaxation with all 10 representative days. `integer` has integer units, starts and shut-downs;
it uses only the first representative day (the full instance is not solved to a small gap within minutes).
The minimum up and down time windows of upstream reach into the previous representative day; this is kept.
"""

from _capacity_expansion import load_lab2_inputs, solve_expansion

GAP = 1e-5


def solve():
    linear = solve_expansion(load_lab2_inputs(), lab2_storage_cost=True, uc="linear")
    integer = solve_expansion(load_lab2_inputs(periods=1), lab2_storage_cost=True, uc="integer", gap=GAP)
    return {"linear": linear, "integer": integer}


if __name__ == "__main__":
    print(solve())
