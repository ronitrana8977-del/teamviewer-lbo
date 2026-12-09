"""Debt Schedule, LBO Returns, Sensitivity Analysis, IC Summary and the Deal Dashboard.

Every figure on these pages comes from the shared model run (components.model_state),
so a change to any assumption, scenario or financing case flows through all of them.
"""

from __future__ import annotations

import html

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components import model_state as ms
from components.charts import GRID, MUTED, PANEL, TEXT, apply_layout
from components.m1_views import _checks, _missing_banner, _num, _pct, _table, _x
from components.tables import kpi_card
from models.inputs import FINANCING_CASES, HOLD_YEARS, SCENARIOS

# Validated categorical slots on the #131E33 surface (dataviz validator: all checks pass)
C_BLUE, C_GOLD, C_AQUA, C_VIOLET = "#4F7CC4", "#B08A3E", "#00A888", "#9887EF"
SCENARIO_COLOURS = {"Downside": C_GOLD, "Base": C_BLUE, "Upside": C_AQUA}
YEARS = ("FY2026E",) + HOLD_YEARS
YEAR_LABELS = {"FY2026E": "Close FY26E"}


def _short(y: str) -> str:
    """FY2027E -> FY27E for chart axes."""
    return "FY" + y[4:]


def _legend_top(fig: go.Figure) -> go.Figure:
    fig.update_layout(legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0, xanchor="left", font=dict(color=MUTED)),
                      margin=dict(t=96, b=48))
    fig.update_xaxes(tickangle=0)
    return fig


def _m(v, dec=1) -> str:
    return "—" if v is None or pd.isna(v) else f"€{v:,.{dec}f}m"


def _moic(v) -> str:
    return "n/m" if v is None or pd.isna(v) else f"{v:.2f}x"


def _irr(v) -> str:
    return "n/m" if v is None or pd.isna(v) else f"{v * 100:.1f}%"


def _hypothetical_note() -> None:
    st.caption("Hypothetical acquisition analysis. Not an actual TeamViewer transaction, offer or investment recommendation.")


# =============================================================================
# Debt Schedule
# =============================================================================

RATE_LINES = {"tlb_rate", "sweep_pct"}
X_LINES = {"lev_total", "lev_funded", "lev_sponsor", "coverage"}
SECTIONS_DEBT = {
    "Cash flow available for debt service": ("ufcf", "tax_shield", "cash_interest", "levered_fcf", "mandatory",
                                             "cf_after_mandatory", "rcf_draw", "rcf_repay", "sweep", "voluntary",
                                             "total_repayment", "cash_open", "cash_close"),
    "Funded debt by tranche": ("tlb_open", "mandatory", "sweep", "tlb_close", "notes_open", "notes_close",
                               "rcf_open", "rcf_draw", "rcf_repay", "rcf_close", "debt_close", "cum_paydown"),
    "Interest (on opening balances, no circularity)": ("tlb_rate", "tlb_interest", "notes_interest", "rcf_interest",
                                                       "cash_income", "cash_interest", "fee_amort", "pl_interest",
                                                       "deductible", "tax_shield", "unamortised"),
    "Credit statistics": ("adj_ebitda", "sponsor_ebitda", "debt_close", "cash_close", "net_funded_debt", "lease",
                          "net_debt", "lev_funded", "lev_sponsor", "lev_total", "coverage", "sweep_pct"),
}


def _debt_frame(res, keys) -> pd.DataFrame:
    from models.debt_schedule import LINES
    d = res.debt.values
    rows = []
    for k in keys:
        row = {"Line item": LINES[k]}
        for y in YEARS:
            val = d[k][y]
            if k in RATE_LINES:
                row[YEAR_LABELS.get(y, y)] = _pct(val, 2 if k == "tlb_rate" else 0)
            elif k in X_LINES:
                row[YEAR_LABELS.get(y, y)] = _x(val)
            else:
                row[YEAR_LABELS.get(y, y)] = _num(val)
        rows.append(row)
    return pd.DataFrame(rows)


def render_debt() -> None:
    ms.case_selector()
    res = ms.current_result()
    _missing_banner(res)
    d, t, r = res.debt.values, res.transaction.values, res.returns.values
    case = res.financing_case
    cols = st.columns(4)
    with cols[0]:
        kpi_card("Funded debt at closing", _m(d["debt_close"]["FY2026E"]), "calculated",
                 f"{_x(t['lev_adj'])} Company Adj. · {_x(t['lev_sponsor'])} Sponsor EBITDA")
    with cols[1]:
        kpi_card("Debt repaid FY27E–FY31E", _m(d["cum_paydown"]["FY2031E"]), "calculated",
                 f"{d['cum_paydown']['FY2031E'] / d['debt_close']['FY2026E']:.0%} of opening funded debt")
    with cols[2]:
        kpi_card("Funded debt at exit", _m(r["debt_exit"]), "calculated",
                 f"Net leverage incl. leases {_x(d['lev_total']['FY2031E'])}")
    with cols[3]:
        min_cov = min(d["coverage"][y] for y in HOLD_YEARS)
        kpi_card("Minimum interest cover", _x(min_cov), "calculated", "Company Adj. EBITDA / cash interest")
    st.write("")
    for _, msg in res.debt.flags:
        st.error(msg)
    c1, c2, c3 = st.columns([1, 1, 2])
    sweep_def = ms.assumption_default("financing", "cash_sweep_on", case)
    vol_def = ms.assumption_default("financing", "voluntary_prepay", case)
    with c1:
        sweep = st.toggle("Excess cash flow sweep", value=res.inputs.fin("cash_sweep_on") >= 0.5, key=f"tg_sweep_{case}")
    with c2:
        vol = st.toggle("Voluntary TLB prepayment", value=res.inputs.fin("voluntary_prepay") >= 0.5, key=f"tg_vol_{case}")
    with c3:
        st.caption("Switches apply to the selected financing case and flow to returns, sensitivity and the IC summary. "
                   "With both off, surplus cash builds on the balance sheet and still counts in net debt at exit.")
    if (1.0 if sweep else 0.0) != res.inputs.fin("cash_sweep_on"):
        ms.set_override(("financing", "cash_sweep_on", case), 1.0 if sweep else 0.0, sweep_def)
    if (1.0 if vol else 0.0) != res.inputs.fin("voluntary_prepay"):
        ms.set_override(("financing", "voluntary_prepay", case), 1.0 if vol else 0.0, vol_def)

    tabs = st.tabs(["Schedule", "Interest", "Credit statistics", "Charts", "Method and checks"])
    with tabs[0]:
        for title in ("Cash flow available for debt service", "Funded debt by tranche"):
            st.markdown(f"**{title} (EUR m)**")
            _table(_debt_frame(res, SECTIONS_DEBT[title]))
        st.caption("Leases are not funded acquisition debt: lease payments sit inside unlevered FCF and the retained lease "
                   "liability is shown under credit statistics only. The notes are a bullet and are repaid from exit proceeds.")
    with tabs[1]:
        st.markdown("**Interest (EUR m)**")
        _table(_debt_frame(res, SECTIONS_DEBT["Interest (on opening balances, no circularity)"]))
        st.caption("Interest is charged on opening balances, so there is no circular reference. Fees and OID were paid at "
                   "closing (Sources & Uses) and are amortised here as non-cash interest only. Deductible interest is capped "
                   "at a share of IFRS EBITDA (simplified German interest barrier).")
    with tabs[2]:
        st.markdown("**Credit statistics**")
        _table(_debt_frame(res, SECTIONS_DEBT["Credit statistics"]))
        st.caption("Leverage is shown on Company Adjusted EBITDA (the sizing basis) and on Sponsor-underwritten EBITDA. "
                   "Neither is lender covenant EBITDA.")
    with tabs[3]:
        left, right = st.columns(2)
        with left:
            st.plotly_chart(debt_chart(res), width="stretch")
        with right:
            st.plotly_chart(leverage_chart(res), width="stretch")
    with tabs[4]:
        st.markdown(
            "- **Order of cash:** levered FCF → TLB mandatory amortisation (1% of original a year) → revolver repaid first → "
            "excess cash flow sweep on the TLB (grid on opening net leverage) → optional voluntary prepayment at par → cash.\n"
            "- **Shortfalls** are funded by the revolver up to its commitment; anything beyond is flagged in red.\n"
            "- **Leases** grow with lease inflation (new leases replace those repaid) and are never repaid from the sweep.\n"
            "- **Tax shield** = tax rate × (unlevered tax base − deductible interest), floored at zero tax.")
        _table(_checks(res.debt.checks))


