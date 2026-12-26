"""Capacity expansion with storage, ramp limits and three zones, 10 days (07-Complex-Capacity-Expansion.ipynb)."""

from _capacity_expansion import load_inputs, solve_expansion


def solve():
    return solve_expansion(load_inputs("10_days"))


if __name__ == "__main__":
    print(solve())
