"""Unit commitment of one day with ramp limits and spinning reserves (05-Unit-Commitment.ipynb, section 3)."""

from _sdge import load_system
from _unit_commitment import committed_hours, day_inputs, solve_commitment

HOURS = range(2401, 2425)  # day 101


def solve():
    gens, demand, factors = load_system("uc_data")
    gens.loc[gens["resource"] == "solar_photovoltaic", "existing_cap_mw"] = 3500
    load, available = day_inputs(gens, demand, factors, HOURS)
    uc = solve_commitment(gens, load, available, ramps=True, reserve_share=0.05, reserve_up=300)
    return {"objective": uc.objective, "committed_hours": committed_hours(uc)}


if __name__ == "__main__":
    print(solve())