def debt_chart(res, height: int = 340) -> go.Figure:
    d = res.debt.values
    x = ["Close" if y == "FY2026E" else _short(y) for y in YEARS]
    fig = go.Figure()
    for key, name, colour in (("tlb_close", "Term Loan B", C_BLUE), ("notes_close", "Senior secured notes", C_GOLD),
                              ("rcf_close", "Revolver", C_VIOLET)):
        vals = [d[key][y] for y in YEARS]
        if key == "rcf_close" and max(vals) < 0.05:
            continue
        fig.add_bar(x=x, y=vals, name=name, marker_color=colour, marker_line_color=PANEL, marker_line_width=2,
                    hovertemplate=f"{name}<br>%{{x}}: €%{{y:,.1f}}m<extra></extra>")
    totals = [d["debt_close"][y] for y in YEARS]
    fig.add_scatter(x=x, y=totals, mode="text", text=[f"{v:,.0f}" for v in totals], textposition="top center",
                    textfont=dict(color=TEXT, size=11), showlegend=False, hoverinfo="skip")
    fig.update_layout(barmode="stack", bargap=0.35)
    fig.update_yaxes(title_text="EUR m")
    return _legend_top(apply_layout(fig, "Funded debt by tranche, closing balance (EUR m)", height))


def leverage_chart(res, height: int = 340) -> go.Figure:
    d = res.debt.values
    x = ["Close" if y == "FY2026E" else _short(y) for y in YEARS]
    fig = go.Figure()
    for key, name, colour in (("lev_total", "Net leverage incl. leases", C_BLUE),
                              ("lev_funded", "Net funded leverage", C_AQUA)):
        vals = [d[key][y] for y in YEARS]
        fig.add_scatter(x=x, y=vals, name=name, mode="lines+markers", line=dict(color=colour, width=2),
                        marker=dict(size=8, line=dict(color=PANEL, width=2)),
                        hovertemplate=f"{name}<br>%{{x}}: %{{y:.2f}}x<extra></extra>")
    fig.update_yaxes(title_text="x Company Adjusted EBITDA", rangemode="tozero")
    return _legend_top(apply_layout(fig, "Net leverage path", height))


# =============================================================================
# LBO Returns
# =============================================================================

def render_returns() -> None:
    ms.case_selector()
    res = ms.current_result()
    _missing_banner(res)
    r = res.returns.values
    cols = st.columns(4)
    with cols[0]:
        kpi_card("Entry enterprise value", _m(r["entry_ev"]), "calculated", f"{_x(r['entry_multiple'])} FY2026E Company Adj. EBITDA")
    with cols[1]:
        kpi_card("Sponsor equity invested", _m(r["equity_in"]), "calculated", "31 Dec 2026, from Sources & Uses")
    with cols[2]:
        kpi_card("Gross IRR", _irr(r["irr"]), "calculated", "Five-year hold to 31 Dec 2031")
    with cols[3]:
        kpi_card("Gross MOIC", _moic(r["moic"]), "calculated", f"Proceeds {_m(r['proceeds'])}")
    st.write("")
    c1, c2 = st.columns([1, 3])
    x_default = ms.assumption_default("transaction", "exit_multiple")
    with c1:
        xm = st.number_input("Exit EV / FY2031E Company Adj. EBITDA", min_value=2.0, max_value=15.0, step=0.1,
                             value=float(r["exit_multiple"]), format="%.2f", key="ni_exit_multiple")
    with c2:
        st.caption(f"Entry multiple {_x(r['entry_multiple'])}; default exit {x_default:.1f}x (no expansion). The exit multiple "
                   "is an assumption and applies to every scenario, case and page. Returns are gross: before management "
                   "incentives, fund fees and carry.")
    if abs(xm - r["exit_multiple"]) > 1e-9:
        ms.set_override(("transaction", "exit_multiple"), xm, x_default)

    tabs = st.tabs(["Exit and returns", "Value creation", "Operating performance", "All cases", "Cash flows and IRR check", "Checks"])
    with tabs[0]:
        b = res.returns.bridge.copy()
        b["Value"] = [_x(v) if "multiple" in l and "x " in l[:2] else (_moic(v) if l == "Gross MOIC" else
                      (_irr(v) if l == "Gross IRR" else _num(v))) for l, v in zip(b["Line"], b["Value"])]
        _table(b)
    with tabs[1]:
        st.plotly_chart(attribution_chart(res), width="stretch")
        a = res.returns.attribution.copy()
        a["EUR m"] = a["EUR m"].map(_num)
        _table(a)
        st.caption("EBITDA growth is valued at the entry multiple; multiple change at exit EBITDA; deleveraging is the fall in "
                   "net debt including leases from closing to exit. The residual is fees, exit costs and the earn-out.")
    with tabs[2]:
        p = res.projection.values
        d = res.debt.values
        rows = []
        for key, label in (("rev", "Revenue"), ("rev_growth", "Revenue growth"), ("adj_ebitda", "Company Adjusted EBITDA"),
                           ("adj_margin", "Margin"), ("sponsor_ebitda", "Sponsor-underwritten EBITDA"), ("ufcf", "Unlevered FCF"),
                           ("cash_conversion", "Cash conversion (UFCF / Sponsor EBITDA)")):
            fmt = _pct if key in ("rev_growth", "adj_margin", "cash_conversion") else _num
            rows.append([label] + [fmt(p[key][y]) for y in YEARS])
        rows.append(["Levered FCF before debt repayment", "—"] + [_num(d["levered_fcf"][y]) for y in HOLD_YEARS])
        rows.append(["Net leverage incl. leases"] + [_x(d["lev_total"][y]) for y in YEARS])
        _table(pd.DataFrame(rows, columns=["EUR m"] + [YEAR_LABELS.get(y, y) for y in YEARS]))
    with tabs[3]:
        _all_cases(res)
    with tabs[4]:
        cf = res.returns.cash_flows.copy()
        cf["Sponsor cash flow (EUR m)"] = cf["Sponsor cash flow (EUR m)"].map(_num)
        _table(cf)
        st.markdown(f"- Closed form: MOIC^(1/5) − 1 = **{_irr(r['irr'])}**\n"
                    f"- Solved from the cash flows (bisection on NPV = 0): **{_irr(r['irr_numeric'])}**\n"
                    f"- Difference: {abs(r['irr'] - r['irr_numeric']) * 1e4:.4f} bp" if r["irr"] == r["irr"] else "- n/m")
    with tabs[5]:
        _table(_checks(res.returns.checks))
    _hypothetical_note()


