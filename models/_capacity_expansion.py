"""Capacity expansion of the 3-zone ERCOT system with chronological dispatch in representative periods.

Time is indexed by period p and hour of the period h; the ramp and storage constraints wrap around in each period.
"""

from pathlib import Path
from types import SimpleNamespace

import gamspy as gp
import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "data" / "complex_expansion_data"
ZONES = ["z1", "z2", "z3"]


def load_inputs(name="10_days", periods=None):
    """Read one of the data sets; `periods` keeps only the first representative periods."""
    folder = DATA / name
    gens = pd.read_csv(folder / "Generators_data.csv", keep_default_na=False, na_values=[""]).set_index("R_ID")
    fuels = pd.read_csv(folder / "Fuels_data.csv", keep_default_na=False).set_index("Fuel")
    load = pd.read_csv(folder / "Load_data.csv")
    factors = pd.read_csv(folder / "Generators_variability.csv").iloc[:, 1:]
    network = pd.read_csv(folder / "Network.csv").iloc[:2]

    fuel_cost, fuel_co2 = (
        gens["Fuel"].map(fuels["Cost_per_MMBtu"]),
        gens["Fuel"].map(fuels["CO2_content_tons_per_MMBtu"]),
    )
    gens["Var_Cost"] = gens["Var_OM_cost_per_MWh"] + fuel_cost * gens["Heat_rate_MMBTU_per_MWh"]
    gens["Start_Cost"] = gens["Start_cost_per_MW"] + fuel_cost * gens["Start_fuel_MMBTU_per_MW"]
    gens["CO2_Rate"] = fuel_co2 * gens["Heat_rate_MMBTU_per_MWh"]
    # Hydropower and biomass are dropped, as in the notebook.
    gens = gens[(gens["HYDRO"] != 1) & (gens["NDISP"] != 1)]

    hours = int(load["Hours_per_period"][0])
    n = periods or int(load["Subperiods"][0])
    index = pd.MultiIndex.from_product([range(1, n + 1), range(1, hours + 1)], names=["p", "h"])
    demand = load[[f"Load_MW_{z}" for z in ZONES]].iloc[: n * hours].set_axis(index).set_axis(ZONES, axis=1)
    segments = load[["Cost_of_demand_curtailment_perMW", "Max_demand_curtailment"]].dropna()
    lines = network[[*ZONES, "Line_Max_Flow_MW", "Line_Max_Reinforcement_MW", "Line_Reinforcement_Cost_per_MW_yr"]]
    lines = lines.set_axis([*ZONES, "existing", "max_new", "new_cost"], axis=1).set_axis(["line1", "line2"])
    return SimpleNamespace(
        gens=gens,
        lines=lines.assign(fixed_cost=lines["new_cost"] / 20),
        demand=demand,
        factors=factors.iloc[: n * hours, gens.index - 1].set_axis(index).set_axis(gens.index, axis=1),
        weight=pd.Series(load["Sub_Weights"].dropna().to_numpy()[:n] / hours, index=range(1, n + 1)),
        nse_cost=dict(zip(["s1", "s2"], load["Voll"][0] * segments["Cost_of_demand_curtailment_perMW"])),
        nse_max=dict(zip(["s1", "s2"], segments["Max_demand_curtailment"])),
    )


def load_lab2_inputs(name="10_days", periods=None):
    """The inputs of Lab2_code.jl, which overrides the energy investment cost of storage."""
    data = load_inputs(name, periods)
    data.gens.loc[data.gens["STOR"] >= 1, "Inv_cost_per_MWhyr"] = 400
    return data


