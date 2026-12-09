"""FY2026E entry year: 9M 2026 actuals + Q4 2026 forecast, anchored to guidance.

Method (approved Milestone 1 design):

    FY2026E revenue (reported) = FY2025 pro forma revenue x (1 + cc growth + FX impact in pp)
    Q4 2026E revenue           = FY2026E revenue - 9M 2026 reported revenue
    FY2026E Company Adj. EBITDA = FY2026E revenue x margin;  Q4E = FY2026E - 9M actual

The 9M column only ever holds company-reported figures (or a figure derived from two
reported ones, labelled DERIVED); anything else in it is labelled ASSUMPTION. 1E is
consolidated in every month of 2026, so nothing from the pro forma FY2025 base is added.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from models.inputs import Inputs

# Column type labels used in every table
ACTUAL = "Actual"
GUIDANCE = "Guidance"
FORECAST = "Forecast"
ASSUMPTION = "Assumption"
DERIVED = "Derived"
CALCULATED = "Calculated"


@dataclass
class FY2026:
    values: dict
    table: pd.DataFrame
    revenue_bridge: pd.DataFrame
    ebitda_bridge: pd.DataFrame
    bases: pd.DataFrame
    checks: list = field(default_factory=list)   # integrity: must always pass
    flags: list = field(default_factory=list)    # plausibility vs guidance: may deliberately fail


def _row(rows, key, label, m9, m9_type, q4, q4_type, fy, basis):
    rows.append({"key": key, "Line item": label, "9M 2026": m9, "9M type": m9_type,
                 "Q4 2026E": q4, "Q4 type": q4_type, "FY2026E": fy, "Basis or formula": basis})


def build(inp: Inputs) -> FY2026:
    g = inp.get
    v: dict = {}

    # --- revenue bridge ---------------------------------------------------------
    pf25 = g("guid_pf_base")
    cc = inp.op("fy26_cc_growth", "FY2026E")
    fx = inp.op("fy26_fx_pp", "FY2026E")
    v["pf25"], v["cc"], v["fx"] = pf25, cc, fx
    v["rev_cc"] = pf25 * (1 + cc)
    v["fx_eur"] = pf25 * fx
    v["rev"] = pf25 * (1 + cc + fx)
    v["rev_9m"] = g("rev_9m26")
    v["rev_q4"] = v["rev"] - v["rev_9m"]
    v["growth_vs_pf"] = v["rev"] / pf25 - 1
    ifrs25 = inp.hist("revenue", "FY2025", 1 / 1000)
    v["rev_ifrs25"] = ifrs25
    v["growth_vs_ifrs"] = v["rev"] / ifrs25 - 1
    rev_9m25_pf = g("rev_9m25_pf")
    v["rev_9m_cc"] = rev_9m25_pf * (1 + g("rev_growth_cc_pf_9m26"))
    v["fx_9m"] = v["rev_9m"] - v["rev_9m_cc"]
    v["fx_q4"] = v["fx_eur"] - v["fx_9m"]
    v["rev_q4_cc"] = v["rev_cc"] - v["rev_9m_cc"]
    v["q4_cc_growth"] = v["rev_q4_cc"] / g("rev_q4_25_pf") - 1

    # --- segments ---------------------------------------------------------------
    q1, q3 = g("rev_q1_26"), g("rev_q3_26")
    v["rev_q2"] = v["rev_9m"] - q1 - q3
    q2_smb = v["rev_q2"] * inp.op("q2_smb_share", "FY2026E")
    v["smb_9m"] = g("rev_smb_q1_26") + q2_smb + g("rev_smb_q3_26")
    v["ent_9m"] = v["rev_9m"] - v["smb_9m"]
    q4_share = inp.op("q4_smb_share", "FY2026E")
    v["smb_q4"] = v["rev_q4"] * q4_share
    v["ent_q4"] = v["rev_q4"] - v["smb_q4"]
    v["smb"] = v["smb_9m"] + v["smb_q4"]
    v["ent"] = v["ent_9m"] + v["ent_q4"]

    # --- EBITDA -----------------------------------------------------------------
    margin = inp.op("fy26_adj_margin", "FY2026E")
    v["margin"] = margin
    v["adj_ebitda"] = v["rev"] * margin
    v["adj_ebitda_9m"] = g("adj_ebitda_9m26")
    v["adj_ebitda_q4"] = v["adj_ebitda"] - v["adj_ebitda_9m"]
    v["q4_margin"] = v["adj_ebitda_q4"] / v["rev_q4"]
    v["q3_margin"] = g("adj_ebitda_q3_26") / q3
    v["ebitda_9m"] = g("ebitda_9m26")
    v["adjustments_9m"] = v["adj_ebitda_9m"] - v["ebitda_9m"]
    v["adjustments_q4"] = v["adjustments_9m"] * inp.op("q4_adjustments_factor", "FY2026E")
    v["adjustments"] = v["adjustments_9m"] + v["adjustments_q4"]
    v["ebitda_q4"] = v["adj_ebitda_q4"] - v["adjustments_q4"]
    v["ebitda"] = v["ebitda_9m"] + v["ebitda_q4"]
    sbc_rate = inp.op("fy26_recurring_sbc", "FY2026E")
    v["rec_sbc"] = sbc_rate * v["rev"]
    v["rec_sbc_9m"] = sbc_rate * v["rev_9m"]
    v["rec_sbc_q4"] = v["rec_sbc"] - v["rec_sbc_9m"]
    v["special"] = v["adjustments"] - v["rec_sbc"]
    v["special_9m"] = v["adjustments_9m"] - v["rec_sbc_9m"]
    v["special_q4"] = v["adjustments_q4"] - v["rec_sbc_q4"]
    v["sponsor_ebitda"] = v["adj_ebitda"] - v["rec_sbc"]
    v["sponsor_ebitda_9m"] = v["adj_ebitda_9m"] - v["rec_sbc_9m"]
    v["sponsor_ebitda_q4"] = v["adj_ebitda_q4"] - v["rec_sbc_q4"]
    v["da_9m"] = g("da_9m26")
    v["da_q4"] = v["da_9m"] * inp.op("q4_da_factor", "FY2026E")
    v["da"] = v["da_9m"] + v["da_q4"]
    v["ebit_9m"] = v["ebitda_9m"] - v["da_9m"]
    v["ebit_q4"] = v["ebitda_q4"] - v["da_q4"]
    v["ebit"] = v["ebit_9m"] + v["ebit_q4"]

    # --- cash flow --------------------------------------------------------------
    v["cfo_9m"] = g("cfo_9m26")
    v["capex_9m"] = g("capex_9m26")
    v["lease_principal_9m"] = g("lease_principal_9m26")
    v["interest_paid_9m"] = g("interest_paid_9m26")
    v["fcfe_9m"] = v["cfo_9m"] + v["capex_9m"] + v["lease_principal_9m"] + v["interest_paid_9m"]
    # Q4E FCFE (company definition: after interest and the capital element of lease payments).
    # The scaled Q4 2025 figure already contains a lease principal payment; it is taken out at
    # the 9M 2026 run-rate, so Q4 lease principal is an explicit input deducted exactly once.
    v["fcfe_q4_scaled"] = g("fcfe_q4_25") * v["adj_ebitda_q4"] / g("adj_ebitda_q4_25")
    v["lease_principal_q4_runrate"] = -v["lease_principal_9m"] / 3
    v["fcfe_q4_pre_lease_fcst"] = v["fcfe_q4_scaled"] + v["lease_principal_q4_runrate"]
    v["fcfe_q4_haircut"] = inp.tx("q4_fcfe_haircut")
    v["fcfe_q4_pre_lease"] = v["fcfe_q4_pre_lease_fcst"] * (1 - v["fcfe_q4_haircut"])
    v["lease_principal_q4"] = inp.tx("q4_lease_principal")
    v["fcfe_q4"] = v["fcfe_q4_pre_lease"] - v["lease_principal_q4"]
    v["fcfe"] = v["fcfe_9m"] + v["fcfe_q4"]
    v["lease_payments"] = g("lease_payments_25") * (1 + inp.op("lease_inflation"))
    v["ltm_pf_adj_ebitda_q3"] = g("adj_ebitda_q4_25_pf") + v["adj_ebitda_9m"]

    # --- tables -----------------------------------------------------------------
    rows: list = []
    _row(rows, "smb", "SMB revenue", v["smb_9m"], f"{ACTUAL} Q1+Q3; {ASSUMPTION} Q2 split", v["smb_q4"], FORECAST,
         v["smb"], "Q1 p.4 + Q2 (Q2 total derived, split assumed) + Q3 p.5; Q4E = Q4 revenue x Q3 mix")
    _row(rows, "ent", "Enterprise revenue", v["ent_9m"], DERIVED, v["ent_q4"], FORECAST, v["ent"],
         "9M revenue - 9M SMB; Q4E = Q4 revenue - Q4 SMB")
    _row(rows, "rev", "Revenue (reported)", v["rev_9m"], ACTUAL, v["rev_q4"], FORECAST, v["rev"],
         "9M: Q3 p.10-11. FY = 767.5 x (1 + cc + FX); Q4E = FY - 9M")
    _row(rows, "adj_ebitda", "Company Adjusted EBITDA", v["adj_ebitda_9m"], ACTUAL, v["adj_ebitda_q4"], FORECAST,
         v["adj_ebitda"], "9M: Q3 p.10. FY = revenue x margin; Q4E = FY - 9M")
    _row(rows, "rec_sbc", "Less recurring SBC", -v["rec_sbc_9m"], ASSUMPTION, -v["rec_sbc_q4"], FORECAST, -v["rec_sbc"],
         "Rate x revenue; the 9M split of SBC is not disclosed, so 9M is allocated by revenue")
    _row(rows, "sponsor_ebitda", "Sponsor-underwritten EBITDA", v["sponsor_ebitda_9m"], CALCULATED,
         v["sponsor_ebitda_q4"], FORECAST, v["sponsor_ebitda"], "Company Adjusted EBITDA - recurring SBC (deducted once)")
    _row(rows, "special", "Less other special items (incl. non-recurring SBC)", -v["special_9m"], DERIVED,
         -v["special_q4"], FORECAST, -v["special"], "Total adjustments - recurring SBC")
    _row(rows, "ebitda", "IFRS EBITDA", v["ebitda_9m"], ACTUAL, v["ebitda_q4"], FORECAST, v["ebitda"],
         "9M: Q3 p.10 (EBIT 182.5 + D&A 40.3). Q4E = Q4 adj. EBITDA - Q4 adjustments")
    _row(rows, "da", "Less D&A", -v["da_9m"], ACTUAL, -v["da_q4"], FORECAST, -v["da"], "9M: Q3 p.14; Q4E = 9M x factor")
    _row(rows, "ebit", "EBIT", v["ebit_9m"], ACTUAL, v["ebit_q4"], FORECAST, v["ebit"], "IFRS EBITDA - D&A; 9M ties to Q3 p.11")
    _row(rows, "fcfe", "FCFE (company definition, before adjustments)", v["fcfe_9m"], DERIVED, v["fcfe_q4"], FORECAST,
         v["fcfe"], "9M: CFO 140.6 - capex 6.0 - lease principal 13.2 - interest 33.1 (Q3 p.14). Q4E = Q4 2025 FCFE 81.2 x Q4 adj. EBITDA / 85.2, with lease principal at the explicit Q4 input")
    table = pd.DataFrame(rows)

    rb = [
        ("FY2025 pro forma revenue (guidance base)", pf25, GUIDANCE, "Q3 p.8"),
        ("FY2026 growth, constant currency", cc, ASSUMPTION, "Inside guidance -2% to -1% (Q3 p.7-8)"),
        ("FY2026E revenue at constant currency", v["rev_cc"], CALCULATED, "767.5 x (1 + cc)"),
        ("FX impact on growth (pp)", fx, GUIDANCE, "Company expectation (Q3 p.8)"),
        ("FX impact in euros", v["fx_eur"], CALCULATED, "767.5 x FX pp"),
        ("FY2026E revenue, reported", v["rev"], FORECAST, "767.5 x (1 + cc + FX)"),
        ("Reported growth vs pro forma 767.5", v["growth_vs_pf"], CALCULATED, ""),
        ("Reported growth vs IFRS 746.8", v["growth_vs_ifrs"], CALCULATED, "For information"),
        ("Less 9M 2026 reported revenue", -v["rev_9m"], ACTUAL, "Q3 p.10-11"),
        ("Q4 2026E revenue, reported", v["rev_q4"], FORECAST, "FY2026E - 9M"),
        ("Check: implied Q4 cc growth vs Q4 2025 pro forma 194.6", v["q4_cc_growth"], CALCULATED, "Q3 2026 actual -2.2% cc (Q3 p.6)"),
        ("Check: 9M FX effect (calculated)", v["fx_9m"], DERIVED, "550.4 - 572.9 x (1 - 1.3%)"),
        ("Check: implied Q4 FX effect", v["fx_q4"], CALCULATED, "FY FX - 9M FX"),
    ]
    revenue_bridge = pd.DataFrame(rb, columns=["Step", "Value", "Type", "Source or formula"])

    eb = [
        ("FY2026E Company Adjusted EBITDA margin", margin, ASSUMPTION, "Guidance around 43% (Q3 p.7-8)"),
        ("FY2026E Company Adjusted EBITDA", v["adj_ebitda"], FORECAST, "Revenue x margin"),
        ("Less 9M 2026 Company Adjusted EBITDA", -v["adj_ebitda_9m"], ACTUAL, "Q3 p.10 (43.7%)"),
        ("Q4 2026E Company Adjusted EBITDA", v["adj_ebitda_q4"], FORECAST, "FY - 9M"),
        ("Check: implied Q4 margin", v["q4_margin"], CALCULATED, f"Q3 2026 actual {v['q3_margin']:.1%}"),
    ]
    ebitda_bridge = pd.DataFrame(eb, columns=["Step", "Value", "Type", "Source or formula"])

    bases = pd.DataFrame([
        ("FY2025", "IFRS, audited", ifrs25, "Phase 2 dataset (A25 p.133)"),
        ("FY2025", "Pro forma (guidance base)", pf25, "Q3 p.8"),
        ("9M 2025", "IFRS comparative", g("rev_9m25_ifrs"), "Q3 p.11"),
        ("9M 2025", "Pro forma comparative", rev_9m25_pf, "Q3 p.10"),
        ("9M 2026", "IFRS (reported = IFRS in 2026)", v["rev_9m"], "Q3 p.10-11"),
    ], columns=["Period", "Basis", "Revenue (EUR m)", "Source"])
    v["growth_9m_vs_ifrs"] = v["rev_9m"] / g("rev_9m25_ifrs") - 1
    v["growth_9m_vs_pf"] = v["rev_9m"] / rev_9m25_pf - 1

    lo, hi = g("guid_cc_low"), g("guid_cc_high")
    flags = [
        ("FY2026E cc growth inside guidance (-2% to -1%)", lo - 1e-9 <= cc <= hi + 1e-9),
        ("Implied Q4 margin within 3 pp of Q3 2026 actual", abs(v["q4_margin"] - v["q3_margin"]) <= 0.03),
        ("FY2026E margin within 1 pp of guidance (~43%)", abs(margin - g("guid_margin")) <= 0.01 + 1e-9),
    ]
    checks = [
        ("FY2026E = 9M + Q4E on every line", all(abs(r["9M 2026"] + r["Q4 2026E"] - r["FY2026E"]) < 1e-9 for r in rows)),
        ("SMB + Enterprise = revenue", abs(v["smb"] + v["ent"] - v["rev"]) < 1e-9),
        ("9M EBIT ties to the reported 182.5 (Q3 p.11)", abs(v["ebit_9m"] - g("ebit_9m26")) <= 0.15),
    ]
    return FY2026(values=v, table=table, revenue_bridge=revenue_bridge, ebitda_bridge=ebitda_bridge,
                  bases=bases, checks=checks, flags=flags)
