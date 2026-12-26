"""Five days of unit commitment under uncertainty with three policies (extra_labs/Lab1/Lab1.ipynb, simulator).

Policies: deterministic, deterministic with 5% operating reserves, and stochastic with -5%, 0 and +5% scenarios. The
actual costs depend on which optimal commitment the solver returns, the predicted costs do not.
"""

from _lab1 import commit_day, day_load, simulate


def deterministic(gens, net_load, day):
    return commit_day(gens, day_load(net_load, day))


def reserves(gens, net_load, day):
    return commit_day(gens, day_load(net_load, day), reserve_share=0.05, reserve_up=300)


def stochastic(gens, net_load, day):
    return commit_day(gens, day_load(net_load, day, 1, 0.95, 1.05))


def solve():
    return {policy.__name__: simulate(policy) for policy in (deterministic, reserves, stochastic)}


if __name__ == "__main__":
    print(solve())
