"""Lease liability treatment in the closing net debt bridge (Milestone 1 review, item: leases)."""

import pandas as pd
import pytest

from models import engine
from models.inputs import load_assumptions, load_sourced


def test_historical_calibration_uses_reported_balances(base):
    hist = base.transaction.lease_history.set_index("Year")
    assert hist.loc["FY2025", "Opening (audited)"] == pytest.approx(28.976)
    assert hist.loc["FY2025", "Closing (audited)"] == pytest.approx(33.057)
    assert hist.loc["FY2025", "Principal repaid (reported)"] == pytest.approx(-12.598)
    # implied additions = closing - opening + principal
    assert hist.loc["FY2025", "Additions and other movements (implied)"] == pytest.approx(33.057 - 28.976 + 12.598)
    assert base.transaction.values["lease_additions_hist_avg"] == pytest.approx(12.134, abs=0.001)


def test_lease_rollforward_closes(base):
    t = base.transaction.values
    assert t["lease_q3"] == pytest.approx(33.057 - 13.177 + 9.101)
    assert t["lease_close"] == pytest.approx(t["lease_q3"] + 3.034 - 13.177 / 3 + 0.0, abs=1e-3)
    rf = base.transaction.lease_rollforward
    assert rf["EUR m"].iloc[:3].sum() == pytest.approx(rf["EUR m"].iloc[3])
    assert rf["EUR m"].iloc[3:7].sum() == pytest.approx(rf["EUR m"].iloc[7])


def test_q3_lease_balance_stays_unavailable(base):
    t = base.transaction.values
    src = load_sourced().set_index("id")
    assert src.loc["lease_liab_q3", "status"] == "UNAVAILABLE"
    assert pd.isna(src.loc["lease_liab_q3", "value"]) or src.loc["lease_liab_q3", "value"] == ""
    assert not t["lease_q3_disclosed"]
    row = base.transaction.lease_rollforward.set_index("Step").loc["Lease liabilities, 30 Sep 2026"]
    assert row["Type"] == "Estimate" and "UNAVAILABLE" in row["Source or basis"]
    # the 35.9 residual is never presented as the lease balance
    assert t["lease_q3"] != pytest.approx(t["residual_q3"], abs=0.5)
    assert "sourced:lease_liab_q3" not in base.missing


def test_disclosed_lease_balance_replaces_estimate():
    r = engine.run("Base", "4.0x", {("sourced", "lease_liab_q3"): 31.0})
    t = r.transaction.values
    assert t["lease_q3_disclosed"] and t["lease_q3"] == 31.0
    assert r.transaction.lease_rollforward.set_index("Step").loc["Lease liabilities, 30 Sep 2026", "Type"] == "Actual"
    assert r.all_pass


def test_lease_estimate_does_not_move_net_debt(base):
    r = engine.run("Base", "4.0x", {("transaction", "lease_additions_9m26"): 14.0})
    t0, t1 = base.transaction.values, r.transaction.values
    assert t1["lease_q3"] == pytest.approx(t0["lease_q3"] + 14.0 - 9.101)
    assert t1["net_debt_close"] == pytest.approx(t0["net_debt_close"])
    assert t1["ev"] == pytest.approx(t0["ev"])
    assert t1["other_fin_liab_close"] == pytest.approx(t0["other_fin_liab_close"] - (14.0 - 9.101))


def test_lease_principal_is_not_double_counted(base):
    r = engine.run("Base", "4.0x", {("transaction", "q4_lease_principal"): base.transaction.values["lease_principal_q4"] + 2.0})
    t0, t1 = base.transaction.values, r.transaction.values
    assert t1["q4_fcfe"] == pytest.approx(t0["q4_fcfe"] - 2.0)              # paid in cash, inside FCFE
    assert t1["cash_close"] == pytest.approx(t0["cash_close"] - 2.0)        # cash falls once
    assert t1["lease_close"] == pytest.approx(t0["lease_close"] - 2.0)      # liability falls once
    assert t1["net_debt_close"] == pytest.approx(t0["net_debt_close"])      # net effect zero
    assert r.all_pass


def test_default_q4_fcfe_unchanged_by_explicit_lease_split(base):
    f = base.fy2026.values
    assert f["fcfe_q4"] == pytest.approx(81.2 * f["adj_ebitda_q4"] / 85.2, rel=1e-3)
    assert f["fcfe_q4"] == pytest.approx(73.08, abs=0.01)
    assert f["lease_principal_q4"] == pytest.approx(13.177 / 3, abs=1e-3)


