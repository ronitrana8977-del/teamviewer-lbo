"""Transaction layer: offer price, fully diluted share bridge, net debt to closing,
enterprise value and debt sizing.

Conventions (approved Milestone 1 design):

* Net debt = financial liabilities (loans + leases; other financial liabilities excluded)
  - cash, the company definition. Leases are INCLUDED in net debt and EV, and multiples
  use IFRS 16 EBITDA (which excludes lease costs), so numerator and denominator match.
* The EUR 847.9m of financial liabilities at 30 Sep 2026 is not all bank debt. Loan
  principal is derived from the audited 908.0 and the 9M cash flows. The lease balance
  is not disclosed at Q3: it is ESTIMATED by rolling the audited 31 Dec 2025 balance
  forward (reported 9M principal, estimated additions), never taken from the 35.9
  residual. Accrued interest and other loan items are the remainder.
* Closing net debt at 31 Dec 2026 is a PROJECTION. Cash moves by the Q4E FCFE (company
  definition, already after the capital element of lease payments) and the financing
  inputs; the lease liability moves by its own roll-forward. Lease principal therefore
  hits cash once and the liability once, and has no net effect on net debt.
* Debt is sized on FY2026E Company Adjusted EBITDA. Leverage is also shown on
  Sponsor-underwritten EBITDA. Neither is lender covenant EBITDA.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from models.fy2026_build import ACTUAL, ASSUMPTION, CALCULATED, DERIVED, FORECAST, FY2026
from models.inputs import Inputs

USER = "User-supplied"
ESTIMATE = "Estimate"
COVENANT_NOTE = ("Leverage on the company's APM (Company Adjusted EBITDA) and on the sponsor's measure "
                 "(Sponsor-underwritten EBITDA). Neither is lender covenant EBITDA: this hypothetical "
                 "transaction has no credit agreement.")


@dataclass
class Transaction:
    values: dict
    share_bridge: pd.DataFrame
    net_debt_q3: pd.DataFrame
    loan_split: pd.DataFrame
    net_debt_bridge: pd.DataFrame
    lease_rollforward: pd.DataFrame
    lease_history: pd.DataFrame
    closing_recon: pd.DataFrame
    fcfe_view: pd.DataFrame
    ev_bridge: pd.DataFrame
    multiples: pd.DataFrame
    financing: pd.DataFrame
    terms: pd.DataFrame
    checks: list


def build(inp: Inputs, fy: FY2026) -> Transaction:
    g = inp.get
    f = fy.values
    v: dict = {}

    # --- price and shares --------------------------------------------------------
    v["ref_price"] = g("xetra_price")
    v["premium"] = inp.tx("offer_premium")
    v["offer_price"] = round(v["ref_price"] * (1 + v["premium"]), 3)
    issued, treasury = g("shares_issued_25"), g("treasury_shares_25")
    delivered, unvested = g("rsu_vested_25"), g("rsu_unvested_25")
    grants = inp.tx("rsu_grants_2026")
    vest = inp.tx("rsu_vest_on_coc")
    options = g("options_25")
    v["basic_25"] = issued - treasury
    v["basic_q3_calc"] = v["basic_25"] + delivered
    v["treasury_q3_calc"] = treasury - delivered
    v["basic_q3_reported"] = g("basic_shares_q3") * 1e6
    v["unvested_rsu"] = (unvested + grants) * vest
    v["fd_shares"] = v["basic_q3_calc"] + v["unvested_rsu"] + options
    v["diluted_eps_9m"] = g("diluted_shares_9m26") * 1e6
    v["equity_value"] = v["fd_shares"] * v["offer_price"] / 1e6
    v["psu_cash"] = g("psu_pending_25") * v["offer_price"] / 1e6

    share_bridge = pd.DataFrame([
        ("Issued shares, after cancelling 6,500,000 on 5 Dec 2025", issued, "31 Dec 2025 and 30 Sep 2026", inp.source_of("shares_issued_25") + "; Q3 p.13", ACTUAL),
        ("Less treasury shares", -treasury, "31 Dec 2025", inp.source_of("treasury_shares_25"), ACTUAL),
        ("Basic shares outstanding", v["basic_25"], "31 Dec 2025", "Issued - treasury", CALCULATED),
        ("Plus RSUs vested 31 Dec 2025, delivered from treasury in 2026", delivered, "2026", inp.source_of("rsu_vested_25") + "; delivery in Q1 per treasury reserve (Q1 p.13)", ACTUAL),
        ("Basic shares outstanding, calculated", v["basic_q3_calc"], "30 Sep 2026", "Calculated", CALCULATED),
        ("Check: reported basic shares issued and outstanding", v["basic_q3_reported"], "30 Sep 2026", inp.source_of("basic_shares_q3"), ACTUAL),
        ("Plus unvested RSUs (2026: 676,825; 2027: 376,391; 2028: 99,541), vest on change of control", unvested * vest, "31 Dec 2025", inp.source_of("rsu_unvested_25"), ACTUAL),
        ("Plus RSUs granted in 2026 (not disclosed)", grants * vest, "2026", "Flagged; editable", ASSUMPTION),
        ("Plus share options", options, "31 Dec 2025", inp.source_of("options_25"), ACTUAL),
        ("Fully diluted shares for the purchase price", v["fd_shares"], "Closing", "Calculated", CALCULATED),
        ("Not used: diluted EPS denominator, 9M 2026 (weighted)", v["diluted_eps_9m"], "9M 2026", inp.source_of("diluted_shares_9m26") + "; cross-check only", ACTUAL),
    ], columns=["Step", "Shares", "Date", "Source", "Type"])

    # --- net debt at Q3 ---------------------------------------------------------
    fl_nc, fl_c, cash_q3 = g("fin_liab_nc_q3"), g("fin_liab_c_q3"), g("cash_q3")
    v["fin_liab_q3"] = fl_nc + fl_c
    v["net_debt_q3_calc"] = v["fin_liab_q3"] - cash_q3
    v["net_debt_q3"] = g("net_debt_q3")
    v["cash_q3"] = cash_q3
    net_debt_q3 = pd.DataFrame([
        ("Financial liabilities, non-current", fl_nc, inp.source_of("fin_liab_nc_q3"), ACTUAL),
        ("Financial liabilities, current", fl_c, inp.source_of("fin_liab_c_q3"), ACTUAL),
        ("Total financial liabilities (loans, leases, accrued interest)", v["fin_liab_q3"], "Calculated", CALCULATED),
        ("Other financial liabilities (excluded from net debt)", g("other_fin_liab_c_q3"), inp.source_of("other_fin_liab_c_q3"), ACTUAL),
        ("Less cash and cash equivalents", -cash_q3, inp.source_of("cash_q3"), ACTUAL),
        ("Net debt, calculated", v["net_debt_q3_calc"], "Financial liabilities - cash", CALCULATED),
        ("Net debt, reported", v["net_debt_q3"], inp.source_of("net_debt_q3"), ACTUAL),
    ], columns=["Line", "EUR m", "Source", "Type"])

    v["principal_25"] = g("debt_principal_25")
    v["repaid_9m"] = g("debt_repaid_9m26")
    v["raised_9m"] = g("debt_raised_9m26")
    v["principal_q3"] = v["principal_25"] + v["repaid_9m"] + v["raised_9m"]
    v["residual_q3"] = v["fin_liab_q3"] - v["principal_q3"]
    v["residual_25"] = inp.hist("fin_liab_c", "FY2025", 1 / 1000) + inp.hist("fin_liab_nc", "FY2025", 1 / 1000) - v["principal_25"]
    v["lease_liab_25"] = inp.hist("lease_liab", "FY2025", 1 / 1000)
    v["other_fin_liab_25"] = v["residual_25"] - v["lease_liab_25"]
    v["fixed_rate_debt"] = g("ssd_principal_25") - g("ssd_repaid_26") + g("ssd_new_26") + g("pp_principal_25")

    # --- lease liabilities --------------------------------------------------------
    # Audited year-end balances and reported principal payments come from the Phase 2
    # dataset. Additions are not in the dataset, so they are IMPLIED: closing - opening +
    # principal (new leases, modifications, FX and disposals together).
    hist_rows = []
    implied = []
    for y0, y1 in (("FY2021", "FY2022"), ("FY2022", "FY2023"), ("FY2023", "FY2024"), ("FY2024", "FY2025")):
        o = inp.hist("lease_liab", y0, 1 / 1000)
        c = inp.hist("lease_liab", y1, 1 / 1000)
        pr = inp.hist("lease_principal", y1, 1 / 1000)          # negative (cash outflow)
        add = c - o - pr
        implied.append(add)
        hist_rows.append((y1, o, add, pr, c))
    v["lease_additions_hist_avg"] = sum(implied) / len(implied)
    lease_history = pd.DataFrame(hist_rows, columns=["Year", "Opening (audited)", "Additions and other movements (implied)",
                                                     "Principal repaid (reported)", "Closing (audited)"])

    v["lease_principal_9m"] = -f["lease_principal_9m"]
    v["lease_additions_9m"] = inp.tx("lease_additions_9m26")
    v["lease_q3_est"] = v["lease_liab_25"] - v["lease_principal_9m"] + v["lease_additions_9m"]
    disclosed = _peek_sourced(inp, "lease_liab_q3")
    v["lease_q3_disclosed"] = disclosed is not None
    v["lease_q3"] = disclosed if disclosed is not None else v["lease_q3_est"]
    q3_type = ACTUAL if disclosed is not None else ESTIMATE
    v["other_fin_liab_q3"] = v["residual_q3"] - v["lease_q3"]
    v["lease_q3_alt"] = v["residual_q3"] - v["other_fin_liab_25"]

    nb, payouts = inp.tx("q4_net_borrowings"), inp.tx("q4_payouts")
    other_inv = inp.tx("q4_other_investing")
    v["q4_fcfe"] = f["fcfe_q4"]
    v["q4_fcfe_pre_lease"] = f["fcfe_q4_pre_lease"]
    v["lease_principal_q4"] = f["lease_principal_q4"]
    v["lease_additions_q4"] = inp.tx("q4_lease_additions")
    v["lease_other_q4"] = inp.tx("q4_lease_other")
    v["lease_close"] = v["lease_q3"] + v["lease_additions_q4"] - v["lease_principal_q4"] + v["lease_other_q4"]
    v["lease_chg_q4"] = v["lease_close"] - v["lease_q3"]
    v["other_fin_liab_chg_q4"] = inp.tx("q4_other_fin_liab_change")
    v["other_fin_liab_close"] = v["other_fin_liab_q3"] + v["other_fin_liab_chg_q4"]

    lease_rollforward = pd.DataFrame([
        ("Opening lease liabilities, 31 Dec 2025", v["lease_liab_25"], ACTUAL, "Phase 2 dataset (A25 notes)"),
        ("Plus new leases and other movements, 9M 2026", v["lease_additions_9m"], ASSUMPTION, "Not disclosed; editable estimate"),
        ("Less principal repaid, 9M 2026", -v["lease_principal_9m"], ACTUAL, inp.source_of("lease_principal_9m26")),
        ("Lease liabilities, 30 Sep 2026", v["lease_q3"], q3_type,
         "Disclosed value" if disclosed is not None else "UNAVAILABLE: not disclosed at Q3; estimate, not a verified balance"),
        ("Plus new leases, Q4 2026E", v["lease_additions_q4"], ASSUMPTION, "Editable estimate"),
        ("Less principal repaid, Q4 2026E", -v["lease_principal_q4"], ASSUMPTION, "Editable; deducted inside Q4 FCFE"),
        ("Plus other movements, Q4 2026E", v["lease_other_q4"], ASSUMPTION, "Editable"),
        ("Lease liabilities, 31 Dec 2026 (PROJECTED, retained)", v["lease_close"], FORECAST, "Retained, not refinanced"),
    ], columns=["Step", "EUR m", "Type", "Source or basis"])

    loan_split = pd.DataFrame([
        ("Loan principal, 31 Dec 2025", v["principal_25"], inp.source_of("debt_principal_25"), ACTUAL),
        ("Repayments of borrowings, 9M 2026", v["repaid_9m"], inp.source_of("debt_repaid_9m26"), ACTUAL),
        ("Proceeds from borrowings, 9M 2026", v["raised_9m"], inp.source_of("debt_raised_9m26"), ACTUAL),
        ("Loan principal, 30 Sep 2026", v["principal_q3"], "Calculated from reported cash flows", DERIVED),
        ("Financial liabilities less loan principal (leases + accrued interest and other)", v["residual_q3"], "847.9 - 812.0; NOT a lease balance", DERIVED),
        ("  of which lease liabilities", v["lease_q3"], "Lease roll-forward" if disclosed is None else "Disclosed", q3_type),
        ("  of which accrued interest and other loan items", v["other_fin_liab_q3"], "Remainder", DERIVED),
        ("Same split at 31 Dec 2025: leases (audited)", v["lease_liab_25"], "A25 notes", ACTUAL),
        ("Same split at 31 Dec 2025: accrued interest and other", v["other_fin_liab_25"], "942.966 - 908.0 - 33.057", DERIVED),
        ("Check: loans carrying amount - nominal, 31 Dec 2025", g("loans_carrying_25") - v["principal_25"], "909.909 - 908.0 (A25 p.176)", ACTUAL),
        ("Fixed-rate Schuldschein and private placements after 2026 changes", v["fixed_rate_debt"], "315 - 193 + 125 + 30 (A25 p.46; Q3 p.7)", DERIVED),
    ], columns=["Item", "EUR m", "Source", "Type"])

    # --- roll-forward to closing (projection) -----------------------------------
    # Cash moves by FCFE (already after lease principal) and the financing items; the lease
    # liability moves by its own roll-forward. Lease principal therefore reduces cash once
    # (inside FCFE) and the liability once: its net effect on net debt is zero.
    v["principal_close"] = v["principal_q3"] + nb
    v["residual_close"] = v["lease_close"] + v["other_fin_liab_close"]
    v["cash_close"] = cash_q3 + v["q4_fcfe"] + nb - payouts - other_inv
    v["net_debt_close"] = v["principal_close"] + v["residual_close"] - v["cash_close"]
    v["net_debt_close_check"] = (v["net_debt_q3"] - v["q4_fcfe"] + payouts + other_inv
                                 + v["lease_chg_q4"] + v["other_fin_liab_chg_q4"])
    v["net_debt_q3_split"] = v["principal_q3"] + v["lease_q3"] + v["other_fin_liab_q3"] - cash_q3
    months = inp.tx("accrued_interest_months")
    v["accrued_interest_formula"] = v["principal_close"] * g("avg_rate_26") * months / 12
    # The non-lease remainder is the loans' carrying amount above nominal: accrued interest,
    # net of capitalised transaction costs (at 31 Dec 2025 exactly 909.909 - 908.0, A25 p.176).
    # It is split into one month of interest and the rest; each part is classified in S&U.
    v["loans_carrying_25"] = g("loans_carrying_25")
    v["loan_adj_25"] = v["loans_carrying_25"] - v["principal_25"]
    v["accrued_interest_1m"] = v["accrued_interest_formula"]
    v["loan_items_remainder"] = v["other_fin_liab_close"] - v["accrued_interest_1m"]
    v["loan_items_treatment"] = inp.tx("loan_items_remainder_treatment")
    v["accrued_interest"] = v["other_fin_liab_close"]        # total loan carrying-amount items at closing
    # other financial liabilities: outside the company's net debt definition (mainly the
    # Exoprise earn-out); held flat to closing and retained by the company
    v["other_fin_liab_outside_nd"] = g("other_fin_liab_c_q3")
    v["contingent_consideration_25"] = g("contingent_consideration_25")
    v["retained_leases"] = v["lease_close"]
    net_debt_bridge = pd.DataFrame([
        ("Net debt at 30 Sep 2026 (reported)", v["net_debt_q3"], ACTUAL, inp.source_of("net_debt_q3")),
        ("Less Q4 2026E FCFE before lease principal", -v["q4_fcfe_pre_lease"], FORECAST,
         "Q4 2025 FCFE 81.2 x Q4E / Q4 2025 adj. EBITDA, plus run-rate lease principal" + (", after haircut" if f["fcfe_q4_haircut"] else "")),
        ("Plus Q4 lease principal paid in cash (inside FCFE)", v["lease_principal_q4"], ASSUMPTION, "Cash out: raises net debt"),
        ("  = Q4 2026E FCFE, company definition (forecast)", -v["q4_fcfe"], FORECAST, "Not a reported figure"),
        ("Less Q4 lease principal: lease liability reduced", -v["lease_principal_q4"], ASSUMPTION, "Same payment, liability side: offsets the line above"),
        ("Plus Q4 new leases", v["lease_additions_q4"], ASSUMPTION, "Non-cash: raises lease liabilities"),
        ("Plus Q4 other lease movements", v["lease_other_q4"], ASSUMPTION, "Input"),
        ("Plus Q4 change in accrued interest and other loan items", v["other_fin_liab_chg_q4"], ASSUMPTION, "Input"),
        ("Plus Q4 shareholder payouts", payouts, ASSUMPTION, "Input"),
        ("Plus Q4 other investing outflows", other_inv, ASSUMPTION, "Input"),
        ("Net debt at 31 Dec 2026 (PROJECTED)", v["net_debt_close"], FORECAST, "Projection, not an actual"),
    ], columns=["Step", "EUR m", "Type", "Source or formula"])

    cash_mv = v["cash_close"] - cash_q3
    closing_recon = pd.DataFrame([
        ("Loan principal", v["principal_q3"], nb, 0.0, v["principal_close"], "Refinanced at closing"),
        ("Lease liabilities", v["lease_q3"], -v["lease_principal_q4"], v["lease_additions_q4"] + v["lease_other_q4"], v["lease_close"],
         "Retained; 30 Sep balance is an estimate" if disclosed is None else "Retained"),
        ("Accrued interest and other loan items", v["other_fin_liab_q3"], 0.0, v["other_fin_liab_chg_q4"], v["other_fin_liab_close"],
         "Settled at refinancing"),
        ("Financial liabilities", v["fin_liab_q3"], nb - v["lease_principal_q4"],
         v["lease_additions_q4"] + v["lease_other_q4"] + v["other_fin_liab_chg_q4"],
         v["principal_close"] + v["residual_close"], ""),
        ("Less cash", -cash_q3, -cash_mv, 0.0, -v["cash_close"], "FCFE + net borrowings - payouts - other investing"),
        ("Net debt", v["net_debt_q3_split"], nb - v["lease_principal_q4"] - cash_mv,
         v["lease_additions_q4"] + v["lease_other_q4"] + v["other_fin_liab_chg_q4"], v["net_debt_close"], "PROJECTED at 31 Dec"),
    ], columns=["Component", "30 Sep 2026", "Q4 cash movements", "Q4 non-cash movements", "31 Dec 2026E", "Treatment"])

    fcfe_view = pd.DataFrame([
        ("FCFE 9M 2026, company headline adjusted for 1E", g("fcfe_adj_9m26"), ACTUAL, inp.source_of("fcfe_adj_9m26")),
        ("FCFE 9M 2026, before adjustments (CFO - capex - lease principal - interest)", f["fcfe_9m"], DERIVED, "Q3 p.14 cash flow lines"),
        ("  of which lease principal", -v["lease_principal_9m"], ACTUAL, inp.source_of("lease_principal_9m26")),
        ("FCFE Q4 2025, before adjustments", g("fcfe_q4_25"), ACTUAL, inp.source_of("fcfe_q4_25")),
        ("FCFE Q4 2026E, scaled from Q4 2025 by adj. EBITDA", f["fcfe_q4_scaled"], FORECAST, "81.2 x Q4E adj. EBITDA / Q4 2025 adj. EBITDA"),
        ("  add back run-rate lease principal (13.177 / 3)", f["lease_principal_q4_runrate"], DERIVED, "Q3 p.14"),
        ("  haircut (downside input)", f["fcfe_q4_pre_lease"] - f["fcfe_q4_pre_lease_fcst"], ASSUMPTION, f"{f['fcfe_q4_haircut']:.0%}"),
        ("  less Q4 lease principal (input)", -f["lease_principal_q4"], ASSUMPTION, "Deducted once"),
        ("FCFE Q4 2026E used in the bridge (FORECAST)", f["fcfe_q4"], FORECAST, "Not a reported figure"),
    ], columns=["Line", "EUR m", "Type", "Source or basis"])
    # --- EV and multiples ---------------------------------------------------------
    v["ev"] = v["equity_value"] + v["psu_cash"] + v["net_debt_close"]
    adj, spon = f["adj_ebitda"], f["sponsor_ebitda"]
    v["ev_adj"] = v["ev"] / adj
    v["ev_sponsor"] = v["ev"] / spon
    v["ev_ltm"] = v["ev"] / f["ltm_pf_adj_ebitda_q3"]
    v["ev_pre_ifrs16"] = (v["ev"] - v["retained_leases"]) / (adj - f["lease_payments"])
    v["ltm_leverage_q3"] = v["net_debt_q3"] / f["ltm_pf_adj_ebitda_q3"]
    ev_bridge = pd.DataFrame([
        ("Equity purchase price", v["equity_value"], CALCULATED, "Fully diluted shares x offer price"),
        ("PSU cash settlement", v["psu_cash"], CALCULATED, "48,781 PSUs x offer price"),
        ("Loan principal at closing", v["principal_close"], FORECAST, "Net debt roll-forward"),
        ("Lease liabilities at closing (retained)", v["lease_close"], FORECAST, "Lease roll-forward"),
        ("Accrued interest and other loan items (settled)", v["other_fin_liab_close"], DERIVED, "Financial liabilities - principal - leases"),
        ("Less cash at closing", -v["cash_close"], FORECAST, "Net debt roll-forward"),
        ("Enterprise value", v["ev"], CALCULATED, "Equity + PSU + projected closing net debt (leases included)"),
    ], columns=["Line", "EUR m", "Type", "Basis"])
    multiples = pd.DataFrame([
        ("EV / FY2026E Company Adjusted EBITDA", v["ev_adj"], adj),
        ("EV / FY2026E Sponsor-underwritten EBITDA", v["ev_sponsor"], spon),
        ("EV / LTM Q3 2026 pro forma Company Adjusted EBITDA", v["ev_ltm"], f["ltm_pf_adj_ebitda_q3"]),
        ("Pre-IFRS 16 cross-check: (EV - leases) / (EBITDA - lease payments)", v["ev_pre_ifrs16"], adj - f["lease_payments"]),
    ], columns=["Multiple", "Value (x)", "EBITDA used (EUR m)"])

    # --- financing -------------------------------------------------------------------
    v["target_leverage"] = inp.fin("total_leverage")
    v["rcf_drawn"] = inp.fin("rcf_drawn")
    v["notes"] = inp.fin("notes_multiple") * adj
    v["tlb_multiple"] = v["target_leverage"] - inp.fin("notes_multiple") - v["rcf_drawn"] / adj
    v["tlb"] = v["tlb_multiple"] * adj
    v["rcf_commitment"] = inp.fin("rcf_commitment")
    v["new_debt"] = v["tlb"] + v["notes"] + v["rcf_drawn"]
    v["lev_adj"] = v["new_debt"] / adj
    v["lev_sponsor"] = v["new_debt"] / spon
    v["lev_incl_leases"] = (v["new_debt"] + v["retained_leases"]) / adj
    v["tlb_fee"] = v["tlb"] * inp.fin("tlb_fee")
    v["tlb_oid"] = v["tlb"] * inp.fin("tlb_oid")
    v["notes_fee"] = v["notes"] * inp.fin("notes_fee")
    v["notes_oid"] = v["notes"] * inp.fin("notes_oid")
    v["rcf_fee"] = v["rcf_commitment"] * inp.fin("rcf_fee")
    v["financing_fees"] = v["tlb_fee"] + v["tlb_oid"] + v["notes_fee"] + v["notes_oid"] + v["rcf_fee"]
    financing = pd.DataFrame([
        ("Term Loan B (balancing tranche)", v["tlb_multiple"], v["tlb"]),
        ("Senior secured notes", inp.fin("notes_multiple"), v["notes"]),
        ("Revolver drawn", v["rcf_drawn"] / adj, v["rcf_drawn"]),
        ("New funded debt", v["lev_adj"], v["new_debt"]),
    ], columns=["Tranche", "x Company Adjusted EBITDA", "EUR m"])
    terms = pd.DataFrame([
        ("Interest", f"EURIBOR {inp.fin('euribor'):.2%} (floor {inp.fin('tlb_floor'):.0%}) + {inp.fin('tlb_margin'):.2%}",
         f"Fixed {inp.fin('notes_coupon'):.2%}", f"EURIBOR + {inp.fin('rcf_margin'):.2%} when drawn"),
        ("Upfront fee", f"{inp.fin('tlb_fee'):.1%}", f"{inp.fin('notes_fee'):.1%}", f"{inp.fin('rcf_fee'):.1%} of commitment"),
        ("Original issue discount", f"{inp.fin('tlb_oid'):.1%}", f"{inp.fin('notes_oid'):.1%}", "None"),
        ("Mandatory amortisation", f"{inp.fin('tlb_amortisation'):.1%} a year", "None, bullet", "None"),
        ("Cash sweep", f"{inp.fin('cash_sweep'):.0%} of excess cash flow (25% below 3.5x, 0% below 3.0x)", "None", "Repaid first"),
        ("Commitment fee", "n/a", "n/a", f"{inp.fin('rcf_commitment_fee'):.0%} of margin on undrawn"),
        ("Maturity", f"{inp.fin('tlb_maturity_years'):.0f} years", f"{inp.fin('notes_maturity_years'):.0f} years, non-call 2",
         f"{inp.fin('rcf_maturity_years'):.0f} years"),
    ], columns=["Term (hypothetical)", "Term Loan B", "Senior secured notes", "Revolver"])

    checks = [
        ("Offer price = reference price x (1 + premium)", abs(v["offer_price"] - v["ref_price"] * (1 + v["premium"])) < 0.0005),
        ("Calculated basic shares within 1,000 of reported 157,795k (Q3 p.11)", abs(v["basic_q3_calc"] - v["basic_q3_reported"]) <= 1000),
        ("Diluted EPS denominator not used in the purchase price", v["fd_shares"] != v["diluted_eps_9m"]),
        ("Financial liabilities - cash = reported net debt (within 0.1)", abs(v["net_debt_q3_calc"] - v["net_debt_q3"]) <= 0.1),
        ("Closing net debt = 819.0 - Q4 FCFE + payouts + other investing + lease change + other change", abs(v["net_debt_close"] - v["net_debt_close_check"]) <= 0.1),
        ("Q3 split (loans + leases + other - cash) = reported net debt (within 0.1)", abs(v["net_debt_q3_split"] - v["net_debt_q3"]) <= 0.1),
        ("Lease roll-forward closes: opening + additions - principal + other = closing", abs(v["lease_q3"] + v["lease_additions_q4"] - v["lease_principal_q4"] + v["lease_other_q4"] - v["lease_close"]) < 1e-9),
        ("Lease principal counted once: it is in FCFE and in the liability, not again in cash", abs((v["cash_close"] - cash_q3) - (v["q4_fcfe"] + nb - payouts - other_inv)) < 1e-9),
        ("Retained leases are not negative", v["retained_leases"] >= 0),
        ("Accrued interest and other loan items are not negative", v["other_fin_liab_close"] >= 0),
        ("31 Dec 2025 non-lease remainder = loans carrying amount - nominal (A25 p.176)", abs(v["other_fin_liab_25"] - v["loan_adj_25"]) < 0.01),
        ("Equity + PSU + net debt = EV", abs(v["equity_value"] + v["psu_cash"] + v["net_debt_close"] - v["ev"]) < 1e-9),
        ("Company LTM leverage reproduces reported 2.5x (Q3 p.7)", abs(round(v["ltm_leverage_q3"], 1) - g("net_leverage_q3")) < 1e-9),
        ("New funded debt = case leverage x Company Adjusted EBITDA", abs(v["lev_adj"] - v["target_leverage"]) < 1e-9),
    ]
    return Transaction(values=v, share_bridge=share_bridge, net_debt_q3=net_debt_q3, loan_split=loan_split,
                       net_debt_bridge=net_debt_bridge, lease_rollforward=lease_rollforward,
                       lease_history=lease_history, closing_recon=closing_recon, fcfe_view=fcfe_view, ev_bridge=ev_bridge, multiples=multiples,
                       financing=financing, terms=terms, checks=checks)


def _peek_sourced(inp: Inputs, key: str):
    """A sourced value if one is disclosed or supplied as an override, else None.
    Does not record the id as missing: an undisclosed balance is replaced by a labelled estimate."""
    import math
    if ("sourced", key) in inp.overrides:
        val = float(inp.overrides[("sourced", key)])
        return None if math.isnan(val) else val
    hit = inp.sourced[inp.sourced["id"] == key]
    if hit.empty or pd.isna(hit["value_num"].iloc[0]):
        return None
    return float(hit["value_num"].iloc[0])


# Backwards-compatible helpers kept from the Phase 1 interface
def entry_valuation(offer_price_per_share, diluted_shares, net_debt):
    """Equity value, enterprise value (EUR m) for a price, a share count and net debt."""
    equity = offer_price_per_share * diluted_shares / 1e6
    return {"equity_value": equity, "enterprise_value": equity + net_debt}
