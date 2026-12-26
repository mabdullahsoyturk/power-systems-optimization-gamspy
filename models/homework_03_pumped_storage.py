"""Unit commitment with a pumped hydro storage that must be charged (Homework-03.ipynb, question 2)."""

from _sdge import load_system
from _unit_commitment import committed_hours, day_inputs, solve_commitment


def solve():
    gens, demand, factors = load_system("hw3_data", local_time=True)
    load, available = day_inputs(gens, demand, factors, range(1, 25))
    uc = solve_commitment(gens, load, available, storage=True)
    return {
        "objective": uc.objective,
        "committed_hours": committed_hours(uc),
        "charged_mwh": uc.charge.records["level"].sum(),
    }


if __name__ == "__main__":
    print(solve())
