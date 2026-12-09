"""TEAMVIEWER — LEVERAGED BUYOUT ANALYSIS

Entry point. Run with:  streamlit run app.py

All nine modules run on one shared financial model (models/engine.py): FY2026E build ->
operating model -> transaction -> Sources & Uses -> debt schedule -> returns, with the
sensitivity tables re-running that chain. Company Financials shows the approved Phase 2
historical dataset (read only).
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from components import financials_view, m1_views, m2_views
from components.sidebar import APP_TITLE, MODULES, SECTIONS, Module, render_sidebar_footer
from components.tables import data_legend

ROOT = Path(__file__).resolve().parent
HISTORICALS_PATH = ROOT / "data" / "historical_financials.csv"

st.set_page_config(page_title="TeamViewer LBO Analysis", page_icon=":material/analytics:", layout="wide")

CSS = """
<style>
  /* Streamlit's fixed top bar (stHeader) is 3.75rem tall and opaque on hosted deployments and narrow
     screens, so the page must start below it: bar height + 1.5rem breathing space. */
  .block-container, [data-testid="stMainBlockContainer"] { padding-top: 5.25rem !important; max-width: 1280px; }
  h1, h2, h3 { letter-spacing: -0.01em; font-weight: 600; }
  .page-head { display: block; overflow: visible; margin: 0; padding: 0; }
  .eyebrow { display: block; color: #8A96AB; font-size: 0.72rem; line-height: 1.5; letter-spacing: 0.14em;
             font-weight: 600; margin: 0; padding: 0; overflow: visible; white-space: normal; overflow-wrap: anywhere; }
  .page-title { font-size: 1.75rem; line-height: 1.25; font-weight: 600; margin: 0.35rem 0 0.3rem 0; color: #E6EAF1; }
  @media (max-width: 640px) {
    .block-container, [data-testid="stMainBlockContainer"] { padding-top: 4.75rem !important;
                                                              padding-left: 1rem !important; padding-right: 1rem !important; }
    .eyebrow { font-size: 0.66rem; letter-spacing: 0.1em; }
    .page-title { font-size: 1.45rem; }
  }
  .page-summary { color: #AEB8C9; margin-bottom: 1.1rem; }
  .rule { border-top: 1px solid #24314A; margin: 0.4rem 0 1.4rem 0; }
  .kpi-card { background: #131E33; border: 1px solid #24314A; border-radius: 4px; padding: 14px 16px; height: 100%; }
  .kpi-label { color: #8A96AB; font-size: 0.72rem; letter-spacing: 0.08em; text-transform: uppercase; }
  .kpi-value { color: #E6EAF1; font-size: 1.6rem; font-weight: 600; margin: 4px 0 8px 0; font-variant-numeric: tabular-nums; }
  .kpi-foot { display: flex; gap: 8px; align-items: center; }
  .kpi-note { color: #8A96AB; font-size: 0.72rem; }
  .tag { font-size: 0.66rem; letter-spacing: 0.06em; text-transform: uppercase; padding: 2px 7px; border-radius: 2px; border: 1px solid; }
  .tag-reported   { color: #E6EAF1; border-color: #8A96AB; }
  .tag-calculated { color: #8FB0E3; border-color: #4F7CC4; }
  .tag-assumption { color: #D9B86C; border-color: #8C7440; }
  .tag-pending    { color: #8A96AB; border-color: #3A4760; }
  .legend { display: flex; gap: 10px; margin: 0.2rem 0 1rem 0; }
  .status { background: #131E33; border-left: 3px solid #4F7CC4; padding: 10px 14px; color: #AEB8C9; font-size: 0.88rem; margin-bottom: 1.2rem; }
  .sidebar-foot { color: #6F7B91; font-size: 0.7rem; line-height: 1.4; margin-top: 1.5rem; }
</style>
"""


def page_header(module: Module) -> None:
    st.markdown(
        f'<div class="page-head"><div class="eyebrow">{APP_TITLE} &nbsp;·&nbsp; MODULE {module.number} OF {len(MODULES)}</div>'
        f'<div class="page-title">{module.title}</div>'
        f'<div class="page-summary">{module.summary}</div></div>'
        '<div class="rule"></div>',
        unsafe_allow_html=True,
    )


def render_dashboard(module: Module) -> None:
    page_header(module)
    data_legend()
    m2_views.render_dashboard()


def render_financials(module: Module) -> None:
    page_header(module)
    financials_view.render(financials_view.load_cached(HISTORICALS_PATH))


def _m1(renderer):
    def render(module: Module) -> None:
        page_header(module)
        data_legend()
        renderer()
    return render


RENDERERS = {"dashboard": render_dashboard, "financials": render_financials,
             "operating-model": _m1(m1_views.render_operating), "assumptions": _m1(m1_views.render_transaction),
             "sources-uses": _m1(m1_views.render_sources_uses), "debt-schedule": _m1(m2_views.render_debt),
             "returns": _m1(m2_views.render_returns), "sensitivity": _m1(m2_views.render_sensitivity),
             "ic-summary": _m1(m2_views.render_ic)}


def make_page(module: Module) -> st.Page:
    renderer = RENDERERS[module.slug]
    return st.Page(
        lambda m=module, r=renderer: r(m),
        title=f"{module.number}. {module.nav_label or module.title}",
        icon=module.icon,
        url_path=module.slug,
        default=module.number == 1,
    )


def main() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
    pages = {section: [make_page(m) for m in MODULES if m.section == section] for section in SECTIONS}
    nav = st.navigation(pages, position="sidebar")
    render_sidebar_footer()
    nav.run()


main()