def attribution_chart(res, height: int = 340) -> go.Figure:
    r = res.returns.values
    labels = ["Equity invested", "EBITDA growth", "Multiple", "Deleveraging", "Fees and other", "Exit equity"]
    vals = [r["equity_in"], r["attr_growth"], r["attr_multiple"], r["attr_deleverage"], r["attr_other"], r["proceeds"]]
    fig = go.Figure(go.Waterfall(
        x=labels, y=vals, measure=["absolute", "relative", "relative", "relative", "relative", "total"],
        text=[f"{v:,.0f}" for v in vals], textposition="outside", textfont=dict(color=TEXT),
        connector=dict(line=dict(color=GRID)),
        increasing=dict(marker=dict(color=C_AQUA)), decreasing=dict(marker=dict(color=C_GOLD)),
        totals=dict(marker=dict(color=C_BLUE)),
        hovertemplate="%{x}: €%{y:,.1f}m<extra></extra>"))
    fig.update_yaxes(title_text="EUR m")
    fig.update_layout(showlegend=False)
    return apply_layout(fig, "Sponsor value creation, entry to exit (EUR m)", height)


def _all_cases(res) -> None:
    allr = ms.all_results()
    irr = pd.DataFrame(index=SCENARIOS, columns=FINANCING_CASES)
    moic = irr.copy()
    eq = irr.copy()
    for (s, c), r in allr.items():
        rv = r.returns.values
        irr.loc[s, c], moic.loc[s, c], eq.loc[s, c] = _irr(rv["irr"]), _moic(rv["moic"]), _num(rv["equity_in"])
    left, mid, right = st.columns(3)
    for col, title, df in ((left, "Gross IRR", irr), (mid, "Gross MOIC", moic), (right, "Sponsor equity (EUR m)", eq)):
        with col:
            st.markdown(f"**{title}**")
            st.dataframe(df.rename_axis("Scenario").reset_index(), hide_index=True, width="stretch")
    st.plotly_chart(returns_comparison_chart(allr), width="stretch")


def returns_comparison_chart(allr, height: int = 340) -> go.Figure:
    fig = go.Figure()
    for s in SCENARIOS:
        vals = [allr[(s, c)].returns.values["irr"] * 100 for c in FINANCING_CASES]
        fig.add_bar(x=list(FINANCING_CASES), y=vals, name=s, marker_color=SCENARIO_COLOURS[s],
                    marker_line_color=PANEL, marker_line_width=2,
                    text=[f"{v:.0f}%" for v in vals], textposition="outside", textfont=dict(color=TEXT, size=11),
                    hovertemplate=f"{s}, %{{x}}: IRR %{{y:.1f}}%<extra></extra>")
    fig.update_layout(barmode="group", bargap=0.25)
    fig.update_yaxes(title_text="Gross IRR (%)", rangemode="tozero")
    return _legend_top(apply_layout(fig, "Sponsor IRR by scenario and opening leverage", height))


# =============================================================================
# Sensitivity Analysis
# =============================================================================

def _heat(df: pd.DataFrame, fmt, base_row, base_col, row_fmt, col_fmt, row_labels=None):
    vals = df.astype(float)
    lo, hi = vals.min().min(), vals.max().max()
    shown = df.copy()
    shown.index = [row_labels.get(i, row_fmt(i)) if row_labels else row_fmt(i) for i in df.index]
    shown.columns = [col_fmt(c) for c in df.columns]
    text = shown.astype(object)
    for i in range(len(df.index)):
        for j in range(len(df.columns)):
            text.iat[i, j] = fmt(vals.iat[i, j])

    def colour(v):
        if pd.isna(v) or hi == lo:
            return "background-color: #1A2740; color: #8A96AB"
        a = (v - lo) / (hi - lo)
        # one hue, dark to light blue, on the dark surface
        c0, c1 = (0x1A, 0x27, 0x40), (0x4F, 0x7C, 0xC4)
        rgb = tuple(int(c0[k] + a * (c1[k] - c0[k])) for k in range(3))
        return f"background-color: rgb{rgb}; color: #E6EAF1"
    styles = pd.DataFrame([[colour(vals.iat[i, j]) for j in range(vals.shape[1])] for i in range(vals.shape[0])],
                          index=text.index, columns=text.columns)
    for i, ri in enumerate(df.index):
        for j, cj in enumerate(df.columns):
            if _close(ri, base_row) and _close(cj, base_col):
                styles.iat[i, j] = styles.iat[i, j].replace("color: #E6EAF1", "color: #F2D48A") + "; font-weight: 700"
    text.index.name = df.index.name
    return text.style.apply(lambda _: styles, axis=None)


def _close(a, b) -> bool:
    if isinstance(a, str) or isinstance(b, str):
        return a == b
    try:
        return abs(float(a) - float(b)) < 1e-6
    except (TypeError, ValueError):
        return False


def _grid_block(g, row_fmt, col_fmt, row_labels=None) -> None:
    st.markdown(f"**{g.title}**")
    st.caption(f"Rows: {g.row_name} · Columns: {g.col_name} · current case in gold bold")
    left, right = st.columns(2)
    with left:
        st.caption("Gross IRR")
        st.dataframe(_heat(g.irr, _irr, g.base_row, g.base_col, row_fmt, col_fmt, row_labels), width="stretch")
    with right:
        st.caption("Gross MOIC")
        st.dataframe(_heat(g.moic, _moic, g.base_row, g.base_col, row_fmt, col_fmt, row_labels), width="stretch")


