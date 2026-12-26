"""IEEE 14-bus system with linearized transmission losses (Homework-04.ipynb, question 2)."""

from _power_flow import load_ieee14, optimal_power_flow


def solve():
    gens, lines, demand = load_ieee14()
    gens["cost"] = gens["cost"].where(gens["bus"] != 1, 30)
    lines["cap"] = 200.0
    return optimal_power_flow(gens, lines, demand, losses=True)


if __name__ == "__main__":
    print(solve())
