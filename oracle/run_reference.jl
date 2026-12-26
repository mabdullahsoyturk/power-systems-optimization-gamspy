# Run the upstream notebooks and scripts and record their results in expected.json.
#
#   julia --project=oracle oracle/run_reference.jl <checkout of power-systems-optimization> [name ...]
#
# Without names every group is run; with names only those groups are updated. The changes to the upstream code are the
# replacements passed below: HiGHS instead of Gurobi, a zero MIP gap, and paths that work on a case sensitive system.

include("upstream.jl")
include("homeworks.jl")

const ROOT = dirname(@__DIR__)
const FILE = joinpath(@__DIR__, "expected.json")
const UPSTREAM = working_copy(ARGS[1])
const NOTEBOOKS = joinpath(UPSTREAM, "Notebooks")
const HOMEWORKS = joinpath(UPSTREAM, "Homeworks")
const SILENT_HIGHS = optimizer_with_attributes(HiGHS.Optimizer, "output_flag" => false)

function record(model, source, kind, expected; note = nothing, rtol = nothing, atol = nothing)
    entry = Dict{String,Any}("source" => source, "kind" => kind, "expected" => expected)
    note === nothing || (entry["note"] = note)
    rtol === nothing || (entry["rtol"] = rtol)
    atol === nothing || (entry["atol"] = atol)
    entries = Dict{String,Any}(isfile(FILE) ? JSON.parsefile(FILE) : Dict())
    entries["models/$model.py"] = entry
    open(io -> JSON.print(io, entries, 2), FILE, "w")
    println(model, "  ", first(string(expected), 300))
    flush(stdout)
end

sum_by(keys, values) = (d = Dict{String,Float64}(); foreach((k, v) -> d[String(k)] = get(d, String(k), 0.0) + v, keys, values); d)
objective(x) = Dict("objective" => x)

groups = Pair{String,Function}[]

push!(groups, "factory" => () -> begin
    m = run_notebook(joinpath(NOTEBOOKS, "01-Constrained-Optimization.ipynb"); cells = [5, 20])
    stage(x, y) = Dict("objective" => Base.invokelatest(m.f, x, y), "x" => x, "y" => y)
    record("notebook_01_constrained_optimization", "Notebooks/01-Constrained-Optimization.ipynb", "executed", Dict(
        "materials" => stage(11, 0), "materials_capacity" => stage(8, (77 - 7 * 8) / 11),
        "all_constraints" => stage(m.sol...), "integer" => stage(3, 5));
        note = "The notebook states the solutions of the stages and evaluates the revenue there. " *
               "It rounds the second point to (8, 1.9), 1532.5; the exact vertex (77 - 56)/11 is recorded.")
    m = run_notebook(joinpath(NOTEBOOKS, "02-Anatomy-of-a-Model.ipynb"); skip = [23])
    factory = Dict("objective" => objective_value(m.factory_model), "x" => value(m.x), "y" => value(m.y))
    record("notebook_02_factory", "Notebooks/02-Anatomy-of-a-Model.ipynb", "executed",
        merge(factory, Dict("total_widgets" => value(m.total_widgets))))
    record("notebook_02_solar_battery", "Notebooks/02-Anatomy-of-a-Model.ipynb", "executed",
        objective(objective_value(m.PV_model)))
    t = run_notebook(joinpath(UPSTREAM, "Tutorials/jump_infeasibilities.ipynb"); skip = [12],
        after = Dict(5 => n -> global feasible = (objective_value(n.factory_model), value(n.x), value(n.y))))
    @assert termination_status(t.factory_model) in (MOI.INFEASIBLE, MOI.INFEASIBLE_OR_UNBOUNDED)
    record("tutorial_jump_infeasibilities", "Tutorials/jump_infeasibilities.ipynb", "executed",
        Dict("objective" => feasible[1], "x" => feasible[2], "y" => feasible[3], "status" => "infeasible",
            "conflict_equations" => ["test_constraint"], "conflict_variables" => ["x(A)"]);
        note = "The conflict (x >= 10 against x <= 8) is the one Gurobi reports in the saved output: " *
               "'IIS computed: 1 constraints and 1 bounds'.")
    # The script stops at its first deliberate error; its bounds and data are evaluated here.
    low, high = round.(Int, [-0.10 1.0; 0.35 -0.17] \ [8.4, -1.4])
    d = Model(SILENT_HIGHS)
    @variable(d, low <= x <= high)
    @variable(d, y)
    @constraint(d, 10x + 8y <= 80)
    @constraint(d, 7x + 11y <= 77)
    @objective(d, Max, 150x + 175y)
    optimize!(d)
    record("tutorial_exercise_debugging", "Tutorials/exercise_debugging.jl", "derived",
        Dict("objective" => objective_value(d), "x" => value(x), "y" => value(y), "x_bounds" => [low, high]);
        note = "Corrected script, solved with JuMP and HiGHS; the upstream script does not run on purpose.")
end)

