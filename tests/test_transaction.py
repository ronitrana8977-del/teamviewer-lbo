"""Transaction layer: price, share bridge, net debt to closing, EV, debt sizing."""
import pytest

from models import engine


def test_offer_price(base):
    assert base.transaction.values["offer_price"] == pytest.approx(5.913)
    assert 4.38 * 1.35 == pytest.approx(5.913)


def test_share_bridge(base):
    t = base.transaction.values
    assert t["basic_25"] == 163_500_000 - 6_533_838 == 156_966_162
    assert t["basic_q3_calc"] == 156_966_162 + 828_432 == 157_794_594
    assert abs(t["basic_q3_calc"] - 157_795_000) <= 1000
    assert t["treasury_q3_calc"] == 5_705_406
    assert t["unvested_rsu"] == 676_825 + 376_391 + 99_541 == 1_152_757
    assert t["fd_shares"] == 158_947_351


def test_diluted_eps_denominator_not_used(base):
    t = base.transaction.values
    assert t["diluted_eps_9m"] == pytest.approx(158_664_000)
    assert t["equity_value"] == pytest.approx(t["fd_shares"] * 5.913 / 1e6)
    assert t["equity_value"] != pytest.approx(t["diluted_eps_9m"] * 5.913 / 1e6)


def test_170m_register_figure_not_used(base):
    assert 170_000_000 not in set(base.transaction.share_bridge["Shares"])


def test_rsus_not_double_counted_with_treasury(base):
    t = base.transaction.values
    # delivered RSUs move from treasury into basic shares exactly once
    assert t["fd_shares"] == 163_500_000 - t["treasury_q3_calc"] + t["unvested_rsu"]


def test_psus_are_cash_not_shares(base):
    t = base.transaction.values
    assert t["psu_cash"] == pytest.approx(48_781 * 5.913 / 1e6)
    assert not base.transaction.share_bridge["Step"].str.contains("PSU").any()


def test_2026_rsu_grants_flag_flows_through():
    r = engine.run("Base", "4.0x", {("transaction", "rsu_grants_2026"): 500_000})
    assert r.transaction.values["fd_shares"] == 158_947_351 + 500_000


def test_net_debt_at_q3(base):
    t = base.transaction.values
    assert t["fin_liab_q3"] == pytest.approx(847.871)
    assert t["net_debt_q3_calc"] == pytest.approx(818.952)
    assert abs(t["net_debt_q3_calc"] - 819.0) <= 0.1


def test_loans_and_leases_split(base):
    t = base.transaction.values
    assert t["principal_q3"] == pytest.approx(908.0 - 481.0 + 385.0) == 812.0
    assert t["residual_q3"] == pytest.approx(847.871 - 812.0)
    assert t["residual_25"] == pytest.approx(942.966 - 908.0)
    assert t["fixed_rate_debt"] == pytest.approx(277.0)


def test_closing_net_debt_projection_bridge(base):
    t = base.transaction.values
    lease_chg = t["lease_additions_q4"] - t["lease_principal_q4"] + t["lease_other_q4"]
    assert t["net_debt_close"] == pytest.approx(819.0 - t["q4_fcfe"] + lease_chg, abs=0.1)
    assert t["net_debt_close"] == pytest.approx(744.5, abs=0.05)
    assert t["cash_close"] == pytest.approx(28.919 + t["q4_fcfe"])
    bridge = base.transaction.net_debt_bridge.set_index("Step")
    assert bridge.loc["Net debt at 31 Dec 2026 (PROJECTED)", "Type"] == "Forecast"
    assert bridge.loc["Net debt at 30 Sep 2026 (reported)", "Type"] == "Actual"


def test_q4_borrowings_leave_net_debt_unchanged(base):
    r = engine.run("Base", "4.0x", {("transaction", "q4_net_borrowings"): -50.0})
    t0, t1 = base.transaction.values, r.transaction.values
    assert t1["net_debt_close"] == pytest.approx(t0["net_debt_close"])
    assert t1["principal_close"] == pytest.approx(t0["principal_close"] - 50)
    assert t1["cash_close"] == pytest.approx(t0["cash_close"] - 50)


def test_payouts_increase_net_debt(base):
    r = engine.run("Base", "4.0x", {("transaction", "q4_payouts"): 20.0})
    assert r.transaction.values["net_debt_close"] == pytest.approx(base.transaction.values["net_debt_close"] + 20)
    assert all(ok for _, ok in r.transaction.checks)


def test_ev_and_lease_convention(base):
    t = base.transaction.values
    assert t["ev"] == pytest.approx(t["equity_value"] + t["psu_cash"] + t["net_debt_close"])
    assert t["ev"] == pytest.approx(1684.65, abs=0.1)
    assert t["retained_leases"] == pytest.approx(t["lease_close"]) == pytest.approx(t["residual_close"] - t["accrued_interest"])
    assert t["ev_pre_ifrs16"] == pytest.approx((t["ev"] - t["retained_leases"]) / (317.484 - 13.743 * 1.02), rel=1e-4)
    assert t["ev_adj"] == pytest.approx(5.31, abs=0.005)
    assert t["ev_sponsor"] == pytest.approx(5.45, abs=0.005)


def test_ltm_leverage_reproduces_reported(base):
    assert round(base.transaction.values["ltm_leverage_q3"], 1) == 2.5


@pytest.mark.parametrize("case,lev,debt", [("4.0x", 4.0, 1270.0), ("4.5x", 4.5, 1428.7), ("5.0x", 5.0, 1587.4)])
def test_debt_sizing_on_company_adjusted_ebitda(matrix, case, lev, debt):
    t = matrix[("Base", case)].transaction.values
    adj = matrix[("Base", case)].fy2026.values["adj_ebitda"]
    assert t["lev_adj"] == pytest.approx(lev)
    assert t["new_debt"] == pytest.approx(debt, abs=0.1)
    assert t["notes"] == pytest.approx(adj)
    assert t["lev_sponsor"] > t["lev_adj"]
    assert t["lev_incl_leases"] == pytest.approx((t["new_debt"] + t["retained_leases"]) / adj)


def test_leverage_edit_moves_tlb_dynamically():
    r = engine.run("Base", "4.0x", {("financing", "total_leverage", "4.0x"): 4.2})
    t = r.transaction.values
    assert t["lev_adj"] == pytest.approx(4.2)
    assert t["tlb_multiple"] == pytest.approx(3.2)


def test_covenant_disclaimer():
    from models.transaction_model import COVENANT_NOTE
    assert "Neither is lender covenant EBITDA" in COVENANT_NOTE


def test_fees(base):
    t = base.transaction.values
    assert t["tlb_fee"] == pytest.approx(t["tlb"] * 0.02)
    assert t["tlb_oid"] == pytest.approx(t["tlb"] * 0.01)
    assert t["notes_fee"] == pytest.approx(t["notes"] * 0.02)
    assert t["rcf_fee"] == pytest.approx(1.5)


def test_terms_present_and_maturities_after_exit(base):
    terms = base.transaction.terms
    assert len(terms) == 7
    inp = base.inputs
    for k in ("tlb_maturity_years", "notes_maturity_years", "rcf_maturity_years"):
        assert 2026 + inp.fin(k) > 2031


def test_transaction_checks_pass_everywhere(matrix):
    for key, r in matrix.items():
        assert all(ok for _, ok in r.transaction.checks), (key, [n for n, ok in r.transaction.checks if not ok])
