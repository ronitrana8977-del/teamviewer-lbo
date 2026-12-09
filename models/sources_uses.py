"""Sources & Uses at closing (31 Dec 2026) and its independent validations.

Sponsor equity is the balancing source. Every other line is calculated from the
transaction layer, and the eight validations below are computed from the components
themselves, so a broken input fails a check rather than being absorbed by the plug.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from models.inputs import Inputs
from models.transaction_model import Transaction

TOL = 0.005  # EUR m

REFINANCED, SETTLED, RETAINED, EXCLUDED, UNRESOLVED = "Refinanced", "Settled at closing", "Retained", "Excluded", "Unresolved"
TREATMENT_CODES = {1: SETTLED, 2: RETAINED, 3: EXCLUDED, 0: UNRESOLVED}
ACCRUED_LINE = "Accrued interest on refinanced loans (one month)"
REMAINDER_LINE = "Other carrying-amount items on refinanced loans, settled"


@dataclass
class SourcesUses:
    values: dict
    uses: pd.DataFrame
    sources: pd.DataFrame
    validations: pd.DataFrame
    warnings: list
    register: pd.DataFrame = None
    pro_forma: pd.DataFrame = None


def build(inp: Inputs, tx: Transaction) -> SourcesUses:
    t = tx.values
    v: dict = {}
    min_cash = inp.tx("min_cash")
    v["min_cash"] = min_cash
    v["cash_close"] = t["cash_close"]
    v["cash_used"] = max(0.0, t["cash_close"] - min_cash)
    v["cash_topup"] = max(0.0, min_cash - t["cash_close"])
    v["transaction_costs"] = inp.tx("transaction_cost_pct") * t["ev"]
    v["break_costs"] = inp.tx("break_cost_pct") * t["fixed_rate_debt"]

    code = t["loan_items_treatment"]
    treatment = TREATMENT_CODES.get(int(code) if code == code else 0, UNRESOLVED)
    settle_rem = treatment == SETTLED
    uses = [
        ("Purchase of equity", t["equity_value"], "Fully diluted shares x offer price"),
        ("Cash settlement of PSUs", t["psu_cash"], "Pending PSUs x offer price"),
        ("Refinancing of existing loans (principal)", t["principal_close"], "Projected loan principal at closing"),
        (ACCRUED_LINE, t["accrued_interest_1m"], "Principal x average rate (~4%, Q3 p.7) x months / 12"),
        (REMAINDER_LINE, t["loan_items_remainder"] if settle_rem else None, "Loan carrying amount above nominal, less the line above (derived)"),
        ("Break costs", v["break_costs"], "Rate x fixed-rate Schuldschein and private placements"),
        ("Transaction costs", v["transaction_costs"], "Rate x enterprise value"),
        ("Financing fees and OID", t["financing_fees"], "Upfront fees + OID + revolver fee"),
        ("Cash to balance sheet", v["cash_topup"], "max(0, minimum cash - cash at closing)"),
    ]
    sources = [
        ("Term Loan B (face value)", t["tlb"], "TLB multiple x FY2026E Company Adjusted EBITDA"),
        ("Senior secured notes", t["notes"], "Notes multiple x FY2026E Company Adjusted EBITDA"),
        ("Revolver drawn", t["rcf_drawn"], "Input"),
        ("Existing cash used", v["cash_used"], "max(0, cash at closing - minimum cash)"),
    ]
    uses = [u for u in uses if u[1] is not None]
    v["total_uses"] = sum(x[1] for x in uses)
    non_equity = sum(x[1] for x in sources)
    register = _liability_register(t, treatment, uses)
    v["unresolved"] = list(register.loc[register["Classification"] == UNRESOLVED, "Item"])
    # Sponsor equity balances the table only when every debt-like liability is classified
    v["sponsor_equity"] = v["total_uses"] - non_equity if not v["unresolved"] else float("nan")
    sources.append(("Sponsor equity (balancing)", v["sponsor_equity"],
                    "Total uses - all other sources" if not v["unresolved"] else "NOT DETERMINED: unresolved liability classification"))
    v["total_sources"] = sum(x[1] for x in sources)
    v["equity_share"] = v["sponsor_equity"] / v["total_sources"]
    v["debt_share"] = (t["tlb"] + t["notes"] + t["rcf_drawn"]) / v["total_sources"]
    v["cash_share"] = v["cash_used"] / v["total_sources"]

    def frame(items, total_label, total):
        df = pd.DataFrame(items, columns=["Line", "EUR m", "Calculation"])
        df["% of total"] = df["EUR m"] / total
        df.loc[len(df)] = [total_label, total, "", 1.0]
        return df

    # --- validations, each from components (not from the plug) -------------------
    uses_sum = sum(x[1] for x in uses)
    sources_sum = t["tlb"] + t["notes"] + t["rcf_drawn"] + v["cash_used"] + v["sponsor_equity"]
    cash_after = t["cash_close"] - v["cash_used"] + v["cash_topup"]
    refi_ok = (abs(t["principal_close"] - (t["principal_25"] + t["repaid_9m"] + t["raised_9m"] + inp.tx("q4_net_borrowings"))) < TOL
               and abs(t["principal_close"] + t["residual_close"] - t["cash_close"] - t["net_debt_close"]) < TOL)
    fee_ok = all([
        abs(t["tlb_fee"] - t["tlb"] * inp.fin("tlb_fee")) < TOL,
        abs(t["tlb_oid"] - t["tlb"] * inp.fin("tlb_oid")) < TOL,
        abs(t["notes_fee"] - t["notes"] * inp.fin("notes_fee")) < TOL,
        abs(t["rcf_fee"] - t["rcf_commitment"] * inp.fin("rcf_fee")) < TOL,
        abs(v["transaction_costs"] - inp.tx("transaction_cost_pct") * t["ev"]) < TOL,
        (t["tlb"] <= 0 or t["tlb_fee"] > 0) and (t["ev"] <= 0 or v["transaction_costs"] > 0),
    ])
    lease_line_names = [x[0].lower() for x in uses + sources]
    lease_ok = (not any("lease" in n for n in lease_line_names)
                and t["retained_leases"] >= 0
                and abs(t["residual_close"] - t["accrued_interest"] - t["retained_leases"]) < TOL)
    complete_ok, complete_detail = _completeness_check(t, register, uses, v)
    validations = [
        ("1", "Sources equal uses", abs(uses_sum - sources_sum) < TOL, f"Uses {uses_sum:,.2f} vs sources {sources_sum:,.2f}"),
        ("2", "Sponsor equity is positive", v["sponsor_equity"] > 0, f"Sponsor equity {v['sponsor_equity']:,.1f} ({v['equity_share']:.1%} of sources)"),
        ("3", "Cash is not double-counted", (v["cash_used"] == 0 or v["cash_topup"] == 0) and abs(cash_after - min_cash) < TOL,
         f"Cash at closing {t['cash_close']:,.1f}; used {v['cash_used']:,.1f}; topped up {v['cash_topup']:,.1f}; after closing {cash_after:,.1f}; the same cash is deducted in EV"),
        ("4", "Refinanced debt is correctly identified", refi_ok,
         f"Refinanced principal {t['principal_close']:,.1f} = 908.0 - 481.0 + 385.0 + Q4 net borrowings; no lease liability; accrued interest and other loan items settled from the derived remainder"),
        ("5", "Transaction and financing fees are included", fee_ok,
         f"Financing fees {t['financing_fees']:,.1f}; transaction costs {v['transaction_costs']:,.1f}; each recomputed as rate x base"),
        ("6", "Leases are treated consistently", lease_ok,
         f"Retained leases {t['retained_leases']:,.1f}: in net debt and EV, in no source or use; multiples on IFRS 16 EBITDA"),
        ("7", "EV ties out", abs(t["equity_value"] + t["psu_cash"] + t["net_debt_close"] - t["ev"]) < TOL,
         f"{t['equity_value']:,.1f} + {t['psu_cash']:,.1f} + {t['net_debt_close']:,.1f} = {t['ev']:,.1f}"),
        ("8", "Shares tie out", abs(t["basic_q3_calc"] - t["basic_q3_reported"]) <= 1000 and t["fd_shares"] != t["diluted_eps_9m"],
         f"Calculated basic {t['basic_q3_calc']:,.0f} vs reported {t['basic_q3_reported']:,.0f}; diluted EPS count not used"),
    ]
    validations.append(("9", "Every debt-like liability is refinanced, settled, retained or excluded, once", complete_ok, complete_detail))
    vdf = pd.DataFrame(validations, columns=["#", "Validation", "Pass", "Detail"])

    warnings = []
    warn_pct = inp.tx("equity_warning_pct")
    if v["unresolved"]:
        warnings.append(("error", "Unresolved liability", "Sources & Uses is not balanced: the classification of "
                         + "; ".join(v["unresolved"]) + " is unresolved, so sponsor equity is not determined."))
    elif not v["sponsor_equity"] > 0:
        warnings.append(("error", "Equity not positive", "Sponsor equity is zero or negative: debt and cash exceed the uses. The case is not fundable as structured."))
    elif v["equity_share"] < warn_pct:
        warnings.append(("warning", f"Equity below {warn_pct:.0%}", f"Aggressive leverage: sponsor equity is {v['equity_share']:.1%} of sources, below the {warn_pct:.0%} threshold."))
    if t["lev_adj"] >= 5.0 - 1e-9:
        warnings.append(("warning", "Leverage 5.0x or more", f"Opening leverage of {t['lev_adj']:.2f}x Company Adjusted EBITDA ({t['lev_sponsor']:.2f}x Sponsor-underwritten) is aggressive for a business with declining SMB revenue."))
    elif t["lev_adj"] >= 4.5 - 1e-9:
        warnings.append(("info", "Elevated leverage", f"Elevated leverage: {t['lev_adj']:.2f}x Company Adjusted EBITDA ({t['lev_sponsor']:.2f}x Sponsor-underwritten)."))

    pro_forma = _pro_forma_opening(t, v, treatment)
    v["net_debt_pro_forma"] = pro_forma.set_index("Line").loc["Net debt (company definition)", "Pro forma opening"]
    return SourcesUses(values=v, uses=frame(uses, "Total uses", v["total_uses"]),
                       sources=frame(sources, "Total sources", v["total_sources"]),
                       validations=vdf, warnings=warnings, register=register, pro_forma=pro_forma)


def _liability_register(t: dict, treatment: str, uses: list) -> pd.DataFrame:
    """Every debt-like liability at closing, with one classification each."""
    rem_where = {SETTLED: REMAINDER_LINE, RETAINED: "Pro forma opening balance sheet",
                 EXCLUDED: "Neither: non-cash write-off on refinancing", UNRESOLVED: "UNRESOLVED"}[treatment]
    rem_reason = {
        SETTLED: "Loans are repaid in full at closing, so their whole carrying amount is extinguished. At 31 Dec 2025 this line was "
                 "exactly the loans' carrying amount above nominal (909.9 - 908.0, A25 p.176): accrued interest (payment dates 1-12 "
                 "months, A25 p.177) net of capitalised transaction costs. Composition at Q3 not disclosed.",
        RETAINED: "Input: treated as a liability that survives closing.",
        EXCLUDED: "Input: treated as capitalised transaction costs and timing items written off without cash on refinancing.",
        UNRESOLVED: "Input: classification left open; Sources & Uses is not balanced.",
    }[treatment]
    rows = [
        ("Existing loan principal", t["principal_close"], REFINANCED, True, "Refinancing of existing loans (principal)",
         "908.0 - 481.0 + 385.0 + Q4 net borrowings; all instruments repaid (prepayable or broken, A25 p.177)"),
        ("Accrued interest on refinanced loans (one month)", t["accrued_interest_1m"], SETTLED, True, ACCRUED_LINE,
         "Part of the loans' carrying amount; paid to lenders with the principal"),
        ("Other loan carrying-amount items (above one month's interest)", t["loan_items_remainder"], treatment, True, rem_where,
         rem_reason),
        ("Lease liabilities", t["lease_close"], RETAINED, True, "Pro forma opening balance sheet",
         "Leases stay with the company; in net debt and EV, in no source or use. 30 Sep balance is an estimate"),
        ("Other financial liabilities (mainly Exoprise earn-out)", t["other_fin_liab_outside_nd"], RETAINED, False,
         "Pro forma opening balance sheet",
         "Outside the company's net debt definition (Q3 p.13; earn-out 10.7 at 31 Dec 2025, A25 p.184); paid by the company when due. Held flat in Q4"),
        ("Cash-settled PSUs", t["psu_cash"], SETTLED, False, "Cash settlement of PSUs", "Pending PSUs x offer price, paid at closing"),
        ("Interest rate derivatives on refinanced loans", float("nan"), EXCLUDED, False, "Neither: not quantified",
         "Fair value not disclosed at Q3; the positive hedge reserve (4.5, Q3 p.13) points to a net asset, not a liability. Close-out not modelled"),
    ]
    return pd.DataFrame(rows, columns=["Item", "EUR m", "Classification", "In company net debt", "Where it goes", "Basis"])


def _completeness_check(t: dict, register: pd.DataFrame, uses: list, v: dict):
    """Independent of the register's own arithmetic: rebuilds the expected totals from the
    transaction roll-forward and the S&U lines and compares them item by item."""
    problems = []
    if (register["Classification"] == UNRESOLVED).any():
        problems.append("unresolved: " + "; ".join(register.loc[register["Classification"] == UNRESOLVED, "Item"]))
    if not register["Classification"].isin([REFINANCED, SETTLED, RETAINED, EXCLUDED, UNRESOLVED]).all():
        problems.append("unknown classification")
    if register["Item"].duplicated().any():
        problems.append("an item appears twice")
    nd = register[register["In company net debt"]]
    fin_liab_close = t["principal_close"] + t["lease_close"] + t["other_fin_liab_close"]
    if abs(nd["EUR m"].sum() - fin_liab_close) > TOL:
        problems.append(f"net-debt items {nd['EUR m'].sum():.2f} vs financial liabilities {fin_liab_close:.2f}")
    if abs(fin_liab_close - t["cash_close"] - t["net_debt_close"]) > TOL:
        problems.append("financial liabilities - cash does not equal closing net debt")
    use_amt = {name: amt for name, amt, _ in uses}
    for _, r in register.iterrows():
        in_uses = r["Where it goes"] in use_amt
        if r["Classification"] in (REFINANCED, SETTLED):
            if not in_uses or abs(use_amt[r["Where it goes"]] - r["EUR m"]) > TOL:
                problems.append(f"{r['Item']} not matched by a use")
        elif in_uses:
            problems.append(f"{r['Item']} is {r['Classification'].lower()} but also a use (double count)")
        if r["Classification"] == EXCLUDED and not str(r["Basis"]).strip():
            problems.append(f"{r['Item']} excluded without a reason")
    liability_uses = [n for n in use_amt if n in set(register["Where it goes"])]
    if len(liability_uses) != len(set(liability_uses)):
        problems.append("a use is claimed by two liabilities")
    paid = register[register["Classification"].isin([REFINANCED, SETTLED])]["EUR m"].sum()
    detail = (f"{len(register)} items; refinanced or settled {paid:,.1f} (all matched to uses); retained "
              f"{register.loc[register['Classification'] == RETAINED, 'EUR m'].sum():,.1f}; excluded "
              f"{int((register['Classification'] == EXCLUDED).sum())} with reasons; net-debt items = financial liabilities {fin_liab_close:,.1f}")
    return (not problems), ("; ".join(problems) if problems else detail)


def _pro_forma_opening(t: dict, v: dict, treatment: str) -> pd.DataFrame:
    """Pro forma opening balance sheet at closing: financing and debt-like items only (the
    operating balance sheet is unchanged by the transaction and is not projected in M1)."""
    rem = t["loan_items_remainder"]
    rem_out = -rem if treatment in (SETTLED, EXCLUDED) else 0.0
    rows = [
        ("Cash and cash equivalents", t["cash_close"], -v["cash_used"] + v["cash_topup"], 0.0),
        ("Existing loan principal", t["principal_close"], -t["principal_close"], 0.0),
        ("Accrued interest on refinanced loans (one month)", t["accrued_interest_1m"], -t["accrued_interest_1m"], 0.0),
        ("Other loan carrying-amount items", rem, rem_out, 0.0),
        ("Term Loan B (face value)", 0.0, 0.0, t["tlb"]),
        ("Senior secured notes", 0.0, 0.0, t["notes"]),
        ("Revolver drawn", 0.0, 0.0, t["rcf_drawn"]),
        ("Lease liabilities (retained)", t["lease_close"], 0.0, 0.0),
    ]
    df = pd.DataFrame(rows, columns=["Line", "Pre-close 31 Dec 2026E", "Refinanced or settled", "New financing"])
    df["Pro forma opening"] = df["Pre-close 31 Dec 2026E"] + df["Refinanced or settled"] + df["New financing"]
    debt = df.iloc[1:].sum(numeric_only=True)
    cash = df.iloc[0]
    total = pd.DataFrame([["Financial liabilities", *debt.values]], columns=df.columns)
    nd = pd.DataFrame([["Net debt (company definition)", *(debt.values - cash.iloc[1:].values)]], columns=df.columns)
    ofl = t["other_fin_liab_outside_nd"]
    other = pd.DataFrame([["Other financial liabilities, outside net debt (retained)", ofl, 0.0, 0.0, ofl]], columns=df.columns)
    psu = pd.DataFrame([["Cash-settled PSUs (closing obligation)", t["psu_cash"], -t["psu_cash"], 0.0, 0.0]], columns=df.columns)
    all_dl = pd.DataFrame([["Net debt and other debt-like items",
                            *(nd.iloc[0, 1:].values + other.iloc[0, 1:].values + psu.iloc[0, 1:].values)]], columns=df.columns)
    return pd.concat([df, total, nd, other, psu, all_dl], ignore_index=True)

