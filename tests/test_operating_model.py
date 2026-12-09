"""Operating model: FY2026E build (9M actuals + Q4 forecast), hold-year projection, EBITDA measures, SBC."""
import pytest

from models import engine
from models.inputs import HOLD_YEARS
from models.operating_model import COLUMNS, COST_LINES

TOL = 1e-6


# --- FY2026E: guidance and FX bridge -------------------------------------------------------
def test_fy2026_revenue_formula(base):
    f = base.fy2026.values
    assert f["rev"] == pytest.approx(767.5 * (1 - 0.015 - 0.023))
    assert f["rev"] == pytest.approx(738.3, abs=0.05)
    assert f["rev_cc"] == pytest.approx(756.0, abs=0.05)
    assert f["fx_eur"] == pytest.approx(-17.65, abs=0.01)


@pytest.mark.parametrize("scenario,expected", [("Downside", 734.5), ("Base", 738.3), ("Upside", 742.2)])
def test_fy2026_reported_revenue_by_scenario(matrix, scenario, expected):
    assert matrix[(scenario, "4.0x")].fy2026.values["rev"] == pytest.approx(expected, abs=0.05)


def test_q4_is_fy_minus_9m(base):
    f = base.fy2026.values
    assert f["rev_9m"] == pytest.approx(550.408)
    assert f["rev_q4"] == pytest.approx(f["rev"] - f["rev_9m"])
    assert f["adj_ebitda_9m"] == 240.8
    assert f["adj_ebitda_q4"] == pytest.approx(f["adj_ebitda"] - 240.8)


def test_9m_and_q4_columns_sum_to_fy_on_every_line(base):
    for _, r in base.fy2026.table.iterrows():
        assert r["9M 2026"] + r["Q4 2026E"] == pytest.approx(r["FY2026E"]), r["Line item"]


def test_9m_column_types_never_forecast(base):
    t = base.fy2026.table
    assert not t["9M type"].str.contains("Forecast").any()
    assert (t["Q4 type"] == "Forecast").all()
    assert t.set_index("key").loc["rev", "9M type"] == "Actual"


def test_ifrs_and_pro_forma_bases_kept_separate(base):
    b = base.fy2026.bases.set_index(["Period", "Basis"])["Revenue (EUR m)"]
    assert b[("9M 2025", "IFRS comparative")] == pytest.approx(553.866)
    assert b[("9M 2025", "Pro forma comparative")] == pytest.approx(572.9)
    assert b[("FY2025", "IFRS, audited")] == pytest.approx(746.774)
    assert b[("FY2025", "Pro forma (guidance base)")] == 767.5
    f = base.fy2026.values
    assert f["growth_9m_vs_pf"] == pytest.approx(-0.039, abs=0.0005)
    assert f["growth_9m_vs_ifrs"] == pytest.approx(-0.006, abs=0.0005)


def test_no_1e_step_up_added(base):
    # FY2026E revenue depends only on guidance base, cc, FX; the 20.7 pro forma gap is never added
    f = base.fy2026.values
    assert f["rev"] == pytest.approx(f["pf25"] * (1 + f["cc"] + f["fx"]))
    assert "1E" not in " ".join(base.projection.table["Line item"])


def test_fx_bridge_checks(base):
    f = base.fy2026.values
    assert f["fx_9m"] == pytest.approx(550.408 - 572.9 * (1 - 0.013))
    assert f["fx_q4"] == pytest.approx(f["fx_eur"] - f["fx_9m"])
    assert f["q4_cc_growth"] == pytest.approx(-0.021, abs=0.001)


def test_segments_sum_and_q2_flagged(base):
    f = base.fy2026.values
    assert f["smb"] + f["ent"] == pytest.approx(f["rev"])
    assert f["rev_q2"] == pytest.approx(550.408 - 183.168 - 184.490)
    smb_row = base.fy2026.table.set_index("key").loc["smb"]
    assert "Assumption" in smb_row["9M type"]


def test_guidance_flags(matrix):
    assert all(ok for _, ok in matrix[("Base", "4.0x")].fy2026.flags)
    down = dict(matrix[("Downside", "4.0x")].fy2026.flags)
    assert down["Implied Q4 margin within 3 pp of Q3 2026 actual"] is False
    r = engine.run("Base", "4.0x", {("operating", "fy26_cc_growth", "FY2026E"): 0.01})
    assert dict(r.fy2026.flags)["FY2026E cc growth inside guidance (-2% to -1%)"] is False


# --- EBITDA measures and SBC -----------------------------------------------------------------
def test_three_ebitda_measures_reconcile_every_year(base):
    v = base.projection.values
    for y in COLUMNS:
        assert v["adj_ebitda"][y] + v["rec_sbc"][y] + v["special"][y] == pytest.approx(v["ebitda"][y]), y
        assert v["adj_ebitda"][y] + v["rec_sbc"][y] == pytest.approx(v["sponsor_ebitda"][y]), y


def test_fy2025_ebitda_measures(base):
    v = base.projection.values
    assert v["adj_ebitda"]["FY2025A"] == 325.6
    assert v["rec_sbc"]["FY2025A"] == pytest.approx(-7.9)
    assert v["sponsor_ebitda"]["FY2025A"] == pytest.approx(317.7)
    assert v["ebitda"]["FY2025A"] == 306.4


