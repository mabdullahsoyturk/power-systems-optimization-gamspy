"""Transport model of a 3-bus network (06-Optimal-Power-Flow.ipynb, section "Transport model")."""

from _power_flow import load_three_bus, optimal_power_flow


def solve():
    return optimal_power_flow(*load_three_bus(), angles=False)


if __name__ == "__main__":
    print(solve())