def expansion_model(
    data, demand_scale=None, probability=None, co2_price=None, ces_share=None, uc=None, lab2_storage_cost=False
):
    """Build the planning model.

    demand_scale, probability   scenarios of the demand (default: one scenario)
    co2_price                   $/t added to the cost of generation
    ces_share                   minimum share of clean energy in the generation without storage
    uc                          "integer" or "linear" commitment of the thermal clusters
    lab2_storage_cost           charge the energy investment of a new storage per MW, as Lab2_code.jl does
    """
    gens, lines = data.gens, data.lines
    demand_scale, probability = demand_scale or [1.0], probability or [1.0]
    scenarios = [f"w{k}" for k in range(1, len(probability) + 1)]

    m = gp.Container()
    h = gp.Set(m, "h", records=data.demand.index.levels[1], description="hour of the period")
    p = gp.Set(m, "p", records=[f"p{k}" for k in data.weight.index], description="representative periods")
    w = gp.Set(m, "w", records=scenarios, description="scenarios")
    g = gp.Set(m, "g", records=[f"g{k}" for k in gens.index], description="generators and storage")
    z = gp.Set(m, "z", records=ZONES, description="zones")
    li = gp.Set(m, "l", records=lines.index, description="lines")
    s = gp.Set(m, "s", records=list(data.nse_cost), description="segments of non-served energy")

    def subset(name, mask):
        return gp.Set(m, name, domain=g, records=[f"g{k}" for k in gens.index[mask]])

    stor = subset("stor", gens["STOR"] >= 1)
    new = subset("new", gens["New_Build"] == 1)
    clean = subset("clean", gens["CES"] == 1)
    unit = subset("unit", (gens["Commit"] == 1) & (uc is not None))
    zone = gp.Set(m, "zone", domain=[g, z], records=[(f"g{k}", f"z{v}") for k, v in gens["zone"].items()])

    def by_generator(name, column):
        return gp.Parameter(m, name, domain=g, records=[(f"g{k}", v) for k, v in gens[column].items()])

    def by_line(name, column):
        return gp.Parameter(m, name, domain=li, records=lines[column].reset_index())

    existing, existing_mwh = (
        by_generator("existing", "Existing_Cap_MW"),
        by_generator("existing_mwh", "Existing_Cap_MWh"),
    )
    size = by_generator("size", "Cap_size")
    fom, inv = by_generator("fom", "Fixed_OM_cost_per_MWyr"), by_generator("inv", "Inv_cost_per_MWyr")
    fom_mwh, inv_mwh = by_generator("fom_mwh", "Fixed_OM_cost_per_MWhyr"), by_generator("inv_mwh", "Inv_cost_per_MWhyr")
    var_cost, co2_rate = by_generator("var_cost", "Var_Cost"), by_generator("co2_rate", "CO2_Rate")
    up, down = by_generator("up", "Ramp_Up_percentage"), by_generator("down", "Ramp_Dn_percentage")
    eff_up, eff_down = by_generator("eff_up", "Eff_up"), by_generator("eff_down", "Eff_down")
    line_cap, line_inv, line_fom = (
        by_line("line_cap", "existing"),
        by_line("line_inv", "new_cost"),
        by_line("line_fom", "fixed_cost"),
    )
    incidence = gp.Parameter(m, "incidence", domain=[li, z], records=lines[ZONES].stack().reset_index())

    def by_time(name, domain, table):
        records = table.stack().reset_index()
        records["p"] = "p" + records["p"].astype(str)
        return gp.Parameter(m, name, domain=domain, records=records)

    demand = by_time("demand", [p, h, z], data.demand)
    factor = by_time("factor", [p, h, g], data.factors.rename(columns=lambda k: f"g{k}"))
    weight = gp.Parameter(m, "weight", domain=p, records=[(f"p{k}", v) for k, v in data.weight.items()])
    nse_cost = gp.Parameter(m, "nse_cost", domain=s, records=list(data.nse_cost.items()))
    nse_max = gp.Parameter(m, "nse_max", domain=s, records=list(data.nse_max.items()))
    scale = gp.Parameter(m, "scale", domain=w, records=list(zip(scenarios, demand_scale)))
    chance = gp.Parameter(m, "chance", domain=w, records=list(zip(scenarios, probability)))

    cap = gp.Variable(m, "cap", type="positive", domain=g, description="capacity (MW)")
    ret = gp.Variable(m, "ret", type="positive", domain=g, description="retired MW (units if committed)")
    build = gp.Variable(m, "build", type="positive", domain=g, description="new MW (units if committed)")
    e_cap = gp.Variable(m, "e_cap", type="positive", domain=g, description="storage energy capacity (MWh)")
    e_ret = gp.Variable(m, "e_ret", type="positive", domain=g, description="retired storage energy (MWh)")
    e_build = gp.Variable(m, "e_build", type="positive", domain=g, description="new storage energy (MWh)")
    t_cap = gp.Variable(m, "t_cap", type="positive", domain=li, description="line capacity (MW)")
    t_ret = gp.Variable(m, "t_ret", type="positive", domain=li, description="retired line capacity (MW)")
    t_build = gp.Variable(m, "t_build", type="positive", domain=li, description="new line capacity (MW)")
    build.up[g] = np.inf
    limited = gens.index[(gens["New_Build"] == 1) & (gens["Max_Cap_MW"] > 0)]
    for k in limited:
        build.up[f"g{k}"] = gens["Max_Cap_MW"][k]
    t_build.up[li] = by_line("max_new", "max_new")[li]

    gen = gp.Variable(m, "gen", type="positive", domain=[w, p, h, g], description="generation or discharge (MW)")
    charge = gp.Variable(m, "charge", type="positive", domain=[w, p, h, g], description="charging (MW)")
    soc = gp.Variable(m, "soc", type="positive", domain=[w, p, h, g], description="stored energy (MWh)")
    nse = gp.Variable(m, "nse", type="positive", domain=[w, p, h, s, z], description="non-served energy (MW)")
    flow = gp.Variable(m, "flow", type="free", domain=[w, p, h, li], description="line flow (MW)")

    planning, operation = [], []

    def equation(name, domain, group):
        group.append(gp.Equation(m, name, domain=domain))
        return group[-1]

    mw = gp.Number(1).where[~unit[g]] + size[g].where[unit[g]]  # MW per unit of the investment decision
    cap_old = equation("cap_old", g, planning)
    cap_old[g].where[~new[g]] = cap[g] == existing[g] - mw * ret[g]
    cap_new = equation("cap_new", g, planning)
    cap_new[new[g]] = cap[g] == mw * build[g]
    if ((gens["STOR"] >= 1) & (gens["New_Build"] != 1)).any():
        energy_old = equation("energy_old", g, planning)
        energy_old[stor[g]].where[~new[g]] = e_cap[g] == existing_mwh[g] - e_ret[g]
    energy_new = equation("energy_new", g, planning)
    energy_new[stor[g]].where[new[g]] = e_cap[g] == e_build[g]
    line_total = equation("line_total", li, planning)
    line_total[li] = t_cap[li] == line_cap[li] - t_ret[li] + t_build[li]

    balance = equation("balance", [w, p, h, z], operation)
    balance[w, p, h, z] = (
        gp.Sum(zone[g, z], gen[w, p, h, g])
        + gp.Sum(s, nse[w, p, h, s, z])
        - gp.Sum(zone[stor, z], charge[w, p, h, stor])
        - gp.Sum(li, incidence[li, z] * flow[w, p, h, li])
        == scale[w] * demand[p, h, z]
    )
    max_power = equation("max_power", [w, p, h, g], operation)
    max_power[w, p, h, g].where[~unit[g]] = gen[w, p, h, g] <= factor[p, h, g] * cap[g]
    max_charge = equation("max_charge", [w, p, h, g], operation)
    max_charge[w, p, h, stor] = charge[w, p, h, stor] <= cap[stor]
    max_soc = equation("max_soc", [w, p, h, g], operation)
    max_soc[w, p, h, stor] = soc[w, p, h, stor] <= e_cap[stor]
    max_nse = equation("max_nse", [w, p, h, s, z], operation)
    max_nse[w, p, h, s, z] = nse[w, p, h, s, z] <= nse_max[s] * scale[w] * demand[p, h, z]
    max_flow = equation("max_flow", [w, p, h, li], operation)
    max_flow[w, p, h, li] = flow[w, p, h, li] <= t_cap[li]
    min_flow = equation("min_flow", [w, p, h, li], operation)
    min_flow[w, p, h, li] = flow[w, p, h, li] >= -t_cap[li]
    before = h.lag(1, "circular")
    ramp_up = equation("ramp_up", [w, p, h, g], operation)
    ramp_up[w, p, h, g].where[~unit[g]] = gen[w, p, h, g] - gen[w, p, before, g] <= up[g] * cap[g]
    ramp_down = equation("ramp_down", [w, p, h, g], operation)
    ramp_down[w, p, h, g].where[~unit[g]] = gen[w, p, before, g] - gen[w, p, h, g] <= down[g] * cap[g]
    storage = equation("storage", [w, p, h, g], operation)
    storage[w, p, h, stor] = (
        soc[w, p, h, stor]
        == soc[w, p, before, stor] + eff_up[stor] * charge[w, p, h, stor] - gen[w, p, h, stor] / eff_down[stor]
    )

    fixed = (
        gp.Sum(g, fom[g] * cap[g])
        + gp.Sum(new[g], inv[g] * mw * build[g])
        + gp.Sum(stor, fom_mwh[stor] * e_cap[stor])
        + gp.Sum(stor.where[new[stor]], inv_mwh[stor] * (build[stor] if lab2_storage_cost else e_build[stor]))
        + gp.Sum(li, line_fom[li] * t_cap[li] + line_inv[li] * t_build[li])
    )

    def operating_cost(p):
        return gp.Sum(
            [w, h],
            chance[w]
            * weight[p]
            * (gp.Sum(g, var_cost[g] * gen[w, p, h, g]) + gp.Sum([s, z], nse_cost[s] * nse[w, p, h, s, z])),
        )

    objective = fixed + gp.Sum(p, operating_cost(p))
    if co2_price:
        objective = objective + co2_price * gp.Sum([w, p, h, g], chance[w] * weight[p] * co2_rate[g] * gen[w, p, h, g])
    if ces_share is not None:
        annual = gp.Sum([w, p, h], chance[w] * weight[p] * gen[w, p, h, g])
        standard = equation("clean_standard", None, operation)
        standard[...] = gp.Sum(clean[g], annual) >= ces_share * gp.Sum(g.where[~stor[g]], annual)
    if uc:
        objective = objective + _commitment(data, SimpleNamespace(**locals()))

    return SimpleNamespace(
        container=m,
        equations=planning + operation,
        planning=planning,
        operation=operation,
        objective=objective,
        fixed=fixed,
        operating_cost=operating_cost,
        integer=uc == "integer",
        **{name: m[name] for name in ["p", "g", "stor", "l", "cap", "e_cap", "t_cap", "gen", "build", "weight"]},
    )


