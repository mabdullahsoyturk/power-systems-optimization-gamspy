"""Revenue of a battery in Austin with perfect foresight and with a threshold policy (HW6/Simulator_HW6.ipynb).

The linear program gives the perfect foresight dispatch over 8712 hours of 2023. The "buy low, sell high" policy of
the notebook is then simulated on the same prices. The policy is reproduced with its sign error: when the battery holds
too little energy to discharge at full power, it charges (x = +SOC * efficiency) instead of discharging the rest.
`corrected_policy_revenue` is the result with the right sign.
"""

import gamspy as gp
import pandas as pd
from _download import fetch

POWER, ENERGY, EFF = 100, 400, 0.95
BUY_BELOW, SELL_ABOVE = 20, 80


def perfect_foresight(prices):
    m = gp.Container()
    t = gp.Set(m, "t", records=range(1, len(prices) + 1), description="hours")
    price = gp.Parameter(m, "price", domain=t, records=list(enumerate(prices, start=1)))
    charge = gp.Variable(m, "charge", type="positive", domain=t, description="MW bought")
    discharge = gp.Variable(m, "discharge", type="positive", domain=t, description="MW sold")
    soc = gp.Variable(m, "soc", type="positive", domain=t, description="energy at the beginning of the hour (MWh)")
    charge.up[t] = POWER
    discharge.up[t] = POWER
    soc.up[t] = ENERGY
    soc.fx["1"] = 0

    transition = gp.Equation(m, "transition", domain=t)
    transition[t].where[~t.last] = soc[t.lead(1)] == soc[t] + charge[t] * EFF - discharge[t] / EFF
    charge_fits = gp.Equation(m, "charge_fits", domain=t)
    charge_fits[t].where[~t.last] = soc[t] + charge[t] * EFF <= ENERGY
    discharge_fits = gp.Equation(m, "discharge_fits", domain=t)
    discharge_fits[t].where[~t.last] = soc[t] - discharge[t] / EFF >= 0
    model = gp.Model(
        m,
        "perfect_foresight",
        equations=m.getEquations(),
        problem="LP",
        sense="max",
        objective=gp.Sum(t, price[t] * (discharge[t] - charge[t])),
    )
    model.solve()
    assert model.status == gp.ModelStatus.OptimalGlobal
    return model.objective_value


def simulate(prices, sign=1):
    """Revenue of the threshold policy; sign=1 reproduces the policy of the notebook, -1 corrects it."""
    soc = revenue = 0.0
    for price in prices:
        x = 0.0
        if price < BUY_BELOW:
            x = min(POWER, (ENERGY - soc) / EFF)
        elif price > SELL_ABOVE:
            x = -POWER if soc - POWER / EFF >= 0 else sign * soc * EFF
        revenue -= x * price
        soc += x * EFF if x > 0 else x / EFF
    return revenue


def solve():
    prices = pd.read_csv(fetch("Austin_Prices.csv"))["price"].to_numpy()
    prices = prices[len(prices) - 8760 + 24 : len(prices) - 24]
    return {
        "objective": perfect_foresight(prices),
        "policy_revenue": simulate(prices),
        "corrected_policy_revenue": simulate(prices, sign=-1),
    }


if __name__ == "__main__":
    print(solve())
