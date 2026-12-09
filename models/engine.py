"""The shared financial model. Every page reads one `ModelResult` from `run()`.

Fixed run order, one direction, no circularity:

    inputs -> FY2026E build -> operating model -> transaction (price, net debt, EV,
    financing) -> Sources & Uses

    -> debt schedule (FY2027E-FY2031E) -> sponsor returns (exit 31 Dec 2031)

Sensitivity tables (models/sensitivity.py) re-run this whole chain for every cell.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from models import debt_schedule, fy2026_build, lbo_returns, operating_model, sources_uses, transaction_model
from models.inputs import FINANCING_CASES, SCENARIOS, Inputs, load_assumptions, load_sourced, make_inputs


@dataclass
class ModelResult:
    scenario: str
    financing_case: str
    inputs: Inputs
    fy2026: fy2026_build.FY2026
    projection: operating_model.Projection
    transaction: transaction_model.Transaction
    sources_uses: sources_uses.SourcesUses
    debt: debt_schedule.DebtSchedule = None
    returns: lbo_returns.Returns = None
    missing: list = field(default_factory=list)

    @property
    def checks(self) -> pd.DataFrame:
        rows = [("FY2026E build", n, ok) for n, ok in self.fy2026.checks]
        rows += [("Operating model", n, ok) for n, ok in self.projection.checks]
        rows += [("Transaction", n, ok) for n, ok in self.transaction.checks]
        rows += [("Sources & Uses", f"{r['#']}. {r['Validation']}", bool(r["Pass"]))
                 for _, r in self.sources_uses.validations.iterrows()]
        rows += [("Debt schedule", n, ok) for n, ok in self.debt.checks]
        rows += [("Returns", n, ok) for n, ok in self.returns.checks]
        return pd.DataFrame(rows, columns=["Area", "Check", "Pass"])

    @property
    def all_pass(self) -> bool:
        return bool(self.checks["Pass"].all()) and not self.missing

    def headline(self) -> dict:
        f, t, s = self.fy2026.values, self.transaction.values, self.sources_uses.values
        return {
            "FY2026E revenue": f["rev"], "FY2026E Company Adjusted EBITDA": f["adj_ebitda"],
            "FY2026E Sponsor-underwritten EBITDA": f["sponsor_ebitda"], "Offer price": t["offer_price"],
            "Fully diluted shares": t["fd_shares"], "Equity purchase price": t["equity_value"],
            "Closing net debt (projected)": t["net_debt_close"], "Enterprise value": t["ev"],
            "EV / Company Adjusted EBITDA": t["ev_adj"], "EV / Sponsor-underwritten EBITDA": t["ev_sponsor"],
            "New funded debt": t["new_debt"], "Sponsor equity": s["sponsor_equity"], "Equity share of sources": s["equity_share"],
            "Exit EV": self.returns.values["exit_ev"], "Gross MOIC": self.returns.values["moic"], "Gross IRR": self.returns.values["irr"],
        }


def run(scenario: str = "Base", financing_case: str = "4.0x", overrides: dict | None = None, **data) -> ModelResult:
    inp = make_inputs(scenario, financing_case, overrides, **data)
    fy = fy2026_build.build(inp)
    proj = operating_model.build_projection(inp, fy)
    tx = transaction_model.build(inp, fy)
    su = sources_uses.build(inp, tx)
    debt = debt_schedule.build(inp, proj, tx, su)
    ret = lbo_returns.build(inp, fy, proj, tx, su, debt)
    return ModelResult(scenario, financing_case, inp, fy, proj, tx, su, debt, ret, missing=list(inp.missing))


def run_matrix(overrides: dict | None = None, **data) -> dict:
    """All nine operating scenario x financing case combinations."""
    data.setdefault("sourced", load_sourced())
    data.setdefault("assumptions", load_assumptions())
    return {(s, c): run(s, c, overrides, **data) for s in SCENARIOS for c in FINANCING_CASES}


FCFE_HAIRCUTS = (0.0, 0.10, 0.20, 0.30, 0.50)


def fcfe_sensitivity(scenario: str = "Base", financing_case: str = "4.0x", overrides: dict | None = None, **data) -> pd.DataFrame:
    """Downside sensitivity of the closing position to the Q4 2026E FCFE forecast.

    Each row re-runs the whole model with a haircut on Q4E FCFE before lease principal
    (lease principal itself is unchanged). The last row is a stress: Q4 equal to the
    average 9M 2026 quarter (no Q4 seasonality)."""
    data.setdefault("sourced", load_sourced())
    data.setdefault("assumptions", load_assumptions())
    base = dict(overrides or {})
    ref = run(scenario, financing_case, base, **data)
    f = ref.fy2026.values
    nine_m_q = (f["fcfe_9m"] + f["lease_principal_9m"] * -1) / 3            # 9M pre-lease FCFE per quarter
    stress = 1 - nine_m_q / f["fcfe_q4_pre_lease_fcst"]
    cases = [(f"Forecast less {h:.0%}" if h else "Forecast", h) for h in FCFE_HAIRCUTS]
    cases.append(("Stress: Q4 = average 9M 2026 quarter", stress))
    rows = []
    for label, h in cases:
        o = dict(base)
        o[("transaction", "q4_fcfe_haircut")] = h
        r = run(scenario, financing_case, o, **data)
        t, s = r.transaction.values, r.sources_uses.values
        rows.append((label, h, r.fy2026.values["fcfe_q4"], t["cash_close"], t["net_debt_close"], t["ev"], t["ev_adj"],
                     s["sponsor_equity"], s["equity_share"], len(r.sources_uses.warnings), r.all_pass))
    return pd.DataFrame(rows, columns=["Case", "Haircut", "Q4 2026E FCFE", "Cash at closing", "Closing net debt", "Enterprise value",
                                       "EV / Company Adj. EBITDA", "Sponsor equity", "Equity share", "Warnings", "All checks pass"])