def _commitment(data, v):
    """Add the clustered unit commitment of Lab2_code.jl; returns the start-up cost."""
    m, w, p, h, g, unit, gen, cap, size = v.m, v.w, v.p, v.h, v.g, v.unit, v.gen, v.cap, v.size
    kind = "integer" if v.uc == "integer" else "positive"
    if v.uc == "integer":
        # Discrete numbers of built and retired units.
        for name in ("build", "ret"):
            units = gp.Variable(m, f"{name}_units", type="integer", domain=g)
            units.up[unit] = 10000
            link = v.equation(f"{name}_integer", g, v.planning)
            link[unit] = m[name][unit] == units[unit]
    p_min = v.by_generator("p_min", "Min_power")
    start_cost = v.by_generator("start_cost", "Start_Cost")
    commit = gp.Variable(m, "commit", type=kind, domain=[w, p, h, g], description="units on")
    start = gp.Variable(m, "start", type=kind, domain=[w, p, h, g], description="units started")
    shut = gp.Variable(m, "shut", type=kind, domain=[w, p, h, g], description="units shut down")
    if kind == "integer":
        for variable in (commit, start, shut):
            variable.up[w, p, h, unit] = 10000

    index = [w, p, h, g]
    now = (w, p, h, unit)
    previous = (w, p, h.lag(1, "circular"), unit)

    def add(name, expression):
        v.equation(name, index, v.operation)[now] = expression

    add("uc_max_power", gen[now] <= size[unit] * commit[now])
    add("uc_min_power", gen[now] >= p_min[unit] * size[unit] * commit[now])
    add("uc_max_commit", commit[now] <= cap[unit] / size[unit])
    add("uc_max_start", start[now] <= cap[unit] / size[unit])
    add("uc_max_shut", shut[now] <= cap[unit] / size[unit])
    add("uc_status", commit[now] == commit[previous] + start[now] - shut[now])
    for name, rate, begin, end, change in (
        ("uc_ramp_up", v.up, start, shut, gen[now] - gen[previous]),
        ("uc_ramp_down", v.down, shut, start, gen[previous] - gen[now]),
    ):
        jump = gp.math.Max(p_min[unit], rate[unit])
        add(
            name,
            change
            <= size[unit] * (rate[unit] * (commit[now] - start[now]) + jump * begin[now] - p_min[unit] * end[now]),
        )

    # Hours whose starts (shut-downs) still bind in hour (p, h). As upstream, the window reaches into the
    # previous representative period in addition to wrapping around.
    p2, h2 = gp.Alias(m, "p2", p), gp.Alias(m, "h2", h)
    n_hours = len(data.demand.index.levels[1])
    position = np.arange(len(data.demand))
    period = position // n_hours
    names = [(f"p{a + 1}", str(b + 1)) for a, b in zip(period, position % n_hours)]
    for name, column in (("uc_min_up", "Up_time"), ("uc_min_down", "Down_time")):
        records = []
        for k in unit.toList():
            time = int(data.gens[column][int(k[1:])])
            for i in position:
                last = (period[i] + 1) * n_hours
                window = set(range(max(0, i - time), i + 1)) | set(range(max(0, i - time + n_hours), last))
                records += [(*names[i], k, *names[j]) for j in window]
        window = gp.Set(m, f"{name}_window", domain=[p, h, g, p2, h2], records=records)
        event = start if name == "uc_min_up" else shut
        online = commit[now] if name == "uc_min_up" else cap[unit] / size[unit] - commit[now]
        add(name, online >= gp.Sum(window[p, h, unit, p2, h2], event[w, p2, h2, unit]))

    return gp.Sum([w, p, h, unit], v.chance[w] * v.weight[p] * start_cost[unit] * start[w, p, h, unit])


