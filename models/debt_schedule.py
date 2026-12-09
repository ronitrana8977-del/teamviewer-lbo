"""Five-year debt schedule: FY2027E-FY2031E, tranche by tranche.

Rules (all hypothetical, all editable in data/assumptions/financing.csv):

* Interest is charged on OPENING balances. There is no circular reference: each year's
  interest is known before that year's cash flow is computed.
* Term Loan B: floating (EURIBOR, floored, + margin); mandatory amortisation of a share
  of the ORIGINAL principal each year; optional excess cash flow sweep with a leverage
  grid (full sweep above the high step, the middle rate between steps, none below the
  low step), tested on opening net leverage over prior-year Company Adjusted EBITDA.
* Senior secured notes: fixed coupon, bullet, no repayment during the hold.
* Voluntary prepayment (switchable): after the sweep, any cash above the minimum
  prepays the TLB at par.
* Revolver: drawn only to keep cash at the minimum; repaid first from any surplus;
  commitment fee on the undrawn amount.
* Upfront fees and OID are paid at closing (Sources & Uses) and amortised straight
  line over each tranche's maturity as NON-CASH interest; the cash flow never deducts
  them again.
* Leases are NOT funded acquisition debt. They stay outside this schedule; lease
  payments are already inside unlevered FCF, and the retained lease liability is
  carried separately (growing with lease inflation: new leases replace those repaid)
  so it can be included in net debt on the same basis as at entry.
* Taxes: the operating model's unlevered taxes, less the tax shield on interest.
  Deductible interest (cash + non-cash, net of interest income) is capped at a share of
  IFRS EBITDA (simplified German interest barrier; no carry-forward).
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from models.inputs import HOLD_YEARS, Inputs

ENTRY = "FY2026E"


@dataclass
class DebtSchedule:
    values: dict            # {line: {year: value}}; FY2026E column = closing position
    table: pd.DataFrame     # display table, one row per line
    checks: list
    flags: list


LINES = {
    # cash flow waterfall
    "ufcf": "Unlevered free cash flow (after lease payments)",
    "tax_shield": "Tax shield on interest",
    "cash_interest": "Cash interest, net of interest income",
    "levered_fcf": "Levered free cash flow before debt repayment",
    "mandatory": "TLB mandatory amortisation",
    "cf_after_mandatory": "Cash flow after mandatory debt service",
    "rcf_draw": "Revolver drawn",
    "rcf_repay": "Revolver repaid",
    "sweep": "TLB prepayment: sweep + voluntary",
    "voluntary": "  of which voluntary prepayment",
    "total_repayment": "Total debt repayment (net of revolver draws)",
    "cash_open": "Cash, opening",
    "cash_close": "Cash, closing",
    # tranches
    "tlb_open": "Term Loan B, opening", "tlb_close": "Term Loan B, closing",
    "notes_open": "Senior secured notes, opening", "notes_close": "Senior secured notes, closing",
    "rcf_open": "Revolver drawn, opening", "rcf_close": "Revolver drawn, closing",
    "debt_close": "Total funded debt, closing",
    # interest
    "tlb_rate": "TLB all-in rate", "tlb_interest": "TLB interest",
    "notes_interest": "Notes interest", "rcf_interest": "Revolver interest and commitment fee",
    "cash_income": "Interest income on cash",
    "fee_amort": "Amortisation of fees and OID (non-cash)",
    "pl_interest": "Net interest expense in P&L",
    "deductible": "Deductible interest (after cap)",
    "unamortised": "Unamortised fees and OID, closing",
    # credit statistics
    "lease": "Lease liabilities (retained, outside funded debt)",
    "net_debt": "Net debt incl. leases",
    "net_funded_debt": "Net funded debt (excl. leases)",
    "adj_ebitda": "Company Adjusted EBITDA",
    "sponsor_ebitda": "Sponsor-underwritten EBITDA",
    "lev_total": "Net leverage incl. leases (x Company Adjusted EBITDA)",
    "lev_funded": "Net funded leverage (x Company Adjusted EBITDA)",
    "lev_sponsor": "Net funded leverage (x Sponsor-underwritten EBITDA)",
    "coverage": "Interest cover (Company Adjusted EBITDA / cash interest)",
    "sweep_pct": "Sweep percentage applied",
    "cum_paydown": "Cumulative funded debt repaid",
}


def build(inp: Inputs, proj, tx, su) -> DebtSchedule:
    p, t, s = proj.values, tx.values, su.values
    nan = float("nan")
    cols = (ENTRY,) + HOLD_YEARS
    v = {k: {c: nan for c in cols} for k in LINES}
    f = inp.fin
    base_rate = max(f("euribor"), f("tlb_floor"))
    tlb_rate = base_rate + f("tlb_margin")
    rcf_rate = f("euribor") + f("rcf_margin")
    commit_fee = f("rcf_margin") * f("rcf_commitment_fee")
    commitment = t["rcf_commitment"]
    tax_rate = inp.op("tax_rate")
    cap = inp.tx("interest_cap_pct")
    min_cash = s["min_cash"]
    infl = inp.op("lease_inflation")
    sweep_on = f("cash_sweep_on") >= 0.5
    voluntary = f("voluntary_prepay") >= 0.5

    fee_tlb = t["tlb_fee"] + t["tlb_oid"]
    fee_notes = t["notes_fee"] + t["notes_oid"]
    fee_rcf = t["rcf_fee"]
    amort_per_year = (fee_tlb / f("tlb_maturity_years") + fee_notes / f("notes_maturity_years")
                      + fee_rcf / f("rcf_maturity_years"))
    unamortised = fee_tlb + fee_notes + fee_rcf

    # closing position (FY2026E column)
    e = ENTRY
    v["tlb_close"][e] = t["tlb"]
    v["notes_close"][e] = t["notes"]
    v["rcf_close"][e] = t["rcf_drawn"]
    v["cash_close"][e] = s["cash_close"] - s["cash_used"] + s["cash_topup"]
    v["lease"][e] = t["lease_close"]
    v["unamortised"][e] = unamortised
    v["cum_paydown"][e] = 0.0
    v["adj_ebitda"][e] = p["adj_ebitda"][e]
    v["sponsor_ebitda"][e] = p["sponsor_ebitda"][e]

    mandatory_amt = t["tlb"] * f("tlb_amortisation")
    prev = e
    flags = []
    for y in HOLD_YEARS:
        tlb0, notes0, rcf0, cash0 = v["tlb_close"][prev], v["notes_close"][prev], v["rcf_close"][prev], v["cash_close"][prev]
        v["tlb_open"][y], v["notes_open"][y], v["rcf_open"][y], v["cash_open"][y] = tlb0, notes0, rcf0, cash0
        # interest on opening balances
        v["tlb_rate"][y] = tlb_rate
        v["tlb_interest"][y] = tlb0 * tlb_rate
        v["notes_interest"][y] = notes0 * f("notes_coupon")
        v["rcf_interest"][y] = rcf0 * rcf_rate + max(0.0, commitment - rcf0) * commit_fee
        v["cash_income"][y] = cash0 * f("cash_interest_rate")
        v["cash_interest"][y] = v["tlb_interest"][y] + v["notes_interest"][y] + v["rcf_interest"][y] - v["cash_income"][y]
        fee_amort = min(amort_per_year, v["unamortised"][prev])
        v["fee_amort"][y] = fee_amort
        v["unamortised"][y] = v["unamortised"][prev] - fee_amort
        v["pl_interest"][y] = v["cash_interest"][y] + fee_amort
        # tax shield: unlevered tax base less capped deductible interest
        v["deductible"][y] = max(0.0, min(v["pl_interest"][y], cap * p["ebitda"][y]))
        base = p["tax_base"][y]
        v["tax_shield"][y] = tax_rate * (max(0.0, base) - max(0.0, base - v["deductible"][y]))
        v["ufcf"][y] = p["ufcf"][y]
        v["levered_fcf"][y] = v["ufcf"][y] + v["tax_shield"][y] - v["cash_interest"][y]
        # mandatory amortisation
        mand = min(mandatory_amt, tlb0)
        v["mandatory"][y] = mand
        cfam = v["levered_fcf"][y] - mand
        v["cf_after_mandatory"][y] = cfam
        avail = cash0 + cfam - min_cash
        draw = repay = sweep = 0.0
        if avail < 0:
            draw = min(-avail, commitment - rcf0)
            if draw < -avail - 1e-9:
                flags.append((y, f"{y}: cash falls below the minimum even with the revolver fully drawn"))
        else:
            repay = min(avail, rcf0)
            avail -= repay
            lev_open = (tlb0 + notes0 + rcf0 - cash0) / v["adj_ebitda"][prev]
            if lev_open > f("sweep_step_high"):
                pct = f("cash_sweep")
            elif lev_open > f("sweep_step_low"):
                pct = f("sweep_mid")
            else:
                pct = 0.0
            pct = pct if sweep_on else 0.0
            v["sweep_pct"][y] = pct
            sweep = min(pct * max(0.0, cfam - repay), avail, tlb0 - mand)
            if voluntary:
                v["voluntary"][y] = min(avail - sweep, tlb0 - mand - sweep)
                sweep += v["voluntary"][y]
        if pd.isna(v["sweep_pct"][y]):
            v["sweep_pct"][y] = 0.0
        if pd.isna(v["voluntary"][y]):
            v["voluntary"][y] = 0.0
        v["rcf_draw"][y], v["rcf_repay"][y], v["sweep"][y] = draw, repay, sweep
        v["tlb_close"][y] = tlb0 - mand - sweep
        v["notes_close"][y] = notes0
        v["rcf_close"][y] = rcf0 + draw - repay
        v["cash_close"][y] = cash0 + cfam + draw - repay - sweep
        v["total_repayment"][y] = mand + sweep + repay - draw
        v["lease"][y] = v["lease"][prev] * (1 + infl)
        v["adj_ebitda"][y] = p["adj_ebitda"][y]
        v["sponsor_ebitda"][y] = p["sponsor_ebitda"][y]
        v["cum_paydown"][y] = v["cum_paydown"][prev] + v["total_repayment"][y]
        v["coverage"][y] = v["adj_ebitda"][y] / v["cash_interest"][y] if v["cash_interest"][y] else nan
        prev = y

    for c in cols:
        v["debt_close"][c] = v["tlb_close"][c] + v["notes_close"][c] + v["rcf_close"][c]
        v["net_funded_debt"][c] = v["debt_close"][c] - v["cash_close"][c]
        v["net_debt"][c] = v["net_funded_debt"][c] + v["lease"][c]
        v["lev_total"][c] = v["net_debt"][c] / v["adj_ebitda"][c]
        v["lev_funded"][c] = v["net_funded_debt"][c] / v["adj_ebitda"][c]
        v["lev_sponsor"][c] = v["net_funded_debt"][c] / v["sponsor_ebitda"][c]

    rows = []
    for key, label in LINES.items():
        row = {"key": key, "Line item": label}
        row.update({c: v[key][c] for c in cols})
        rows.append(row)
    table = pd.DataFrame(rows)

    tol = 1e-6
    checks = [("Closing funded debt = Sources & Uses new debt", abs(v["debt_close"][e] - t["new_debt"]) < tol),
              ("Opening cash after closing = minimum cash (Sources & Uses)", abs(v["cash_close"][e] - min_cash) < 0.01)]
    for y in HOLD_YEARS:
        i = HOLD_YEARS.index(y)
        p_ = cols[i]
        checks += [
            (f"{y}: TLB opening - mandatory - sweep = closing",
             abs(v["tlb_open"][y] - v["mandatory"][y] - v["sweep"][y] - v["tlb_close"][y]) < tol),
            (f"{y}: opening balance = prior closing (all tranches and cash)",
             all(abs(v[a][y] - v[b][p_]) < tol for a, b in (("tlb_open", "tlb_close"), ("notes_open", "notes_close"),
                                                              ("rcf_open", "rcf_close"), ("cash_open", "cash_close")))),
            (f"{y}: cash roll-forward (opening + levered FCF - repayments = closing)",
             abs(v["cash_open"][y] + v["levered_fcf"][y] - v["total_repayment"][y] - v["cash_close"][y]) < tol),
            (f"{y}: cash at or above the minimum", v["cash_close"][y] >= min_cash - 0.01),
            (f"{y}: no negative balances", min(v["tlb_close"][y], v["notes_close"][y], v["rcf_close"][y]) >= -tol),
            (f"{y}: revolver within commitment", v["rcf_close"][y] <= commitment + tol),
            (f"{y}: interest on opening balances",
             abs(v["tlb_interest"][y] - v["tlb_open"][y] * tlb_rate) < tol and abs(v["notes_interest"][y] - v["notes_open"][y] * f("notes_coupon")) < tol),
            (f"{y}: fees and OID amortised as non-cash only (not in cash interest)",
             abs(v["pl_interest"][y] - v["cash_interest"][y] - v["fee_amort"][y]) < tol),
        ]
    checks.append(("Notes are bullet: no repayment during the hold", abs(v["notes_close"][HOLD_YEARS[-1]] - t["notes"]) < tol))
    checks.append(("Leases are never in funded debt or repaid from the sweep",
                   all(abs(v["debt_close"][c] - v["tlb_close"][c] - v["notes_close"][c] - v["rcf_close"][c]) < tol for c in cols)))
    return DebtSchedule(values=v, table=table, checks=checks, flags=flags)
