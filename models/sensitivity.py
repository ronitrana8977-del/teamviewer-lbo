"""Sensitivity analysis: two-way IRR and MOIC tables.

Every cell re-runs the WHOLE shared model (models/engine.run) with one pair of inputs
flexed through the same override mechanism as the assumption editors, so the tables
can never drift from the core model and nothing is hard-coded. Cells whose sponsor
equity is zero or negative are returned as NaN (shown as "n/m").
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import pandas as pd

from models import engine
from models.inputs import FINANCING_CASES, SCENARIOS, load_assumptions, load_sourced
from models import historicals as h
from models.inputs import HISTORICALS_PATH


@dataclass
class Grid:
    title: str
    row_name: str
    col_name: str
    irr: pd.DataFrame
    moic: pd.DataFrame
    base_row: object
    base_col: object


def _data(data: dict) -> dict:
    data = dict(data)
    data.setdefault("sourced", load_sourced())
    data.setdefault("assumptions", load_assumptions())
    data.setdefault("historicals", h.load(HISTORICALS_PATH))
    return data


def _cell(scenario, case, overrides, data):
    r = engine.run(scenario, case, overrides, **data)
    rv = r.returns.values
    ok = rv["equity_in"] == rv["equity_in"] and rv["equity_in"] > 0
    return (rv["irr"] if ok else float("nan")), (rv["moic"] if ok else float("nan")), r


def two_way(title: str, row_name: str, rows: list, col_name: str, cols: list,
            make: Callable, base_row=None, base_col=None) -> Grid:
    """`make(row_value, col_value)` returns (scenario, case, overrides) for one cell."""
    irr = pd.DataFrame(index=pd.Index(rows, name=row_name), columns=pd.Index(cols, name=col_name), dtype=float)
    moic = irr.copy()
    for rv in rows:
        for cv in cols:
            s, c, ov, data = make(rv, cv)
            i, m, _ = _cell(s, c, ov, data)
            irr.loc[rv, cv], moic.loc[rv, cv] = i, m
    return Grid(title, row_name, col_name, irr, moic, base_row, base_col)


def centred(centre: float, step: float, n: int = 2) -> list:
    return [round(centre + k * step, 4) for k in range(-n, n + 1)]


def premium_for_entry_multiple(base: engine.ModelResult, multiple: float) -> float:
    """Offer premium that gives the target EV / FY2026E Company Adjusted EBITDA.
    EV = (FD shares + PSUs) x price + closing net debt, so price = (m x EBITDA - net debt) / (FD + PSUs)."""
    t, f = base.transaction.values, base.fy2026.values
    psu_units = t["psu_cash"] * 1e6 / t["offer_price"]
    price = (multiple * f["adj_ebitda"] - t["net_debt_close"]) * 1e6 / (t["fd_shares"] + psu_units)
    return price / t["ref_price"] - 1


def entry_vs_exit(scenario, case, overrides=None, entry=None, exit_=None, **data) -> Grid:
    data = _data(data)
    ov = dict(overrides or {})
    base = engine.run(scenario, case, ov, **data)
    e0 = base.transaction.values["ev_adj"]
    x0 = base.returns.values["exit_multiple"]
    entry = entry or centred(e0, 0.25)
    exit_ = exit_ or centred(x0, 0.5)

    def make(em, xm):
        o = dict(ov)
        o[("transaction", "offer_premium")] = premium_for_entry_multiple(base, em)
        o[("transaction", "exit_multiple")] = xm
        return scenario, case, o, data
    return two_way("Entry multiple vs exit multiple", "Entry EV / EBITDA", entry, "Exit EV / EBITDA", exit_, make, round(e0, 4), x0)


def growth_vs_exit(scenario, case, overrides=None, shifts=None, exit_=None, **data) -> Grid:
    data = _data(data)
    ov = dict(overrides or {})
    base = engine.run(scenario, case, ov, **data)
    x0 = base.returns.values["exit_multiple"]
    s0 = ov.get(("operating", "growth_shift", ""), 0.0)
    shifts = shifts or centred(s0, 0.02)
    exit_ = exit_ or centred(x0, 0.5)

    def make(sh, xm):
        o = dict(ov)
        o[("operating", "growth_shift", "")] = sh
        o[("transaction", "exit_multiple")] = xm
        return scenario, case, o, data
    g = two_way("EBITDA growth vs exit multiple", "Annual revenue growth shift", shifts, "Exit EV / EBITDA", exit_, make, s0, x0)
    # label rows with the resulting FY2026E-FY2031E EBITDA CAGR, computed by the model
    cagr = {}
    for sh in shifts:
        o = dict(ov)
        o[("operating", "growth_shift", "")] = sh
        cagr[sh] = engine.run(scenario, case, o, **data).returns.values["ebitda_cagr"]
    g.row_labels = {sh: f"{sh * 100:+.0f}pp (EBITDA CAGR {cagr[sh] * 100:.1f}%)" for sh in shifts}
    return g


def leverage_vs_exit(scenario, case, overrides=None, leverage=None, exit_=None, **data) -> Grid:
    data = _data(data)
    ov = dict(overrides or {})
    base = engine.run(scenario, case, ov, **data)
    x0 = base.returns.values["exit_multiple"]
    l0 = base.transaction.values["target_leverage"]
    leverage = leverage or centred(l0, 0.5)
    exit_ = exit_ or centred(x0, 0.5)

    def make(lv, xm):
        o = dict(ov)
        o[("financing", "total_leverage", case)] = lv
        o[("transaction", "exit_multiple")] = xm
        return scenario, case, o, data
    return two_way("Opening leverage vs exit multiple", "Opening leverage (x Company Adj. EBITDA)", leverage,
                   "Exit EV / EBITDA", exit_, make, l0, x0)


def scenario_vs_case(overrides=None, **data) -> Grid:
    data = _data(data)
    ov = dict(overrides or {})
    return two_way("Operating scenario vs financing case", "Operating scenario", list(SCENARIOS), "Financing case",
                   list(FINANCING_CASES), lambda s, c: (s, c, ov, data))


def scenario_vs_exit(case, overrides=None, exit_=None, **data) -> Grid:
    data = _data(data)
    ov = dict(overrides or {})
    x0 = engine.run("Base", case, ov, **data).returns.values["exit_multiple"]
    exit_ = exit_ or centred(x0, 0.5)

    def make(s, xm):
        o = dict(ov)
        o[("transaction", "exit_multiple")] = xm
        return s, case, o, data
    return two_way("Operating scenario vs exit multiple", "Operating scenario", list(SCENARIOS), "Exit EV / EBITDA",
                   exit_, make, "Base", x0)
