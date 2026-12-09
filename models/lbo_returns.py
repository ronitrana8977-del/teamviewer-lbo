"""Sponsor returns: exit valuation, IRR and MOIC.

Entry at closing on 31 Dec 2026 (FY2026E is the entry year); exit on 31 Dec 2031 at the
end of FY2031E, exactly five years later. The sponsor invests once (sponsor equity from
Sources & Uses) and receives one distribution at exit (no interim dividends), so

    MOIC = exit equity value / sponsor equity
    IRR  = MOIC ** (1 / 5) - 1

`irr()` below solves the same IRR numerically from the cash flow vector as an
independent check. Returns are GROSS: before management incentives, fund fees and carry.

Exit equity value = exit EV
                  - funded debt at exit (TLB + notes + revolver)
                  - lease liabilities at exit (same treatment as at entry)
                  + cash at exit
                  - other financial liabilities still outstanding (debt-like, e.g. the earn-out)
                  - exit transaction costs
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from models.inputs import HOLD_YEARS, Inputs

EXIT = HOLD_YEARS[-1]
ENTRY = "FY2026E"
HOLD_PERIOD = 5.0


@dataclass
class Returns:
    values: dict
    bridge: pd.DataFrame
    attribution: pd.DataFrame
    cash_flows: pd.DataFrame
    checks: list


def irr(cash_flows: list[float], lo: float = -0.99, hi: float = 10.0, tol: float = 1e-12) -> float:
    """IRR of annual cash flows (t = 0, 1, 2, ...) by bisection on the NPV."""
    def npv(r):
        return sum(cf / (1 + r) ** i for i, cf in enumerate(cash_flows))
    f_lo, f_hi = npv(lo), npv(hi)
    if f_lo != f_lo or f_hi != f_hi or f_lo * f_hi > 0:
        return float("nan")
    for _ in range(300):
        mid = (lo + hi) / 2
        f_mid = npv(mid)
        if abs(f_mid) < tol:
            return mid
        if f_lo * f_mid < 0:
            hi = mid
        else:
            lo, f_lo = mid, f_mid
    return (lo + hi) / 2


def build(inp: Inputs, fy, proj, tx, su, debt) -> Returns:
    p, t, s, d = proj.values, tx.values, su.values, debt.values
    nan = float("nan")
    v: dict = {}
    v["entry_ev"] = t["ev"]
    v["entry_ebitda"] = fy.values["adj_ebitda"]
    v["entry_multiple"] = t["ev_adj"]
    v["entry_sponsor_ebitda"] = fy.values["sponsor_ebitda"]
    v["equity_in"] = s["sponsor_equity"]
    v["exit_multiple"] = inp.tx("exit_multiple")
    v["exit_ebitda"] = p["adj_ebitda"][EXIT]
    v["exit_sponsor_ebitda"] = p["sponsor_ebitda"][EXIT]
    v["exit_ev"] = v["exit_multiple"] * v["exit_ebitda"]
    v["exit_ev_sponsor_multiple"] = v["exit_ev"] / v["exit_sponsor_ebitda"]
    v["tlb_exit"], v["notes_exit"], v["rcf_exit"] = d["tlb_close"][EXIT], d["notes_close"][EXIT], d["rcf_close"][EXIT]
    v["debt_exit"] = d["debt_close"][EXIT]
    v["lease_exit"] = d["lease"][EXIT]
    v["cash_exit"] = d["cash_close"][EXIT]
    v["net_debt_exit"] = v["debt_exit"] + v["lease_exit"] - v["cash_exit"]
    v["other_liab_exit"] = inp.tx("other_fin_liab_at_exit")
    v["exit_costs"] = inp.tx("exit_cost_pct") * v["exit_ev"]
    v["exit_equity"] = v["exit_ev"] - v["net_debt_exit"] - v["other_liab_exit"] - v["exit_costs"]
    v["proceeds"] = v["exit_equity"]
    v["moic"] = v["proceeds"] / v["equity_in"] if v["equity_in"] and v["equity_in"] > 0 else nan
    v["irr"] = v["moic"] ** (1 / HOLD_PERIOD) - 1 if v["moic"] == v["moic"] and v["moic"] > 0 else nan
    flows = [-v["equity_in"], 0.0, 0.0, 0.0, 0.0, v["proceeds"]]
    v["irr_numeric"] = irr(flows) if v["equity_in"] == v["equity_in"] else nan
    v["value_created"] = v["proceeds"] - v["equity_in"]
    v["ebitda_cagr"] = (v["exit_ebitda"] / v["entry_ebitda"]) ** (1 / HOLD_PERIOD) - 1
    v["rev_cagr"] = (p["rev"][EXIT] / p["rev"][ENTRY]) ** (1 / HOLD_PERIOD) - 1
    v["net_debt_entry"] = d["net_debt"][ENTRY]
    v["cum_paydown"] = d["cum_paydown"][EXIT]

    bridge = pd.DataFrame([
        ("FY2031E Company Adjusted EBITDA (LTM at exit)", v["exit_ebitda"], "Forecast", "Operating model"),
        ("x exit multiple", v["exit_multiple"], "Assumption", "Editable"),
        ("Exit enterprise value", v["exit_ev"], "Calculated", "EBITDA x multiple"),
        ("Less Term Loan B at exit", -v["tlb_exit"], "Calculated", "Debt schedule"),
        ("Less senior secured notes at exit", -v["notes_exit"], "Calculated", "Debt schedule (bullet)"),
        ("Less revolver drawn at exit", -v["rcf_exit"], "Calculated", "Debt schedule"),
        ("Less lease liabilities at exit", -v["lease_exit"], "Calculated", "Retained leases, same treatment as entry"),
        ("Plus cash at exit", v["cash_exit"], "Calculated", "Debt schedule"),
        ("Less other financial liabilities (earn-out and other)", -v["other_liab_exit"], "Assumption", "Debt-like; held flat"),
        ("Less exit transaction costs", -v["exit_costs"], "Assumption", "Rate x exit EV"),
        ("Exit equity value = sponsor proceeds", v["exit_equity"], "Calculated", "100% owned; gross of fees and carry"),
        ("Sponsor equity invested (31 Dec 2026)", v["equity_in"], "Calculated", "Sources & Uses"),
        ("Gross MOIC", v["moic"], "Calculated", "Proceeds / equity"),
        ("Gross IRR", v["irr"], "Calculated", "MOIC ^ (1/5) - 1"),
    ], columns=["Line", "Value", "Type", "Basis"])

    # value creation bridge (entry multiple held for EBITDA growth; residual shown openly)
    growth = (v["exit_ebitda"] - v["entry_ebitda"]) * v["entry_multiple"]
    multiple = (v["exit_multiple"] - v["entry_multiple"]) * v["exit_ebitda"]
    deleverage = v["net_debt_entry"] - v["net_debt_exit"]
    other = v["value_created"] - growth - multiple - deleverage
    attribution = pd.DataFrame([
        ("EBITDA growth (at the entry multiple)", growth),
        ("Multiple expansion or contraction", multiple),
        ("Debt paydown and cash build (net debt incl. leases)", deleverage),
        ("Fees, costs and other leakage (residual)", other),
        ("Value created for the sponsor", v["value_created"]),
    ], columns=["Driver", "EUR m"])
    v["attr_growth"], v["attr_multiple"], v["attr_deleverage"], v["attr_other"] = growth, multiple, deleverage, other

    cash_flows = pd.DataFrame({"Date": ["31 Dec 2026"] + [f"31 Dec {y[2:6]}" for y in HOLD_YEARS],
                               "Year": [ENTRY] + list(HOLD_YEARS), "Sponsor cash flow (EUR m)": flows})

    tol = 1e-6
    checks = [
        ("Exit EV = exit multiple x FY2031E Company Adjusted EBITDA", abs(v["exit_ev"] - v["exit_multiple"] * v["exit_ebitda"]) < tol),
        ("Exit equity bridge sums", abs(v["exit_ev"] - v["debt_exit"] - v["lease_exit"] + v["cash_exit"] - v["other_liab_exit"]
                                        - v["exit_costs"] - v["exit_equity"]) < tol),
        ("IRR closed form = IRR solved from the cash flows", abs(v["irr"] - v["irr_numeric"]) < 1e-7),
        ("MOIC = proceeds / equity invested", abs(v["moic"] * v["equity_in"] - v["proceeds"]) < 1e-6),
        ("Value creation attribution sums", abs(growth + multiple + deleverage + other - v["value_created"]) < tol),
        ("Remaining debt at exit = debt schedule closing FY2031E", abs(v["debt_exit"] - (v["tlb_exit"] + v["notes_exit"] + v["rcf_exit"])) < tol),
    ]
    return Returns(values=v, bridge=bridge, attribution=attribution, cash_flows=cash_flows, checks=checks)