def render_sensitivity() -> None:
    ms.case_selector()
    res = ms.current_result()
    _missing_banner(res)
    r = res.returns.values
    st.markdown(f"Current case: **{res.scenario}, {res.financing_case}** · IRR **{_irr(r['irr'])}** · MOIC "
                f"**{_moic(r['moic'])}** · entry {_x(r['entry_multiple'])} · exit {_x(r['exit_multiple'])}. "
                "Every cell re-runs the full model; the current case is shown in gold bold.")
    with st.expander("Grid steps"):
        c1, c2, c3, c4 = st.columns(4)
        e_step = c1.number_input("Entry multiple step (x)", 0.05, 2.0, 0.25, 0.05)
        x_step = c2.number_input("Exit multiple step (x)", 0.05, 2.0, 0.50, 0.05)
        g_step = c3.number_input("Growth step (pp)", 0.5, 10.0, 2.0, 0.5) / 100
        l_step = c4.number_input("Leverage step (x)", 0.1, 1.0, 0.5, 0.1)
    tabs = st.tabs(["Entry vs exit multiple", "EBITDA growth vs exit multiple", "Leverage vs exit multiple",
                    "Operating scenarios"])
    with tabs[0]:
        g = ms.grid("entry_exit", (e_step, x_step))
        _grid_block(g, lambda v: f"{v:.2f}x", lambda v: f"{v:.2f}x")
        st.caption("Entry multiple is moved through the offer premium, solved so that EV / FY2026E Company Adjusted EBITDA "
                   "hits each row; debt, fees and sponsor equity re-size with it.")
    with tabs[1]:
        g = ms.grid("growth_exit", (g_step, x_step))
        _grid_block(g, lambda v: f"{v * 100:+.0f}pp", lambda v: f"{v:.2f}x", getattr(g, "row_labels", None))
        st.caption("Rows shift SMB and Enterprise growth in every hold year; the resulting FY2026E–FY2031E Company Adjusted "
                   "EBITDA CAGR, computed by the model, is shown in each row label.")
    with tabs[2]:
        g = ms.grid("leverage_exit", (l_step, x_step))
        _grid_block(g, lambda v: f"{v:.1f}x", lambda v: f"{v:.2f}x")
        st.caption(f"Opening leverage on FY2026E Company Adjusted EBITDA, with the pricing terms of the {res.financing_case} "
                   "case held. The TLB absorbs the change; sponsor equity balances.")
    with tabs[3]:
        g = ms.grid("scenario_case", (0.25, x_step))
        _grid_block(g, str, str)
        g2 = ms.grid("scenario_exit", (0.25, x_step))
        _grid_block(g2, str, lambda v: f"{v:.2f}x")
    _hypothetical_note()


# =============================================================================
# Investment Committee Summary
# =============================================================================

def _sm(v, dec=1) -> str:
    """Signed €m for attribution lines: +€377.9m / −€2.4m."""
    if v is None or pd.isna(v):
        return "—"
    return f"{'−' if v < 0 else '+'}€{abs(v):,.{dec}f}m"


def _rounding_note(uses: list, total_uses: float, _label: str, sources: list, total_sources: float) -> str:
    """Explain a displayed rounding difference in Sources & Uses, after proving the unrounded figures reconcile."""
    errors, diffs = [], []
    for what, parts, total in (("uses", uses, total_uses), ("sources", sources, total_sources)):
        exact = sum(parts)
        if abs(exact - total) > 1e-6:
            errors.append(f"**Reconciliation error:** the unrounded {what} add to €{exact:,.3f}m, not the reported €{total:,.3f}m.")
        shown = round(sum(round(v, 1) for v in parts), 1)
        if abs(shown - round(total, 1)) >= 0.05:
            diffs.append((what, shown, exact, total))
    if errors:
        return "\n\n".join(errors)
    if not diffs:
        return ""
    gap = max(abs(sh - round(tot, 1)) for _, sh, _, tot in diffs)
    if len(diffs) == 2 and abs(diffs[0][1] - diffs[1][1]) < 1e-9:
        shown_txt = f"the displayed uses and the displayed sources each add to €{diffs[0][1]:,.1f}m"
        exact_txt = f"each side adds to €{diffs[0][2]:,.3f}m"
    else:
        shown_txt = " and ".join(f"the displayed {w} add to €{sh:,.1f}m" for w, sh, _, _ in diffs)
        exact_txt = " and ".join(f"the {w} add to €{ex:,.3f}m" for w, _, ex, _ in diffs)
    return (f"*Rounding:* amounts are shown to €0.1m, so {shown_txt}. Unrounded, {exact_txt}, "
            f"which equals the reported total of €{total_uses:,.1f}m. The €{gap:.1f}m difference is display rounding only; "
            f"the underlying figures reconcile exactly.")


def _chg(g: float) -> str:
    return f"{'declines' if g < 0 else 'grows'} {abs(g) * 100:.1f}%"


def _share(v: float) -> str:
    return "<0.1%" if 0 < v < 0.0005 else _pct(v)


def breakeven_multiple(rv: dict, exit_cost_pct: float, target_equity: float) -> float:
    """Exit EV / FY2031E Company Adjusted EBITDA at which exit equity equals `target_equity`,
    holding that case's exit net debt (incl. leases), other financial liabilities and exit cost rate fixed."""
    return (target_equity + rv["net_debt_exit"] + rv["other_liab_exit"]) / (rv["exit_ebitda"] * (1 - exit_cost_pct))


def ic_numbers(res) -> dict:
    """Every number used in the IC summary, from the shared model."""
    allr = ms.all_results()
    f, t, s = res.fy2026.values, res.transaction.values, res.sources_uses.values
    p, d, r = res.projection.values, res.debt.values, res.returns.values
    c = res.inputs.tx("exit_cost_pct")
    by_scen = {}
    for sc in SCENARIOS:
        rv = (res if sc == res.scenario else allr[(sc, res.financing_case)]).returns.values
        e = rv["equity_in"]
        by_scen[sc] = dict(rv=rv, be_1x=breakeven_multiple(rv, c, e), be_2x=breakeven_multiple(rv, c, 2 * e),
                           be_20=breakeven_multiple(rv, c, e * 1.2 ** 5))
    return dict(allr=allr, f=f, t=t, s=s, p=p, d=d, r=r, by_scen=by_scen,
                down=by_scen["Downside"]["rv"], base=by_scen["Base"]["rv"], up=by_scen["Upside"]["rv"],
                be_1x=by_scen[res.scenario]["be_1x"], down_be_1x=by_scen["Downside"]["be_1x"])


IC_TITLE = "TeamViewer SE: hypothetical leveraged buyout, Investment Committee summary"


