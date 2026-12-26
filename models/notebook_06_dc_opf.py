"""DC optimal power flow of a 3-bus network with 600 and 800 MW of demand (06-Optimal-Power-Flow.ipynb)."""

from _power_flow import load_three_bus, optimal_power_flow


def solve():
    gens, lines, demand = load_three_bus()
    base = optimal_power_flow(gens, lines, demand)
    demand[3] = 800
    return {"base": base, "high_demand": optimal_power_flow(gens, lines, demand)}


if __name__ == "__main__":
    print(solve())
