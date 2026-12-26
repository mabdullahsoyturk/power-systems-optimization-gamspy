"""Factory example as a first algebraic model (02-Anatomy-of-a-Model.ipynb, section 1)."""

import gamspy as gp
from _factory import build


def solve():
    model, x = build()
    model.solve()
    assert model.status == gp.ModelStatus.OptimalGlobal
    level = x.toDict()
    return {
        "objective": model.objective_value,
        "x": level["A"],
        "y": level["B"],
        "total_widgets": level["A"] + level["B"],
    }


if __name__ == "__main__":
    print(solve())
