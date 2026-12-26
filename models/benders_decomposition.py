"""Benders decomposition of a small MILP (Benders_Decomposition/Benders-Decomposition.ipynb).

The notebook writes out the first iteration and asks the reader to repeat it until the gap closes.
"""

import gamspy as gp


def solve(theta_min=-1000, tolerance=1e-9, max_iterations=50):
    m = gp.Container()
    n = gp.Set(m, "n", records=["1", "2"], description="components of x and y")
    r = gp.Set(m, "r", records=["r1", "r2"], description="rows")
    k = gp.Set(m, "k", records=[f"k{i}" for i in range(1, max_iterations + 1)], description="iterations")
    active = gp.Set(m, "active", domain=k, description="iterations with a cut")
    f = gp.Parameter(m, "f", domain=n, records=[("1", 1), ("2", 4)])
    c = gp.Parameter(m, "c", domain=n, records=[("1", 2), ("2", 3)])
    e = gp.Parameter(m, "e", domain=r, records=[("r1", -2), ("r2", -3)])
    a = gp.Parameter(m, "a", domain=[r, n], records=[("r1", "1", 1), ("r1", "2", -3), ("r2", "1", -1), ("r2", "2", -3)])
    d = gp.Parameter(m, "d", domain=[r, n], records=[("r1", "1", 1), ("r1", "2", -2), ("r2", "1", -1), ("r2", "2", -1)])
    x = gp.Variable(m, "x", type="integer", domain=n)
    y = gp.Variable(m, "y", type="positive", domain=n)
    rows = gp.Equation(m, "rows", domain=r)
    rows[r] = gp.Sum(n, a[r, n] * x[n] + d[r, n] * y[n]) <= e[r]
    exact = gp.Options(relative_optimality_gap=0)
    monolithic = gp.Model(
        m,
        "monolithic",
        equations=[rows],
        problem="MIP",
        sense="min",
        objective=gp.Sum(n, f[n] * x[n] + c[n] * y[n]),
    )
    monolithic.solve(options=exact)
    assert monolithic.status in (gp.ModelStatus.OptimalGlobal, gp.ModelStatus.Integer)

    # Master problem with the cuts theta >= f_k + lambda_k (x - x_k).
    theta = gp.Variable(m, "theta", type="free")
    theta.lo = theta_min
    f_k = gp.Parameter(m, "f_k", domain=k)
    x_k = gp.Parameter(m, "x_k", domain=[k, n])
    slope = gp.Parameter(m, "slope", domain=[k, n])
    cut = gp.Equation(m, "cut", domain=k)
    cut[active[k]] = theta >= f_k[k] + gp.Sum(n, slope[k, n] * (x[n] - x_k[k, n]))
    master = gp.Model(
        m, "master", equations=[cut], problem="MIP", sense="min", objective=gp.Sum(n, f[n] * x[n]) + theta
    )
    # Subproblem with a local copy z of the master variables.
    z = gp.Variable(m, "z", type="positive", domain=n)
    link = gp.Equation(m, "link", domain=n)
    x_hat = gp.Parameter(m, "x_hat", domain=n)
    link[n] = z[n] == x_hat[n]
    sub_rows = gp.Equation(m, "sub_rows", domain=r)
    sub_rows[r] = gp.Sum(n, a[r, n] * z[n] + d[r, n] * y[n]) <= e[r]
    subproblem = gp.Model(
        m, "subproblem", equations=[link, sub_rows], problem="LP", sense="min", objective=gp.Sum(n, c[n] * y[n])
    )

    upper, best, history = float("inf"), None, []
    for step in k.toList():
        master.solve(options=exact)
        assert master.status in (gp.ModelStatus.OptimalGlobal, gp.ModelStatus.Integer), master.status
        lower = master.objective_value
        x_hat[n] = gp.math.Round(x.l[n])
        subproblem.solve()
        assert subproblem.status == gp.ModelStatus.OptimalGlobal, subproblem.status
        guess = x_hat.toDict()
        first_stage = guess.get("1", 0) + 4 * guess.get("2", 0)
        if first_stage + subproblem.objective_value < upper:
            upper, best = first_stage + subproblem.objective_value, [guess.get("1", 0), guess.get("2", 0)]
        history.append((lower, upper))
        if upper - lower <= tolerance * max(1, abs(upper)):
            break
        f_k[step] = subproblem.objective_value
        x_k[step, n] = x_hat[n]
        slope[step, n] = link.m[n]
        active[step] = True
    return {
        "objective": upper,
        "lower_bound": lower,
        "monolithic_objective": monolithic.objective_value,
        "x": best,
        "iterations": len(history),
    }


if __name__ == "__main__":
    print(solve())
