"""Feasibility of the IEEE 14-bus system after the loss of each line (Homework-04.ipynb, question 3).

All lines are limited to 100 MW except line 1-2 (200 MW) and demand grows by 10%. As in the exercise, a line is
taken out by setting its reactance to 1e9.
"""

from _power_flow import load_ieee14, optimal_power_flow


def solve():
    gens, lines, demand = load_ieee14()
    lines["cap"] = 100.0
    lines.loc[(lines["from"] == 1) & (lines["to"] == 2), "cap"] = 200
    status = {}
    for k in lines.index:
        outage = lines.copy()
        outage.loc[k, "x"] = 1e9
        name = f"{lines.loc[k, 'from']}-{lines.loc[k, 'to']}"
        status[name] = optimal_power_flow(gens, outage, 1.1 * demand)["status"]
    return {"status": status, "infeasible": sum(s == "infeasible" for s in status.values())}


if __name__ == "__main__":
    print(solve())
