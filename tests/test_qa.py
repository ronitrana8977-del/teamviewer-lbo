"""Phase 2 QA tests: data loading and missing data, source links and register, page ranges,
net leverage, rounding tolerance, charts, imports and project files."""

import importlib
import os
import re
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd
import pytest

from components import financials_view as fv
from models import historicals as h

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "historical_financials.csv"
SOURCES_MD = ROOT / "data" / "sources.md"

COLUMNS = ["metric", "label", "statement", "fiscal_year", "period_end", "value", "unit", "currency", "basis",
           "version", "source_id", "source_document", "source_url", "page_reference", "audited", "accessed_via",
           "retrieved_on", "status", "cross_check", "notes"]
# Official hosts only (TeamViewer IR and its hosting provider EQS)
OFFICIAL_HOSTS = {"ir.teamviewer.com", "ir-api.eqs.com", "irpages2.eqs.com"}
# PDF page counts of the documents as downloaded on 2026-12-09
PAGE_COUNTS = {"A21": 196, "A22": 213, "A23": 206, "A24": 237, "A25": 241,
               "S1": 19, "S5": 12, "S6": 14, "S8": 14}


@pytest.fixture(scope="module")
def df():
    return h.load(DATA)


# --- CSV loading and missing data -------------------------------------------------------------

def test_csv_has_expected_columns_and_types(df):
    assert list(df.columns) == COLUMNS
    assert pd.api.types.is_float_dtype(df["value"])
    assert df["fiscal_year"].isin(h.YEARS).all()
    assert (df["period_end"] == df["fiscal_year"].str[2:] + "-12-31").all()


def test_dataset_counts(df):
    p = h.primary(df)
    counts = p["status"].value_counts().to_dict()
    assert len(df) == 568 and len(p) == 561
    assert counts == {"VERIFIED": 522, "VERIFIED_SINGLE_SOURCE": 29, "UNAVAILABLE": 10}


def test_every_metric_has_label_unit_and_definition(df):
    for metric, sub in df.groupby("metric"):
        assert sub["label"].nunique() == 1 and sub["label"].iloc[0], metric
        assert sub["unit"].nunique() == 1 and sub["unit"].iloc[0], metric
        assert sub["statement"].nunique() == 1, metric


def _tiny_csv(tmp_path, rows):
    base = {c: "" for c in COLUMNS}
    frame = pd.DataFrame([{**base, **r} for r in rows])
    path = tmp_path / "tiny.csv"
    frame.to_csv(path, index=False)
    return path


def test_missing_values_load_as_blank_not_zero(tmp_path):
    path = _tiny_csv(tmp_path, [
        {"metric": "revenue", "statement": "IS", "fiscal_year": "FY2021", "value": "", "unit": "EUR k",
         "basis": h.IFRS, "version": "as reported", "status": "UNAVAILABLE"},
        {"metric": "ebit", "statement": "IS", "fiscal_year": "FY2021", "value": "1000", "unit": "EUR k",
         "basis": h.IFRS, "version": "as reported", "status": "VERIFIED"},
    ])
    tiny = h.load(path)
    assert h.value(tiny, "revenue", "FY2021") is None
    assert h.value(tiny, "ebit", "FY2021") == 1000.0
    assert h.value(tiny, "ebit", "FY2022") is None            # absent row
    assert h.fcfe_from_ifrs(tiny, "FY2021") is None            # incomplete inputs give no result
    assert h.net_debt_bridge(tiny, "FY2021") is None
    assert h.net_leverage(tiny, "FY2021") is None


def test_checks_skip_rather_than_fail_on_missing_inputs(tmp_path):
    path = _tiny_csv(tmp_path, [{"metric": "revenue", "statement": "IS", "fiscal_year": "FY2021",
                                 "value": "100", "unit": "EUR k", "basis": h.IFRS, "version": "as reported"}])
    frame = h.checks_frame(h.run_checks(h.load(path)))
    assert set(frame["Result"]) == {"SKIPPED"}


