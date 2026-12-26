"""Economic dispatch for a single hour (04-Economic-Dispatch.ipynb, section 1)."""

from _economic_dispatch import by_resource, dispatch
from _sdge import load_system

HOUR = 2416  # 4 pm on a spring day


def solve():
    gens, demand, factors = load_system("ed_data")
    model, gen = dispatch(gens, demand, factors, [HOUR])
    return {"objective": model.objective_value, "generation": by_resource(gens, gen)}


if __name__ == "__main__":
    print(solve())