push!(groups, "expansion" => () -> begin
    m = run_notebook(joinpath(NOTEBOOKS, "03-Basic-Capacity-Expansion.ipynb"))
    r = m.results
    record("notebook_03_basic_capacity_expansion", "Notebooks/03-Basic-Capacity-Expansion.ipynb", "executed", Dict(
        "objective" => objective_value(m.Expansion_Model), "capacity" => Dict(String.(r.Resource[1:4]) .=> r.MW[1:4]),
        "max_nse" => r.MW[5]))
    thermal = m.generators[1:4, :]
    curves = screening_curves(thermal, m.demand)
    @assert curves["max_nse"] == r.MW[5] && all(curves["capacity"][k] ≈ v for (k, v) in zip(r.Resource, r.MW[1:4]))
    thermal.VarCost = Float64.(thermal.VarCost)
    gas = in.(thermal.G, Ref(["CCGT", "CT"]))
    thermal[gas, :VarCost] = thermal[gas, :VarOM] .+ 8.0 .* thermal[gas, :HeatRate]
    solution = basic_expansion(thermal, m.demand, m.variability)
    record("homework_02_fuel_cost", "Homeworks/Homework-02.ipynb", "derived", merge(solution, screening_curves(thermal, m.demand));
        note = "Objective from JuMP and HiGHS, capacities from screening curves (question 2B).")
    record("homework_02_renewables", "Homeworks/Homework-02.ipynb", "derived",
        basic_expansion(m.generators, m.demand, m.variability); note = "JuMP and HiGHS.")
    old = Dict("Old_CC" => 1260, "Old_CT" => 925)
    hw = run_notebook(joinpath(HOMEWORKS, "Homework-02.ipynb"); cells = [2, 21],
        replacements = ["push!(generators, [\"Old_CC\"" => "generators.VarCost = Float64.(generators.VarCost); push!(generators, [\"Old_CC\"",
            "push!(generators, [" => "push!(generators, Any[", r"(?<=[\"\d]) (?=[\"\d])(?=.*\]\))" => ", "])
    record("homework_02_brownfield", "Homeworks/Homework-02.ipynb", "derived",
        basic_expansion(hw.generators, m.demand, m.variability; existing = old); note = "JuMP and HiGHS.")
end)

push!(groups, "dispatch" => () -> begin
    file, source = joinpath(NOTEBOOKS, "04-Economic-Dispatch.ipynb"), "Notebooks/04-Economic-Dispatch.ipynb"
    costs = Dict{Int,Any}()
    keep(n) = n => m -> costs[n] = (m.solution.cost, copy(m.solution.solution), copy(m.gen_df))
    m = run_notebook(file; after = Dict(keep(24), keep(42), keep(54), keep(57)))
    function by_resource((cost, s, gens))
        j = innerjoin(s[:, [:r_id, :gen]], gens[:, [:r_id, :resource]]; on = :r_id)
        return Dict("objective" => cost, "generation" => sum_by(j.resource, j.gen))
    end
    record("notebook_04_economic_dispatch_single", source, "executed", by_resource(costs[24]))
    record("notebook_04_economic_dispatch_multi", source, "executed", by_resource(costs[42]))
    record("notebook_04_economic_dispatch_ramps", source, "executed", Dict("objective_base" => costs[54][1],
        "objective" => costs[57][1], "steepest_ramp_up_marginal" => minimum(m.marg_gen.gen)))
end)

