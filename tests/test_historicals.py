"""Integrity tests for data/historical_financials.csv."""

from pathlib import Path

import pytest

from models import historicals as h

DATA = Path(__file__).resolve().parents[1] / "data" / "historical_financials.csv"


@pytest.fixture(scope="module")
def df():
    return h.load(DATA)


def test_all_arithmetic_checks_pass(df):
    frame = h.checks_frame(h.run_checks(df))
    failed = frame[frame["Result"] == "FAIL"]
    assert failed.empty, failed.to_string()


def test_every_populated_value_has_source_and_page(df):
    populated = df[df["value"].notna()]
    for col in ("source_document", "source_url", "page_reference", "unit", "currency", "basis", "fiscal_year"):
        assert (populated[col] != "").all(), f"missing {col}"


def test_blank_values_are_flagged(df):
    blank = df[df["value"].isna()]
    assert blank["status"].isin(["RESEARCH_REQUIRED", "UNAVAILABLE"]).all()


def test_pro_forma_never_labelled_ifrs(df):
    pf = df[df["statement"] == "PF"]
    assert (pf["basis"].str.startswith("Pro forma")).all()
    assert not (df[df["basis"] == h.IFRS]["metric"].str.startswith("pf_")).any()


def test_statuses_are_known(df):
    assert df["status"].isin(h.STATUS_ORDER).all(), set(df["status"]) - set(h.STATUS_ORDER)


def test_verified_rows_name_a_second_document(df):
    v = df[df["status"] == "VERIFIED"]
    assert (v["cross_check"] != "").all(), v[v["cross_check"] == ""][["metric", "fiscal_year"]]


def test_leases_not_double_counted(df):
    for y in h.YEARS:
        b = h.net_debt_bridge(df, y)
        total_fl = h.value(df, "fin_liab_c", y) + h.value(df, "fin_liab_nc", y)
        assert abs(b["gross_debt"] - total_fl) <= 3, y


def test_one_as_reported_row_per_metric_and_year(df):
    dup = h.primary(df).duplicated(["metric", "fiscal_year"])
    assert not dup.any(), h.primary(df)[dup]


CORE_METRICS = ["revenue", "ebit", "net_income", "da", "cfo", "capex", "cash", "fin_liab_c", "fin_liab_nc",
                "total_equity", "total_assets", "loans", "lease_liab", "adj_ebitda", "ebitda", "levered_fcf_adj",
                "rev_smb", "rev_ent", "rev_emea", "rev_americas", "rev_apac", "basic_shares"]


@pytest.mark.parametrize("metric", CORE_METRICS)
def test_core_metric_populated_every_year(df, metric):
    for y in h.YEARS:
        assert h.value(df, metric, y) is not None, f"{metric} {y} missing"


def test_basis_never_mixed_within_metric(df):
    assert (df.groupby("metric")["basis"].nunique() == 1).all()
    assert (df.groupby("metric")["unit"].nunique() == 1).all()


def test_statement_tables_exclude_other_bases(df):
    for stmt in ("IS", "BS", "CF"):
        view = h.statement_view(df, stmt, h.IFRS)
        keys = set(view["key"])
        bases = set(df[df["metric"].isin(keys)]["basis"])
        assert bases == {h.IFRS}, (stmt, bases)
    pf = h.statement_view(df, "PF")
    assert set(df[df["metric"].isin(pf["key"])]["basis"]) == {"Pro forma (company-published)"}


def test_pro_forma_only_fy2024_fy2025(df):
    assert set(df[df["statement"] == "PF"]["fiscal_year"]) <= {"FY2024", "FY2025"}


def test_fy2025_da_breakdown(df):
    split = [h.value(df, k, "FY2025") for k in ("da_intangibles", "da_ppe", "da_rou")]
    assert split == [-35272, -4921, -13644]
    assert -sum(split) == h.value(df, "da", "FY2025") == 53837
    # 1E intangible amortisation sits inside PPA D&A, which sits inside total intangible amortisation
    assert 23318 <= h.value(df, "ppa_da", "FY2025") * 1000 <= 35272


def test_fcfe_bridge_unrounded(df):
    f25 = h.fcfe_from_ifrs(df, "FY2025")
    assert f25 == 232986 - 5765 - 12598 - 33826 == 180797
    assert round(f25 / 1000, 1) == h.value(df, "levered_fcf", "FY2025") == 180.8
    assert round(f25 / 1000 + h.value(df, "fcfe_adjustments", "FY2025"), 1) == h.value(df, "levered_fcf_adj", "FY2025") == 208.3
    for y in ("FY2021", "FY2022", "FY2023"):
        assert round(h.fcfe_from_ifrs(df, y) / 1000, 1) == h.value(df, "levered_fcf_adj", y)


def test_net_debt_matches_company_figure(df):
    for y in h.YEARS:
        b = h.net_debt_bridge(df, y)
        assert abs(b["net_debt"] / 1000 - h.value(df, "net_fin_liab", y)) <= 0.15, y


def test_segments_tie_to_revenue(df):
    for y in h.YEARS:
        rev = h.value(df, "revenue", y)
        assert abs(h.value(df, "rev_smb", y) + h.value(df, "rev_ent", y) - rev) <= 3, y
        assert abs(sum(h.value(df, k, y) for k in ("rev_emea", "rev_americas", "rev_apac")) - rev) <= 3, y


def test_reconciliation_counts(df):
    p = h.primary(df)
    populated = p[p["value"].notna()]
    assert len(p) == len(populated) + int(p["value"].isna().sum())
    assert set(p[p["value"].isna()]["status"]) == {"UNAVAILABLE"}
    assert set(populated["status"]) <= {"VERIFIED", "VERIFIED_SINGLE_SOURCE"}


def test_page_references_are_numeric_for_populated_rows(df):
    pop = df[df["value"].notna()]
    bad = pop[~pop["page_reference"].str.fullmatch(r"\d+")]
    assert bad.empty, bad[["metric", "fiscal_year", "page_reference"]]
