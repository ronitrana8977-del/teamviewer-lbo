"""Debt-like liability classification, the completeness check and the pro forma opening balance sheet."""

import math

import pytest

from models import engine
from models.sources_uses import EXCLUDED, REFINANCED, RETAINED, SETTLED, UNRESOLVED


def _reg(r):
    return r.sources_uses.register.set_index("Item")


def test_loan_items_identified_from_audited_note(base):
    t = base.transaction.values
    assert t["loan_adj_25"] == pytest.approx(909.909 - 908.0)
    assert t["other_fin_liab_25"] == pytest.approx(t["loan_adj_25"], abs=0.01)   # 31 Dec 2025: all of it was loan carrying amount
    assert t["accrued_interest"] == pytest.approx(t["accrued_interest_1m"] + t["loan_items_remainder"])
    assert t["accrued_interest_1m"] == pytest.approx(2.707, abs=0.001)
    assert t["loan_items_remainder"] == pytest.approx(4.183, abs=0.001)


def test_every_item_has_one_classification(base):
    reg = base.sources_uses.register
    assert not reg["Item"].duplicated().any()
    assert set(reg["Classification"]) <= {REFINANCED, SETTLED, RETAINED, EXCLUDED}
    r = _reg(base)
    assert r.loc["Existing loan principal", "Classification"] == REFINANCED
    assert r.loc["Other loan carrying-amount items (above one month's interest)", "Classification"] == SETTLED
    assert r.loc["Lease liabilities", "Classification"] == RETAINED
    assert r.loc["Other financial liabilities (mainly Exoprise earn-out)", "Classification"] == RETAINED
    assert r.loc["Interest rate derivatives on refinanced loans", "Classification"] == EXCLUDED
    assert r.loc["Interest rate derivatives on refinanced loans", "Basis"]


def test_completeness_check_passes_in_all_combinations(matrix):
    for key, r in matrix.items():
        v9 = r.sources_uses.validations.set_index("#").loc["9"]
        assert v9["Pass"], (key, v9["Detail"])


def test_net_debt_items_equal_financial_liabilities(base):
    t = base.transaction.values
    reg = base.sources_uses.register
    assert reg.loc[reg["In company net debt"], "EUR m"].sum() == pytest.approx(t["net_debt_close"] + t["cash_close"])


def test_settled_items_match_uses_once(base):
    uses = base.sources_uses.uses.set_index("Line")["EUR m"]
    reg = base.sources_uses.register
    paid = reg[reg["Classification"].isin([REFINANCED, SETTLED])]
    for _, row in paid.iterrows():
        assert uses[row["Where it goes"]] == pytest.approx(row["EUR m"])
    retained = reg[reg["Classification"] == RETAINED]
    assert not any(w in uses.index for w in retained["Where it goes"])


def test_double_count_is_caught():
    from models import sources_uses
    r = engine.run("Base", "4.0x")
    reg = r.sources_uses.register.copy()
    reg.loc[reg["Item"] == "Lease liabilities", "Where it goes"] = "Refinancing of existing loans (principal)"
    ok, detail = sources_uses._completeness_check(r.transaction.values, reg,
                                                  [tuple(x) for x in r.sources_uses.uses.iloc[:-1][["Line", "EUR m", "Calculation"]].values],
                                                  r.sources_uses.values)
    assert not ok and "double count" in detail


def test_unresolved_classification_blocks_the_equity_plug():
    r = engine.run("Base", "4.0x", {("transaction", "loan_items_remainder_treatment"): 0})
    s = r.sources_uses
    assert math.isnan(s.values["sponsor_equity"])
    assert s.values["unresolved"]
    v = s.validations.set_index("#")
    assert not v.loc["9", "Pass"] and not v.loc["1", "Pass"]
    assert s.warnings[0][0] == "error" and "not balanced" in s.warnings[0][2]
    assert _reg(r).loc["Other loan carrying-amount items (above one month's interest)", "Classification"] == UNRESOLVED
    assert not r.all_pass


@pytest.mark.parametrize("code,in_uses,pf_line", [(1, True, 0.0), (2, False, 4.183), (3, False, 0.0)])
def test_each_treatment_flows_to_uses_and_balance_sheet(code, in_uses, pf_line):
    r = engine.run("Base", "4.0x", {("transaction", "loan_items_remainder_treatment"): code})
    s = r.sources_uses
    assert ("Other carrying-amount items on refinanced loans, settled" in set(s.uses["Line"])) == in_uses
    pf = s.pro_forma.set_index("Line")
    assert pf.loc["Other loan carrying-amount items", "Pro forma opening"] == pytest.approx(pf_line, abs=0.001)
    assert s.validations["Pass"].all()


def test_pro_forma_opening_balance_sheet(base):
    t = base.transaction.values
    pf = base.sources_uses.pro_forma.set_index("Line")
    col = "Pro forma opening"
    assert pf.loc["Cash and cash equivalents", col] == pytest.approx(50.0)
    assert pf.loc["Existing loan principal", col] == 0
    assert pf.loc["Lease liabilities (retained)", col] == pytest.approx(t["lease_close"])
    assert pf.loc["Net debt (company definition)", "Pre-close 31 Dec 2026E"] == pytest.approx(t["net_debt_close"])
    assert pf.loc["Net debt (company definition)", col] == pytest.approx(t["new_debt"] + t["lease_close"] - 50.0)
    assert pf.loc["Other financial liabilities, outside net debt (retained)", col] == pytest.approx(11.567)
    for c in ("Pre-close 31 Dec 2026E", "Refinanced or settled", "New financing", col):
        debt = pf.drop(index=["Cash and cash equivalents", "Financial liabilities", "Net debt (company definition)",
                              "Other financial liabilities, outside net debt (retained)", "Cash-settled PSUs (closing obligation)",
                              "Net debt and other debt-like items"])[c].sum()
        assert debt == pytest.approx(pf.loc["Financial liabilities", c])