push!(groups, "commitment" => () -> begin
    file, source = joinpath(NOTEBOOKS, "05-Unit-Commitment.ipynb"), "Notebooks/05-Unit-Commitment.ipynb"
    costs = Dict{Int,Float64}()
    keep(n) = n => m -> costs[n] = m.solution.cost
    m = run_notebook(file; after = Dict(keep(17), keep(27), keep(36)),
        replacements = ["gen_variable_multi, 0.01" => "gen_variable_multi, 0.0", "gen_variable_multi, 0.02" => "gen_variable_multi, 0.0"])
    note = "Run with a zero MIP gap instead of 1 or 2%."
    record("notebook_05_unit_commitment_simple", source, "executed", objective(costs[17]); note)
    record("notebook_05_unit_commitment_ramps", source, "executed", objective(costs[27]); note)
    record("notebook_05_unit_commitment_reserves", source, "executed", objective(costs[36]); note)
    # Homework 3 uses the function of notebook 5 with other data, already in local time.
    h = run_notebook(file; cells = [4, 6, 8, 10, 13, 15], replacements = [
        "joinpath(\"uc_data\")" => repr(joinpath(HOMEWORKS, "hw3_data")), r"mod\.\((\w+\.hour) \.- 9, 8760\) \.\+ 1" => s"\1"])
    solve(gens) = Base.invokelatest(h.unit_commitment_simple, gens, h.loads, h.gen_variable_long, 0.0).cost
    free = copy(h.gen_df)
    free.start_cost_per_mw .= 0
    base, without = redirect_stdout(() -> (solve(h.gen_df), solve(free)), devnull)
    record("homework_03_startup_costs", "Homeworks/Homework-03.ipynb", "executed",
        Dict("objective" => base, "objective_without_startup_costs" => without);
        note = "unit_commitment_simple of notebook 5 with the homework data and a zero MIP gap.")
    record("homework_03_pumped_storage", "Homeworks/Homework-03.ipynb", "derived",
        objective(unit_commitment_storage(h.gen_df, h.loads, h.gen_variable_long)); note = "JuMP and HiGHS.")
end)

push!(groups, "power_flow" => () -> begin
    source = "Notebooks/06-Optimal-Power-Flow.ipynb"
    found = Dict{String,Any}()
    m = run_notebook(joinpath(NOTEBOOKS, "06-Optimal-Power-Flow.ipynb"); replacements = ["OPF_data" => "opf_data"],
        after = Dict(16 => m -> found["transport"] = m.solution, 25 => m -> found["dc"] = m.solution))
    summary(s) = Dict{String,Any}("objective" => s.cost, "generation" => Dict("g$k" => v for (k, v) in zip(s.generation.node, s.generation.gen)),
        "flows" => Dict("l$k" => v for (k, v) in zip(s.flows.id, s.flows.flow)))
    prices(s) = merge(summary(s), Dict("prices" => Dict("bus$k" => v for (k, v) in zip(s.prices.node, s.prices.value))))
    record("notebook_06_transport", source, "executed", summary(found["transport"]))
    record("notebook_06_dc_opf", source, "executed", Dict("base" => prices(found["dc"]), "high_demand" => prices(m.sol_high)))
    record("notebook_06_ieee14", source, "executed", prices(m.solution))
    # Homework 4 uses the functions of the notebook with other data.
    hw = run_notebook(joinpath(HOMEWORKS, "Homework-04.ipynb"); cells = [2, 4, 37])
    function dcopf(gens, lines, loads)
        solution = try
            redirect_stdout(() -> Base.invokelatest(m.dcopf_ieee, gens, lines, loads), devnull)
        catch   # reading the values of an infeasible model can fail
            return nothing
        end
        return solution.status == MOI.OPTIMAL ? solution : nothing
    end
    gens, loads = copy(hw.gens), hw.loads
    gens.c1[1] = 30
    lines = Base.invokelatest(hw.format_lines, copy(hw.lines))
    lines.capacity = Float64.(lines.capacity)
    limited = copy(lines)
    limited[(limited.fromnode .== 2) .& (limited.tonode .== 3), :capacity] .= 70
    more = copy(loads)
    more.demand .*= 1.05
    c = dcopf(gens, limited, more)
    record("homework_04_ieee14_variants", "Homeworks/Homework-04.ipynb", "executed", Dict("A" => prices(dcopf(gens, lines, loads)),
        "B" => prices(dcopf(gens, limited, loads)), "C" => c === nothing ? Dict("status" => "infeasible") : prices(c));
        note = "dcopf_ieee of notebook 6 with the data changes of the homework.")
    record("homework_04_linear_losses", "Homeworks/Homework-04.ipynb", "derived", dcopf_lossy(gens, lines, loads); note = "JuMP and HiGHS.")
    lines.capacity .= 100
    lines[(lines.fromnode .== 1) .& (lines.tonode .== 2), :capacity] .= 200
    more.demand = 1.1 .* loads.demand
    status = Dict{String,String}()
    for l in 1:nrow(lines)
        outage = copy(lines)
        outage.reactance[l] = 1e9
        s = dcopf(hw.gens, Base.invokelatest(hw.format_lines, outage), more)
        status["$(lines.fromnode[l])-$(lines.tonode[l])"] = s === nothing ? "infeasible" : "optimal"
    end
    record("homework_04_contingencies", "Homeworks/Homework-04.ipynb", "executed",
        Dict("status" => status, "infeasible" => count(==("infeasible"), values(status)));
        note = "dcopf_ieee of notebook 6 in the loop described in the homework.")
end)

