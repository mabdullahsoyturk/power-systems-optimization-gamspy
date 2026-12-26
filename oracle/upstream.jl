# Execute the code cells of the upstream notebooks without a notebook server.
#
# Plotting packages are replaced by stubs, package installation is skipped and Gurobi is replaced
# by HiGHS. The mathematical code of the notebooks is run as it is, apart from the string
# replacements that a caller asks for (all of them are listed in run_reference.jl).

using JSON, REPL, JuMP, HiGHS, DataFrames, CSV, LinearAlgebra, Statistics

const HEADER = """
using JuMP, HiGHS, DataFrames, CSV, LinearAlgebra, Statistics
import Printf
macro vlplot(args...) :(identity) end
for f in (:plot, :plot!, :contour, :contour!, :scatter!, :scatter, :areaplot!, :xaxis!, :yaxis!, :title!, :xticks!,
          :yticks!, :xlabel!, :ylabel!, :vline!, :hline!, :Shape, :pretty_table, :fmt__printf, :gr, :plotly, :save,
          :display, :latex_formulation, :twinx)
    @eval \$f(args...; kwargs...) = nothing
end
"""

const SKIPPED_LINE = r"^\s*(import Pkg|using Pkg|Pkg\.|using (Plots|VegaLite|FileIO|PrettyTables|Gurobi|JLD2|CairoMakie|JuMP, Gurobi)|gr\(|const gurobi_env)"

# A module that was filled at run time; its bindings are read in the latest world.
struct Notebook
    mod::Module
end
Base.getproperty(n::Notebook, name::Symbol) = Base.invokelatest(getglobal, getfield(n, :mod), name)

function patch(code, replacements)
    code = join(filter(l -> !occursin(SKIPPED_LINE, l), split(code, "\n")), "\n")
    for (old, new) in replacements
        code = replace(code, old => new)
    end
    code = replace(code, ", PrettyTables" => "")
    code = replace(code, r"set_optimizer_attribute\((\w+), \"OutputFlag\", 0\)" => s"set_silent(\1)")
    code = replace(code, "\"MIPGap\"" => "\"mip_rel_gap\"", "Gurobi.Optimizer" => "HiGHS.Optimizer")
    return code
end

# Run the code cells of a notebook in a new module, in the directory of the notebook, with the scope rules of IJulia.
# `cells` restricts the run to some cells (numbered from 0, as in the .ipynb file).
# `after` maps a cell number to a function of the module that is called once the cell has run.
function run_notebook(path; cells = nothing, skip = Int[], replacements = [], after = Dict())
    notebook = JSON.parsefile(path)
    m = Module(:Notebook)
    Core.eval(m, :(using Base))
    Core.eval(m, :(include(f) = Base.include($m, abspath(f))))
    include_string(m, HEADER, "header")
    cd(dirname(path)) do
        for (i, cell) in enumerate(notebook["cells"])
            n = i - 1
            cell["cell_type"] == "code" || continue
            (n in skip || (cells !== nothing && !(n in cells))) && continue
            code = patch(join(cell["source"]), replacements)
            redirect_stdout(devnull) do
                Base.invokelatest(include_string, REPL.softscope, m, code, "$(basename(path))[$n]")
            end
            haskey(after, n) && Base.invokelatest(after[n], Notebook(m))
        end
    end
    return Notebook(m)
end

# A copy of the checkout, because the notebooks write their results next to the data.
function working_copy(checkout)
    copy = joinpath(mktempdir(), "upstream")
    cp(checkout, copy)
    foreach(f -> chmod(f, 0o755), (joinpath(r, d) for (r, ds, _) in walkdir(copy) for d in ds))
    return copy
end
