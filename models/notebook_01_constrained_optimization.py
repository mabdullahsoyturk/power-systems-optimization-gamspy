"""Factory example: material, capacity and time limits, then whole widgets (01-Constrained-Optimization.ipynb).

The notebook solves the problem graphically and by linear algebra; here each stage is a model.
"""

import gamspy as gp
from _factory import build


def solve():
    stages = {
        "materials": dict(capacity=False, time=False),
        "materials_capacity": dict(time=False),
        "all_constraints": dict(),
        "integer": dict(variable_type="integer"),
    }
    results = {}
    for name, options in stages.items():
        model, x = build(**options)
        model.solve(options=gp.Options(relative_optimality_gap=0))
        assert model.status in (gp.ModelStatus.OptimalGlobal, gp.ModelStatus.Integer)
        level = x.toDict()
        results[name] = {"objective": model.objective_value, "x": level["A"], "y": level["B"]}
    return results


if __name__ == "__main__":
    print(solve())