push!(groups, "homework_1" => () -> begin
    m = run_notebook(joinpath(HOMEWORKS, "Homework-01.ipynb"))
    set_silent(m.transport)
    optimize!(m.transport)
    first_run = objective_value(m.transport)
    q = run_notebook(joinpath(HOMEWORKS, "Homework-01.ipynb"); replacements = ["\"philadelphia\"] #" => "\"philadelphia\", \"newbrunswick\"] #",
        "[325, 300, 275]" => "[325, 300, 275, 50]", "2.5 0.5 1.5;" => "2.5 0.5 1.5 1.0;", "0.5 1.5 3.5]" => "0.5 1.5 3.5 1.0]"])
    set_silent(q.transport)
    optimize!(q.transport)
    record("homework_01_transport", "Homeworks/Homework-01.ipynb", "executed",
        Dict("base" => objective(first_run), "new_market" => objective(objective_value(q.transport)));
        note = "The cells of the homework, solved, and again with the New Brunswick market of question (e).")
end)

push!(groups, "benders" => () -> begin
    folder = joinpath(NOTEBOOKS, "Benders_Decomposition")
    m = run_notebook(joinpath(folder, "Benders-Decomposition.ipynb"); cells = [1, 2, 4, 5])
    best = objective_value(m.monolithic_model)
    record("benders_decomposition", "Notebooks/Benders_Decomposition/Benders-Decomposition.ipynb", "executed",
        Dict("objective" => best, "lower_bound" => best, "monolithic_objective" => best, "x" => value.(m.monolithic_model[:x]));
        note = "Optimum of the monolithic model of the notebook.")
    c = run_notebook(joinpath(folder, "Benders-Complex-Capacity-Expansion.ipynb"); cells = [2, 4, 6, 8, 10, 12],
        replacements = ["optimizer = \"Gurobi\"" => "optimizer = \"HiGHS\""])
    best = objective_value(c.Expansion_Model)
    record("benders_complex_capacity_expansion", "Notebooks/Benders_Decomposition/Benders-Complex-Capacity-Expansion.ipynb", "executed",
        Dict("objective" => best, "lower_bound" => best, "monolithic_objective" => best); rtol = 1e-5,
        note = "Optimum of generate_monolithic_model on the scaled inputs. rtol is the convergence tolerance of the decomposition. " *
               "Upstream's scaling! leaves Existing_Cap_MW unscaled and scales Line_Max_Flow_MW twice, so this is not the optimum of notebook 7; " *
               "its upper bound also omits the storage and transmission costs.")
end)

push!(groups, "complex" => () -> begin
    m = run_notebook(joinpath(NOTEBOOKS, "07-Complex-Capacity-Expansion.ipynb"))
    g = m.generator_results
    record("notebook_07_complex_capacity_expansion", "Notebooks/07-Complex-Capacity-Expansion.ipynb", "executed",
        Dict("objective" => objective_value(m.Expansion_Model), "capacity_mw" => sum_by(g.Resource, g.Total_MW)); rtol = 1e-5)
end)