def test_formatting_of_missing_and_units():
    assert fv._fmt(None, "EUR k") == fv.MISSING
    assert fv._fmt(float("nan"), "EUR m") == fv.MISSING
    assert fv._fmt(-1234.0, "EUR k") == "(1.2)"
    assert fv._fmt(2.6, "x") == "2.6x"
    assert fv._fmt(0.58, "EUR per share") == "0.58"


# --- Charts ------------------------------------------------------------------------------------

def test_revenue_chart_matches_data(df):
    fig = fv._chart_revenue_ebitda(df)
    assert len(fig.data) == 2
    rev = list(fig.data[0].y)
    assert list(fig.data[0].x) == list(h.YEARS)
    assert rev == pytest.approx([h.value(df, "revenue", y) / 1000 for y in h.YEARS])
    assert list(fig.data[1].y) == pytest.approx([h.value(df, "adj_ebitda", y) for y in h.YEARS])


def test_segment_chart_sums_to_revenue(df):
    fig = fv._chart_segments(df)
    totals = [a + b for a, b in zip(fig.data[0].y, fig.data[1].y)]
    assert totals == pytest.approx([h.value(df, "revenue", y) / 1000 for y in fig.data[0].x], abs=0.01)


def test_charts_survive_missing_data(df):
    gappy = df.copy()
    gappy.loc[(gappy["metric"].isin(["revenue", "rev_ent"])) & (gappy["fiscal_year"] == "FY2023"), "value"] = None
    fig = fv._chart_revenue_ebitda(gappy)
    assert fig.data[0].y[2] is None                            # shown as a gap, not as zero
    seg = fv._chart_segments(gappy)
    assert seg.data[1].y[list(seg.data[1].x).index("FY2023")] is None


# --- Sources: links, register, pages ---------------------------------------------------------

def test_source_urls_are_official_and_direct(df):
    pop = df[df["value"].notna()]
    for url in pop["source_url"].unique():
        parsed = urlparse(url)
        assert parsed.scheme == "https" and parsed.hostname in OFFICIAL_HOSTS, url
        assert url.lower().endswith(".pdf"), url
        # ir.teamviewer.com/download/... now serves a page shell, not the PDF (fixed in QA)
        assert not url.startswith("https://ir.teamviewer.com/download/"), url


def test_each_source_id_maps_to_one_document(df):
    pop = df[df["value"].notna()]
    per_id = pop.groupby("source_id")[["source_url", "source_document"]].nunique()
    assert (per_id == 1).all().all(), per_id


def test_every_source_id_is_in_the_register(df):
    register = SOURCES_MD.read_text()
    ids = set(df["source_id"])
    ids |= {m for c in df["cross_check"] for m in re.findall(r"\b([AS]\d+)\b", c)}
    for sid in ids:
        assert f"| {sid} |" in register, f"{sid} missing from data/sources.md"


def test_page_references_exist_in_documents(df):
    pop = df[df["value"].notna()]
    for r in pop.itertuples():
        assert 1 <= int(r.page_reference) <= PAGE_COUNTS[r.source_id], (r.metric, r.fiscal_year)
        for sid, page in re.findall(r"\b([AS]\d+) p\.(\d+)", r.cross_check):
            if sid in PAGE_COUNTS:
                assert 1 <= int(page) <= PAGE_COUNTS[sid], (r.metric, r.fiscal_year, sid, page)


