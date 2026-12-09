"""Headless page tests for the Deal Dashboard, Debt Schedule, LBO Returns, Sensitivity and IC Summary."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


def _page(name):
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path.cwd()))
    from components import m2_views
    getattr(m2_views, name)()


def _run(name, monkeypatch, state=None):
    monkeypatch.chdir(ROOT)
    at = AppTest.from_function(_page, args=(name,), default_timeout=180)
    for k, v in (state or {}).items():
        at.session_state[k] = v
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def _text(at):
    return " ".join(m.value for m in at.markdown)


def test_dashboard_renders_live_kpis(monkeypatch):
    at = _run("render_dashboard", monkeypatch)
    t = _text(at)
    for s in ("€738.3m", "€317.5m", "€309.4m", "€1,684.7m", "4.00x", "€1,269.9m", "€508.6m", "28.6%", "3.51x"):
        assert s in t, s
    assert "Pending" not in t and "awaiting" not in t.lower()
    assert "all pass" in t


def test_debt_page(monkeypatch):
    at = _run("render_debt", monkeypatch)
    assert len(at.tabs) == 5 and len(at.dataframe) >= 4
    assert "€1,269.9m" in _text(at)
    assert not at.error


def test_returns_page_and_exit_multiple_input(monkeypatch):
    at = _run("render_returns", monkeypatch)
    assert "28.6%" in _text(at) and "3.51x" in _text(at)
    at.number_input(key="ni_exit_multiple").set_value(6.3).run()
    assert not at.exception
    assert "28.6%" not in _text(at)


def test_sensitivity_page(monkeypatch):
    at = _run("render_sensitivity", monkeypatch)
    assert len(at.tabs) == 4
    assert len(at.dataframe) == 10        # 5 grids x (IRR, MOIC)


def test_ic_summary(monkeypatch):
    at = _run("render_ic", monkeypatch)
    t = _text(at)
    assert "Hypothetical acquisition analysis" in t
    for heading in ("Company overview", "Investment thesis", "Transaction overview", "Entry valuation", "Operating projections",
                    "Financing structure", "Debt repayment", "Exit valuation", "Sponsor returns", "Key investment risks",
                    "Downside scenario", "Final investment assessment"):
        assert heading in t, heading
    assert "not an investment recommendation" in t


@pytest.mark.parametrize("scenario,case", [("Downside", "5.0x"), ("Upside", "4.5x")])
def test_pages_follow_the_selection(monkeypatch, scenario, case):
    from models import engine
    r = engine.run(scenario, case).returns.values
    at = _run("render_returns", monkeypatch, {"m1_scenario": scenario, "m1_financing_case": case})
    assert f"{r['irr'] * 100:.1f}%" in _text(at)


# --- IC Markdown report: headline figures must match the application ---------------------------

def _ic(scenario, case):
    from components.m2_views import ic_markdown
    from models import engine
    res = engine.run(scenario, case)
    return res, ic_markdown(res, standalone=True)


@pytest.mark.parametrize("scenario", ["Downside", "Base", "Upside"])
@pytest.mark.parametrize("case", ["4.0x", "4.5x", "5.0x"])
def test_ic_report_headlines_match_model(scenario, case):
    res, md = _ic(scenario, case)
    r, t, s, f = res.returns.values, res.transaction.values, res.sources_uses.values, res.fy2026.values
    for fig in (f"gross IRR {r['irr'] * 100:.1f}%", f"gross MOIC {r['moic']:.2f}x",
                f"Sponsor equity invested €{r['equity_in']:,.1f}m", f"exit proceeds €{r['proceeds']:,.1f}m",
                f"**Entry enterprise value** | **{t['ev']:,.1f}**", f"**Total uses** | **{s['total_uses']:,.1f}**",
                f"**Total sources** | **{s['total_sources']:,.1f}**", f"FY2026E revenue €{f['rev']:,.1f}m",
                f"**Exit enterprise value** | **{r['exit_ev']:,.1f}**", f"**Exit equity value (sponsor proceeds)** | **{r['exit_equity']:,.1f}**"):
        assert fig in md, (scenario, case, fig)
    assert "Reconciliation error" not in md
    assert "€-" not in md                      # negative euro amounts use a minus sign or brackets


def test_ic_report_base_case_wording():
    _, md = _ic("Base", "4.0x")
    assert "### 6. Financing structure: sources and uses of funds" in md and "**Uses of funds**" in md and "**Sources of funds**" in md
    for line in ("Purchase of equity", "Refinancing of existing loans (principal)", "Accrued interest on refinanced loans",
                 "Other carrying-amount items on refinanced loans, settled", "Break costs", "Transaction costs",
                 "Financing fees and OID", "Cash to balance sheet"):
        assert f"| {line}" in md, line
    assert "display rounding only" in md and "€1,830.535m" in md
    assert "The €952.5m Term Loan B is fully repaid during the holding period" in md
    assert "The €317.5m senior secured notes are a bullet instrument and remain outstanding at exit" in md
    assert "| Base (case shown) | 388.7 | 1.98x |" in md and "| Downside | 319.1 | 3.24x |" in md
    assert "in the Base case shown, the break-even exit multiple is **1.98x**; in the Downside case it is **3.24x**" in md
    assert md.startswith("# TeamViewer SE: hypothetical leveraged buyout")


def test_ic_breakeven_reproduces_equity():
    """At the break-even multiple, the exit bridge returns exactly the equity invested."""
    from components.m2_views import breakeven_multiple
    res, _ = _ic("Downside", "4.0x")
    rv, c = res.returns.values, res.inputs.tx("exit_cost_pct")
    m = breakeven_multiple(rv, c, rv["equity_in"])
    ev = m * rv["exit_ebitda"]
    equity = ev - rv["net_debt_exit"] - rv["other_liab_exit"] - c * ev
    assert abs(equity - rv["equity_in"]) < 1e-6
