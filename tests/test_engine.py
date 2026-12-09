"""Shared engine: historical data connections, Phase 2 integrity, scenario switching, sensitivity, missing data."""
import hashlib
from pathlib import Path

import pandas as pd
import pytest

from models import engine, historicals as h
from models.inputs import HISTORICALS_PATH, HOLD_YEARS, SOURCED_PATH, load_sourced

ROOT = Path(__file__).resolve().parents[1]


# --- Phase 2 preserved -----------------------------------------------------------------------
def test_phase2_dataset_untouched():
    df = h.load(HISTORICALS_PATH)
    assert len(df) == 568
    assert len(h.primary(df)) == 561
    assert (df["status"] != "").all()
    # the engine never writes: hash before and after a run is identical
    before = hashlib.sha256(HISTORICALS_PATH.read_bytes()).hexdigest()
    engine.run_matrix()
    assert hashlib.sha256(HISTORICALS_PATH.read_bytes()).hexdigest() == before


def test_phase2_checks_still_pass():
    checks = h.run_checks(h.load(HISTORICALS_PATH))
    assert len(checks) == 154
    assert all(c.result != "FAIL" for c in checks)


# --- historical data connections ---------------------------------------------------------------
def test_fy2025_values_come_from_phase2(base):
    df = h.load(HISTORICALS_PATH)
    v = base.projection.values
    assert v["rev"]["FY2025A"] == pytest.approx(h.value(df, "revenue", "FY2025") / 1000)
    assert v["smb"]["FY2025A"] == pytest.approx(h.value(df, "rev_smb", "FY2025") / 1000)
    assert v["adj_ebitda"]["FY2025A"] == h.value(df, "adj_ebitda", "FY2025")
    assert v["ebitda"]["FY2025A"] == h.value(df, "ebitda", "FY2025")
    assert v["ebit"]["FY2025A"] == pytest.approx(h.value(df, "ebit", "FY2025") / 1000)
    assert base.fy2026.values["rev_ifrs25"] == pytest.approx(746.774)
    assert base.transaction.values["lease_liab_25"] == pytest.approx(h.value(df, "lease_liab", "FY2025") / 1000)


def test_guidance_base_matches_phase2_pro_forma():
    df = h.load(HISTORICALS_PATH)
    src = load_sourced()
    assert float(src.set_index("id").loc["guid_pf_base", "value"]) == h.value(df, "pf_revenue", "FY2025") == 767.5


def test_sourced_file_schema_and_sources():
    src = load_sourced()
    assert {"id", "value", "unit", "basis", "source_id", "source_url", "page_reference", "status"} <= set(src.columns)
    assert src["id"].is_unique
    populated = src[src["value"] != ""]
    official = populated[populated["source_id"] != "USER"]
    assert official["source_url"].str.startswith(("https://ir.teamviewer.com/", "https://ir-api.eqs.com/")).all()
    assert (official["page_reference"] != "").all()
    blank = src[src["value"] == ""]
    assert (blank["status"] == "UNAVAILABLE").all() and len(blank) == 4
    assert (src.loc[src["source_id"] == "USER", "status"] == "USER_SUPPLIED").all()
    interim = src[src["period"].str.contains("2026")]
    assert not (interim["basis"] == "IFRS reported (audited notes)").any()
    assert (src.loc[src["period"].isin(["9M 2026", "30 Sep 2026", "Q1 2026", "Q3 2026"]), "basis"]
            .isin(["Company interim (unaudited)", "Company adjusted (non-IFRS)"])).all()


def test_interim_rows_never_enter_phase2_views():
    df = h.load(HISTORICALS_PATH)
    assert not df["fiscal_year"].str.contains("2026").any()


# --- scenario switching and sensitivity --------------------------------------------------------
def test_scenario_switching_changes_outputs(matrix):
    revs = [matrix[(s, "4.0x")].projection.values["rev"]["FY2031E"] for s in ("Downside", "Base", "Upside")]
    assert revs[0] < revs[1] < revs[2]
    eqs = [matrix[("Base", c)].sources_uses.values["sponsor_equity"] for c in ("4.0x", "4.5x", "5.0x")]
    assert eqs[0] > eqs[1] > eqs[2]


