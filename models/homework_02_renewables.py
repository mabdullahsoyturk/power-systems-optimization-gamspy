"""Capacity expansion with thermal generators, wind and solar (Homework-02.ipynb, question 3)."""

from _basic_expansion import expansion, load_generators


def solve():
    return expansion(load_generators())


if __name__ == "__main__":
    print(solve())