function lab3_run()
    file = joinpath(NOTEBOOKS, "extra_labs/Lab3/Lab3__stochastic.ipynb")
    return run_notebook(file; cells = [5, 7, 9, 10, 12, 14])
end

push!(groups, "lab3" => () -> begin
    m = lab3_run()
    solve(s, w) = objective(objective_value(redirect_stdout(() -> Base.invokelatest(m.generate_stochastic_model, m.base_inputs, s, w), devnull)))
    scenarios = [m.SCENARIOS[k] for k in (1, 3, 5)]
    record("lab3_stochastic_capacity_expansion", "Notebooks/extra_labs/Lab3/Lab3__stochastic.ipynb", "executed", Dict(
        "stochastic" => objective(objective_value(m.stochastic_Model)),
        "deterministic" => Dict("scenario$k" => solve([m.SCENARIOS[k]], [1.0]) for k in (1, 3, 5)),
        "worst_case_weighted" => solve(scenarios, [0.2, 0.2, 0.6]));
        note = "generate_stochastic_model for the example and for the single scenarios and weights asked for in the lab sheet. " *
               "The function takes Var_Cost from the base inputs, so the gas price multipliers of the scenarios have no effect.")
end)

# Lab 2 and homework 5 share the functions of Lab2_code.jl.
function lab2_module(replacements = [])
    m = Module(:Lab2)
    Core.eval(m, :(using Base))
    include_string(m, HEADER, "header")
    code = read(joinpath(NOTEBOOKS, "extra_labs/Lab2/Lab2_code.jl"), String)
    include_string(m, patch(replace(code, "using Plots, DataFrames, CSV, JuMP" => ""), replacements), "Lab2_code.jl")
    return Notebook(m)
end

function lab2_inputs(m, name; periods = nothing)
    path = joinpath(NOTEBOOKS, "complex_expansion_data", name)
    call(f, x...) = Base.invokelatest(f, x...)
    (generators, G) = call(m.load_input_generator, path)
    (demand, nse, weight, hours, P, S, W, T, Z) = call(m.load_input_demand, path)
    (lines, L) = call(m.load_input_network, path)
    if periods !== nothing
        T, weight, demand = T[1:periods*hours], weight[1:periods*hours], demand[1:periods*hours, :]
    end
    return (generators, G, demand, S, T, Z, nse, weight, hours, lines, L, call(m.load_input_variability, path))
end

total_cost(results) = objective(results[5].Total_Costs[1] * 1e6)

push!(groups, "lab2" => () -> begin
    m = lab2_module()
    run(f, inputs, extra...) = total_cost(Base.invokelatest(f, inputs..., extra...))
    source = "Notebooks/extra_labs/Lab2/Lab2_code.jl"
    record("lab2_capacity_expansion", source, "executed", run(m.solve_cap_expansion, lab2_inputs(m, "10_days"), SILENT_HIGHS))
    linear = run(m.solve_cap_expansion_uc, lab2_inputs(m, "10_days"), SILENT_HIGHS, 0.0, true)
    integer = run(m.solve_cap_expansion_uc, lab2_inputs(m, "10_days"; periods = 1), SILENT_HIGHS, 1e-5)
    record("lab2_capacity_expansion_uc", source, "executed", Dict("linear" => linear, "integer" => integer); rtol = 2e-5,
        note = "The integer model is run on the first representative day only, by both sides, with a relative MIP gap of 1e-5.")
end)

push!(groups, "homework_5" => () -> begin
    # The two changes that the homework asks for, applied to solve_cap_expansion.
    ipm = optimizer_with_attributes(HiGHS.Optimizer, "output_flag" => false, "solver" => "ipm")
    tax = lab2_module(["eVariableCosts + eNSECosts\n" =>
        "eVariableCosts + eNSECosts + 50 * sum(sample_weight[t] * generators.CO2_Rate[g] * vGEN[t, g] for t in T, g in G)\n"])
    base = lab2_module()
    expected = Dict{String,Any}()
    for name in ("10_days", "4_weeks", "8_weeks")
        expected[name] = total_cost(Base.invokelatest(base.solve_cap_expansion, lab2_inputs(base, name)..., ipm))
        expected["$(name)_co2"] = total_cost(Base.invokelatest(tax.solve_cap_expansion, lab2_inputs(tax, name)..., ipm))
        record("homework_05_time_sampling", "Homeworks/Homework-05.ipynb", "executed", expected; rtol = 1e-5,
            note = "solve_cap_expansion of Lab2_code.jl, for the tax with the cost term given in the homework.")
    end
end)

