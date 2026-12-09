"""Milestone 1 pages: Operating Model, Transaction Assumptions, Sources & Uses.

Every figure comes from the shared model run (components.model_state.current_result).
Each table carries a Type column so actual results, company guidance, forecasts,
derived figures and hypothetical assumptions are never confused.
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components import model_state as ms
from components.charts import SERIES, apply_layout
from components.tables import kpi_card
from models.inputs import FINANCING_CASES, HOLD_YEARS, SCENARIOS, load_sourced
from models.operating_model import COLUMNS
from models.transaction_model import COVENANT_NOTE
from utils.formatting import MISSING

TYPE_LEGEND = {
    "Actual": "Company-reported (audited annual report or unaudited quarterly statement), with page reference",
    "Guidance": "Company-stated outlook (FY2026 guidance, expected FX impact)",
    "Forecast": "Calculated projection from the model",
    "Derived": "Calculated directly from reported figures where the company does not disclose the line",
    "Assumption": "Hypothetical and editable",
    "Estimate": "Stands in for a balance the company does not disclose (UNAVAILABLE); editable through its assumptions, never a verified figure",
    "Calculated": "Arithmetic on the lines above",
}


def _num(v, dec=1) -> str:
    if v is None or pd.isna(v):
        return MISSING
    body = f"{abs(v):,.{dec}f}"
    return f"({body})" if v < 0 else body


def _pct(v, dec=1) -> str:
    return MISSING if v is None or pd.isna(v) else f"{v * 100:.{dec}f}%"


def _x(v, dec=2) -> str:
    return MISSING if v is None or pd.isna(v) else f"{v:.{dec}f}x"


def _h(rows: int) -> int:
    return 38 + 35 * rows


def _table(df: pd.DataFrame) -> None:
    st.dataframe(df, hide_index=True, width="stretch", height=_h(len(df)))


def _type_note() -> None:
    with st.expander("What the Type column means"):
        st.markdown("\n".join(f"- **{k}**: {v}" for k, v in TYPE_LEGEND.items()))


def _missing_banner(res) -> None:
    if res.missing:
        st.error("Missing input data: " + ", ".join(res.missing)
                 + ". Dependent figures show as — and the related checks fail. Nothing has been filled with an estimate.")


def _checks(items) -> pd.DataFrame:
    return pd.DataFrame([(n, "Pass" if ok else "FAIL") for n, ok in items], columns=["Check", "Result"])


def _fmt_steps(df: pd.DataFrame, value_col: str = "Value") -> pd.DataFrame:
    out = df.copy()
    vals = []
    for step, v in zip(out.iloc[:, 0], out[value_col]):
        s = str(step).lower()
        is_ratio = (abs(v) < 1 and ("growth" in s or "margin" in s or "pp" in s)) if not pd.isna(v) else False
        vals.append(_pct(v) if is_ratio else _num(v))
    out[value_col] = vals
    return out


# =============================================================================
# Operating Model
# =============================================================================

def render_operating() -> None:
    ms.case_selector()
    res = ms.current_result()
    _missing_banner(res)
    f, p = res.fy2026.values, res.projection.values
    cols = st.columns(4)
    cagr = (p["rev"]["FY2031E"] / p["rev"]["FY2026E"]) ** (1 / 5) - 1
    with cols[0]:
        kpi_card("FY2026E revenue (reported)", f"€{f['rev']:,.1f}m", "calculated", f"9M actual {f['rev_9m']:,.1f} + Q4E {f['rev_q4']:,.1f}")
    with cols[1]:
        kpi_card("FY2026E Company Adj. EBITDA", f"€{f['adj_ebitda']:,.1f}m", "calculated", f"Margin {_pct(f['margin'])}")
    with cols[2]:
        kpi_card("FY2031E revenue", f"€{p['rev']['FY2031E']:,.1f}m", "calculated", f"CAGR {_pct(cagr)} (cc)")
    with cols[3]:
        kpi_card("FY2031E Sponsor-underwritten EBITDA", f"€{p['sponsor_ebitda']['FY2031E']:,.1f}m", "calculated",
                 f"Margin {_pct(p['sponsor_margin']['FY2031E'])}")
    st.write("")
    flags = [n for n, ok in res.fy2026.flags if not ok]
    if flags:
        st.warning("This scenario sits outside guidance on purpose or by edit: " + "; ".join(flags) + ".")

    tabs = st.tabs(["FY2026E build", "Projection", "EBITDA measures and SBC", "Charts", "Scenario comparison",
                    "Assumptions", "Formulas and checks"])
    with tabs[0]:
        _fy2026_tab(res)
    with tabs[1]:
        _projection_tab(res)
    with tabs[2]:
        _ebitda_tab(res)
    with tabs[3]:
        _charts_tab(res)
    with tabs[4]:
        _scenario_tab(res)
    with tabs[5]:
        ms.assumption_editor("operating", "Operating assumptions")
        ms.overrides_toolbar()
    with tabs[6]:
        st.markdown("**Line formulas**")
        _table(res.projection.table[["Line item", "Unit", "Formula"]])
        st.markdown("**Integrity checks**")
        _table(_checks(res.fy2026.checks + res.projection.checks))
        st.markdown("**Guidance plausibility flags** (may fail deliberately in a scenario)")
        _table(_checks(res.fy2026.flags))


def _fy2026_tab(res) -> None:
    fy = res.fy2026
    f = fy.values
    st.markdown("FY2026E is anchored to guidance and the company's −2.3 pp FX expectation. "
                "Q4 2026E is FY2026E less the reported 9M actuals. 1E is consolidated all year, so nothing is added from the pro forma base.")
    st.markdown("**Comparison bases, kept separate**")
    b = fy.bases.copy()
    b["Revenue (EUR m)"] = b["Revenue (EUR m)"].map(_num)
    _table(b)
    st.caption(f"9M 2026 vs IFRS 9M 2025: {_pct(f['growth_9m_vs_ifrs'])} reported, +2.1% cc. "
               f"9M 2026 vs pro forma 9M 2025: {_pct(f['growth_9m_vs_pf'])} reported, −1.3% cc (Q3 p.5, p.10, p.11).")
    st.markdown("**Revenue bridge: constant-currency guidance to reported euros (EUR m)**")
    _table(_fmt_steps(fy.revenue_bridge))
    st.markdown("**Company Adjusted EBITDA bridge (EUR m)**")
    _table(_fmt_steps(fy.ebitda_bridge))
    st.markdown("**FY2026E = 9M 2026 actuals + Q4 2026E forecast (EUR m)**")
    t = fy.table.drop(columns=["key"]).copy()
    for c in ("9M 2026", "Q4 2026E", "FY2026E"):
        t[c] = t[c].map(_num)
    _table(t)
    st.caption("9M segment split: Q1 (Q1 p.4) and Q3 (Q3 p.5) are reported; the Q2 2026 statement was not found on "
               "TeamViewer's IR hosts, so the derived Q2 total is split at the average Q1/Q3 mix (labelled ASSUMPTION).")
    _type_note()


def _projection_tab(res) -> None:
    st.markdown("**FY2025A (actual) · FY2026E (entry year: 9M actual + Q4 forecast) · FY2027E–FY2031E (hold, forecast in constant currency)**")
    t = res.projection.table.copy()
    shown = pd.DataFrame({"Line item": t["Line item"]})
    for c in COLUMNS:
        shown[c] = [(_pct(v) if u == "%" else _num(v)) for v, u in zip(t[c], t["Unit"])]
    shown.insert(1, "Type", ["Forecast" if k not in ("rev_growth", "adj_margin", "sponsor_margin", "cash_conversion") else "Calculated"
                             for k in t["key"]])
    _table(shown)
    st.caption("FY2025A comes from the approved Phase 2 dataset (read only), with the recurring SBC split from S1 p.13. "
               "FY2026E lines are the 9M + Q4E build. Cost lines, D&A detail, taxes, working capital and FCF are "
               "projected for the hold years only; FY2026E cash flows before closing are reflected in the closing net debt bridge.")


def _ebitda_tab(res) -> None:
    p = res.projection.values
    rows = []
    for key, label in (("adj_ebitda", "Company Adjusted EBITDA"), ("rec_sbc", "Recurring SBC (deducted once)"),
                       ("sponsor_ebitda", "Sponsor-underwritten EBITDA"),
                       ("special", "Other special items, incl. non-recurring SBC"), ("ebitda", "IFRS EBITDA")):
        rows.append([label] + [_num(p[key][c]) for c in COLUMNS])
    _table(pd.DataFrame(rows, columns=["Measure"] + list(COLUMNS)))
    inp = res.inputs
    sbc = pd.DataFrame([
        ("RSU/PSU plans", inp.get("sbc_rsu_psu_25"), "RSU equity-settled; PSU cash-settled", "Recurring", inp.source_of("sbc_rsu_psu_25")),
        ("TeamViewer LTIP", inp.get("sbc_ltip_25"), "Cash-settled", "Recurring", inp.source_of("sbc_ltip_25")),
        ("SBC related to M&A", inp.get("sbc_ma_25"), "n/a", "Non-recurring", inp.source_of("sbc_ma_25")),
        ("Pre-IPO programme of Tiger LuxOne S.à r.l. (TLO)", inp.get("sbc_tlo_25"), "Funded by TLO", "Non-recurring", inp.source_of("sbc_tlo_25")),
    ], columns=["FY2025 SBC component", "EUR m", "Settlement", "Treatment", "Source"])
    sbc["EUR m"] = sbc["EUR m"].map(_num)
    st.markdown("**FY2025 SBC by plan**")
    _table(sbc)
    st.markdown(
        "- **SBC adjustment.** Sponsor-underwritten EBITDA = Company Adjusted EBITDA − recurring SBC (RSU/PSU + LTIP). "
        "Non-recurring SBC (M&A, TLO) stays with other special items.\n"
        "- **No double count.** Unlevered FCF starts from Sponsor-underwritten EBITDA, which already deducts recurring SBC "
        "as a cash-like cost. It does not add SBC back (as an IFRS cash flow does) and does not deduct it again.\n"
        "- **Equity-settled awards** (RSU): non-cash under IFRS; unvested RSUs at closing are paid through the purchase price. "
        "**Cash-settled awards** (PSU, LTIP): a cash cost; pending PSUs are a separate cash use at closing.\n"
        "- **9M 2026.** Total adjustments of 18.0 = 240.8 − 222.8 (Q3 p.10). The Q1 and Q3 statements do not split them into SBC "
        "and special items, so FY2026E recurring SBC uses the FY2025 ratio (1.1% of revenue), labelled ASSUMPTION.")


def _charts_tab(res) -> None:
    p = res.projection.values
    cols = list(COLUMNS)
    left, right = st.columns(2)
    with left:
        fig = go.Figure()
        fig.add_bar(x=cols, y=[p["smb"][c] for c in cols], name="SMB", marker_color=SERIES[0],
                    hovertemplate="%{x}<br>SMB €%{y:,.1f}m<extra></extra>")
        fig.add_bar(x=cols, y=[p["ent"][c] for c in cols], name="Enterprise", marker_color=SERIES[1],
                    hovertemplate="%{x}<br>Enterprise €%{y:,.1f}m<extra></extra>")
        fig.update_layout(barmode="stack", bargap=0.35)
        fig.update_yaxes(title_text="EUR m")
        st.plotly_chart(apply_layout(fig, f"Revenue by customer group, {res.scenario} (EUR m)"), width="stretch")
    with right:
        fig = go.Figure()
        fig.add_scatter(x=cols, y=[p["adj_margin"][c] for c in cols], name="Company Adjusted EBITDA margin",
                        mode="lines+markers", line=dict(color=SERIES[0], width=2), marker=dict(size=8),
                        hovertemplate="%{x}<br>%{y:.1%}<extra></extra>")
        fig.add_scatter(x=cols, y=[p["sponsor_margin"][c] for c in cols], name="Sponsor-underwritten EBITDA margin",
                        mode="lines+markers", line=dict(color=SERIES[1], width=2), marker=dict(size=8),
                        hovertemplate="%{x}<br>%{y:.1%}<extra></extra>")
        fig.update_yaxes(tickformat=".0%", title_text="% of revenue")
        st.plotly_chart(apply_layout(fig, "EBITDA margins"), width="stretch")
    fig = go.Figure()
    hold = list(HOLD_YEARS)
    fig.add_bar(x=hold, y=[p["ufcf"][c] for c in hold], name="Unlevered FCF", marker_color=SERIES[0],
                hovertemplate="%{x}<br>Unlevered FCF €%{y:,.1f}m<extra></extra>")
    fig.update_yaxes(title_text="EUR m")
    st.plotly_chart(apply_layout(fig, "Unlevered free cash flow, hold years (EUR m)", height=320), width="stretch")


def _scenario_tab(res) -> None:
    rows = []
    for s in SCENARIOS:
        r = ms.result_for(s, res.financing_case)
        p = r.projection.values
        for key, label in (("rev", "Revenue"), ("adj_ebitda", "Company Adjusted EBITDA"),
                           ("sponsor_ebitda", "Sponsor-underwritten EBITDA"), ("ufcf", "Unlevered FCF")):
            rows.append([s, label] + [_num(p[key][c]) for c in COLUMNS])
    st.markdown("**All three operating scenarios (EUR m), with the current assumption edits applied**")
    _table(pd.DataFrame(rows, columns=["Scenario", "Metric"] + list(COLUMNS)))


# =============================================================================
# Transaction Assumptions
# =============================================================================

def render_transaction() -> None:
    ms.case_selector()
    res = ms.current_result()
    _missing_banner(res)
    t = res.transaction.values
    cols = st.columns(4)
    with cols[0]:
        kpi_card("Offer price", f"€{t['offer_price']:.3f}", "assumption", f"€{t['ref_price']:.2f} Xetra 8 Dec 2026 + {_pct(t['premium'], 0)}")
    with cols[1]:
        kpi_card("Equity purchase price", f"€{t['equity_value']:,.1f}m", "calculated", f"{t['fd_shares']:,.0f} FD shares")
    with cols[2]:
        kpi_card("Enterprise value", f"€{t['ev']:,.1f}m", "calculated", f"{_x(t['ev_adj'], 1)} Company Adj. EBITDA")
    with cols[3]:
        kpi_card("Closing net debt (projected)", f"€{t['net_debt_close']:,.1f}m", "calculated", "31 Dec 2026, from €819.0m actual")
    st.write("")
    tabs = st.tabs(["Price and shares", "Net debt", "Enterprise value", "Financing", "Assumptions", "Sourced data", "Checks"])
    with tabs[0]:
        sb = res.transaction.share_bridge.copy()
        sb["Shares"] = sb["Shares"].map(lambda v: _num(v, 0))
        st.markdown(f"**Offer price** = €{t['ref_price']:.2f} (Xetra reference price, 8 Dec 2026, user-supplied) × "
                    f"(1 + {_pct(t['premium'], 0)} premium, user decision) = **€{t['offer_price']:.3f}**")
        st.markdown("**Fully diluted share bridge**")
        _table(sb)
        st.caption(f"Calculated basic shares at 30 Sep 2026 ({t['basic_q3_calc']:,.0f}) match the reported 157,795k within rounding. "
                   f"Implied treasury shares at 30 Sep 2026: {t['treasury_q3_calc']:,.0f}. PSUs (48,781, cash-settled) are a cash use "
                   f"of €{t['psu_cash']:.2f}m, not shares. A25 p.113 also cites 170,000,000 shares per the commercial register "
                   "(registration of the 5 Dec 2025 reduction pending); it is not used.")
        _type_note()
    with tabs[1]:
        st.markdown("**Net debt at 30 September 2026 (actual)**")
        _table(_fmt_money(res.transaction.net_debt_q3, "EUR m"))
        st.markdown("**Financial liabilities are loans, leases and accrued interest, not all bank debt**")
        _table(_fmt_money(res.transaction.loan_split, "EUR m"))
        if not t["lease_q3_disclosed"]:
            st.warning("The lease balance at 30 Sep 2026 is UNAVAILABLE: TeamViewer does not disclose it in the Q3 statement. "
                       f"The {t['lease_q3']:.1f} used here is an estimate rolled forward from the audited 31 Dec 2025 balance. "
                       f"The {t['residual_q3']:.1f} residual (financial liabilities less loan principal) is not a lease balance.")
        st.markdown("**Lease liability roll-forward**")
        _table(_fmt_money(res.transaction.lease_rollforward, "EUR m"))
        hist = res.transaction.lease_history.copy()
        for c in hist.columns[1:]:
            hist[c] = hist[c].map(_num)
        st.markdown("**Historical calibration (Phase 2 dataset, EUR m)**")
        _table(hist)
        st.caption(f"Additions are not in the dataset, so they are implied: closing - opening + principal repaid. Average "
                   f"{t['lease_additions_hist_avg']:.2f} a year, used for the 9M and Q4 estimates. Cross-check: if accrued interest and "
                   f"other loan items were at their 31 Dec 2025 level ({t['other_fin_liab_25']:.1f}), leases at 30 Sep would be "
                   f"{t['lease_q3_alt']:.1f}. The estimate moves value between retained leases and items settled at closing; "
                   "it does not change net debt or EV.")
        st.markdown("**Q4 2026E FCFE: forecast, not a reported figure**")
        _table(_fmt_money(res.transaction.fcfe_view, "EUR m"))
        st.markdown("**Roll-forward to closing, 31 December 2026: a PROJECTED figure**")
        _table(_fmt_money(res.transaction.net_debt_bridge, "EUR m"))
        st.caption("Lease principal is paid in cash and is already deducted in FCFE (company definition). The same payment reduces "
                   "the lease liability, so the two bridge lines offset and lease principal is never deducted twice.")
        st.markdown("**Closing reconciliation by component (EUR m)**")
        rec = res.transaction.closing_recon.copy()
        for c in rec.columns[1:5]:
            rec[c] = rec[c].map(_num)
        _table(rec)
        st.markdown("**Downside sensitivity: Q4 2026E FCFE (current scenario and financing case)**")
        sens = ms.fcfe_sensitivity_for(res.scenario, res.financing_case).copy()
        sens["Haircut"] = sens["Haircut"].map(lambda x: _pct(x, 0))
        for c in ("Q4 2026E FCFE", "Cash at closing", "Closing net debt", "Enterprise value", "Sponsor equity"):
            sens[c] = sens[c].map(_num)
        sens["EV / Company Adj. EBITDA"] = sens["EV / Company Adj. EBITDA"].map(_x)
        sens["Equity share"] = sens["Equity share"].map(_pct)
        _table(sens)
        st.caption("The haircut applies to Q4 FCFE before lease principal. The offer price is fixed, so lower Q4 cash raises "
                   "closing net debt and EV one for one and is funded by more sponsor equity. Set the haircut in Assumptions to "
                   "carry it through every page.")
    with tabs[2]:
        st.markdown("**Enterprise value bridge (leases included in net debt; multiples on IFRS 16 EBITDA)**")
        _table(_fmt_money(res.transaction.ev_bridge, "EUR m"))
        m = res.transaction.multiples.copy()
        m["Value (x)"] = m["Value (x)"].map(_x)
        m["EBITDA used (EUR m)"] = m["EBITDA used (EUR m)"].map(_num)
        _table(m)
        st.caption("Lease convention: leases are in net debt and EV; Company Adjusted and Sponsor-underwritten EBITDA are IFRS 16 "
                   "measures that exclude lease costs, so both sides match. The pre-IFRS 16 cross-check removes leases from both.")
    with tabs[3]:
        _financing_tab(res)
    with tabs[4]:
        ms.assumption_editor("transaction", "Transaction assumptions")
        ms.assumption_editor("financing", "Financing assumptions (hypothetical)")
        ms.overrides_toolbar()
    with tabs[5]:
        src = load_sourced()
        shown = src[["id", "label", "period", "value", "unit", "basis", "source_id", "page_reference", "status", "notes"]]
        st.markdown(f"**{len(shown)} sourced inputs** (official TeamViewer documents; separate from the approved Phase 2 dataset)")
        st.dataframe(shown, hide_index=True, width="stretch", height=min(_h(len(shown)), 700))
    with tabs[6]:
        _table(_checks(res.transaction.checks))


def _fmt_money(df: pd.DataFrame, col: str) -> pd.DataFrame:
    out = df.copy()
    out[col] = out[col].map(_num)
    return out


def _financing_tab(res) -> None:
    rows = []
    for c in FINANCING_CASES:
        t = ms.result_for(res.scenario, c).transaction.values
        rows.append([c, _num(t["tlb"]), _num(t["notes"]), _num(t["rcf_commitment"]) + " (undrawn)", _num(t["new_debt"]),
                     _x(t["lev_adj"]), _x(t["lev_sponsor"]), _x(t["lev_incl_leases"])])
    st.markdown(f"**Debt sizing on FY2026E Company Adjusted EBITDA ({res.scenario} scenario, EUR m)**")
    _table(pd.DataFrame(rows, columns=["Case", "Term Loan B", "Senior secured notes", "Revolver", "New funded debt",
                                       "Leverage, Company Adjusted EBITDA", "Leverage, Sponsor-underwritten EBITDA",
                                       "Incl. retained leases"]))
    st.info(COVENANT_NOTE)
    st.markdown(f"**Hypothetical terms, {res.financing_case} case**")
    _table(res.transaction.terms)
    st.caption("All maturities fall after the 31 Dec 2031 exit. Interest, amortisation and the sweep are calculated in Milestone 2; "
               "fees and OID are cash uses at closing.")


# =============================================================================
# Sources & Uses
# =============================================================================

def render_sources_uses() -> None:
    ms.case_selector()
    res = ms.current_result()
    _missing_banner(res)
    s, t = res.sources_uses.values, res.transaction.values
    for level, _, msg in res.sources_uses.warnings:
        {"error": st.error, "warning": st.warning, "info": st.info}[level](msg)
    cols = st.columns(4)
    with cols[0]:
        kpi_card("Total uses", f"€{s['total_uses']:,.1f}m", "calculated", "Equals total sources")
    with cols[1]:
        kpi_card("New funded debt", f"€{t['new_debt']:,.1f}m", "calculated", f"{_x(t['lev_adj'])} adj. · {_x(t['lev_sponsor'])} sponsor")
    with cols[2]:
        if s["unresolved"]:
            kpi_card("Sponsor equity", "Not determined", "calculated", "Unresolved liability classification")
        else:
            kpi_card("Sponsor equity", f"€{s['sponsor_equity']:,.1f}m", "calculated", f"{_pct(s['equity_share'])} of sources")
    with cols[3]:
        passed = int(res.sources_uses.validations["Pass"].sum())
        kpi_card("Validations", f"{passed} / {len(res.sources_uses.validations)}", "calculated", "Independent of the equity plug")
    st.write("")
    left, right = st.columns(2)
    with left:
        st.markdown(f"**Uses ({res.scenario}, {res.financing_case})**")
        _table(_fmt_su(res.sources_uses.uses))
    with right:
        st.markdown("**Sources**")
        _table(_fmt_su(res.sources_uses.sources))
    st.caption("Retained leases are in neither table: they stay inside net debt and EV. OID is a use; the TLB is a source at face value.")
    st.markdown("**Debt-like liabilities at closing: one classification each**")
    reg = res.sources_uses.register.copy()
    reg["EUR m"] = reg["EUR m"].map(lambda x: "not quantified" if pd.isna(x) else _num(x))
    reg["In company net debt"] = reg["In company net debt"].map(lambda b: "Yes" if b else "No")
    _table(reg)
    st.caption(f"The {_num(t['accrued_interest'])} of accrued interest and other loan items is the loans' carrying amount above "
               f"nominal (at 31 Dec 2025 exactly {_num(t['loan_adj_25'])} = 909.9 - 908.0, A25 p.176). One month of interest "
               f"({_num(t['accrued_interest_1m'])}) and the remaining {_num(t['loan_items_remainder'])} are classified separately; "
               "change the remainder's treatment in Transaction Assumptions (1 settled, 2 retained, 3 excluded, 0 unresolved). "
               "The split between this line and leases depends on the undisclosed 30 Sep lease balance.")
    st.markdown("**Pro forma opening balance sheet: financing and debt-like items (EUR m)**")
    pf = res.sources_uses.pro_forma.copy()
    for c in pf.columns[1:]:
        pf[c] = pf[c].map(_num)
    _table(pf)
    st.caption("The operating balance sheet (receivables, deferred revenue, goodwill and so on) is unchanged by the transaction "
               "and is not projected in Milestone 1. Purchase accounting comes with the returns work in Milestone 2.")
    st.markdown("**Independent validations**")
    v = res.sources_uses.validations.copy()
    v["Pass"] = v["Pass"].map(lambda ok: "Pass" if ok else "FAIL")
    _table(v)
    st.markdown("**The three financing cases side by side**")
    rows = []
    for c in FINANCING_CASES:
        r = ms.result_for(res.scenario, c)
        sv, tv = r.sources_uses.values, r.transaction.values
        rows.append([c, _num(tv["new_debt"]), _num(sv["cash_used"]), _num(sv["sponsor_equity"]), _num(sv["total_sources"]),
                     f"{_pct(sv['debt_share'])} / {_pct(sv['cash_share'])} / {_pct(sv['equity_share'])}",
                     "Pass" if r.sources_uses.validations["Pass"].all() else "FAIL",
                     "; ".join(w[1] for w in r.sources_uses.warnings) or "none"])
    _table(pd.DataFrame(rows, columns=["Case", "New debt", "Existing cash used", "Sponsor equity", "Total sources",
                                       "Debt / cash / equity", "Validations", "Warnings"]))
    with st.expander("Formulas"):
        st.markdown(
            "- Purchase of equity = fully diluted shares × offer price\n"
            "- Refinancing = projected loan principal at closing (908.0 − 481.0 + 385.0 + Q4 net borrowings)\n"
            "- Accrued interest (one month) = principal × average rate (~4%, Q3 p.7) × months / 12\n"
            "- Other carrying-amount items = (financial liabilities − loan principal − lease liabilities) − accrued interest (one month)\n"
            "- Break costs = rate × fixed-rate Schuldschein and private placements (315 − 193 + 125 + 30)\n"
            "- Transaction costs = rate × enterprise value; financing fees = fee rates × tranche amounts + OID + revolver fee\n"
            "- TLB = (case leverage − notes multiple) × FY2026E Company Adjusted EBITDA; notes = multiple × the same EBITDA\n"
            "- Existing cash used = max(0, projected cash at closing − minimum cash)\n"
            "- Sponsor equity = total uses − all other sources")


def _fmt_su(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["EUR m"] = out["EUR m"].map(_num)
    out["% of total"] = out["% of total"].map(_pct)
    return out[["Line", "EUR m", "% of total", "Calculation"]]


def dashboard_entry_kpis() -> dict:
    """Headline figures for the Deal Dashboard, from the same shared model run."""
    res = ms.current_result()
    return {"res": res, "ev_adj": res.transaction.values["ev_adj"], "ev": res.transaction.values["ev"]}


__all__ = ["render_operating", "render_transaction", "render_sources_uses", "dashboard_entry_kpis"]
