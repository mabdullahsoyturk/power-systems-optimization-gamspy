"""IEEE 14-bus system with a dearer generator, a constrained line and more demand (Homework-04.ipynb, question 1).

A: generator 1 at $30/MWh. B: also line 2-3 limited to 70 MW. C: also 5% more demand.
"""

from _power_flow import load_ieee14, optimal_power_flow


def solve():
    gens, lines, demand = load_ieee14()
    gens["cost"] = gens["cost"].where(gens["bus"] != 1, 30)
    results = {"A": optimal_power_flow(gens, lines, demand)}
    lines.loc[(lines["from"] == 2) & (lines["to"] == 3), "cap"] = 70
    results["B"] = optimal_power_flow(gens, lines, demand)
    results["C"] = optimal_power_flow(gens, lines, 1.05 * demand)
    return results


if __name__ == "__main__":
    print(solve())
