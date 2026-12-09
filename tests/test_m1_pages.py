"""Headless page tests for the three Milestone 1 modules: render, scenario switching, assumption edits."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


def _page(name):
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path.cwd()))
    from components import m1_views
    getattr(m1_views, name)()


def _run(name, monkeypatch, state=None):
    monkeypatch.chdir(ROOT)
    at = AppTest.from_function(_page, args=(name,), default_timeout=90)
    for k, v in (state or {}).items():
        at.session_state[k] = v
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def _text(at):
    return " ".join(m.value for m in at.markdown)


def test_operating_page_renders(monkeypatch):
    at = _run("render_operating", monkeypatch)
    assert len(at.tabs) == 7
    assert len(at.dataframe) >= 8
    assert "€738.3m" in _text(at)


def test_transaction_page_renders(monkeypatch):
    at = _run("render_transaction", monkeypatch)
    t = _text(at)
    assert "€5.913" in t and "€939.9m" in t and "€1,684.7m" in t and "€744.5m" in t
    assert any("UNAVAILABLE" in w.value for w in at.warning)
    assert any("not lender covenant" in i.value or "Neither is lender covenant EBITDA" in i.value for i in at.info)


def test_sources_uses_page_renders_and_balances(monkeypatch):
    at = _run("render_sources_uses", monkeypatch)
    t = _text(at)
    assert "€1,830.5m" in t and "€508.6m" in t and "9 / 9" in t
    assert not at.warning


def test_aggressive_case_shows_warnings(monkeypatch):
    at = _run("render_sources_uses", monkeypatch, {"m1_financing_case": "5.0x"})
    assert "€200.6m" in _text(at)
    assert len(at.warning) == 2


def test_scenario_switch_changes_page(monkeypatch):
    at = _run("render_operating", monkeypatch, {"m1_scenario": "Downside"})
    assert "€734.5m" in _text(at)
    assert at.warning  # downside Q4 margin flag is shown, not hidden


def test_assumption_override_flows_to_all_pages(monkeypatch):
    ov = {("transaction", "offer_premium"): 0.40}
    at = _run("render_transaction", monkeypatch, {"m1_overrides": ov})
    assert "€6.132" in _text(at)
    at2 = _run("render_sources_uses", monkeypatch, {"m1_overrides": ov})
    assert "€508.6m" not in _text(at2)


def test_missing_data_banner(monkeypatch):
    # an override that blanks a sourced value is treated as missing
    at = _run("render_transaction", monkeypatch, {"m1_overrides": {("sourced", "cash_q3"): float("nan")}})
    assert at.error and "Missing input data" in at.error[0].value


def test_unresolved_liability_is_shown_not_plugged(monkeypatch):
    ov = {("transaction", "loan_items_remainder_treatment"): 0}
    at = _run("render_sources_uses", monkeypatch, {"m1_overrides": ov})
    t = _text(at)
    assert "Not determined" in t
    assert at.error and "not balanced" in at.error[0].value