def test_9m_2026_ebitda_bridge(base):
    f = base.fy2026.values
    assert f["ebitda_9m"] + f["adjustments_9m"] == pytest.approx(240.8)
    assert f["adjustments_9m"] == pytest.approx(18.0)
    assert f["ebit_9m"] == pytest.approx(182.48, abs=0.01)


def test_sbc_deducted_once_no_fcf_addback(base):
    v = base.projection.values
    for y in HOLD_YEARS:
        rebuilt = (v["sponsor_ebitda"][y] + v["special"][y] + v["taxes"][y] + v["capex"][y]
                   + v["nwc_change"][y] + v["lease_payments"][y])
        assert rebuilt == pytest.approx(v["ufcf"][y])
        # adding SBC back would change FCF by exactly the SBC amount: it is not there
        assert v["ufcf"][y] != pytest.approx(rebuilt - v["rec_sbc"][y])


def test_recurring_sbc_change_moves_sponsor_ebitda_only(base):
    r = engine.run("Base", "4.0x", {("operating", "recurring_sbc_pct", ""): 0.02})
    for y in HOLD_YEARS:
        assert r.projection.values["adj_ebitda"][y] == pytest.approx(base.projection.values["adj_ebitda"][y])
        d = r.projection.values["sponsor_ebitda"][y] - base.projection.values["sponsor_ebitda"][y]
        assert d == pytest.approx(-0.009 * r.projection.values["rev"][y])
        # FCF falls by the extra SBC less its tax shield: counted once
        dfcf = r.projection.values["ufcf"][y] - base.projection.values["ufcf"][y]
        assert dfcf == pytest.approx(d * (1 - 0.30), rel=1e-6)


# --- hold-year projection ----------------------------------------------------------------------
def test_revenue_compounds(base):
    v = base.projection.values
    inp = base.inputs
    prev = "FY2026E"
    for y in HOLD_YEARS:
        assert v["smb"][y] == pytest.approx(v["smb"][prev] * (1 + inp.op("smb_growth", y)))
        assert v["ent"][y] == pytest.approx(v["ent"][prev] * (1 + inp.op("ent_growth", y)))
        assert v["rev"][y] == pytest.approx(v["smb"][y] + v["ent"][y])
        prev = y


def test_costs_sum_to_adjusted_ebitda(base):
    v = base.projection.values
    for y in HOLD_YEARS:
        assert v["rev"][y] + sum(v[k][y] for k, _, _ in COST_LINES) == pytest.approx(v["adj_ebitda"][y])


def test_fy2027_steps_halfway_to_target_margin(base):
    v = base.projection.values
    target = 1 - sum(base.inputs.op(pid) for _, _, pid in COST_LINES)
    assert v["adj_margin"]["FY2027E"] == pytest.approx((base.fy2026.values["margin"] + target) / 2)
    assert v["adj_margin"]["FY2028E"] == pytest.approx(target)


def test_cost_change_moves_ebitda_by_revenue_times_change(base):
    r = engine.run("Base", "4.0x", {("operating", "marketing_pct", ""): 0.135})
    y = "FY2029E"
    d = r.projection.values["adj_ebitda"][y] - base.projection.values["adj_ebitda"][y]
    assert d == pytest.approx(-0.01 * base.projection.values["rev"][y])


def test_ebit_and_da(base):
    v = base.projection.values
    for y in HOLD_YEARS:
        assert v["ebitda"][y] + v["da"][y] == pytest.approx(v["ebit"][y])
        assert v["ppa"][y] == pytest.approx(-25.4)          # 1E run-rate, legacy fully run off
    cum = 23.318 + 25.4 * 6
    assert cum < 256.479                                      # never amortises more than acquired


def test_ppa_cap_when_run_rate_raised():
    r = engine.run("Base", "4.0x", {("operating", "ppa_1e_annual", ""): 80.0})
    total = -sum(r.projection.values["ppa"][y] for y in HOLD_YEARS)
    assert total <= 256.479 - 23.318 - 80.0 + 1e-6


def test_taxes_and_nwc(base):
    v = base.projection.values
    for y in HOLD_YEARS:
        assert v["taxes"][y] == pytest.approx(-0.30 * (v["ebit"][y] - v["ppa"][y]))
    assert v["nwc_change"]["FY2028E"] > 0     # deferred revenue grows with revenue: cash inflow


def test_leases_only_in_lease_payments(base):
    v = base.projection.values
    assert v["lease_payments"]["FY2027E"] == pytest.approx(-13.743 * 1.02 ** 2)
    assert not any("lease" in k for k in ("smb", "ent", "cogs", "sales", "marketing", "rnd", "gna", "other"))


def test_projection_integrity_checks_pass(matrix):
    for key, r in matrix.items():
        assert all(ok for _, ok in r.projection.checks), key
        assert all(ok for _, ok in r.fy2026.checks), key


def test_indicative_outputs_match_design(matrix):
    expected = {"Downside": (734.5, 312.2), "Base": (738.3, 317.5), "Upside": (742.2, 322.8)}
    for s, (rev, ebitda) in expected.items():
        f = matrix[(s, "4.0x")].fy2026.values
        assert f["rev"] == pytest.approx(rev, abs=0.05)
        assert f["adj_ebitda"] == pytest.approx(ebitda, abs=0.05)
