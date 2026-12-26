"""Unit commitment of a generator fleet: the options add ramps, reserves, load shedding, storage and scenarios."""

from types import SimpleNamespace

import gamspy as gp
import pandas as pd
from _sdge import max_output

STORAGE = "hydroelectric_pumped_storage"
STORAGE_EFF, STORAGE_HOURS = 0.84, 4  # assumptions of homework 3


def commitment_model(
    gens, load, available, ramps=False, reserve_share=None, reserve_up=0, nse_cost=None, storage=False, fixed=None
):
    """Build the model.

    load       DataFrame hour x scenario (MW); the scenarios are equally likely
    available  DataFrame r_id x hour, maximum output of the generators without commitment
    fixed      commitment {(generator, hour): 0/1}: only the dispatch is optimized
    """
    m = gp.Container()
    t = gp.Set(m, "t", records=load.index, description="hours")
    tt = gp.Alias(m, "tt", t)
    n = gp.Set(m, "n", records=[f"n{k}" for k in load.columns], description="load scenarios")
    g = gp.Set(m, "g", records=gens.index, description="generators")
    th = gp.Set(m, "th", domain=g, records=gens.index[gens["up_time"] > 0], description="committed units")
    st = gp.Set(m, "st", domain=g, records=gens.index[(gens["resource"] == STORAGE) & storage])

    def by_generator(name, values):
        return gp.Parameter(m, name, domain=g, records=values.reset_index())

    p_max = by_generator("p_max", gens["existing_cap_mw"])
    p_min = by_generator("p_min", gens["existing_cap_mw"] * gens["min_power"])
    cost = by_generator("cost", gens["var_cost"])
    start_cost = by_generator("start_cost", gens["start_cost_per_mw"] * gens["existing_cap_mw"])
    ramp_up = by_generator("ramp_up", gens["existing_cap_mw"] * gens["ramp_up_percentage"])
    ramp_down = by_generator("ramp_down", gens["existing_cap_mw"] * gens["ramp_dn_percentage"])
    up_time = by_generator("up_time", gens["up_time"])
    down_time = by_generator("down_time", gens["down_time"])
    demand = gp.Parameter(m, "demand", domain=[t, n], records=load.set_axis(n.toList(), axis=1).stack().reset_index())
    limit = gp.Parameter(m, "limit", domain=[g, t], records=available.stack().reset_index())
    chance = 1 / len(load.columns)

    gen = gp.Variable(m, "gen", type="positive", domain=[g, t, n], description="generation (MW)")
    commit = gp.Variable(m, "commit", type="binary", domain=[g, t], description="unit is on")
    start = gp.Variable(m, "start", type="binary", domain=[g, t], description="unit starts")
    shut = gp.Variable(m, "shut", type="binary", domain=[g, t], description="unit shuts down")
    nse = gp.Variable(m, "nse", type="positive", domain=[t, n], description="non-served energy (MW)")
    charge = gp.Variable(m, "charge", type="positive", domain=[g, t, n], description="storage charging (MW)")
    if nse_cost is None:
        nse.fx[t, n] = 0

    eq = SimpleNamespace()
    eq.balance = gp.Equation(m, "balance", domain=[t, n])
    eq.balance[t, n] = gp.Sum(g, gen[g, t, n]) - gp.Sum(st, charge[st, t, n]) + nse[t, n] == demand[t, n]
    eq.thermal_min = gp.Equation(m, "thermal_min", domain=[g, t, n])
    eq.thermal_min[th, t, n] = gen[th, t, n] >= p_min[th] * commit[th, t]
    eq.thermal_max = gp.Equation(m, "thermal_max", domain=[g, t, n])
    eq.thermal_max[th, t, n] = gen[th, t, n] <= p_max[th] * commit[th, t]
    eq.available_max = gp.Equation(m, "available_max", domain=[g, t, n])
    eq.available_max[g, t, n].where[~th[g]] = gen[g, t, n] <= limit[g, t]
    eq.status = gp.Equation(m, "status", domain=[g, t])
    eq.status[th, t].where[~t.last] = (
        commit[th, t.lead(1)] - commit[th, t] == start[th, t.lead(1)] - shut[th, t.lead(1)]
    )

    if fixed is None:
        window = (gp.Ord(tt) <= gp.Ord(t)) & (gp.Ord(tt) >= gp.Ord(t) - up_time[th])
        eq.min_up = gp.Equation(m, "min_up", domain=[g, t])
        eq.min_up[th, t] = commit[th, t] >= gp.Sum(tt.where[window], start[th, tt])
        window = (gp.Ord(tt) <= gp.Ord(t)) & (gp.Ord(tt) >= gp.Ord(t) - down_time[th])
        eq.min_down = gp.Equation(m, "min_down", domain=[g, t])
        eq.min_down[th, t] = 1 - commit[th, t] >= gp.Sum(tt.where[window], shut[th, tt])
    else:
        schedule = gp.Parameter(m, "schedule", domain=[g, t], records=[(*k, v) for k, v in fixed.items()])
        commit.fx[th, t] = schedule[th, t]

    if ramps:
        # Committed units ramp on their output above the minimum, so that start-ups are not blocked.
        def above_min(hour):
            return gen[th, hour, n] - p_min[th] * commit[th, hour]

        eq.ramp_up_thermal = gp.Equation(m, "ramp_up_thermal", domain=[g, t, n])
        eq.ramp_up_thermal[th, t, n].where[~t.last] = above_min(t.lead(1)) - above_min(t) <= ramp_up[th]
        eq.ramp_down_thermal = gp.Equation(m, "ramp_down_thermal", domain=[g, t, n])
        eq.ramp_down_thermal[th, t, n].where[~t.last] = above_min(t) - above_min(t.lead(1)) <= ramp_down[th]
        eq.ramp_up_other = gp.Equation(m, "ramp_up_other", domain=[g, t, n])
        eq.ramp_up_other[g, t, n].where[~th[g] & ~t.last] = gen[g, t.lead(1), n] - gen[g, t, n] <= ramp_up[g]
        eq.ramp_down_all = gp.Equation(m, "ramp_down_all", domain=[g, t, n])
        eq.ramp_down_all[g, t, n].where[~t.last] = gen[g, t, n] - gen[g, t.lead(1), n] <= ramp_down[g]

    if reserve_share is not None:
        res_up = gp.Variable(m, "res_up", type="free", domain=[g, t, n], description="up reserve (MW)")
        res_down = gp.Variable(m, "res_down", type="free", domain=[g, t, n], description="down reserve (MW)")
        res_up.up[th, t, n] = ramp_up[th]
        res_down.up[th, t, n] = ramp_down[th]
        eq.res_up_cap = gp.Equation(m, "res_up_cap", domain=[g, t, n])
        eq.res_up_cap[th, t, n] = res_up[th, t, n] <= p_max[th] * commit[th, t] - gen[th, t, n]
        eq.res_down_cap = gp.Equation(m, "res_down_cap", domain=[g, t, n])
        eq.res_down_cap[th, t, n] = res_down[th, t, n] <= gen[th, t, n] - p_min[th] * commit[th, t]
        eq.res_up_req = gp.Equation(m, "res_up_req", domain=[t, n])
        eq.res_up_req[t, n] = gp.Sum(th, res_up[th, t, n]) >= reserve_up + reserve_share * demand[t, n]
        eq.res_down_req = gp.Equation(m, "res_down_req", domain=[t, n])
        eq.res_down_req[t, n] = gp.Sum(th, res_down[th, t, n]) >= reserve_share * demand[t, n]

    if storage:
        # `gen` of a storage unit is its discharge; half full at the start and at the end of the day.
        soc = gp.Variable(m, "soc", type="positive", domain=[g, t, n], description="stored energy (MWh)")
        soc.up[st, t, n] = STORAGE_HOURS * p_max[st]
        soc.fx[st, t, n].where[t.last] = 0.5 * STORAGE_HOURS * p_max[st]
        charge.up[st, t, n] = p_max[st]
        eq.soc = gp.Equation(m, "soc_balance", domain=[g, t, n])
        eq.soc[st, t, n] = (
            soc[st, t, n]
            == soc[st, t.lag(1), n]
            + (0.5 * STORAGE_HOURS * p_max[st]).where[t.first]
            + STORAGE_EFF * charge[st, t, n]
            - gen[st, t, n] / STORAGE_EFF
        )

    energy = chance * gp.Sum([g, t, n], cost[g] * gen[g, t, n])
    starts = gp.Sum([th, t], start_cost[th] * start[th, t])
    shedding = chance * (nse_cost or 0) * gp.Sum([t, n], nse[t, n])
    model = gp.Model(
        m,
        "unit_commitment",
        equations=list(vars(eq).values()),
        problem="MIP" if fixed is None else "RMIP",
        sense="min",
        objective=energy + starts + shedding,
    )
    return SimpleNamespace(
        container=m, model=model, gen=gen, commit=commit, start=start, start_cost=starts, nse=nse, charge=charge
    )


def solve_commitment(*args, time_limit=600, **kwargs):
    uc = commitment_model(*args, **kwargs)
    uc.model.solve(options=gp.Options(relative_optimality_gap=0, time_limit=time_limit, threads=4))
    assert uc.model.status == gp.ModelStatus.OptimalGlobal, uc.model.status
    uc.objective = uc.model.objective_value
    return uc


def day_inputs(gens, demand, factors, hours):
    """Load and availability tables of the notebooks for a list of hours."""
    load = pd.DataFrame({1: demand.loc[hours]})
    return load, max_output(gens, factors, hours)


def committed_hours(uc):
    """Number of unit-hours that are committed."""
    return round(uc.commit.records["level"].sum())
