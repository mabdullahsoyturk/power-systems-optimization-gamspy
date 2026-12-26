"""DC optimal power flow of the IEEE 14-bus system (06-Optimal-Power-Flow.ipynb, section 7)."""

from _power_flow import load_ieee14, optimal_power_flow


def solve():
    return optimal_power_flow(*load_ieee14())


if __name__ == "__main__":
    print(solve())
