# JuMP models for the homework questions that upstream leaves to the reader.

# Homework 2: basic expansion with optional renewables and existing plants (formulations of notebook 3).
function basic_expansion(generators, demand, variability; existing = Dict{String,Int}())
    G, H = String.(generators.G), 1:nrow(demand)
    row = Dict(g => i for (i, g) in enumerate(G))
    OLD = collect(keys(existing))
    NEW = setdiff(G, OLD)
    cf(g, h) = g in ("Wind", "Solar") ? variability[h, g] : 1.0
    m = Model(HiGHS.Optimizer)
    set_silent(m)
    @variable(m, CAP[NEW] >= 0)
    @variable(m, 0 <= RET[g in OLD] <= existing[g])
    @variable(m, GEN[G, H] >= 0)
    @variable(m, NSE[H] >= 0)
    @constraint(m, [h in H], sum(GEN[g, h] for g in G) + NSE[h] == demand.Demand[h])
    @constraint(m, [g in NEW, h in H], GEN[g, h] <= CAP[g] * cf(g, h))
    @constraint(m, [g in OLD, h in H], GEN[g, h] <= existing[g] - RET[g])
    fixed(g) = generators.FixedCost[row[g]]
    @objective(m, Min,
        sum(fixed(g) * CAP[g] for g in NEW) +
        sum((fixed(g) * (existing[g] - RET[g]) for g in OLD); init = 0.0) +
        sum(generators.VarCost[row[g]] * GEN[g, h] for g in G, h in H) + 9000 * sum(NSE))
    optimize!(m)
    @assert termination_status(m) == MOI.OPTIMAL
    capacity = Dict{String,Float64}(g => value(CAP[g]) for g in NEW)
    foreach(g -> capacity[g] = existing[g] - value(RET[g]), OLD)
    return Dict("objective" => objective_value(m), "capacity" => capacity)
end

# Homework 2, question 2B: optimal thermal mix from screening curves and the load duration curve.
function screening_curves(generators, demand; nse_cost = 9000)
    load = sort(demand.Demand; rev = true)
    techs = sort([(f = r.FixedCost, v = r.VarCost, g = String(r.G)) for r in eachrow(generators)]; by = t -> -t.v)
    pushfirst!(techs, (f = 0, v = nse_cost, g = "NSE"))
    cheapest(hours) = argmin(t -> t.f + t.v * hours, techs).g
    # The slice of load that is used in exactly k hours is served by the cheapest technology for k hours.
    capacity = Dict(t.g => 0.0 for t in techs)
    for k in 1:length(load)
        capacity[cheapest(k)] += load[k] - (k < length(load) ? load[k+1] : 0)
    end
    max_nse = pop!(capacity, "NSE")
    return Dict("capacity" => capacity, "max_nse" => max_nse)
end

# Homework 3, question 2: the unit commitment of notebook 5 with a pumped hydro storage.
function unit_commitment_storage(gen_df, loads, gen_variable)
    m = Model(HiGHS.Optimizer)
    set_silent(m)
    set_optimizer_attribute(m, "mip_rel_gap", 0.0)
    r = Dict(row.r_id => row for row in eachrow(gen_df))
    PHS = only(gen_df[gen_df.resource .== "hydroelectric_pumped_storage", :r_id])
    TH, T = gen_df[gen_df.up_time .> 0, :r_id], loads.hour
    G = setdiff(gen_df.r_id, PHS)
    cf = Dict((v.gen_full, v.hour) => v.cf for v in eachrow(gen_variable))
    cost(g) = r[g].var_om_cost_per_mwh + (r[g].is_variable ? 0.0 : r[g].heat_rate_mmbtu_per_mwh * r[g].fuel_cost)
    power, eff = r[PHS].existing_cap_mw, 0.84
    @variables(m, begin
        GEN[G, T] >= 0
        COMMIT[TH, T], Bin
        START[TH, T], Bin
        SHUT[TH, T], Bin
        0 <= CHARGE[T] <= power
        0 <= DISCHARGE[T] <= power
        0 <= SOC[T] <= 4 * power
    end)
    @constraints(m, begin
        [t in T], sum(GEN[g, t] for g in G) + DISCHARGE[t] - CHARGE[t] == loads[loads.hour .== t, :demand][1]
        [g in TH, t in T], GEN[g, t] >= COMMIT[g, t] * r[g].existing_cap_mw * r[g].min_power
        [g in TH, t in T], GEN[g, t] <= COMMIT[g, t] * r[g].existing_cap_mw
        [g in setdiff(G, TH), t in T],
            GEN[g, t] <= r[g].existing_cap_mw * (r[g].is_variable ? cf[r[g].gen_full, t] : 1.0)
        [g in TH, t in T], COMMIT[g, t] >= sum(START[g, s] for s in T if t - r[g].up_time <= s <= t)
        [g in TH, t in T], 1 - COMMIT[g, t] >= sum(SHUT[g, s] for s in T if t - r[g].down_time <= s <= t)
        [g in TH, t in T[1:end-1]], COMMIT[g, t+1] - COMMIT[g, t] == START[g, t+1] - SHUT[g, t+1]
        [t in T], SOC[t] == (t == T[1] ? 2 * power : SOC[t-1]) + CHARGE[t] * eff - DISCHARGE[t] / eff
        SOC[T[end]] == 2 * power
    end)
    @objective(m, Min, sum(cost(g) * GEN[g, t] for g in G, t in T) +
        sum(r[g].start_cost_per_mw * r[g].existing_cap_mw * START[g, t] for g in TH, t in T))
    optimize!(m)
    @assert termination_status(m) == MOI.OPTIMAL
    return objective_value(m)
end

# Homework 4, question 2: DC optimal power flow with linear losses.
function dcopf_lossy(gens, lines, loads; max_flow = 200, base = 100)
    N, L, G = 1:14, 1:nrow(lines), 1:nrow(gens)
    m = Model(HiGHS.Optimizer)
    set_silent(m)
    @variables(m, begin
        0 <= GEN[g in G] <= gens.pgmax[g]
        THETA[N]
        -max_flow <= FLOW[L] <= max_flow
        FP[L] >= 0
        FN[L] >= 0
        LOSS[L] >= 0
    end)
    fix(THETA[1], 0)
    @constraint(m, [l in L], FLOW[l] == base / lines.reactance[l] * (THETA[lines.fromnode[l]] - THETA[lines.tonode[l]]))
    @constraint(m, [l in L], FLOW[l] == FP[l] - FN[l])
    @constraint(m, [l in L],
        LOSS[l] >= lines.resistance[l] / base * max_flow^2 * ((FP[l] + FN[l]) / max_flow - 0.165))
    @constraint(m, balance[i in N],
        sum((GEN[g] for g in G if gens.connnode[g] == i); init = 0.0) +
        sum(loads[loads.connnode .== i, :demand]; init = 0.0) ==
        sum((FLOW[l] + LOSS[l] / 2 for l in L if lines.fromnode[l] == i); init = 0.0) -
        sum((FLOW[l] - LOSS[l] / 2 for l in L if lines.tonode[l] == i); init = 0.0))
    @objective(m, Min, sum(gens.c1[g] * GEN[g] for g in G))
    optimize!(m)
    @assert termination_status(m) == MOI.OPTIMAL
    return Dict("objective" => objective_value(m), "total_loss" => sum(value.(LOSS)),
        "generation" => Dict("g$g" => value(GEN[g]) for g in G),
        "prices" => Dict("bus$i" => dual(balance[i]) for i in N))
end