def test_new_leases_raise_net_debt(base):
    r = engine.run("Base", "4.0x", {("transaction", "q4_lease_additions"): 8.0})
    assert r.transaction.values["net_debt_close"] == pytest.approx(base.transaction.values["net_debt_close"] + 8.0 - 3.034)


def test_closing_net_debt_bridge(base):
    t = base.transaction.values
    expected = 819.0 - t["q4_fcfe_pre_lease"] + t["lease_additions_q4"]
    assert t["net_debt_close"] == pytest.approx(expected, abs=0.1)
    assert t["net_debt_close"] == pytest.approx(744.51, abs=0.01)
    b = base.transaction.net_debt_bridge
    lines = b[~b["Step"].str.startswith("  =") & (b["Step"] != "Net debt at 31 Dec 2026 (PROJECTED)")]
    assert lines["EUR m"].sum() == pytest.approx(t["net_debt_close"], abs=0.1)


def test_component_reconciliation(base):
    t = base.transaction.values
    rec = base.transaction.closing_recon.set_index("Component")
    for c in ("30 Sep 2026", "Q4 cash movements", "Q4 non-cash movements", "31 Dec 2026E"):
        parts = rec.loc[["Loan principal", "Lease liabilities", "Accrued interest and other loan items"], c].sum()
        assert parts == pytest.approx(rec.loc["Financial liabilities", c])
        assert rec.loc["Financial liabilities", c] + rec.loc["Less cash", c] == pytest.approx(rec.loc["Net debt", c])
    for c in rec.index:
        r = rec.loc[c]
        assert r["30 Sep 2026"] + r["Q4 cash movements"] + r["Q4 non-cash movements"] == pytest.approx(r["31 Dec 2026E"])
    assert rec.loc["Financial liabilities", "30 Sep 2026"] == pytest.approx(847.871)
    assert rec.loc["Net debt", "30 Sep 2026"] == pytest.approx(818.952)
    assert rec.loc["Net debt", "31 Dec 2026E"] == pytest.approx(t["net_debt_close"])
    assert rec.loc["Lease liabilities", "31 Dec 2026E"] == pytest.approx(t["retained_leases"])


def test_fcfe_forecast_is_labelled(base):
    fv = base.transaction.fcfe_view.set_index("Line")
    assert fv.loc["FCFE Q4 2026E used in the bridge (FORECAST)", "Type"] == "Forecast"
    assert fv.loc["FCFE Q4 2025, before adjustments", "Type"] == "Actual"
    assert fv.loc["FCFE 9M 2026, company headline adjusted for 1E", "EUR m"] == pytest.approx(91.9)
    b = base.transaction.net_debt_bridge.set_index("Step")
    assert b.loc["  = Q4 2026E FCFE, company definition (forecast)", "Type"] == "Forecast"


def test_fcfe_downside_sensitivity():
    s = engine.fcfe_sensitivity("Base", "4.0x")
    assert s["Haircut"].iloc[0] == 0 and s["Q4 2026E FCFE"].iloc[0] == pytest.approx(73.08, abs=0.01)
    assert s["Closing net debt"].is_monotonic_increasing
    assert s["Sponsor equity"].is_monotonic_increasing
    pre = 73.084 + 13.177 / 3
    row = s.set_index("Case").loc["Forecast less 20%"]
    assert row["Closing net debt"] - s["Closing net debt"].iloc[0] == pytest.approx(0.2 * pre, abs=0.01)
    assert s["All checks pass"].all()
    stress = s.iloc[-1]
    assert stress["Q4 2026E FCFE"] == pytest.approx((88.266 + 13.177) / 3 - 13.177 / 3, abs=0.01)


def test_payouts_and_other_investing_are_zero_and_editable(base):
    tx = load_assumptions()["transaction"].set_index("id")
    for k in ("q4_payouts", "q4_other_investing", "q4_lease_principal", "q4_lease_additions", "q4_lease_other",
              "lease_additions_9m26", "q4_fcfe_haircut", "q4_other_fin_liab_change"):
        assert k in tx.index and tx.loc[k, "type"] == "ASSUMPTION"
    assert float(tx.loc["q4_payouts", "value"]) == 0 and float(tx.loc["q4_other_investing", "value"]) == 0
    r = engine.run("Base", "4.0x", {("transaction", "q4_other_investing"): 10.0})
    assert r.transaction.values["net_debt_close"] == pytest.approx(base.transaction.values["net_debt_close"] + 10.0)


def test_lease_items_never_in_sources_or_uses_and_all_cases_balance(matrix):
    for key, r in matrix.items():
        lines = list(r.sources_uses.uses["Line"]) + list(r.sources_uses.sources["Line"])
        assert not any("lease" in x.lower() for x in lines), key
        assert r.all_pass, key
