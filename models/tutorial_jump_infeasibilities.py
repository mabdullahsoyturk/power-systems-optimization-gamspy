"""Finding the conflicting constraints of an infeasible model (Tutorials/jump_infeasibilities.ipynb).

The notebook asks Gurobi for an irreducible inconsistent subsystem. Here CPLEX computes it with its
option `iis`; the conflict is read from the solver listing.
"""

import re
import tempfile
from pathlib import Path

import gamspy as gp
from _factory import build


def solve():
    model, x = build()
    model.solve()
    assert model.status == gp.ModelStatus.OptimalGlobal
    level = x.toDict()

    infeasible, _ = build(minimum_a=10)
    with tempfile.TemporaryDirectory() as folder:
        listing = Path(folder) / "conflict.lst"
        infeasible.solve(
            solver="CPLEX",
            solver_options={"iis": 1},
            options=gp.Options(listing_file=str(listing)),
        )
        text = listing.read_text()
    assert infeasible.status in (gp.ModelStatus.InfeasibleGlobal, gp.ModelStatus.InfeasibleNoSolution)
    conflict = text[text.index("Number of equations in conflict") :].splitlines()
    split = next(k for k, line in enumerate(conflict) if line.startswith("Number of variables"))
    pattern = re.compile(r"^(?:lower|upper|fixed): (\S+)")

    def names(lines):
        return [match[1] for match in map(pattern.match, lines) if match]

    return {
        "objective": model.objective_value,
        "x": level["A"],
        "y": level["B"],
        "status": "infeasible",
        "conflict_equations": names(conflict[:split]),
        "conflict_variables": names(conflict[split:]),
    }


if __name__ == "__main__":
    print(solve())
