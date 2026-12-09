"""Navigation registry and sidebar branding.

`MODULES` is the single source of truth for the nine modules: app.py turns
each entry into a page, and the sidebar groups them by section.
"""

from __future__ import annotations

from dataclasses import dataclass

import streamlit as st

APP_TITLE = "TEAMVIEWER — LEVERAGED BUYOUT ANALYSIS"


@dataclass(frozen=True)
class Module:
    number: int
    title: str
    slug: str
    section: str
    icon: str
    summary: str
    planned: tuple[str, ...]
    nav_label: str = ""  # shorter sidebar label, if the title is too long


MODULES: tuple[Module, ...] = (
    Module(1, "Deal Dashboard", "dashboard", "Overview", ":material/dashboard:",
           "Headline view of the hypothetical buyout: valuation, financing, deleveraging and sponsor returns.",
           ("Entry and exit valuation KPIs", "IRR and MOIC by case", "Capital structure at entry",
            "Leverage path over the holding period")),
    Module(2, "Company Financials", "financials", "Company", ":material/account_balance:",
           "Historical TeamViewer SE financials from official investor relations reports.",
           ("IFRS reported income statement and cash flow items", "Company-adjusted (non-IFRS) measures shown separately",
            "Source document and page for every figure", "Research status per data point")),
    Module(3, "Operating Model", "operating-model", "Company", ":material/trending_up:",
           "Five-year projection of revenue, EBITDA and free cash flow.",
           ("Downside, base and upside cases", "Editable growth, margin, capex and working capital drivers",
            "Unlevered free cash flow build")),
    Module(4, "Transaction Assumptions", "assumptions", "Transaction", ":material/tune:",
           "Offer price, share bridge, net debt to closing, enterprise value and financing.",
           ("Offer premium and entry multiple", "Debt tranches, pricing and amortisation",
            "Fees and minimum cash", "Exit multiple and timing")),
    Module(5, "Sources & Uses", "sources-uses", "Transaction", ":material/balance:",
           "Funding of the purchase, with a balance check.",
           ("Equity purchase price and refinanced debt", "Transaction and financing fees",
            "Debt and sponsor equity funding", "Sources = Uses check")),
    Module(6, "Debt Schedule", "debt-schedule", "Financing", ":material/account_tree:",
           "Five-year schedule of the Term Loan B, notes and revolver: interest, amortisation, sweep and leverage.",
           ("Mandatory amortisation and cash sweep", "Interest on opening balances (no circularity)",
            "Leverage and coverage ratios")),
    Module(7, "LBO Returns", "returns", "Returns", ":material/paid:",
           "Exit valuation, sponsor proceeds, gross IRR and MOIC, and value creation.",
           ("Exit enterprise and equity value", "IRR and MOIC", "Returns attribution: EBITDA growth, multiple, deleveraging")),
    Module(8, "Sensitivity Analysis", "sensitivity", "Returns", ":material/grid_on:",
           "Two-way IRR and MOIC grids, each cell a full re-run of the model.",
           ("Entry vs exit multiple", "Leverage vs EBITDA growth", "IRR and MOIC grids")),
    Module(9, "Investment Committee Summary", "ic-summary", "Returns", ":material/description:",
           "Investment committee summary generated from the model (hypothetical).",
           ("Thesis and key risks", "Returns by case", "Recommendation and open diligence items"),
           nav_label="IC Summary"),
)

SECTIONS = ("Overview", "Company", "Transaction", "Financing", "Returns")


def render_sidebar_footer() -> None:
    """Disclaimer at the bottom of the sidebar."""
    with st.sidebar:
        st.markdown(
            '<div class="sidebar-foot">Hypothetical transaction for analytical purposes only. '
            "Not affiliated with or endorsed by TeamViewer SE. Not investment advice.</div>",
            unsafe_allow_html=True,
        )
