"""Capacity expansion with retirement of existing gas plants (Homework-02.ipynb, question 4)."""

from _basic_expansion import expansion, load_generators

EXISTING = {"Old_CC": 1260, "Old_CT": 925}  # MW


def solve():
    gens = load_generators()
    # Fixed and variable cost of the existing plants.
    gens.loc["Old_CC", ["FixedCost", "VarCost"]] = [40000, 30]
    gens.loc["Old_CT", ["FixedCost", "VarCost"]] = [30000, 55]
    return expansion(gens, EXISTING)


if __name__ == "__main__":
    print(solve())