def ic_markdown(res, standalone: bool = False) -> str:
    n = ic_numbers(res)
    f, t, s, p, d, r = n["f"], n["t"], n["s"], n["p"], n["d"], n["r"]
    sc, case = res.scenario, res.financing_case
    rev25, adj25 = p["rev"]["FY2025A"], p["adj_ebitda"]["FY2025A"]
    smb_share = p["smb"]["FY2026E"] / p["rev"]["FY2026E"]
    smb_g27 = p["smb"]["FY2027E"] / p["smb"]["FY2026E"] - 1
    ent_g27 = p["ent"]["FY2027E"] / p["ent"]["FY2026E"] - 1
    conv = sum(p["ufcf"][y] for y in HOLD_YEARS) / sum(p["sponsor_ebitda"][y] for y in HOLD_YEARS)
    lev = t["lev_adj"]
    verdict, reasons = _assessment(res, n)
    exit_y = HOLD_YEARS[-1]
    tlb_exit, notes_exit, rcf_exit = d["tlb_close"][exit_y], d["notes_close"][exit_y], d["rcf_close"][exit_y]
    tlb_repaid = d["tlb_open"][HOLD_YEARS[0]] - tlb_exit
    min_cov_year = min(HOLD_YEARS, key=lambda y: d["coverage"][y])

    # --- tables -------------------------------------------------------------------------------
    cases = "\n".join(
        f"| {scn} | " + " | ".join(f"{_irr(n['allr'][(scn, cc)].returns.values['irr'])} / "
                                   f"{_moic(n['allr'][(scn, cc)].returns.values['moic'])}" for cc in FINANCING_CASES) + " |"
        for scn in SCENARIOS)
    op_head = " | ".join(YEARS)
    proj_rows = "\n".join(
        f"| {label} | " + " | ".join((_pct(p[k][y]) if pct else _num(p[k][y])) for y in YEARS) + " |"
        for k, label, pct in (("rev", "Revenue", False), ("rev_growth", "Revenue growth (reported, year on year)", True),
                              ("adj_ebitda", "Company Adjusted EBITDA", False),
                              ("adj_margin", "Company Adjusted EBITDA margin", True),
                              ("sponsor_ebitda", "Sponsor-underwritten EBITDA", False),
                              ("ufcf", "Unlevered free cash flow (hold years)", False)))
    debt_head = " | ".join("Closing 31 Dec 2026" if y == "FY2026E" else y for y in YEARS)
    debt_rows = "\n".join(
        f"| {label} | " + " | ".join((_x(d[k][y]) if xx else _num(d[k][y])) for y in YEARS) + " |"
        for k, label, xx in (("tlb_close", "Term Loan B", False), ("notes_close", "Senior secured notes (bullet)", False),
                             ("rcf_close", "Revolver drawn", False), ("debt_close", "Total funded debt", False),
                             ("cash_close", "Cash", False), ("lease", "Lease liabilities (retained, outside funded debt)", False),
                             ("net_debt", "Net debt incl. leases", False),
                             ("lev_total", "Net debt incl. leases / Company Adjusted EBITDA", True)))
    ebitda0 = f["adj_ebitda"]
    src = [("Term Loan B", t["tlb"], _x(t["tlb"] / ebitda0)),
           ("Senior secured notes", t["notes"], _x(t["notes"] / ebitda0)),
           (f"Revolver drawn ({_m(t['rcf_commitment'], 0)} commitment)", t["rcf_drawn"], _x(t["rcf_drawn"] / ebitda0)),
           ("Existing cash used (above the minimum cash balance)", s["cash_used"], ""),
           ("Sponsor equity (balancing item)", s["sponsor_equity"], "")]
    src_rows = "\n".join(f"| {lbl} | {_num(v)} | {mx} | {_pct(v / s['total_sources'])} |" for lbl, v, mx in src)
    uses_df = res.sources_uses.uses
    uses_items = uses_df[uses_df["Line"] != "Total uses"]
    use_rows = "\n".join(f"| {row.Line} | {_num(row._2)} | {_share(row._2 / s['total_uses'])} |"
                         for row in uses_items.itertuples())
    rounding = _rounding_note(list(uses_items["EUR m"]), s["total_uses"], "uses", [v for _, v, _ in src], s["total_sources"])

    be_rows = "\n".join(
        f"| {scn}{' (case shown)' if scn == sc else ''} | {_num(b['rv']['exit_ebitda'])} | {_x(b['be_1x'])} | "
        f"{_x(b['be_2x'])} | {_x(b['be_20'])} |"
        for scn, b in n["by_scen"].items())

    if tlb_exit < 0.05:
        tlb_text = (f"The {_m(t['tlb'])} Term Loan B is fully repaid during the holding period: its balance is nil at "
                    f"31 Dec {exit_y[2:6]}, through mandatory amortisation, the excess cash flow sweep and voluntary "
                    f"prepayment.")
    else:
        tlb_text = (f"Of the {_m(t['tlb'])} Term Loan B, {_m(tlb_repaid)} is repaid during the holding period and "
                    f"{_m(tlb_exit)} remains outstanding at exit.")
    notes_text = (f"The {_m(t['notes'])} senior secured notes are a bullet instrument and remain outstanding at exit "
                  f"({_m(notes_exit)}); they are deducted from exit enterprise value in the equity bridge.")
    rcf_text = ("The revolver is undrawn throughout." if max(d["rcf_close"][y] for y in YEARS) < 0.05
                else f"The revolver balance at exit is {_m(rcf_exit)}.")

    debt_at_exit = []
    if tlb_exit >= 0.05:
        debt_at_exit.append(f"Term Loan B {_m(tlb_exit)}")
    debt_at_exit.append(f"senior secured notes {_m(notes_exit)}")
    if rcf_exit >= 0.05:
        debt_at_exit.append(f"revolver {_m(rcf_exit)}")
    nil = [x for x, v in (("Term Loan B", tlb_exit), ("revolver", rcf_exit)) if v < 0.05]

    if sc == "Downside":
        be_summary = (f"In the Downside case shown, the break-even exit multiple is **{_x(n['be_1x'])}**, against the assumed "
                      f"exit multiple of {_x(r['exit_multiple'])}. The Base-case break-even exit multiple is "
                      f"**{_x(n['by_scen']['Base']['be_1x'])}**.")
    else:
        be_summary = (f"Break-even multiples are scenario-specific: in the {sc} case shown, the break-even exit multiple is "
                      f"**{_x(n['be_1x'])}**; in the Downside case it is **{_x(n['down_be_1x'])}**. Both compare with the "
                      f"assumed exit multiple of {_x(r['exit_multiple'])}.")
    title = f"# {IC_TITLE}\n\n" if standalone else ""
    footer = ("\n\n---\n*Generated by the TeamViewer LBO application from the shared financial model, using the "
              "assumptions in the application at the time of download. Amounts in € millions unless stated; "
              "figures are rounded to €0.1m.*\n") if standalone else ""
    return f"""{title}> **Hypothetical acquisition analysis.** This is an illustrative leveraged buyout model built for analytical and educational purposes. It is not an actual or proposed TeamViewer transaction, is not affiliated with or endorsed by TeamViewer SE, and is not an investment recommendation.

**Case shown:** {sc} operating scenario, {case} financing case (opening funded debt / FY2026E Company Adjusted EBITDA). Closing 31 Dec 2026; exit 31 Dec 2031 (five-year hold). Returns are gross: before management equity, fund fees and carried interest.

### 1. Company overview
TeamViewer SE is a Frankfurt-listed provider of remote connectivity and digital workplace software. It reports two segments, SMB and Enterprise; the Enterprise business was expanded by the acquisition of 1E, completed in January 2025.
- FY2025 revenue {_m(rev25)} (IFRS, audited) and Company Adjusted EBITDA {_m(adj25)} (company measure, non-IFRS). FY2025 pro forma revenue, including 1E for the full year, was €767.5m.
- FY2026E revenue {_m(f['rev'])} (9M 2026 actual {_m(f['rev_9m'])} plus a Q4 2026 forecast), inside the company's guidance of −2% to −1% constant-currency growth on the pro forma base. FY2026E Company Adjusted EBITDA {_m(f['adj_ebitda'])} ({_pct(f['margin'])} margin).
- SMB is {_pct(smb_share, 0)} of FY2026E revenue. In this scenario, FY2027E SMB revenue {_chg(smb_g27)} and Enterprise revenue {_chg(ent_g27)}.

### 2. Investment thesis
1. **Low entry multiple:** entry enterprise value is {_x(t['ev_adj'])} FY2026E Company Adjusted EBITDA ({_x(t['ev_sponsor'])} Sponsor-underwritten EBITDA) for a business with a {_pct(f['margin'], 0)} Company Adjusted EBITDA margin.
2. **Cash generation funds deleveraging:** cumulative unlevered free cash flow over FY2027E–FY2031E equals {_pct(conv, 0)} of cumulative Sponsor-underwritten EBITDA. Net debt including leases falls from {_x(d['lev_total']['FY2026E'])} Company Adjusted EBITDA at closing to {_x(d['lev_total'][exit_y])} at exit.
3. **Mix shift to Enterprise:** Enterprise growth offsets the weaker SMB segment. Company Adjusted EBITDA grows at a {_pct(r['ebitda_cagr'])} compound annual rate from FY2026E to FY2031E in this scenario.
4. **No multiple expansion required:** the exit multiple ({_x(r['exit_multiple'])}) is set close to the entry multiple ({_x(r['entry_multiple'])}).

### 3. Transaction overview
- Offer price €{t['offer_price']:.3f} per share: Xetra reference price €{t['ref_price']:.2f} (8 Dec 2026, user-supplied) plus a {_pct(t['premium'], 0)} premium.
- {t['fd_shares']:,.0f} fully diluted shares (issued shares less treasury shares, plus RSUs vesting on a change of control); equity purchase price {_m(t['equity_value'])}.
- Existing loan principal of {_m(t['principal_close'])} is refinanced. Accrued interest of {_m(t['accrued_interest_1m'])} and other loan carrying-amount items of {_m(t['loan_items_remainder'])} are settled at closing. Lease liabilities of {_m(t['lease_close'])} are retained, not refinanced.

### 4. Entry valuation
| Item | €m |
|---|---|
| Equity purchase price | {_num(t['equity_value'])} |
| Cash-settled PSUs | {_num(t['psu_cash'])} |
| Projected net debt at 31 Dec 2026 (incl. leases) | {_num(t['net_debt_close'])} |
| **Entry enterprise value** | **{_num(t['ev'])}** |
| Entry EV / FY2026E Company Adjusted EBITDA | {_x(t['ev_adj'])} |
| Entry EV / FY2026E Sponsor-underwritten EBITDA | {_x(t['ev_sponsor'])} |

### 5. Operating projections (€m)
| | {op_head} |
|---|{'---|' * len(YEARS)}
{proj_rows}

FY2026E is the entry year; FY2027E–FY2031E is the holding period. Sponsor-underwritten EBITDA is Company Adjusted EBITDA less recurring share-based compensation, deducted once and never added back in cash flow.

### 6. Financing structure: sources and uses of funds at closing (31 Dec 2026)
**Uses of funds**

| Use | €m | % of total |
|---|---|---|
{use_rows}
| **Total uses** | **{_num(s['total_uses'])}** | **100.0%** |

**Sources of funds**

| Source | €m | x FY2026E Company Adjusted EBITDA | % of total |
|---|---|---|---|
{src_rows}
| **Total sources** | **{_num(s['total_sources'])}** | **{_x((t['tlb'] + t['notes'] + t['rcf_drawn']) / ebitda0)} funded debt** | **100.0%** |

Total sources equal total uses ({_m(s['total_sources'])}).{(chr(10) + chr(10) + rounding) if rounding else ''}

Opening leverage is {_x(lev)} FY2026E Company Adjusted EBITDA ({_x(t['lev_sponsor'])} Sponsor-underwritten EBITDA). Debt is sized on Company Adjusted EBITDA; neither measure is lender covenant EBITDA.

### 7. Debt repayment (closing balances, €m)
| | {debt_head} |
|---|{'---|' * len(YEARS)}
{debt_rows}

- {tlb_text}
- {notes_text}
- {rcf_text}
- Cumulative funded debt repaid over the hold: {_m(d['cum_paydown'][exit_y])}. Minimum interest cover (Company Adjusted EBITDA / net cash interest): {_x(d['coverage'][min_cov_year])} in {min_cov_year}.

### 8. Exit valuation (31 Dec 2031)
| Item | €m |
|---|---|
| FY2031E Company Adjusted EBITDA | {_num(r['exit_ebitda'])} |
| × exit multiple | {_x(r['exit_multiple'])} |
| **Exit enterprise value** | **{_num(r['exit_ev'])}** |
| Less Term Loan B | {_num(-r['tlb_exit'])} |
| Less senior secured notes | {_num(-r['notes_exit'])} |
| Less revolver drawn | {_num(-r['rcf_exit'])} |
| Less lease liabilities | {_num(-r['lease_exit'])} |
| Plus cash | {_num(r['cash_exit'])} |
| Less other financial liabilities (mainly the earn-out) | {_num(-r['other_liab_exit'])} |
| Less exit transaction costs | {_num(-r['exit_costs'])} |
| **Exit equity value (sponsor proceeds)** | **{_num(r['exit_equity'])}** |

Funded debt outstanding at exit: {', '.join(debt_at_exit)}{(' (' + ' and '.join(nil) + ' nil)') if nil else ''}.

### 9. Sponsor returns
- Sponsor equity invested {_m(r['equity_in'])}; exit proceeds {_m(r['proceeds'])}; **gross IRR {_irr(r['irr'])}, gross MOIC {_moic(r['moic'])}**.
- Value created (exit proceeds less equity invested) {_m(r['value_created'])}: EBITDA growth at the entry multiple {_sm(r['attr_growth'])}; change in multiple {_sm(r['attr_multiple'])}; net debt reduction and cash build {_sm(r['attr_deleverage'])}; fees, costs and other leakage {_sm(r['attr_other'])}.

**Gross IRR / gross MOIC, all scenarios and financing cases** (exit multiple {_x(r['exit_multiple'])})

| Scenario \\ financing case | {' | '.join(FINANCING_CASES)} |
|---|---|---|---|
{cases}

### 10. Key investment risks
1. **SMB decline:** SMB is the larger segment and is under pressure; the Downside scenario assumes a deeper and longer decline.
2. **Leverage:** at 5.0x opening leverage the sponsor equity cheque is thin and returns are highly geared to the exit value. The senior secured notes ({_m(t['notes'])}) mature after the exit date and are deducted from exit enterprise value in full.
3. **Interest rates:** the Term Loan B is floating rate (EURIBOR {_pct(res.inputs.fin('euribor'), 2)} assumed flat; no hedging modelled).
4. **Exit multiple:** returns are sensitive to the exit multiple; see section 11 and the Sensitivity Analysis module.
5. **Data limitations:** the Q2 2026 segment split and the 9M 2026 share-based compensation split are not disclosed and are assumed; the 30 Sep 2026 lease balance is estimated; Q4 2026 is a forecast.
6. **Foreign exchange:** reported revenue is exposed to the US dollar; FY2026 guidance includes a −2.3 percentage point FX effect.

### 11. Downside scenario and break-even exit multiples ({case} financing case)
- Downside: gross IRR {_irr(n['down']['irr'])}, gross MOIC {_moic(n['down']['moic'])}. For comparison, Base {_irr(n['base']['irr'])} / {_moic(n['base']['moic'])} and Upside {_irr(n['up']['irr'])} / {_moic(n['up']['moic'])}.
- The **break-even exit multiple** is the exit EV / FY2031E Company Adjusted EBITDA at which exit equity equals the equity invested (1.0x MOIC). Each scenario uses its own FY2031E EBITDA and its own net debt at exit, other financial liabilities and exit costs.

| Scenario | FY2031E Company Adjusted EBITDA (€m) | Break-even exit multiple (1.0x MOIC) | Exit multiple for 2.0x MOIC | Exit multiple for 20% gross IRR |
|---|---|---|---|---|
{be_rows}

{be_summary}

### 12. Final investment assessment
**{verdict}**

{reasons}

*Illustrative assessment produced by fixed rules from the model outputs. It is not an investment recommendation.*{footer}"""


