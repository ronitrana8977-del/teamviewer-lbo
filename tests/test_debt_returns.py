"""Debt schedule, sponsor returns and sensitivity: rebuilt independently of the model code."""

import math

import pytest

from models import engine, sensitivity
from models.inputs import FINANCING_CASES, HOLD_YEARS, SCENARIOS

Y = HOLD_YEARS


def _newton_irr(flows, guess=0.2):
    r = guess
    for _ in range(100):
        f = sum(cf / (1 + r) ** t for t, cf in enumerate(flows))
        df = sum(-t * cf / (1 + r) ** (t + 1) for t, cf in enumerate(flows))
        r -= f / df
    return r


# --- debt schedule ------------------------------------------------------------

def test_opening_debt_ties_to_sources_and_uses(matrix):
    for key, r in matrix.items():
        d, t = r.debt.values, r.transaction.values
        assert d["tlb_close"]["FY2026E"] == pytest.approx(t["tlb"]), key
        assert d["notes_close"]["FY2026E"] == pytest.approx(t["notes"]), key
        assert d["debt_close"]["FY2026E"] == pytest.approx(t["new_debt"]), key
        assert d["cash_close"]["FY2026E"] == pytest.approx(50.0, abs=0.01), key
        assert d["lease"]["FY2026E"] == pytest.approx(t["lease_close"]), key


def test_interest_recomputed_by_hand(base):
    d, inp = base.debt.values, base.inputs
    rate = max(inp.fin("euribor"), inp.fin("tlb_floor")) + inp.fin("tlb_margin")
    for y in Y:
        assert d["tlb_interest"][y] == pytest.approx(d["tlb_open"][y] * rate)
        assert d["notes_interest"][y] == pytest.approx(d["notes_open"][y] * inp.fin("notes_coupon"))
        undrawn = inp.fin("rcf_commitment") - d["rcf_open"][y]
        assert d["rcf_interest"][y] == pytest.approx(d["rcf_open"][y] * (inp.fin("euribor") + inp.fin("rcf_margin"))
                                                     + undrawn * inp.fin("rcf_margin") * inp.fin("rcf_commitment_fee"))


def test_fees_amortised_once_and_never_in_cash(base):
    d, t = base.debt.values, base.transaction.values
    total_fees = t["tlb_fee"] + t["tlb_oid"] + t["notes_fee"] + t["notes_oid"] + t["rcf_fee"]
    assert d["unamortised"]["FY2026E"] == pytest.approx(total_fees)
    assert sum(d["fee_amort"][y] for y in Y) + d["unamortised"]["FY2031E"] == pytest.approx(total_fees)
    for y in Y:
        assert d["cash_interest"][y] == pytest.approx(d["tlb_interest"][y] + d["notes_interest"][y]
                                                      + d["rcf_interest"][y] - d["cash_income"][y])


def test_levered_fcf_rebuilt(base):
    d, p, inp = base.debt.values, base.projection.values, base.inputs
    for y in Y:
        ded = min(d["pl_interest"][y], inp.tx("interest_cap_pct") * p["ebitda"][y])
        shield = inp.op("tax_rate") * (max(0, p["tax_base"][y]) - max(0, p["tax_base"][y] - ded))
        assert d["tax_shield"][y] == pytest.approx(shield)
        assert d["levered_fcf"][y] == pytest.approx(p["ufcf"][y] + shield - d["cash_interest"][y])


def test_cash_waterfall_and_balances_all_cases(matrix):
    for key, r in matrix.items():
        d = r.debt.values
        prev = "FY2026E"
        for y in Y:
            assert d["tlb_open"][y] == pytest.approx(d["tlb_close"][prev])
            assert d["cash_open"][y] + d["levered_fcf"][y] - d["total_repayment"][y] == pytest.approx(d["cash_close"][y])
            assert d["tlb_close"][y] >= -1e-9 and d["rcf_close"][y] >= -1e-9
            assert d["cash_close"][y] >= 50.0 - 0.01, (key, y)
            assert d["notes_close"][y] == pytest.approx(r.transaction.values["notes"])     # bullet
            prev = y
        assert d["cum_paydown"]["FY2031E"] == pytest.approx(d["debt_close"]["FY2026E"] - d["debt_close"]["FY2031E"])
        assert r.all_pass, key


