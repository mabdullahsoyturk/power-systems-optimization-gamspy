"""Stochastic unit commitment of one day with three net load scenarios (extra_labs/Lab1/Lab1.ipynb, demonstration)."""

from _lab1 import commit_day, day_load, load_lab1


def solve():
    gens, net_load = load_lab1()
    uc = commit_day(gens, day_load(net_load, 100, 1, 0.9, 1.1))
    return {"objective": uc.objective, "nse_mwh": uc.nse.records["level"].sum()}


if __name__ == "__main__":
    print(solve())