def _assessment(res, n) -> tuple[str, str]:
    r, down = n["r"], n["down"]
    lev = n["t"]["lev_adj"]
    eq_share = n["s"]["equity_share"]
    sc = res.scenario
    be, dbe = n["be_1x"], n["down_be_1x"]
    dtxt = "" if sc == "Downside" else f" (Downside break-even: {_x(dbe)})"
    rules = [
        (r["irr"] >= 0.20, f"{sc}-case gross IRR of {_irr(r['irr'])} clears a 20% hurdle" if r["irr"] >= 0.20
         else f"{sc}-case gross IRR of {_irr(r['irr'])} is below a 20% hurdle"),
        (down["moic"] >= 1.5, f"Downside gross MOIC of {_moic(down['moic'])} is above a 1.5x capital-protection threshold"
         if down["moic"] >= 1.5 else f"Downside gross MOIC of {_moic(down['moic'])} is below a 1.5x capital-protection threshold"),
        (lev <= 4.5, f"Opening leverage of {_x(lev)} is within a 4.5x comfort level" if lev <= 4.5
         else f"Opening leverage of {_x(lev)} is above a 4.5x comfort level"),
        (eq_share >= 0.20, f"Sponsor equity is {_pct(eq_share)} of sources, above a 20% floor" if eq_share >= 0.20
         else f"Sponsor equity of {_pct(eq_share)} of sources is below a 20% floor"),
        (be < r["entry_multiple"] * 0.75,
         f"The {sc}-case break-even exit multiple of {_x(be)} is below 75% of the {_x(r['entry_multiple'])} entry multiple"
         f"{dtxt}" if be < r["entry_multiple"] * 0.75 else
         f"The {sc}-case break-even exit multiple of {_x(be)} is not below 75% of the {_x(r['entry_multiple'])} entry multiple"
         f"{dtxt}"),
    ]
    passed = sum(ok for ok, _ in rules)
    if passed == len(rules):
        verdict = "Attractive on the model's numbers: proceed to confirmatory diligence"
    elif passed >= 3:
        verdict = "Attractive with conditions: address the flagged points before proceeding"
    else:
        verdict = "Not supported as structured: returns or risk do not meet the criteria"
    bullets = "\n".join(f"- {'✓' if ok else '✗'} {txt}." for ok, txt in rules)
    return verdict, bullets + ("\n\n**Open diligence items:** SMB churn trajectory; Enterprise pipeline and 1E integration; Q4 2026 "
                               "cash generation; lease and accrued-interest balances at closing; tax structuring and interest "
                               "deductibility; earn-out terms.")