def solve_expansion(data, gap=0.0, time_limit=900, **options):
    """Solve the model and collect the results that the notebook writes to its CSV files."""
    x = expansion_model(data, **options)
    model = gp.Model(
        x.container,
        "capacity_expansion",
        equations=x.equations,
        problem="MIP" if x.integer else "LP",
        sense="min",
        objective=x.objective,
    )
    model.solve(
        solver="CPLEX",
        options=gp.Options(relative_optimality_gap=gap, time_limit=time_limit, threads=2),
        solver_options=None if x.integer else {"lpmethod": 4},  # barrier, about twice as fast as the simplex method
    )
    assert model.status in (gp.ModelStatus.OptimalGlobal, gp.ModelStatus.Integer), model.status
    gen = x.gen.records
    unit = gen["g"].astype(str).str[1:].astype(int)
    chance = dict(zip([f"w{k + 1}" for k in range(9)], options.get("probability") or [1.0]))
    energy = gen["level"] * gen["w"].astype(str).map(chance)
    energy = energy * gen["p"].astype(str).str[1:].astype(int).map(data.weight)
    capacity = x.cap.records
    capacity_type = capacity["g"].astype(str).str[1:].astype(int).map(data.gens["Resource"])
    return {
        "objective": model.objective_value,
        "co2_mt": (energy * unit.map(data.gens["CO2_Rate"])).sum() / 1e6,
        "capacity_mw": capacity["level"].groupby(capacity_type).sum().to_dict(),
        "generation_gwh": (energy.groupby(unit.map(data.gens["Resource"])).sum() / 1000).to_dict(),
    }
