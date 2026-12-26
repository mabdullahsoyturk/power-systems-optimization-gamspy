"""Economic dispatch of a generator fleet, with optional ramp limits."""

import gamspy as gp
from _sdge import max_output


def dispatch(gens, demand, factors, hours, ramps=False):
    """Solve the dispatch for `hours`; returns (model, gen, equations by name)."""
    m = gp.Container()
    t = gp.Set(m, "t", records=hours, description="hours")
    g = gp.Set(m, "g", records=gens.index, description="generators")
    cost = gp.Parameter(m, "cost", domain=g, records=gens["var_cost"].reset_index(), description="$/MWh")
    load = gp.Parameter(m, "load", domain=t, records=demand.loc[hours].reset_index(), description="MW")
    available = gp.Parameter(
        m, "available", domain=[g, t], records=max_output(gens, factors, hours).stack().reset_index()
    )
    gen = gp.Variable(m, "gen", type="positive", domain=[g, t], description="generation (MW)")

    balance = gp.Equation(m, "balance", domain=t)
    balance[t] = gp.Sum(g, gen[g, t]) == load[t]
    capacity = gp.Equation(m, "capacity", domain=[g, t])
    capacity[g, t] = gen[g, t] <= available[g, t]

    if ramps:
        cap = gens["existing_cap_mw"]
        up = gp.Parameter(m, "up", domain=g, records=(cap * gens["ramp_up_percentage"]).reset_index())
        down = gp.Parameter(m, "down", domain=g, records=(cap * gens["ramp_dn_percentage"]).reset_index())
        ramp_up = gp.Equation(m, "ramp_up", domain=[g, t])
        ramp_up[g, t].where[~t.last] = gen[g, t.lead(1)] - gen[g, t] <= up[g]
        ramp_down = gp.Equation(m, "ramp_down", domain=[g, t])
        ramp_down[g, t].where[~t.last] = gen[g, t] - gen[g, t.lead(1)] <= down[g]

    model = gp.Model(
        m,
        "economic_dispatch",
        equations=m.getEquations(),
        problem="LP",
        sense="min",
        objective=gp.Sum([g, t], cost[g] * gen[g, t]),
    )
    model.solve()
    assert model.status == gp.ModelStatus.OptimalGlobal
    return model, gen


def by_resource(gens, gen):
    """Total generation (MWh) per resource type."""
    records = gen.records
    return records.groupby(records["g"].astype(str).astype(int).map(gens["resource"]))["level"].sum().to_dict()