def render_ic() -> None:
    ms.case_selector()
    res = ms.current_result()
    _missing_banner(res)
    r = res.returns.values
    st.markdown('<div class="status"><b>Hypothetical acquisition analysis.</b> Not an actual TeamViewer transaction, '
                'offer or investment recommendation. Every figure below is generated from the shared model for the case '
                'selected above.</div>', unsafe_allow_html=True)
    cols = st.columns(4)
    with cols[0]:
        kpi_card("Enterprise value", _m(r["entry_ev"]), "calculated", f"{_x(r['entry_multiple'])} entry")
    with cols[1]:
        kpi_card("Sponsor equity", _m(r["equity_in"]), "calculated", f"{_pct(res.sources_uses.values['equity_share'])} of sources")
    with cols[2]:
        kpi_card("Gross IRR", _irr(r["irr"]), "calculated", f"{res.scenario}, {res.financing_case}")
    with cols[3]:
        kpi_card("Gross MOIC", _moic(r["moic"]), "calculated", f"Exit {_x(r['exit_multiple'])}")
    st.write("")
    md = ic_markdown(res)
    st.download_button("Download IC summary (Markdown)", ic_markdown(res, standalone=True), f"TeamViewer_LBO_IC_summary_{res.scenario}_{res.financing_case}.md",
                       "text/markdown")
    st.markdown(md)


# =============================================================================
# Deal Dashboard
# =============================================================================

