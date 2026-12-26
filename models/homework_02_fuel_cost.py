"""Thermal capacity expansion with natural gas at $8/MMBtu (Homework-02.ipynb, question 2C)."""

from _basic_expansion import RENEWABLE, expansion, load_generators

GAS_PRICE = 8


def solve():
    gens = load_generators().drop(RENEWABLE)
    gas = ["CCGT", "CT"]
    gens["VarCost"] = gens["VarCost"].astype(float)
    gens.loc[gas, "VarCost"] = gens.loc[gas, "VarOM"] + gens.loc[gas, "HeatRate"] * GAS_PRICE
    return expansion(gens)


if __name__ == "__main__":
    print(solve())
