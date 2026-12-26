"""Benders decomposition of the capacity expansion model (Benders-Complex-Capacity-Expansion.ipynb, benders_cems.jl).

The representative periods do not interact, so all of them are solved in one linear program per iteration; every period
still gets its own cut. The cut slopes are assembled from the marginals of the constraints that contain a capacity.

Upstream scales the data to improve the numerics but forgets the existing generation capacity and scales the
existing line capacity twice. The data are scaled in the same way here, so that the results can be compared; the
optimum is therefore not the one of notebook 7. Upstream also omits the fixed costs of storage and transmission
from the upper bound (a line break ends the sum), which is corrected here.
"""

import gamspy as gp
from _capacity_expansion import expansion_model, load_inputs


def scaled_inputs(name="10_days"):
    data = load_inputs(name)
    gens, lines = data.gens, data.lines
    per_thousand = ["Max_Cap_MW", "Existing_Cap_MWh", "Var_Cost"]
    per_thousand += ["Fixed_OM_cost_per_MWyr", "Inv_cost_per_MWyr", "Fixed_OM_cost_per_MWhyr", "Inv_cost_per_MWhyr"]
    gens[per_thousand] = gens[per_thousand] / 1e3
    lines[["max_new", "new_cost", "fixed_cost"]] /= 1e3
    lines["existing"] /= 1e6
    data.nse_cost = {k: v / 1e3 for k, v in data.nse_cost.items()}
    data.demand = data.demand / 1e3
    return data


def solve(tolerance=1e-5, max_iterations=300):
    x = expansion_model(scaled_inputs())
    m, p, h, g, li, stor = x.container, x.p, x.container["h"], x.g, x.l, x.stor
    monolithic = gp.Model(m, "monolithic", equations=x.equations, problem="LP", sense="min", objective=x.objective)
    monolithic.solve()
    assert monolithic.status == gp.ModelStatus.OptimalGlobal

    k = gp.Set(m, "k", records=[f"k{i}" for i in range(1, max_iterations + 1)], description="iterations")
    active = gp.Set(m, "active", domain=k, description="iterations with cuts")
    intercept = gp.Parameter(m, "intercept", domain=[k, p])
    by_cap = gp.Parameter(m, "by_cap", domain=[k, p, g], description="slope for power capacity")
    by_energy = gp.Parameter(m, "by_energy", domain=[k, p, g], description="slope for energy capacity")
    by_line = gp.Parameter(m, "by_line", domain=[k, p, li], description="slope for line capacity")
    theta = gp.Variable(m, "theta", type="positive", domain=p, description="operating cost of a period")
    cut = gp.Equation(m, "cut", domain=[k, p])
    cut[active[k], p] = theta[p] >= intercept[k, p] + gp.Sum(g, by_cap[k, p, g] * x.cap[g]) + gp.Sum(
        stor, by_energy[k, p, stor] * x.e_cap[stor]
    ) + gp.Sum(li, by_line[k, p, li] * x.t_cap[li])
    planning = gp.Model(
        m, "planning", equations=[*x.planning, cut], problem="LP", sense="min", objective=x.fixed + gp.Sum(p, theta[p])
    )
    operation = gp.Model(
        m, "operation", equations=x.operation, problem="LP", sense="min", objective=gp.Sum(p, x.operating_cost(p))
    )
    fixed_cost = gp.Parameter(m, "fixed_cost")
    period_cost = gp.Parameter(m, "period_cost", domain=p)

    w, factor, up, down = (m[name] for name in ("w", "factor", "up", "down"))
    marginal = {eq.name: eq.m for eq in x.operation}
    upper = float("inf")
    for step in k.toList():
        planning.solve()
        assert planning.status == gp.ModelStatus.OptimalGlobal, planning.status
        lower = planning.objective_value
        fixed_cost[...] = lower - gp.Sum(p, theta.l[p])

        x.cap.fx[g], x.e_cap.fx[stor], x.t_cap.fx[li] = x.cap.l[g], x.e_cap.l[stor], x.t_cap.l[li]
        operation.solve()
        assert operation.status == gp.ModelStatus.OptimalGlobal, operation.status
        upper = min(upper, fixed_cost.toValue() + operation.objective_value)
        if upper - lower <= tolerance * lower:
            break

        by_cap[step, p, g] = gp.Sum(
            [w, h],
            factor[p, h, g] * marginal["max_power"][w, p, h, g]
            + marginal["max_charge"][w, p, h, g]
            + up[g] * marginal["ramp_up"][w, p, h, g]
            + down[g] * marginal["ramp_down"][w, p, h, g],
        )
        by_energy[step, p, stor] = gp.Sum([w, h], marginal["max_soc"][w, p, h, stor])
        by_line[step, p, li] = gp.Sum([w, h], marginal["max_flow"][w, p, h, li] - marginal["min_flow"][w, p, h, li])
        period_cost[p] = operating_level(x, p)
        intercept[step, p] = (
            period_cost[p]
            - gp.Sum(g, by_cap[step, p, g] * x.cap.l[g])
            - gp.Sum(stor, by_energy[step, p, stor] * x.e_cap.l[stor])
            - gp.Sum(li, by_line[step, p, li] * x.t_cap.l[li])
        )
        active[step] = True
        for variable, domain in ((x.cap, g), (x.e_cap, stor), (x.t_cap, li)):
            variable.lo[domain], variable.up[domain] = 0, gp.SpecialValues.POSINF
    return {
        "objective": upper,
        "lower_bound": lower,
        "monolithic_objective": monolithic.objective_value,
        "iterations": int(step[1:]),
    }


def operating_level(x, p):
    """Operating cost of period p at the current levels."""
    m = x.container
    w, h, g, s, z = (m[name] for name in ("w", "h", "g", "s", "z"))
    return gp.Sum(
        [w, h],
        m["chance"][w]
        * m["weight"][p]
        * (
            gp.Sum(g, m["var_cost"][g] * m["gen"].l[w, p, h, g])
            + gp.Sum([s, z], m["nse_cost"][s] * m["nse"].l[w, p, h, s, z])
        ),
    )


if __name__ == "__main__":
    print(solve())
