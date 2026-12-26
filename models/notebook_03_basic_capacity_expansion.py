"""Greenfield capacity expansion with thermal generators (03-Basic-Capacity-Expansion.ipynb, homework 2 Q1)."""

from _basic_expansion import RENEWABLE, expansion, load_generators


def solve():
    return expansion(load_generators().drop(RENEWABLE))


if __name__ == "__main__":
    print(solve())
