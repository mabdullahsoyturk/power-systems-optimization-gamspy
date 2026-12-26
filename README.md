# Power Systems Optimization in GAMSPy

GAMSPy translations of the Julia/JuMP models in the course
[Power Systems Optimization](https://github.com/Power-Systems-Optimization-Course/power-systems-optimization)
by Michael Davidson and Jesse Jenkins: economic dispatch, unit commitment, optimal
power flow, capacity expansion, Benders decomposition, the labs and the homeworks.

Translated from `Power-Systems-Optimization-Course/power-systems-optimization` at commit
`1edccc0304c9e3414abc48345b691171e6b5d046`. This is an independent adaptation, not
affiliated with the authors of the course.

## Usage

```sh
uv sync
uv run python models/notebook_06_dc_opf.py   # run one model
uv run pytest -n auto                        # compare every model with its reference value
```

The models run with solvers bundled with GAMSPy (CPLEX). Most of them are larger than
the demo limits and need a full or academic GAMSPy license.

## How the translations are checked

Each model defines `solve()`, which returns its results. The test suite compares them
with `oracle/expected.json`:

- `executed`: the code cells of the notebooks and the `.jl` files were run with Julia
  1.12, JuMP and HiGHS (instead of GLPK, Clp or Gurobi), with a zero gap for the integer
  programs.
- `derived`: the homeworks have no solution in the course. They were solved a second
  time with an independent JuMP model in `oracle/homeworks.jl`, or by changing the
  notebook code as the homework asks.

```sh
julia --project=oracle oracle/run_reference.jl <checkout of the course>
```

Reduced for running time, on both sides: homework 5 uses the samples of 10 days, 4 and
8 weeks but not 16 weeks, and the integer unit commitment version of Lab 2 uses one day.

## Findings in the original material

- `benders_cems.jl`: `scaling!` leaves the existing capacity unscaled and scales the
  line limits twice, so the optimum (about 9.9e3) does not belong to the data of the
  notebook. The upper bound omits the fixed costs of storage and transmission because
  a line ends before a `+`. The translation keeps the scaling to stay comparable.
- `Lab2_code.jl`: the energy cost of storage is charged on the power capacity, and the
  minimum up and down times reach into the previous representative period.
- `Lab3`: the gas price multipliers of the scenarios have no effect, because the
  variable cost is read from the inputs of the base case.
- Homework 6: the example policy uses the wrong sign when the battery holds less than one
  hour of energy: it charges instead of discharging. Its text states 8% of the perfect foresight revenue,
  the saved output 15.6%. Both the original and a corrected policy are translated.
- `06-Optimal-Power-Flow` reads the folder `OPF_data`, which is called `opf_data`.
- `01-Constrained-Optimization` rounds the optimal vertex and states 1532.5; the exact
  optimum is 1534.09.

## Models

| Model | Description | Translated from | Reference value |
|---|---|---|---|
| [benders_complex_capacity_expansion](models/benders_complex_capacity_expansion.py) | Benders decomposition of the capacity expansion model (Benders-Complex-Capacity-Expansion.ipynb, benders_cems.jl). | `Notebooks/Benders_Decomposition/Benders-Complex-Capacity-Expansion.ipynb` | executed |
| [benders_decomposition](models/benders_decomposition.py) | Benders decomposition of a small MILP (Benders_Decomposition/Benders-Decomposition.ipynb). | `Notebooks/Benders_Decomposition/Benders-Decomposition.ipynb` | executed |
| [homework_01_transport](models/homework_01_transport.py) | Transport of goods from two plants to three, then four markets (Homework-01.ipynb). | `Homeworks/Homework-01.ipynb` | executed |
| [homework_02_brownfield](models/homework_02_brownfield.py) | Capacity expansion with retirement of existing gas plants (Homework-02.ipynb, question 4). | `Homeworks/Homework-02.ipynb` | derived |
| [homework_02_fuel_cost](models/homework_02_fuel_cost.py) | Thermal capacity expansion with natural gas at $8/MMBtu (Homework-02.ipynb, question 2C). | `Homeworks/Homework-02.ipynb` | derived |
| [homework_02_renewables](models/homework_02_renewables.py) | Capacity expansion with thermal generators, wind and solar (Homework-02.ipynb, question 3). | `Homeworks/Homework-02.ipynb` | derived |
| [homework_03_pumped_storage](models/homework_03_pumped_storage.py) | Unit commitment with a pumped hydro storage that must be charged (Homework-03.ipynb, question 2). | `Homeworks/Homework-03.ipynb` | derived |
| [homework_03_startup_costs](models/homework_03_startup_costs.py) | Unit commitment with and without start-up costs (Homework-03.ipynb, question 1). | `Homeworks/Homework-03.ipynb` | executed |
| [homework_04_contingencies](models/homework_04_contingencies.py) | Feasibility of the IEEE 14-bus system after the loss of each line (Homework-04.ipynb, question 3). | `Homeworks/Homework-04.ipynb` | executed |
| [homework_04_ieee14_variants](models/homework_04_ieee14_variants.py) | IEEE 14-bus system with a dearer generator, a constrained line and more demand (Homework-04.ipynb, question 1). | `Homeworks/Homework-04.ipynb` | executed |
| [homework_04_linear_losses](models/homework_04_linear_losses.py) | IEEE 14-bus system with linearized transmission losses (Homework-04.ipynb, question 2). | `Homeworks/Homework-04.ipynb` | derived |
| [homework_05_clean_electricity_standard](models/homework_05_clean_electricity_standard.py) | Capacity expansion with a clean electricity standard of 0 to 100% (Homework-05.ipynb, part 2). | `Homeworks/Homework-05.ipynb` | derived |
| [homework_05_time_sampling](models/homework_05_time_sampling.py) | Capacity expansion for 10 days, 4 and 8 weeks of data, without and with a carbon tax (Homework-05.ipynb, part 1). | `Homeworks/Homework-05.ipynb` | executed |
| [homework_06_storage_arbitrage](models/homework_06_storage_arbitrage.py) | Revenue of a battery in Austin with perfect foresight and with a threshold policy (HW6/Simulator_HW6.ipynb). | `Homeworks/HW6/Simulator_HW6.ipynb` | executed |
| [lab1_policy_simulation](models/lab1_policy_simulation.py) | Five days of unit commitment under uncertainty with three policies (extra_labs/Lab1/Lab1.ipynb, simulator). | `Notebooks/extra_labs/Lab1/Lab1.ipynb` | executed |
| [lab1_stochastic_unit_commitment](models/lab1_stochastic_unit_commitment.py) | Stochastic unit commitment of one day with three net load scenarios (extra_labs/Lab1/Lab1.ipynb, demonstration). | `Notebooks/extra_labs/Lab1/Lab1.ipynb` | executed |
| [lab2_capacity_expansion](models/lab2_capacity_expansion.py) | Capacity expansion with cheap storage, 10 days (extra_labs/Lab2/Lab2.jl, function solve_cap_expansion). | `Notebooks/extra_labs/Lab2/Lab2_code.jl` | executed |
| [lab2_capacity_expansion_uc](models/lab2_capacity_expansion_uc.py) | Capacity expansion with clustered unit commitment (extra_labs/Lab2/Lab2_code.jl, function solve_cap_expansion_uc). | `Notebooks/extra_labs/Lab2/Lab2_code.jl` | executed |
| [lab3_stochastic_capacity_expansion](models/lab3_stochastic_capacity_expansion.py) | Two-stage stochastic capacity expansion with demand scenarios (extra_labs/Lab3/Lab3__stochastic.ipynb). | `Notebooks/extra_labs/Lab3/Lab3__stochastic.ipynb` | executed |
| [notebook_01_constrained_optimization](models/notebook_01_constrained_optimization.py) | Factory example: material, capacity and time limits, then whole widgets (01-Constrained-Optimization.ipynb). | `Notebooks/01-Constrained-Optimization.ipynb` | executed |
| [notebook_02_factory](models/notebook_02_factory.py) | Factory example as a first algebraic model (02-Anatomy-of-a-Model.ipynb, section 1). | `Notebooks/02-Anatomy-of-a-Model.ipynb` | executed |
| [notebook_02_solar_battery](models/notebook_02_solar_battery.py) | Revenue maximization of a solar plant with a battery over one day (02-Anatomy-of-a-Model.ipynb, section 2). | `Notebooks/02-Anatomy-of-a-Model.ipynb` | executed |
| [notebook_03_basic_capacity_expansion](models/notebook_03_basic_capacity_expansion.py) | Greenfield capacity expansion with thermal generators (03-Basic-Capacity-Expansion.ipynb, homework 2 Q1). | `Notebooks/03-Basic-Capacity-Expansion.ipynb` | executed |
| [notebook_04_economic_dispatch_multi](models/notebook_04_economic_dispatch_multi.py) | Economic dispatch of one day with 3500 MW of solar capacity (04-Economic-Dispatch.ipynb, section 2). | `Notebooks/04-Economic-Dispatch.ipynb` | executed |
| [notebook_04_economic_dispatch_ramps](models/notebook_04_economic_dispatch_ramps.py) | Economic dispatch of one day with ramp limits, for 500 and 3500 MW of solar (04-Economic-Dispatch.ipynb, section 3). | `Notebooks/04-Economic-Dispatch.ipynb` | executed |
| [notebook_04_economic_dispatch_single](models/notebook_04_economic_dispatch_single.py) | Economic dispatch for a single hour (04-Economic-Dispatch.ipynb, section 1). | `Notebooks/04-Economic-Dispatch.ipynb` | executed |
| [notebook_05_unit_commitment_ramps](models/notebook_05_unit_commitment_ramps.py) | Unit commitment of one day with ramp limits (05-Unit-Commitment.ipynb, section 2). | `Notebooks/05-Unit-Commitment.ipynb` | executed |
| [notebook_05_unit_commitment_reserves](models/notebook_05_unit_commitment_reserves.py) | Unit commitment of one day with ramp limits and spinning reserves (05-Unit-Commitment.ipynb, section 3). | `Notebooks/05-Unit-Commitment.ipynb` | executed |
| [notebook_05_unit_commitment_simple](models/notebook_05_unit_commitment_simple.py) | Unit commitment of one day with start-up costs and minimum up/down times (05-Unit-Commitment.ipynb, section 1). | `Notebooks/05-Unit-Commitment.ipynb` | executed |
| [notebook_06_dc_opf](models/notebook_06_dc_opf.py) | DC optimal power flow of a 3-bus network with 600 and 800 MW of demand (06-Optimal-Power-Flow.ipynb). | `Notebooks/06-Optimal-Power-Flow.ipynb` | executed |
| [notebook_06_ieee14](models/notebook_06_ieee14.py) | DC optimal power flow of the IEEE 14-bus system (06-Optimal-Power-Flow.ipynb, section 7). | `Notebooks/06-Optimal-Power-Flow.ipynb` | executed |
| [notebook_06_transport](models/notebook_06_transport.py) | Transport model of a 3-bus network (06-Optimal-Power-Flow.ipynb, section "Transport model"). | `Notebooks/06-Optimal-Power-Flow.ipynb` | executed |
| [notebook_07_complex_capacity_expansion](models/notebook_07_complex_capacity_expansion.py) | Capacity expansion with storage, ramp limits and three zones, 10 days (07-Complex-Capacity-Expansion.ipynb). | `Notebooks/07-Complex-Capacity-Expansion.ipynb` | executed |
| [tutorial_exercise_debugging](models/tutorial_exercise_debugging.py) | The factory model of the debugging exercise, with its errors fixed (Tutorials/exercise_debugging.jl). | `Tutorials/exercise_debugging.jl` | derived |
| [tutorial_jump_infeasibilities](models/tutorial_jump_infeasibilities.py) | Finding the conflicting constraints of an infeasible model (Tutorials/jump_infeasibilities.ipynb). | `Tutorials/jump_infeasibilities.ipynb` | executed |

## Not translated

- `00-Getting-Started-w-DataFrames` and `julia_tutorial`: introductions to Julia without a model.
- `Project/`: data sets and instructions for a term project, no model.
- Homework 2, question 2B: a screening curve drawn by hand. It is used in
  `oracle/run_reference.jl` as an additional check.
- Homework 5, 16 weeks and the bonus question with 52 weeks: left out for their running time. The
  homework itself expects an hour or more for the full year.
- Homework 6, stochastic policy: open-ended, and the file `prediction_scenarios.jld2` is not distributed.

## Data

The files in `data/` are part of the course material (CC BY 4.0). According to the course, the
power plants, demand and wind and solar profiles come from the open source platform
[PowerGenome](https://github.com/PowerGenome/PowerGenome), with the demand of San Diego Gas and
Electric as reported to FERC Form 714. The course does not document the source of the prices and
solar output of one day in `data/anatomy_data`.

The electricity prices of Austin in homework 6 are data of the grid operator ERCOT without an
open licence. They are not part of this repository: `models/_download.py` downloads the file
from the repository of the course to `data/cache` (3 MB, ignored by git) and checks its hash.

## Licence

The code of the course is under the MIT License, Copyright (c) 2020 Michael Davidson and
Jesse Jenkins, see [LICENSE](LICENSE); this translation is distributed under the same
licence. The course material, including the data in `data/`, is by Michael Davidson and
Jesse Jenkins and licensed under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), see
[LICENSE-course-material.md](LICENSE-course-material.md). Changes were made: the models
were rewritten in GAMSPy, and only the data files used by them were copied.
