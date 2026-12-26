"""Basic capacity expansion: thermal, renewable and existing generators over all hours of a year."""

from pathlib import Path

import gamspy as gp
import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "data" / "expansion_data"
NSE_COST = 9000
RENEWABLE = ["Wind", "Solar"]


def load_generators():
    return pd.read_csv(DATA / "generators_for_expansion.csv", encoding="utf-8-sig").set_index("G")


def expansion(gens, existing=None):
    """Least-cost mix of the generators in `gens`; `existing` maps old generators to their capacity (MW)."""
    demand = pd.read_csv(DATA / "demand_for_expansion.csv", encoding="utf-8-sig")
    factors = pd.read_csv(DATA / "wind_solar_for_expansion.csv", encoding="utf-8-sig")
    renewable = [g for g in gens.index if g in RENEWABLE]
    existing = existing or {}

    m = gp.Container()
    h = gp.Set(m, "h", records=demand["Hour"], description="hours of the year")
    g = gp.Set(m, "g", records=gens.index, description="generators")
    re = gp.Set(m, "re", domain=g, records=renewable, description="renewables")
    old = gp.Set(m, "old", domain=g, records=list(existing), description="existing generators")
    load = gp.Parameter(m, "load", domain=h, records=demand)
    fixed_cost = gp.Parameter(m, "fixed_cost", domain=g, records=gens["FixedCost"].reset_index(), description="$/MW-yr")
    var_cost = gp.Parameter(m, "var_cost", domain=g, records=gens["VarCost"].reset_index(), description="$/MWh")
    existing_cap = gp.Parameter(m, "existing_cap", domain=g, records=list(existing.items()))
    cf = gp.Parameter(m, "cf", domain=[g, h], description="capacity factor")
    if renewable:
        cf.setRecords(factors.melt("Hour", renewable, "g", "cf")[["g", "Hour", "cf"]])

    cap = gp.Variable(m, "cap", type="positive", domain=g, description="new capacity (MW)")
    ret = gp.Variable(m, "ret", type="positive", domain=g, description="retired capacity (MW)")
    gen = gp.Variable(m, "gen", type="positive", domain=[g, h], description="generation (MWh)")
    nse = gp.Variable(m, "nse", type="positive", domain=h, description="non-served energy (MWh)")

    def capacity_of(g):
        return cap[g].where[~old[g]] + (existing_cap[g] - ret[g]).where[old[g]]

    balance = gp.Equation(m, "balance", domain=h)
    balance[h] = gp.Sum(g, gen[g, h]) + nse[h] == load[h]
    capacity = gp.Equation(m, "capacity", domain=[g, h])
    capacity[g, h] = gen[g, h] <= capacity_of(g) * (cf[g, h].where[re[g]] + gp.Number(1).where[~re[g]])

    model = gp.Model(
        m,
        "expansion",
        equations=m.getEquations(),
        problem="LP",
        sense="min",
        objective=gp.Sum(g, fixed_cost[g] * capacity_of(g))
        + gp.Sum([g, h], var_cost[g] * gen[g, h])
        + NSE_COST * gp.Sum(h, nse[h]),
    )
    ret.up[old] = existing_cap[old]
    model.solve()
    assert model.status == gp.ModelStatus.OptimalGlobal
    generation = gen.records.groupby("g", observed=True)["level"].sum() / 1000
    capacity_mw = {k: v for k, v in cap.toDict().items() if k not in existing}
    return {
        "objective": model.objective_value,
        "capacity": capacity_mw | {k: v - ret.toDict()[k] for k, v in existing.items()},
        "generation_gwh": generation.to_dict(),
        "max_nse": nse.records["level"].max(),
    }