@pytest.mark.skipif(os.environ.get("LINKCHECK") != "1", reason="network check; set LINKCHECK=1")
def test_source_links_resolve_to_pdfs(df):
    import urllib.request
    for url in df["source_url"].unique():
        req = urllib.request.Request(url, headers={"Range": "bytes=0-4", "User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            assert resp.read(5) == b"%PDF-", url


# --- Net leverage and rounding -----------------------------------------------------------------

def test_net_leverage_matches_published_ratios(df):
    expected = {("net_leverage_billings", "FY2021"): ("adj_billings_ebitda", 1.3),
                ("net_leverage_billings", "FY2022"): ("adj_billings_ebitda", 1.6),
                ("net_leverage", "FY2022"): ("adj_ebitda", 2.1),
                ("net_leverage", "FY2023"): ("adj_ebitda", 1.8),
                ("net_leverage", "FY2024"): ("adj_ebitda", 1.3),
                ("net_leverage_pf", "FY2025"): ("pf_adj_ebitda", 2.6)}
    for (metric, year), (denom, ratio) in expected.items():
        assert h.value(df, metric, year) == ratio
        assert round(h.net_leverage(df, year, denom), 1) == ratio


def test_fy2025_leverage_is_pro_forma_not_ifrs(df):
    row = df[df["metric"] == "net_leverage_pf"]
    assert (row["statement"] == "PF").all() and (row["basis"] == "Pro forma (company-published)").all()
    # the IFRS-scope denominator gives a different ratio, so the two must not be mixed
    assert round(h.net_leverage(df, "FY2025", "adj_ebitda"), 1) == 2.8


def test_rounding_never_causes_a_failure(df):
    frame = h.checks_frame(h.run_checks(df))
    done = frame[frame["Result"] != "SKIPPED"]
    assert (done["Result"] == "PASS").all()
    # statement checks are exact or within EUR 3k of thousand-unit rounding
    k = done[done["Unit"] == "EUR k"]
    assert (k["Difference"].abs() <= h.TOL_K).all()
    # one-decimal measures: differences stay within half a unit per rounded input
    m = done[done["Unit"] == "EUR m"]
    assert (m["Difference"].abs() <= h.TOL_M).all()


def test_fcfe_uses_unrounded_inputs(df):
    # 16.0 + 11.6 (S1 split) would give 208.4; the unrounded bridge gives the published 208.3
    assert round(h.fcfe_from_ifrs(df, "FY2025") / 1000 + 27.5, 1) == 208.3
    assert round(h.fcfe_from_ifrs(df, "FY2025") / 1000 + 16.0 + 11.6, 1) == 208.4


def test_restated_and_original_rows_both_kept(df):
    restated = df[df["version"] == "restated"]
    assert len(restated) == 7
    for r in restated.itertuples():
        assert not df[(df.metric == r.metric) & (df.fiscal_year == r.fiscal_year) & (df.version == "as reported")].empty


# --- Imports and files -----------------------------------------------------------------------

@pytest.mark.parametrize("module", ["components.sidebar", "components.charts", "components.tables",
                                    "components.financials_view", "models.historicals", "models.operating_model",
                                    "models.transaction_model", "models.debt_schedule", "models.lbo_returns",
                                    "models.sensitivity", "utils.calculations", "utils.formatting",
                                    "models.inputs", "models.fy2026_build", "models.sources_uses", "models.engine",
                                    "components.model_state", "components.m1_views", "components.m2_views"])
def test_module_imports(module):
    importlib.import_module(module)


def test_required_files_exist():
    for rel in ("app.py", "requirements.txt", "README.md", ".streamlit/config.toml", "data/historical_financials.csv",
                "data/sources.md", "models/operating_model.py", "models/transaction_model.py",
                "models/debt_schedule.py", "models/lbo_returns.py", "models/sensitivity.py", "components/sidebar.py",
                "components/charts.py", "components/tables.py", "utils/calculations.py", "utils/formatting.py",
                "data/m1_sourced_data.csv", "data/assumptions/operating.csv", "data/assumptions/transaction.csv",
                "data/assumptions/financing.csv", "models/engine.py", "models/fy2026_build.py", "models/sources_uses.py",
                "models/inputs.py", "components/m1_views.py", "components/model_state.py", "docs/MILESTONE1_METHODOLOGY.md", "docs/DEBT_RETURNS_METHODOLOGY.md",
                "docs/MODEL_ASSUMPTIONS.md", "docs/LIMITATIONS.md", "components/m2_views.py"):
        assert (ROOT / rel).is_file(), rel


def test_nine_modules_registered():
    from components.sidebar import MODULES
    assert [m.number for m in MODULES] == list(range(1, 10))
    assert len({m.slug for m in MODULES}) == 9
