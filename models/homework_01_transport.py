"""Transport of goods from two plants to three, then four markets (Homework-01.ipynb)."""

import gamspy as gp

CAPACITY = {"trenton": 350, "newark": 650}
DEMAND = {"newyork": 325, "princeton": 300, "philadelphia": 275}
DISTANCE = {
    ("trenton", "newyork"): 2.5,
    ("trenton", "princeton"): 0.5,
    ("trenton", "philadelphia"): 1.5,
    ("newark", "newyork"): 0.5,
    ("newark", "princeton"): 1.5,
    ("newark", "philadelphia"): 3.5,
}
FREIGHT_COST = 90  # per unit of distance


def ship(capacities, demands, distances):
    m = gp.Container()
    p = gp.Set(m, "p", records=list(capacities), description="plants")
    k = gp.Set(m, "k", records=list(demands), description="markets")
    capacity = gp.Parameter(m, "capacity", domain=p, records=list(capacities.items()))
    demand = gp.Parameter(m, "demand", domain=k, records=list(demands.items()))
    distance = gp.Parameter(m, "distance", domain=[p, k], records=[(*pair, d) for pair, d in distances.items()])
    x = gp.Variable(m, "x", type="positive", domain=[p, k], description="quantity shipped")

    supply = gp.Equation(m, "supply", domain=p)
    supply[p] = gp.Sum(k, x[p, k]) <= capacity[p]
    satisfy = gp.Equation(m, "satisfy", domain=k)
    satisfy[k] = gp.Sum(p, x[p, k]) >= demand[k]
    model = gp.Model(
        m,
        "transport",
        equations=m.getEquations(),
        problem="LP",
        sense="min",
        objective=gp.Sum([p, k], FREIGHT_COST * distance[p, k] * x[p, k]),
    )
    model.solve()
    assert model.status == gp.ModelStatus.OptimalGlobal
    return {"objective": model.objective_value, "x": {f"{a}-{b}": v for (a, b), v in x.toDict().items()}}


def solve():
    new_market = DEMAND | {"newbrunswick": 50}
    new_distances = DISTANCE | {(plant, "newbrunswick"): 1.0 for plant in CAPACITY}
    return {"base": ship(CAPACITY, DEMAND, DISTANCE), "new_market": ship(CAPACITY, new_market, new_distances)}


if __name__ == "__main__":
    print(solve())