push!(groups, "homework_5_ces" => () -> begin
    costs = Dict{String,Float64}()
    for share in 0:20:100
        m = lab2_module([r"(?=\t@objective\(Expansion_Model, Min,\n\t\teTotalCosts)" => """
            @constraint(Expansion_Model, sum(sample_weight[t] * vGEN[t, g] for t in T, g in G if generators.CES[g] == 1) >=
                $(share / 100) * sum(sample_weight[t] * vGEN[t, g] for t in T, g in setdiff(G, STOR)))
            """])
        costs["$share%"] = total_cost(Base.invokelatest(m.solve_cap_expansion, lab2_inputs(m, "10_days")..., SILENT_HIGHS))["objective"]
    end
    @assert costs["100%"] > costs["80%"] > costs["0%"]
    record("homework_05_clean_electricity_standard", "Homeworks/Homework-05.ipynb", "derived", Dict("objective" => costs); rtol = 1e-5,
        note = "solve_cap_expansion of Lab2_code.jl with the constraint added in JuMP; 10 days of data instead of 8 weeks on both sides.")
end)

push!(groups, "homework_6" => () -> begin
    m = run_notebook(joinpath(HOMEWORKS, "HW6/Simulator_HW6.ipynb"); replacements = [
        "@load \"prediction_scenarios.jld2\" prediction_scenarios" => "prediction_scenarios = zeros(1, 1, 8712)",
        "Model(() -> Gurobi.Optimizer(gurobi_env))" => "Model(HiGHS.Optimizer)"])
    record("homework_06_storage_arbitrage", "Homeworks/HW6/Simulator_HW6.ipynb", "executed",
        Dict("objective" => sum(m.revenue_perfectforesight), "policy_revenue" => m.revenue);
        note = "The forecast file prediction_scenarios.jld2 is not in the repository; the policy does not read it, zeros were used. " *
               "The policy charges instead of discharging when little energy is left (sign error upstream). " *
               "The ratio 15.6% agrees with the saved notebook output.")
end)

push!(groups, "lab1" => () -> begin
    source = "Notebooks/extra_labs/Lab1/Lab1.ipynb"
    demo = Ref(0.0)
    m = run_notebook(joinpath(NOTEBOOKS, "extra_labs/Lab1/Lab1.ipynb"); cells = [12, 13, 14, 15, 16, 19, 23, 25, 27, 29],
        replacements = ["0.01" => "0.0", "for i in 1:3" => "for i in 1:0"], after = Dict(19 => m -> demo[] = m.solution.cost))
    record("lab1_stochastic_unit_commitment", source, "executed", objective(demo[]); note = "Zero MIP gap instead of 1%.")
    days = [begin
        d = m.net_load_for_simulation[(24k+1):(24k+24), :]
        d.hour = 1:24
        d
    end for k in 0:4]
    solve(f, d, extra...) = Base.invokelatest(f, m.gen_df_no_vre, d, 0.0, 9000, extra...).cost
    record("lab1_policy_simulation", source, "executed", Dict(
        "deterministic" => Dict("predicted_cost" => [solve(m.unit_commitment_deterministic, d) for d in days]),
        "reserves" => Dict("predicted_cost" => [solve(m.unit_commitment_reserves, d, 0.05) for d in days]),
        "stochastic" => Dict("predicted_cost" => m.policy_results.predicted_cost));
        note = "Zero MIP gap instead of 1%. The actual costs are not compared because they depend on which optimal " *
               "commitment is returned; upstream found $(round.(m.policy_results.actual_cost_total; digits = 1)) for the stochastic policy.")
end)

wanted = ARGS[2:end]
for (name, run) in groups
    isempty(wanted) || name in wanted || continue
    println("== ", name)
    run()
end