def test_financing_case_does_not_change_operations(matrix):
    a, b = matrix[("Base", "4.0x")], matrix[("Base", "5.0x")]
    for y in HOLD_YEARS:
        assert a.projection.values["ufcf"][y] == b.projection.values["ufcf"][y]
    assert a.transaction.values["ev"] == b.transaction.values["ev"]


def test_reruns_identical():
    a, b = engine.run("Upside", "4.5x"), engine.run("Upside", "4.5x")
    assert a.headline() == b.headline()


@pytest.mark.parametrize("key,delta,metric,direction", [
    (("transaction", "offer_premium"), 0.10, "ev", +1),
    (("operating", "fy26_adj_margin", "FY2026E"), 0.005, "adj_ebitda", +1),
    (("operating", "fy26_cc_growth", "FY2026E"), 0.005, "rev", +1),
    (("transaction", "transaction_cost_pct"), 0.01, "sponsor_equity", +1),
    (("transaction", "min_cash"), 20, "sponsor_equity", +1),
])
def test_assumption_sensitivity(base, key, delta, metric, direction):
    from models.inputs import make_inputs
    inp = make_inputs("Base", "4.0x")
    current = {"transaction": lambda: inp.tx(key[1]), "operating": lambda: inp.op(key[1], key[2])}[key[0]]()
    r = engine.run("Base", "4.0x", {key: current + delta})
    pick = lambda res: {**res.fy2026.values, **res.transaction.values, **res.sources_uses.values}[metric]
    assert (pick(r) - pick(base)) * direction > 0


def test_premium_sensitivity_is_linear(base):
    r = engine.run("Base", "4.0x", {("transaction", "offer_premium"): 0.45})
    d = r.transaction.values["equity_value"] - base.transaction.values["equity_value"]
    assert d == pytest.approx(158_947_351 * (round(4.38 * 1.45, 3) - 5.913) / 1e6)


def test_overrides_do_not_touch_files(base):
    before = {p: p.read_bytes() for p in (SOURCED_PATH, *(ROOT / "data" / "assumptions").glob("*.csv"))}
    engine.run("Base", "4.0x", {("operating", "tax_rate", ""): 0.25})
    assert all(p.read_bytes() == b for p, b in before.items())


# --- missing data -------------------------------------------------------------------------------
def _blank(ids):
    src = load_sourced()
    src.loc[src["id"].isin(ids), ["value"]] = ""
    src["value_num"] = pd.to_numeric(src["value"].replace("", None), errors="coerce")
    return src


def test_missing_sourced_value_is_flagged_not_zero():
    r = engine.run("Base", "4.0x", sourced=_blank(["cash_q3"]))
    assert "sourced:cash_q3" in r.missing
    assert pd.isna(r.transaction.values["net_debt_close"])
    assert pd.isna(r.transaction.values["ev"])
    assert not r.all_pass
    assert not r.sources_uses.validations.set_index("#").loc["7", "Pass"]


def test_missing_9m_revenue_propagates():
    r = engine.run("Base", "4.0x", sourced=_blank(["rev_9m26"]))
    assert "sourced:rev_9m26" in r.missing
    assert pd.isna(r.fy2026.values["rev_q4"])
    assert not all(ok for _, ok in r.fy2026.checks)


def test_unavailable_rows_are_not_used_as_zero(base):
    # Q2 segment revenue and the Q3 lease balance are UNAVAILABLE; the engine never reads them
    assert "sourced:rev_smb_q2_26" not in base.missing
    assert "sourced:lease_liab_q3" not in base.missing
    assert base.missing == []


def test_missing_assumption_is_flagged():
    from models.inputs import load_assumptions
    a = load_assumptions()
    a["operating"].loc[a["operating"]["id"] == "tax_rate", "base"] = ""
    r = engine.run("Base", "4.0x", assumptions=a)
    assert "operating:tax_rate:" in r.missing


def test_unknown_case_rejected():
    with pytest.raises(ValueError):
        engine.run("Stress", "4.0x")
    with pytest.raises(ValueError):
        engine.run("Base", "6.0x")


def test_all_pass_base(base):
    assert base.all_pass
