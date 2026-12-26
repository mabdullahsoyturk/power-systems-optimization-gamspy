"""The factory model of the debugging exercise, with its errors fixed (Tutorials/exercise_debugging.jl).

The script contains deliberate errors (a variable that shadows `Model`, integers passed as floats, the sense `max`). It
computes the bounds of widget A from a linear system, which gives 0 and 8.
"""

import gamspy as gp


def bounds():
    """Solve the 2 x 2 system of the script as a model and round the solution."""
    m = gp.Container()
    lower, upper = gp.Variable(m, "lower"), gp.Variable(m, "upper")
    first, second = gp.Equation(m, "first"), gp.Equation(m, "second")
    first[...] = -0.10 * lower + 1.0 * upper == 8.4
    second[...] = 0.35 * lower - 0.17 * upper == -1.4
    system = gp.Model(m, "bounds", equations=[first, second], problem="LP", sense="min", objective=lower)
    system.solve()
    assert system.status == gp.ModelStatus.OptimalGlobal
    return round(lower.toValue()), round(upper.toValue())


def solve():
    x_lower, x_upper = bounds()
    m = gp.Container()
    x = gp.Variable(m, "x")
    y = gp.Variable(m, "y")  # free in the script, too
    x.lo, x.up = x_lower, x_upper
    time_constraint = gp.Equation(m, "time_constraint")
    time_constraint[...] = 10 * x + 8 * y <= 80
    materials_constraint = gp.Equation(m, "materials_constraint")
    materials_constraint[...] = 7 * x + 11 * y <= 77
    factory = gp.Model(
        m,
        "factory",
        equations=[time_constraint, materials_constraint],
        problem="LP",
        sense="max",
        objective=150 * x + 175 * y,
    )
    factory.solve()
    assert factory.status == gp.ModelStatus.OptimalGlobal
    return {
        "objective": factory.objective_value,
        "x": x.toValue(),
        "y": y.toValue(),
        "x_bounds": [x_lower, x_upper],
    }


if __name__ == "__main__":
    print(solve())