def test_mandatory_amortisation_and_sweep_grid():
    r = engine.run("Base", "5.0x", {("financing", "voluntary_prepay", "5.0x"): 0.0})
    d, t, inp = r.debt.values, r.transaction.values, r.inputs
    for i, y in enumerate(Y):
        assert d["mandatory"][y] == pytest.approx(min(t["tlb"] * 0.01, d["tlb_open"][y]))
        prev = "FY2026E" if i == 0 else Y[i - 1]
        lev = (d["debt_close"][prev] - d["cash_close"][prev]) / d["adj_ebitda"][prev]
        expected = 0.5 if lev > 3.5 else (0.25 if lev > 3.0 else 0.0)
        assert d["sweep_pct"][y] == expected
        assert d["voluntary"][y] == 0


def test_switching_off_sweep_and_prepayment_builds_cash():
    ov = {("financing", "cash_sweep_on", "4.0x"): 0.0, ("financing", "voluntary_prepay", "4.0x"): 0.0}
    r = engine.run("Base", "4.0x", ov)
    d = r.debt.values
    assert all(d["sweep"][y] == 0 for y in Y)
    assert d["tlb_close"]["FY2031E"] == pytest.approx(r.transaction.values["tlb"] * (1 - 0.05))
    assert d["cash_close"]["FY2031E"] > 500
    assert r.all_pass


def test_revolver_funds_a_shortfall():
    r = engine.run("Downside", "5.0x", {("operating", "capex_pct", ""): 0.30})
    d = r.debt.values
    assert any(d["rcf_draw"][y] > 0 for y in Y)
    assert all(d["rcf_close"][y] <= r.transaction.values["rcf_commitment"] + 1e-9 for y in Y)


def test_leases_stay_out_of_funded_debt(base):
    d, inp = base.debt.values, base.inputs
    for y in Y:
        assert d["debt_close"][y] == pytest.approx(d["tlb_close"][y] + d["notes_close"][y] + d["rcf_close"][y])
        assert d["net_debt"][y] == pytest.approx(d["debt_close"][y] - d["cash_close"][y] + d["lease"][y])
    assert d["lease"]["FY2031E"] == pytest.approx(base.transaction.values["lease_close"] * (1 + inp.op("lease_inflation")) ** 5)


# --- returns ------------------------------------------------------------------

def test_exit_equity_rebuilt(base):
    r, d, p, inp = base.returns.values, base.debt.values, base.projection.values, base.inputs
    ev = inp.tx("exit_multiple") * p["adj_ebitda"]["FY2031E"]
    equity = (ev - d["tlb_close"]["FY2031E"] - d["notes_close"]["FY2031E"] - d["rcf_close"]["FY2031E"]
              - d["lease"]["FY2031E"] + d["cash_close"]["FY2031E"] - inp.tx("other_fin_liab_at_exit")
              - inp.tx("exit_cost_pct") * ev)
    assert r["exit_ev"] == pytest.approx(ev)
    assert r["exit_equity"] == pytest.approx(equity)
    assert r["equity_in"] == pytest.approx(base.sources_uses.values["sponsor_equity"])


def test_irr_and_moic_independent_in_all_nine(matrix):
    for key, res in matrix.items():
        r = res.returns.values
        flows = [-r["equity_in"], 0, 0, 0, 0, r["proceeds"]]
        assert r["moic"] == pytest.approx(r["proceeds"] / r["equity_in"]), key
        assert r["irr"] == pytest.approx(_newton_irr(flows), abs=1e-9), key
        assert r["irr_numeric"] == pytest.approx(r["irr"], abs=1e-8), key
        # NPV at the IRR is zero
        assert sum(cf / (1 + r["irr"]) ** t for t, cf in enumerate(flows)) == pytest.approx(0, abs=1e-6)


