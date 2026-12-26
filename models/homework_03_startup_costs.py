"""Unit commitment with and without start-up costs (Homework-03.ipynb, question 1)."""

from _sdge import load_system
from _unit_commitment import committed_hours, day_inputs, solve_commitment


def solve():
    gens, demand, factors = load_system("hw3_data", local_time=True)
    load, available = day_inputs(gens, demand, factors, range(1, 25))
    base = solve_commitment(gens, load, available)
    free = solve_commitment(gens.assign(start_cost_per_mw=0), load, available)
    return {
        "objective": base.objective,
        "committed_hours": committed_hours(base),
        "objective_without_startup_costs": free.objective,
        "committed_hours_without_startup_costs": committed_hours(free),
    }


if __name__ == "__main__":
    print(solve())