def render_dashboard() -> None:
    ms.case_selector()
    res = ms.current_result()
    _missing_banner(res)
    f, t, s, r = res.fy2026.values, res.transaction.values, res.sources_uses.values, res.returns.values
    row1 = st.columns(4)
    cards1 = [("FY2026E revenue", _m(f["rev"]), "calculated", "9M actual + Q4 forecast"),
              ("Company Adjusted EBITDA", _m(f["adj_ebitda"]), "calculated", f"FY2026E · {_pct(f['margin'])} margin"),
              ("Sponsor-underwritten EBITDA", _m(f["sponsor_ebitda"]), "calculated", "After recurring SBC"),
              ("Entry enterprise value", _m(t["ev"]), "calculated", f"{_x(t['ev_adj'])} Company Adj. EBITDA")]
    row2 = [("Opening leverage", _x(t["lev_adj"]), "assumption", f"{_x(t['lev_sponsor'])} Sponsor EBITDA"),
            ("Funded debt", _m(t["new_debt"]), "calculated", "TLB + notes + revolver"),
            ("Sponsor equity", _m(s["sponsor_equity"]), "calculated", f"{_pct(s['equity_share'])} of sources"),
            ("Exit enterprise value", _m(r["exit_ev"]), "calculated", f"{_x(r['exit_multiple'])} FY2031E EBITDA")]
    row3 = [("Sponsor IRR (gross)", _irr(r["irr"]), "calculated", "31 Dec 2026 – 31 Dec 2031"),
            ("Sponsor MOIC (gross)", _moic(r["moic"]), "calculated", f"Proceeds {_m(r['proceeds'])}"),
            ("Entry multiple", _x(t["ev_adj"]), "calculated", f"{_x(t['ev_sponsor'])} Sponsor EBITDA"),
            ("Net leverage at exit", _x(res.debt.values["lev_total"]["FY2031E"]), "calculated", "Incl. leases")]
    for cards in (cards1, row2, row3):
        cols = row1 if cards is cards1 else st.columns(4)
        for col, (label, value, kind, note) in zip(cols, cards):
            with col:
                kpi_card(label, value, kind, note)
        st.write("")
    left, right = st.columns(2)
    with left:
        st.plotly_chart(revenue_ebitda_chart(res), width="stretch")
    with right:
        st.plotly_chart(debt_chart(res, 360), width="stretch")
    left, right = st.columns(2)
    with left:
        st.plotly_chart(capital_structure_chart(res), width="stretch")
    with right:
        st.plotly_chart(returns_comparison_chart(ms.all_results(), 360), width="stretch")
    st.plotly_chart(scenario_chart(), width="stretch")
    _status_strip(res)
    _hypothetical_note()


def revenue_ebitda_chart(res, height: int = 360) -> go.Figure:
    p = res.projection.values
    cols = ("FY2025A", "FY2026E") + HOLD_YEARS
    fig = go.Figure()
    for key, name, colour in (("rev", "Revenue", C_BLUE), ("adj_ebitda", "Company Adj. EBITDA", C_GOLD),
                              ("sponsor_ebitda", "Sponsor EBITDA", C_AQUA)):
        fig.add_bar(x=[_short(c) for c in cols], y=[p[key][c] for c in cols], name=name, marker_color=colour,
                    marker_line_color=PANEL, marker_line_width=2,
                    hovertemplate=f"{name}<br>%{{x}}: €%{{y:,.1f}}m<extra></extra>")
    fig.update_layout(barmode="group", bargap=0.2)
    fig.update_yaxes(title_text="EUR m")
    return _legend_top(apply_layout(fig, f"Revenue and EBITDA, FY2025A–FY2031E ({res.scenario}, EUR m)", height))


def capital_structure_chart(res, height: int = 360) -> go.Figure:
    t, s = res.transaction.values, res.sources_uses.values
    parts = [("Term Loan B", t["tlb"], C_BLUE), ("Senior secured notes", t["notes"], C_GOLD),
             ("Revolver drawn", t["rcf_drawn"], C_VIOLET), ("Existing cash", s["cash_used"], MUTED),
             ("Sponsor equity", s["sponsor_equity"], C_AQUA)]
    total = s["total_sources"]
    fig = go.Figure()
    for name, val, colour in parts:
        if not val or val != val or val < 0.05:
            continue
        fig.add_bar(y=["Sources"], x=[val], name=name, orientation="h", marker_color=colour,
                    marker_line_color=PANEL, marker_line_width=2,
                    text=[f"{name}<br>€{val:,.0f}m · {val / total:.0%}" if val / total >= 0.2 else ""],
                    textposition="inside", insidetextanchor="middle", textangle=0,
                    textfont=dict(color="#0B1426" if colour != C_BLUE else TEXT, size=11),
                    hovertemplate=f"{name}: €{val:,.1f}m ({val / total:.1%})<extra></extra>")
    fig.update_layout(barmode="stack", showlegend=True)
    fig.update_yaxes(visible=False)
    return _legend_top(apply_layout(fig, f"Sources at closing ({res.financing_case}): €{total:,.0f}m", height))


def scenario_chart(height: int = 340) -> go.Figure:
    allr = ms.all_results()
    case = st.session_state.get(ms.CASE_KEY, "4.0x")
    cols = ("FY2026E",) + HOLD_YEARS
    fig = go.Figure()
    for sc in SCENARIOS:
        p = allr[(sc, case)].projection.values
        vals = [p["adj_ebitda"][c] for c in cols]
        fig.add_scatter(x=[_short(c) for c in cols], y=vals, name=sc, mode="lines+markers+text",
                        line=dict(color=SCENARIO_COLOURS[sc], width=2), marker=dict(size=8, line=dict(color=PANEL, width=2)),
                        text=[""] * (len(cols) - 1) + [f"{sc} {vals[-1]:,.0f}"], textposition="middle right",
                        textfont=dict(color=TEXT, size=11),
                        hovertemplate=f"{sc}<br>%{{x}}: €%{{y:,.1f}}m<extra></extra>")
    fig.update_yaxes(title_text="EUR m")
    fig.update_xaxes(range=[-0.3, len(cols) + 0.4], tickangle=0)
    fig.update_layout(showlegend=False)
    return apply_layout(fig, f"Company Adjusted EBITDA by operating scenario ({case}, EUR m)", height)


def _status_strip(res) -> None:
    checks = res.checks
    n_fail = int((~checks["Pass"]).sum())
    msg = (f"Model integrity: {len(checks)} checks across the FY2026E build, operating model, transaction, Sources & Uses, "
           f"debt schedule and returns — {'all pass' if n_fail == 0 else f'{n_fail} FAIL'}.")
    st.markdown(f'<div class="status">{html.escape(msg)}</div>', unsafe_allow_html=True)


__all__ = ["render_debt", "render_returns", "render_sensitivity", "render_ic", "render_dashboard", "ic_markdown"]
