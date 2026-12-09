"""Sources & Uses: balance, positive equity, warnings, the eight validations, broken inputs."""
import pytest

from models import engine
from models.inputs import FINANCING_CASES, SCENARIOS


@pytest.mark.parametrize("scenario", SCENARIOS)
@pytest.mark.parametrize("case", FINANCING_CASES)
def test_all_validations_pass_in_every_combination(matrix, scenario, case):
    r = matrix[(scenario, case)]
    v = r.sources_uses.validations
    assert v["Pass"].all(), v[~v["Pass"]].to_dict("records")
    s = r.sources_uses.values
    assert s["total_uses"] == pytest.approx(s["total_sources"])
    assert s["sponsor_equity"] > 0
    assert len(v) == 9


@pytest.mark.parametrize("case,equity,share", [("4.0x", 508.6, 0.278), ("4.5x", 354.6, 0.193), ("5.0x", 200.6, 0.109)])
def test_base_case_funding_mix_matches_design(matrix, case, equity, share):
    s = matrix[("Base", case)].sources_uses.values
    assert s["sponsor_equity"] == pytest.approx(equity, abs=0.15)
    assert s["equity_share"] == pytest.approx(share, abs=0.001)
    assert s["cash_used"] == pytest.approx(52.0, abs=0.01)


def test_uses_components(base):
    u = base.sources_uses.uses.set_index("Line")["EUR m"]
    assert u["Purchase of equity"] == pytest.approx(939.86, abs=0.01)
    assert u["Refinancing of existing loans (principal)"] == pytest.approx(812.0)
    assert u["Accrued interest on refinanced loans (one month)"] == pytest.approx(812.0 * 0.04 / 12)
    assert (u["Accrued interest on refinanced loans (one month)"] + u["Other carrying-amount items on refinanced loans, settled"]
            == pytest.approx(847.871 - 812.0 - base.transaction.values["lease_q3"]))
    assert u["Break costs"] == pytest.approx(0.005 * 277)
    assert u["Transaction costs"] == pytest.approx(0.02 * base.transaction.values["ev"])
    assert u["Financing fees and OID"] == pytest.approx(36.42, abs=0.01)
    assert u["Cash to balance sheet"] == 0


def test_no_lease_line_in_sources_or_uses(base):
    lines = list(base.sources_uses.uses["Line"]) + list(base.sources_uses.sources["Line"])
    assert not any("lease" in x.lower() for x in lines)


def test_warnings_by_leverage(matrix):
    w = lambda c: [x[1] for x in matrix[("Base", c)].sources_uses.warnings]
    assert w("4.0x") == []
    assert "Equity below 20%" in w("4.5x") and "Elevated leverage" in w("4.5x")
    assert "Equity below 20%" in w("5.0x") and "Leverage 5.0x or more" in w("5.0x")


def test_negative_equity_is_an_error_not_hidden():
    r = engine.run("Base", "5.0x", {("financing", "total_leverage", "5.0x"): 6.0})
    s = r.sources_uses
    assert s.values["sponsor_equity"] < 0
    assert not s.validations.set_index("#").loc["2", "Pass"]
    assert s.warnings[0][0] == "error"
    assert s.values["total_uses"] == pytest.approx(s.values["total_sources"])   # still balances


def test_cash_below_minimum_is_topped_up_once():
    r = engine.run("Base", "4.0x", {("transaction", "min_cash"): 150.0})
    s = r.sources_uses.values
    assert s["cash_used"] == 0 and s["cash_topup"] == pytest.approx(150.0 - s["cash_close"])
    assert r.sources_uses.validations["Pass"].all()


def test_broken_fee_input_fails_validation():
    from models import sources_uses
    r = engine.run("Base", "4.0x")
    r.transaction.values["tlb_fee"] = 0.0                    # deliberately broken
    su = sources_uses.build(r.inputs, r.transaction)
    assert not su.validations.set_index("#").loc["5", "Pass"]


def test_broken_refinancing_fails_validation():
    from models import sources_uses
    r = engine.run("Base", "4.0x")
    r.transaction.values["principal_close"] += 33.2          # leases wrongly refinanced
    su = sources_uses.build(r.inputs, r.transaction)
    assert not su.validations.set_index("#").loc["4", "Pass"]


def test_broken_ev_fails_validation():
    from models import sources_uses
    r = engine.run("Base", "4.0x")
    r.transaction.values["ev"] += 10
    su = sources_uses.build(r.inputs, r.transaction)
    assert not su.validations.set_index("#").loc["7", "Pass"]


def test_negative_retained_leases_fail():
    r = engine.run("Base", "4.0x", {("transaction", "q4_lease_principal"): 40.0})
    assert not r.sources_uses.validations.set_index("#").loc["6", "Pass"]