def test_headline_base_case(base):
    r = base.returns.values
    assert r["entry_ev"] == pytest.approx(1684.65, abs=0.05)
    assert r["equity_in"] == pytest.approx(508.6, abs=0.05)
    assert r["exit_multiple"] == 5.3
    assert r["moic"] == pytest.approx(3.51, abs=0.01)
    assert r["irr"] == pytest.approx(0.286, abs=0.001)


def test_returns_order_is_sensible(matrix):
    for c in FINANCING_CASES:
        irr = [matrix[(s, c)].returns.values["irr"] for s in SCENARIOS]
        assert irr[0] < irr[1] < irr[2], c
    for s in SCENARIOS:
        irr = [matrix[(s, c)].returns.values["irr"] for c in FINANCING_CASES]
        assert irr[0] < irr[1] < irr[2], s       # more leverage, higher IRR (positive spread)


def test_exit_multiple_moves_returns_linearly():
    a = engine.run("Base", "4.0x").returns.values
    b = engine.run("Base", "4.0x", {("transaction", "exit_multiple"): 6.3}).returns.values
    delta = (6.3 - 5.3) * a["exit_ebitda"] * (1 - 0.01)
    assert b["proceeds"] - a["proceeds"] == pytest.approx(delta)


def test_unresolved_liability_gives_no_returns():
    r = engine.run("Base", "4.0x", {("transaction", "loan_items_remainder_treatment"): 0}).returns.values
    assert math.isnan(r["moic"]) and math.isnan(r["irr"])


def test_attribution_sums(matrix):
    for key, res in matrix.items():
        a = res.returns.attribution.set_index("Driver")["EUR m"]
        assert a.iloc[:4].sum() == pytest.approx(a.iloc[4]), key


# --- sensitivity ----------------------------------------------------------------

def test_entry_exit_grid_centre_equals_model():
    g = sensitivity.entry_vs_exit("Base", "4.0x")
    base = engine.run("Base", "4.0x").returns.values
    assert g.irr.loc[g.base_row, g.base_col] == pytest.approx(base["irr"], abs=2e-4)   # offer price rounds to 0.1 cent
    assert g.irr.shape == (5, 5)
    assert (g.irr.diff(axis=1).iloc[:, 1:] > 0).all().all()     # higher exit multiple, higher IRR
    assert (g.irr.diff(axis=0).iloc[1:, :] < 0).all().all()     # higher entry multiple, lower IRR


def test_premium_solver_hits_entry_multiple():
    base = engine.run("Base", "4.0x")
    for m in (4.8, 5.8):
        prem = sensitivity.premium_for_entry_multiple(base, m)
        r = engine.run("Base", "4.0x", {("transaction", "offer_premium"): prem})
        assert r.transaction.values["ev_adj"] == pytest.approx(m, abs=0.001)


def test_growth_and_leverage_grids_are_live():
    g = sensitivity.growth_vs_exit("Base", "4.0x")
    assert (g.irr.diff(axis=0).iloc[1:, :] > 0).all().all()
    assert g.irr.loc[0.0, 5.3] == pytest.approx(engine.run("Base", "4.0x").returns.values["irr"])
    lv = sensitivity.leverage_vs_exit("Base", "4.0x")
    assert lv.irr.loc[4.0, 5.3] == pytest.approx(engine.run("Base", "4.0x").returns.values["irr"])


def test_scenario_grid_matches_matrix(matrix):
    g = sensitivity.scenario_vs_case()
    for (s, c), r in matrix.items():
        assert g.irr.loc[s, c] == pytest.approx(r.returns.values["irr"])
        assert g.moic.loc[s, c] == pytest.approx(r.returns.values["moic"])
