"""The two-widget factory example used by several notebooks."""

import gamspy as gp


def build(materials=True, capacity=True, time=True, variable_type="positive", minimum_a=None):
    """max 150 a + 175 b subject to the selected constraints; returns (model, x)."""
    m = gp.Container()
    w = gp.Set(m, "w", records=["A", "B"], description="widgets")
    r = gp.Set(m, "r", records=["materials", "time"], description="limited resources")
    profit = gp.Parameter(m, "profit", domain=w, records=[("A", 150), ("B", 175)])
    use = gp.Parameter(
        m,
        "use",
        domain=[r, w],
        records=[("materials", "A", 7), ("materials", "B", 11), ("time", "A", 10), ("time", "B", 8)],
    )
    limits = [("materials", 77)] * materials + [("time", 80)] * time
    active = gp.Set(m, "active", domain=r, records=[name for name, _ in limits])
    supply = gp.Parameter(m, "supply", domain=r, records=limits)

    x = gp.Variable(m, "x", type=variable_type, domain=w, description="widgets produced")
    if capacity:
        x.up["A"] = 8

    resource = gp.Equation(m, "resource", domain=r)
    resource[r].where[active[r]] = gp.Sum(w, use[r, w] * x[w]) <= supply[r]
    equations = [resource]
    if minimum_a is not None:
        test_constraint = gp.Equation(m, "test_constraint")
        test_constraint[...] = x["A"] >= minimum_a
        equations.append(test_constraint)

    model = gp.Model(
        m,
        "factory",
        equations=equations,
        problem="MIP" if variable_type == "integer" else "LP",
        sense="max",
        objective=gp.Sum(w, profit[w] * x[w]),
    )
    return model, x
