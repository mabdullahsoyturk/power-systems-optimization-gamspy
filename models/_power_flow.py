"""Transport and linearized ("DC") optimal power flow models."""

from pathlib import Path

import gamspy as gp
import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "data"
BASE_MVA = 100


def load_three_bus():
    """The 3-bus system as (generators, lines, demand by bus)."""
    gens = pd.read_csv(DATA / "opf_data" / "gen.csv")
    gens = pd.DataFrame({"bus": gens["bus"], "p_max": gens["Pmax"]})
    gens["cost"] = pd.read_csv(DATA / "opf_data" / "gencost.csv")["x1"]
    branch = pd.read_csv(DATA / "opf_data" / "branch.csv")
    lines = pd.DataFrame(
        {"from": branch["fbus"], "to": branch["tbus"], "r": branch["r"], "x": branch["x"], "cap": branch["rateA"]}
    )
    demand = pd.read_csv(DATA / "opf_data" / "bus.csv").set_index("bus_i")["Pd"]
    return gens, lines, demand


def load_ieee14():
    """The IEEE 14-bus system as (generators, lines, demand by bus)."""
    gens = pd.read_csv(DATA / "ieee_test_cases" / "Gen14.csv")
    gens = pd.DataFrame(
        {"bus": gens["connnode"].astype(str).str.strip().astype(int), "p_max": gens["PgMax"], "cost": gens["c1"]}
    )
    lines = pd.read_csv(DATA / "ieee_test_cases" / "Tran14.csv", sep="\t")
    lines = lines.set_axis(["from", "to", "r", "x", "contingency", "cap"], axis=1).astype({"cap": float})
    loads = pd.read_csv(DATA / "ieee_test_cases" / "Load14.csv", sep="\t").set_index("ConnNode")["Interval-1_Load"]
    return gens, lines, -loads  # the file holds injections


def optimal_power_flow(gens, lines, demand, angles=True, losses=False):
    """Least-cost dispatch on a network; returns a dict of results or only the status if it is infeasible.

    angles   flows follow the voltage angles; otherwise they are free (transport model)
    losses   linear approximation of the line losses, split evenly between both ends of a line
    """
    buses = sorted(set(lines["from"]) | set(lines["to"]))
    m = gp.Container()
    i = gp.Set(m, "i", records=buses, description="buses")
    g = gp.Set(m, "g", records=[f"g{k}" for k in gens["bus"]], description="generators")
    names = [f"l{k + 1}" for k in range(len(lines))]
    li = gp.Set(m, "l", records=names, description="lines")
    at = gp.Set(m, "at", domain=[g, i], records=[(f"g{k}", k) for k in gens["bus"]], description="generator location")
    begin = gp.Set(m, "begin", domain=[li, i], records=list(zip(names, lines["from"])))
    end = gp.Set(m, "end", domain=[li, i], records=list(zip(names, lines["to"])))
    cost = gp.Parameter(m, "cost", domain=g, records=list(zip(g.toList(), gens["cost"])))
    p_max = gp.Parameter(m, "p_max", domain=g, records=list(zip(g.toList(), gens["p_max"])))
    load = gp.Parameter(m, "load", domain=i, records=demand.reset_index())
    susceptance = gp.Parameter(m, "susceptance", domain=li, records=list(zip(names, 1 / lines["x"])))
    resistance = gp.Parameter(m, "resistance", domain=li, records=list(zip(names, lines["r"])))
    limit = gp.Parameter(m, "limit", domain=li, records=list(zip(names, lines["cap"])))

    gen = gp.Variable(m, "gen", type="positive", domain=g, description="MW")
    theta = gp.Variable(m, "theta", type="free", domain=i, description="voltage angle (rad)")
    flow = gp.Variable(m, "flow", type="free", domain=li, description="flow from begin to end (MW)")
    loss = gp.Variable(m, "loss", type="positive", domain=li, description="MW")
    gen.up[g] = p_max[g]
    flow.lo[li] = -limit[li]
    flow.up[li] = limit[li]
    theta.fx[str(buses[0])] = 0
    if not losses:
        loss.fx[li] = 0

    balance = gp.Equation(m, "balance", domain=i)
    balance[i] = (
        gp.Sum(at[g, i], gen[g])
        - gp.Sum(li.where[begin[li, i]], flow[li] + loss[li] / 2)
        + gp.Sum(li.where[end[li, i]], flow[li] - loss[li] / 2)
        == load[i]
    )
    equations = [balance]
    if angles:
        line_flow = gp.Equation(m, "line_flow", domain=li)
        line_flow[li] = flow[li] == BASE_MVA * susceptance[li] * (
            gp.Sum(begin[li, i], theta[i]) - gp.Sum(end[li, i], theta[i])
        )
        equations.append(line_flow)
    if losses:
        forward = gp.Variable(m, "forward", type="positive", domain=li)
        backward = gp.Variable(m, "backward", type="positive", domain=li)
        split = gp.Equation(m, "split", domain=li)
        split[li] = flow[li] == forward[li] - backward[li]
        line_loss = gp.Equation(m, "line_loss", domain=li)
        line_loss[li] = loss[li] >= resistance[li] / BASE_MVA * limit[li] ** 2 * (
            (forward[li] + backward[li]) / limit[li] - 0.165
        )
        equations += [split, line_loss]

    model = gp.Model(m, "opf", equations=equations, problem="LP", sense="min", objective=gp.Sum(g, cost[g] * gen[g]))
    model.solve()
    if model.status in (gp.ModelStatus.InfeasibleGlobal, gp.ModelStatus.InfeasibleNoSolution):
        return {"status": "infeasible"}
    assert model.status == gp.ModelStatus.OptimalGlobal
    prices = {int(k): v for k, v in zip(balance.records["i"], balance.records["marginal"])}
    return {
        "status": "optimal",
        "objective": model.objective_value,
        "generation": gen.toDict(),
        "flows": flow.toDict(),
        "prices": {f"bus{k}": v for k, v in prices.items()},
        "total_loss": sum(loss.toDict().values()),
    }
