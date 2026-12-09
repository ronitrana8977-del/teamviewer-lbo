"""Company Financials page: statements, company measures, pro forma, validation."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components.charts import SERIES, apply_layout
from components.tables import kpi_card
from models import historicals as h
from utils.formatting import MISSING

STATUS_COLOUR = {
    "VERIFIED": "#E6EAF1",
    "VERIFIED_SINGLE_SOURCE": "#8FB0E3",
    "RESEARCH_REQUIRED": "#D9B86C",
    "UNAVAILABLE": "#6F7B91",
}
STATUS_TEXT = {"RESEARCH_REQUIRED": "⚑ research", "UNAVAILABLE": "n/d"}


LEVERAGE_BASIS = {"net_leverage_billings": "billings-based", "net_leverage": "revenue-based",
                  "net_leverage_pf": "pro forma"}


def _page_key(page: str):
    return (0, int(page)) if page.isdigit() else (1, page)


def _fit_height(rows: int) -> int:
    """Pixel height that shows every row of a table without an inner scroll bar."""
    return 38 + 35 * rows


def _k_to_m(v):
    return None if v is None else v / 1000.0


def _ratio(v) -> str:
    return MISSING if v is None else f"{v:.2f}x"


def _fmt(v, unit: str) -> str:
    if v is None or pd.isna(v):
        return MISSING
    if unit == "EUR k":
        v = v / 1000.0
        dec = 1
    elif unit in ("EUR m",):
        dec = 1
    elif unit == "EUR per share":
        return f"{v:.2f}"
    elif unit == "x":
        return f"{v:.1f}x"
    else:
        return f"{v:,.0f}"
    body = f"{abs(v):,.{dec}f}"
    return f"({body})" if v < 0 else body


def _styled_statement(df: pd.DataFrame, statement: str, basis: str | None = None):
    values = h.statement_view(df, statement, basis)
    status = h.status_view(df, statement, basis)
    years = [c for c in values.columns if c.startswith("FY")]
    shown = pd.DataFrame({"Line item": values["Line item"]})
    unit_col = values["Unit"].replace({"EUR k": "EUR m"})
    for y in years:
        cells = []
        for i, row in values.iterrows():
            stt = status.loc[row["key"], y] if y in status.columns else None
            v = row[y]
            if (v is None or pd.isna(v)) and stt in STATUS_TEXT:
                cells.append(STATUS_TEXT[stt])
            elif row["key"] == "basic_shares":
                # printed in units up to FY2023 and in thousands from FY2024: show millions
                u = df[(df.metric == "basic_shares") & (df.fiscal_year == y)]["unit"].iloc[0]
                cells.append(f"{v / (1000 if u == 'thousand shares' else 1_000_000):,.1f}")
            else:
                cells.append(_fmt(v, row["Unit"]))
        shown[y] = cells
    shown["Unit"] = [("m shares" if k == "basic_shares" else u) for k, u in zip(values["key"], unit_col)]

    def colour(col):
        if col.name not in years:
            return [""] * len(col)
        out = []
        for key in values["key"]:
            stt = status.loc[key, col.name] if col.name in status.columns else None
            out.append(f"color: {STATUS_COLOUR.get(stt, '#8A96AB')}")
        return out

    return shown.style.apply(colour, axis=0)


def _status_legend() -> None:
    items = [
        ("VERIFIED", "Verified: official document, ties arithmetically, confirmed by a second official document"),
        ("VERIFIED_SINGLE_SOURCE", "Single-source verified: one official document, ties arithmetically"),
        ("RESEARCH_REQUIRED", "⚑ Research required: not yet captured"),
        ("UNAVAILABLE", "n/d: not disclosed or line not presented that year"),
    ]
    st.markdown(
        '<div class="legend" style="flex-wrap:wrap">' + "".join(
            f'<span class="tag" style="color:{STATUS_COLOUR[k]};border-color:{STATUS_COLOUR[k]}55">{t}</span>'
            for k, t in items) + "</div>",
        unsafe_allow_html=True,
    )


def _sources_line(df: pd.DataFrame, statement: str, basis: str | None = None) -> None:
    sub = h.primary(df)
    sub = sub[(sub["statement"] == statement) & sub["value"].notna()]
    if basis:
        sub = sub[sub["basis"] == basis]
    pairs = sub.groupby("source_id")["fiscal_year"].agg(lambda s: ", ".join(sorted(set(s))))
    docs = sub.drop_duplicates("source_id").set_index("source_id")
    lines = [f"- **{sid}** ({pairs[sid]}): [{docs.loc[sid, 'source_document']}]({docs.loc[sid, 'source_url']}), "
             f"pages: {', '.join(sorted(set(sub[sub.source_id == sid]['page_reference']), key=_page_key))}" for sid in pairs.index]
    st.caption("Sources")
    st.markdown("\n".join(lines))


def _chart_revenue_ebitda(df: pd.DataFrame) -> go.Figure:
    years = list(h.YEARS)
    rev = [_k_to_m(h.value(df, "revenue", y)) for y in years]  # a missing year stays a gap, never zero
    adj = [h.value(df, "adj_ebitda", y) for y in years]
    fig = go.Figure()
    fig.add_bar(x=years, y=rev, name="Revenue (IFRS)", marker_color=SERIES[0],
                hovertemplate="%{x}<br>Revenue: €%{y:,.1f}m<extra></extra>")
    fig.add_bar(x=years, y=adj, name="Adjusted EBITDA (company APM)", marker_color=SERIES[1],
                hovertemplate="%{x}<br>Adjusted EBITDA: €%{y:,.1f}m<extra></extra>")
    fig.update_layout(barmode="group", bargap=0.35, bargroupgap=0.08)
    fig.update_yaxes(title_text="EUR m")
    return apply_layout(fig, "Revenue and adjusted EBITDA (reported, EUR m)")


def _chart_segments(df: pd.DataFrame) -> go.Figure:
    years = [y for y in h.YEARS if h.value(df, "rev_smb", y) is not None]
    fig = go.Figure()
    for i, (key, name) in enumerate((("rev_smb", "SMB"), ("rev_ent", "Enterprise"))):
        vals = [_k_to_m(h.value(df, key, y)) for y in years]
        fig.add_bar(x=years, y=vals, name=name, marker_color=SERIES[i],
                    marker_line_color="#131E33", marker_line_width=2,
                    hovertemplate=f"%{{x}}<br>{name}: €%{{y:,.1f}}m<extra></extra>")
    fig.update_layout(barmode="stack", bargap=0.45, legend_traceorder="normal")
    fig.update_yaxes(title_text="EUR m")
    return apply_layout(fig, "Revenue by customer group (IFRS, EUR m)")


def render(df: pd.DataFrame) -> None:
    checks = h.run_checks(df)
    cf = h.checks_frame(checks)
    prim = h.primary(df)
    n_ver = int((prim["status"] == "VERIFIED").sum())
    n_src = int((prim["status"] == "VERIFIED_SINGLE_SOURCE").sum())
    n_res = int((prim["status"] == "RESEARCH_REQUIRED").sum())
    n_na = int((prim["status"] == "UNAVAILABLE").sum())
    n_fail = int((cf["Result"] == "FAIL").sum())
    n_pass = int((cf["Result"] == "PASS").sum())

    cols = st.columns(5)
    with cols[0]:
        kpi_card("Data points", f"{len(prim)}", "reported", "FY21–FY25")
    with cols[1]:
        kpi_card("Verified", f"{n_ver}", "reported", "2 sources agree")
    with cols[2]:
        kpi_card("Single-source", f"{n_src}", "reported", "1 official document")
    with cols[3]:
        kpi_card("Research / n.d.", f"{n_res} / {n_na}", "pending", "left blank")
    with cols[4]:
        kpi_card("Checks passed", f"{n_pass} / {n_pass + n_fail}", "calculated", f"{n_fail} failed")
    st.write("")
    st.markdown(
        '<div class="status">Statement figures are from the audited consolidated financial statements in '
        "TeamViewer's annual reports (printed page cited for every figure), cross-checked against the next "
        "year's comparatives and the results releases. Amounts are shown in EUR m, converted from the EUR thousand printed in the "
        "statements; the CSV keeps the exact printed values. Pro forma figures (1E as if owned all year) "
        "appear only in the Pro forma tab.</div>",
        unsafe_allow_html=True,
    )
    _status_legend()

    tabs = st.tabs(["Income statement", "Balance sheet", "Cash flow", "Company measures (non-IFRS)",
                    "Segments", "Pro forma", "Validation", "Data & sources"])
    with tabs[0]:
        left, right = st.columns(2)
        with left:
            st.plotly_chart(_chart_revenue_ebitda(df), width="stretch")
        with right:
            st.plotly_chart(_chart_segments(df), width="stretch")
        st.dataframe(_styled_statement(df, "IS", (h.IFRS, h.IFRS_NOTES)), hide_index=True, width="stretch", height=740)
        restated = df[df["version"] == "restated"][["fiscal_year", "label", "value", "unit", "notes"]]
        if not restated.empty:
            st.caption("Restated presentation (FY2024 release) of FY2023 financial result")
            st.dataframe(restated, hide_index=True, width="stretch")
        _sources_line(df, "IS")
    with tabs[1]:
        st.dataframe(_styled_statement(df, "BS", h.IFRS), hide_index=True, width="stretch", height=1400)
        _sources_line(df, "BS", h.IFRS)
        st.markdown("**Financial liabilities: loans vs lease liabilities** (notes). The balance-sheet line "
                    "'Financial liabilities' = loans + lease liabilities. 'Other financial liabilities' is a separate line.")
        st.dataframe(_styled_statement(df, "BS", h.IFRS_NOTES), hide_index=True, width="stretch")
        _sources_line(df, "BS", h.IFRS_NOTES)
        st.markdown("**Net debt bridge** <span class='tag tag-calculated'>Calculated</span>", unsafe_allow_html=True)
        bridge = {y: h.net_debt_bridge(df, y) for y in h.YEARS}
        nb = pd.DataFrame({y: {k: _fmt(v, "EUR k") for k, v in b.items()} for y, b in bridge.items() if b}).rename(index={
            "loans": "Loans and borrowings", "leases": "Lease liabilities", "gross_debt": "Gross financial debt (loans + leases)",
            "cash": "Cash and cash equivalents", "net_debt": "Net debt incl. leases (= company net financial liabilities)",
            "net_debt_ex_leases": "Net debt excl. leases"})
        st.dataframe(nb, width="stretch")
        st.caption("EUR m. Leases are counted once: they come from the notes split of the balance-sheet line, "
                   "which is never added on top. Other financial liabilities are excluded, as in the company definition.")
    with tabs[2]:
        st.dataframe(_styled_statement(df, "CF"), hide_index=True, width="stretch", height=940)
        _sources_line(df, "CF")
        st.markdown("**Depreciation and amortisation by asset class** (notes)")
        st.dataframe(_styled_statement(df, "NOTE"), hide_index=True, width="stretch")
        _sources_line(df, "NOTE")
    with tabs[3]:
        st.markdown("Management's alternative performance measures. Definitions changed over time; see notes "
                    "in the data tab. Not a substitute for IFRS figures.")
        kpi = _styled_statement(df, "KPI")
        st.dataframe(kpi, hide_index=True, width="stretch", height=_fit_height(len(kpi.data)))
        _sources_line(df, "KPI")
        st.markdown("**FCFE bridge** <span class='tag tag-calculated'>Calculated</span> from IFRS cash-flow lines "
                    "(company definition: operating cash flow - capex - lease principal - interest paid)",
                    unsafe_allow_html=True)
        bridge = {}
        for y in h.YEARS:
            f = h.fcfe_from_ifrs(df, y)
            adj = h.value(df, "fcfe_adjustments", y)
            bridge[y] = {"FCFE before adjustments (unrounded, EUR k)": f"{f:,.0f}" if f is not None else MISSING,
                         "Adjustment for non-recurring outflows (EUR m)": f"{adj:.1f}" if adj is not None else "none",
                         "Bridge result (EUR m)": f"{f / 1000 + (adj or 0):.3f}" if f is not None else MISSING,
                         "Company headline FCFE (EUR m)": _fmt(h.value(df, "levered_fcf_adj", y), "EUR m")}
        st.dataframe(pd.DataFrame(bridge), width="stretch")
        st.markdown("**Net leverage** <span class='tag tag-calculated'>Calculated</span> net financial liabilities "
                    "divided by each adjusted EBITDA measure, next to the ratio the company published",
                    unsafe_allow_html=True)
        lev = {}
        for y in h.YEARS:
            pub = [(k, h.value(df, k, y)) for k in ("net_leverage_billings", "net_leverage", "net_leverage_pf")]
            lev[y] = {
                "Net fin. liabilities (€m)": _fmt(h.value(df, "net_fin_liab", y), "EUR m"),
                "÷ Adj. EBITDA": _ratio(h.net_leverage(df, y, "adj_ebitda")),
                "÷ Adj. Billings EBITDA": _ratio(h.net_leverage(df, y, "adj_billings_ebitda")),
                "÷ Pro forma adj. EBITDA": _ratio(h.net_leverage(df, y, "pf_adj_ebitda")),
                "Company-published": "; ".join(f"{v:.1f}x ({LEVERAGE_BASIS[k]})" for k, v in pub if v is not None) or MISSING,
            }
        st.dataframe(pd.DataFrame(lev).T, width="stretch")
        st.caption("The company's denominator changed: billings-based adjusted EBITDA to FY2022, revenue-based from "
                   "FY2023, and pro forma adjusted EBITDA (1E for the full year) at FY2025. Columns marked ÷ are "
                   "calculated here. Calculated ratios are "
                   "shown to two decimals so that rounding to the published one decimal is visible.")
    with tabs[4]:
        st.dataframe(_styled_statement(df, "SEG"), hide_index=True, width="stretch")
        _sources_line(df, "SEG")
    with tabs[5]:
        st.markdown("Company-published pro forma figures: 1E (acquired 31 Jan 2025) included as if owned for the "
                    "full period (from 1 Jan 2024), plus reversal of the deferred-revenue haircut. **Not comparable "
                    "with the IFRS tabs and not used as IFRS history.**")
        st.dataframe(_styled_statement(df, "PF"), hide_index=True, width="stretch")
        _sources_line(df, "PF")
    with tabs[6]:
        st.markdown("Arithmetic checks on the transcribed figures (tolerance ±3 EUR k for statements, "
                    "±0.15 EUR m for one-decimal KPIs). SKIPPED means an input is missing.")
        result = st.segmented_control("Show", ["All", "PASS", "FAIL", "SKIPPED"], default="All")
        view = cf if result in (None, "All") else cf[cf["Result"] == result]
        st.dataframe(view, hide_index=True, width="stretch", height=600)
    with tabs[7]:
        c1, c2, c3, c4 = st.columns(4)
        stmt = c1.multiselect("Statement", sorted(df["statement"].unique()))
        basis = c2.multiselect("Basis", sorted(df["basis"].unique()))
        stat = c3.multiselect("Status", list(h.STATUS_ORDER))
        year = c4.multiselect("Year", list(h.YEARS))
        view = df
        if basis:
            view = view[view["basis"].isin(basis)]
        if stmt:
            view = view[view["statement"].isin(stmt)]
        if stat:
            view = view[view["status"].isin(stat)]
        if year:
            view = view[view["fiscal_year"].isin(year)]
        st.dataframe(view, hide_index=True, width="stretch", height=600,
                     column_config={"source_url": st.column_config.LinkColumn("source_url")})
        st.caption("Full source register and discrepancy log: data/sources.md")


def load_cached(path: Path) -> pd.DataFrame:
    return _load(str(path), path.stat().st_mtime)


@st.cache_data
def _load(path: str, mtime: float) -> pd.DataFrame:
    return h.load(Path(path))
