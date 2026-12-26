"""Data and simulator of Lab 1, unit commitment under uncertainty."""

import pandas as pd
from _sdge import load_system
from _unit_commitment import commitment_model, solve_commitment

NSE_COST = 9000
SOLAR = 2500  # MW


def load_lab1():
    """Generators without the renewables, and the net load (demand minus renewable output) by hour."""
    gens, demand, factors = load_system("lab1_data")
    gens.loc[gens["resource"] == "solar_photovoltaic", "existing_cap_mw"] = SOLAR
    net_load = demand - (factors * gens["existing_cap_mw"][factors.columns]).sum(axis=1)
    return gens[~gens["variable"]], net_load


def day_load(net_load, day, *scales):
    """Net load of day 0, 1, ... as a table hour x scenario."""
    hours = range(day * 24 + 1, (day + 1) * 24 + 1)
    base = net_load.loc[hours].to_numpy()
    return pd.DataFrame({k: base * s for k, s in enumerate(scales or [1], start=1)}, index=range(1, 25))


def commit_day(gens, load, **options):
    available = pd.DataFrame({h: gens["existing_cap_mw"] for h in range(1, 25)})
    return solve_commitment(gens, load, available, ramps=True, nse_cost=NSE_COST, **options)


def dispatch_day(gens, load, uc):
    """Dispatch against the actual load with the commitment of `uc`; returns (cost, cost of non-served energy)."""
    available = pd.DataFrame({h: gens["existing_cap_mw"] for h in range(1, 25)})
    schedule = {k: round(v) for k, v in uc.commit.toDict().items()}
    ed = commitment_model(gens, load, available, ramps=True, nse_cost=NSE_COST, fixed=schedule)
    ed.model.solve()
    assert ed.model.status.name == "OptimalGlobal", ed.model.status
    return ed.model.objective_value, NSE_COST * ed.nse.records["level"].sum()


def simulate(policy, first_day=186, days=5):
    """Commit every day with the net load of the day before as forecast, then dispatch the actual net load."""
    gens, net_load = load_lab1()
    predicted, actual, shedding = [], [], []
    for day in range(first_day + 1, first_day + days + 1):
        uc = policy(gens, net_load, day - 1)
        cost, nse = dispatch_day(gens, day_load(net_load, day), uc)
        predicted.append(uc.objective)
        actual.append(cost)
        shedding.append(nse)
    return {"predicted_cost": predicted, "actual_cost": actual, "actual_nse_cost": shedding}
