"""Headless Streamlit tests: the app shell and the Company Financials page render without errors."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


def test_app_default_page_renders():
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60)
    at.run()
    assert not at.exception
    assert any("Deal Dashboard" in m.value for m in at.markdown)


def _render_financials():
    import sys
    from pathlib import Path

    root = Path.cwd()
    sys.path.insert(0, str(root))
    from components import financials_view
    from models import historicals as h

    financials_view.render(h.load(root / "data" / "historical_financials.csv"))


def test_company_financials_page_renders(monkeypatch):
    monkeypatch.chdir(ROOT)
    at = AppTest.from_function(_render_financials, default_timeout=60)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert len(at.tabs) == 8
    assert len(at.dataframe) >= 10
