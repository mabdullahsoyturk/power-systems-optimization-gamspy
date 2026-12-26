"""Revenue maximization of a solar plant with a battery over one day (02-Anatomy-of-a-Model.ipynb, section 2)."""

from pathlib import Path

import gamspy as gp
import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "data" / "anatomy_data" / "solar_battery_data.csv"
BATTERY_CAP, ENERGY_CAP, GRID_CAP = 10, 40, 40
BATTERY_EFF, INVERTER_EFF = 0.95, 0.9
START_CHARGE = 0.5 * ENERGY_CAP
STEP = 0.25  # hours per interval


def solve():
    series = pd.read_csv(DATA)
    m = gp.Container()
    t = gp.Set(m, "t", records=series["T"], description="quarter hours")
    price = gp.Parameter(m, "price", domain=t, records=series[["T", "Price"]])
    available = gp.Parameter(m, "available", domain=t, records=series[["T", "Solar"]])

    solar = gp.Variable(m, "solar", type="positive", domain=t, description="solar output (MW DC)")
    charge = gp.Variable(m, "charge", type="positive", domain=t)
    discharge = gp.Variable(m, "discharge", type="positive", domain=t)
    export = gp.Variable(m, "grid_export", type="positive", domain=t, description="MW AC")
    import_ = gp.Variable(m, "grid_import", type="positive", domain=t, description="MW AC")
    soc = gp.Variable(m, "soc", type="positive", domain=t, description="state of charge (MWh)")
    solar.up[t] = available[t]
    charge.up[t] = BATTERY_CAP
    discharge.up[t] = BATTERY_CAP
    export.up[t] = GRID_CAP
    import_.up[t] = GRID_CAP
    soc.up[t] = ENERGY_CAP

    energy_balance = gp.Equation(m, "energy_balance", domain=t)
    energy_balance[t] = solar[t] + discharge[t] - charge[t] == export[t] / INVERTER_EFF - import_[t] * INVERTER_EFF
    state_of_charge = gp.Equation(m, "state_of_charge", domain=t)
    state_of_charge[t] = (
        soc[t]
        == soc[t.lag(1)]
        + START_CHARGE * gp.Number(1).where[gp.Ord(t) == 1]
        + (charge[t] * BATTERY_EFF - discharge[t] / BATTERY_EFF) * STEP
    )

    model = gp.Model(
        m,
        "solar_battery",
        equations=m.getEquations(),
        problem="LP",
        sense="max",
        objective=gp.Sum(t, (export[t] - import_[t]) * price[t] * STEP),
    )
    model.solve()
    assert model.status == gp.ModelStatus.OptimalGlobal
    return {"objective": model.objective_value, "soc": soc.toDict()}


if __name__ == "__main__":
    print(solve())
