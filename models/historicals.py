"""Historical financials: loading, statement views and validation checks.

The CSV in data/ is the single source of truth. Every value in it is taken
from an official TeamViewer document; nothing here estimates or fills gaps.
Validation checks only test that the transcribed figures are internally
consistent (subtotals, statement links, cross-statement ties).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

YEARS = ("FY2021", "FY2022", "FY2023", "FY2024", "FY2025")
TOL_K = 3.0     # EUR thousand: rounding in published statements
TOL_M = 0.15    # EUR million: rounding in one-decimal KPIs

IFRS = "IFRS reported"
IFRS_NOTES = "IFRS reported (notes)"
STATUS_ORDER = ("VERIFIED", "VERIFIED_SINGLE_SOURCE", "RESEARCH_REQUIRED", "UNAVAILABLE")


def load(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    df["value"] = pd.to_numeric(df["value"].replace("", None), errors="coerce")
    return df


def primary(df: pd.DataFrame) -> pd.DataFrame:
    """As-reported rows only (restated rows are shown separately)."""
    return df[df["version"] == "as reported"]


def value(df: pd.DataFrame, metric: str, year: str, version: str = "as reported") -> float | None:
    hit = df[(df["metric"] == metric) & (df["fiscal_year"] == year) & (df["version"] == version)]
    if hit.empty or pd.isna(hit["value"].iloc[0]):
        return None
    return float(hit["value"].iloc[0])


def _filter_basis(sub: pd.DataFrame, basis) -> pd.DataFrame:
    if not basis:
        return sub
    bases = (basis,) if isinstance(basis, str) else tuple(basis)
    return sub[sub["basis"].isin(bases)]


def statement_view(df: pd.DataFrame, statement: str, basis=None) -> pd.DataFrame:
    """Wide table: one row per line item, one column per fiscal year (values as stored).

    `basis` is one basis label or a tuple of them; rows of any other basis are excluded,
    so IFRS, company-adjusted and pro forma figures never share a table by accident.
    """
    sub = primary(df)
    sub = sub[sub["statement"] == statement]
    sub = _filter_basis(sub, basis)
    order = list(dict.fromkeys(sub["metric"]))
    labels = dict(zip(sub["metric"], sub["label"]))
    units = dict(zip(sub["metric"], sub["unit"]))
    wide = sub.pivot_table(index="metric", columns="fiscal_year", values="value", aggfunc="first")
    wide = wide.reindex(index=order, columns=[y for y in YEARS if y in sub["fiscal_year"].unique()])
    wide.insert(0, "Unit", [units[m] for m in wide.index])
    wide.insert(0, "Line item", [labels[m] for m in wide.index])
    return wide.reset_index(drop=False).rename(columns={"metric": "key"})


def status_view(df: pd.DataFrame, statement: str, basis=None) -> pd.DataFrame:
    sub = primary(df)
    sub = sub[sub["statement"] == statement]
    sub = _filter_basis(sub, basis)
    order = list(dict.fromkeys(sub["metric"]))
    wide = sub.pivot_table(index="metric", columns="fiscal_year", values="status", aggfunc="first")
    return wide.reindex(index=order, columns=[y for y in YEARS if y in sub["fiscal_year"].unique()])


# --- validation ---------------------------------------------------------------

@dataclass
class Check:
    group: str
    name: str
    year: str
    expected: float | None
    actual: float | None
    tolerance: float
    unit: str

    @property
    def difference(self) -> float | None:
        if self.expected is None or self.actual is None:
            return None
        return self.actual - self.expected

    @property
    def result(self) -> str:
        if self.difference is None:
            return "SKIPPED"
        return "PASS" if abs(self.difference) <= self.tolerance else "FAIL"


def _sum(df, year, keys):
    vals = [value(df, k, year) for k in keys]
    if any(v is None for v in vals):
        return None
    return sum(vals)


SUBTOTALS = [
    ("Income statement", "Gross profit = revenue + cost of sales", "gross_profit", ["revenue", "cost_of_sales"]),
    ("Income statement", "EBIT = gross profit + operating lines",
     "ebit", ["gross_profit", "rnd", "marketing", "sales", "g_and_a", "bad_debt", "other_income", "other_expenses"]),
    ("Income statement", "Net income = PBT + income taxes", "net_income", ["pbt", "income_tax"]),
    ("Balance sheet", "Total non-current assets",
     "total_nca", ["goodwill", "intangibles", "ppe", "fin_assets_nc", "associates_inv", "other_assets_nc", "dta"]),
    ("Balance sheet", "Total current assets",
     "total_ca", ["trade_receivables", "other_assets_c", "tax_assets", "fin_assets_c", "cash"]),
    ("Balance sheet", "Total assets = non-current + current", "total_assets", ["total_nca", "total_ca"]),
    ("Balance sheet", "Total equity = sum of equity components",
     "total_equity", ["issued_capital", "capital_reserve", "retained_earnings", "hedge_reserve", "fx_reserve", "treasury_reserve"]),
    ("Balance sheet", "Total non-current liabilities",
     "total_ncl", ["provisions_nc", "fin_liab_nc", "deferred_rev_nc", "deferred_other_nc", "other_fin_liab_nc", "dtl"]),
    ("Balance sheet", "Total current liabilities",
     "total_cl", ["provisions_c", "fin_liab_c", "trade_payables", "deferred_rev_c", "deferred_other_c", "other_fin_liab_c", "tax_liab"]),
    ("Balance sheet", "Total liabilities = non-current + current", "total_liabilities", ["total_ncl", "total_cl"]),
    ("Balance sheet", "Balance: total assets = equity + liabilities", "total_assets", ["total_equity", "total_liabilities"]),
    ("Cash flow", "Operating cash flow = sum of lines",
     "cfo", ["cf_pbt", "da", "cf_provisions", "cf_nonop_fx", "sbc", "cf_net_fin_costs", "cf_deferred_rev", "cf_other_nwc", "taxes_paid"]),
    ("Cash flow", "Investing cash flow = sum of lines", "cfi", ["capex", "cf_fin_assets", "acquisitions"]),
    ("Cash flow", "Financing cash flow = sum of lines",
     "cff", ["debt_repaid", "debt_raised", "lease_principal", "interest_paid", "buybacks"]),
    ("Cash flow", "Net change in cash = CFO + CFI + CFF", "net_change_cash", ["cfo", "cfi", "cff"]),
]

# Lines that are not presented in some years count as zero for subtotal checks.
OPTIONAL_LINES = {"associates", "associates_inv", "cash_risk_prov"}


def _sum_opt(df, year, keys):
    total = 0.0
    for k in keys:
        v = value(df, k, year)
        if v is None:
            if k in OPTIONAL_LINES:
                continue
            return None
        total += v
    return total


def run_checks(df: pd.DataFrame) -> list[Check]:
    checks: list[Check] = []
    for year in YEARS:
        for group, name, target, parts in SUBTOTALS:
            checks.append(Check(group, name, year, value(df, target, year), _sum_opt(df, year, parts), TOL_K, "EUR k"))
        checks.append(Check("Income statement", "PBT = EBIT + financial result", year, value(df, "pbt", year),
                            _sum_opt(df, year, ["ebit", "finance_income", "finance_costs", "associates", "fx_result"]),
                            TOL_K, "EUR k"))
        checks.append(Check("Cash flow", "Closing cash = opening + net change + FX + provisioning", year,
                            value(df, "cash_end", year),
                            _sum_opt(df, year, ["cash_begin", "net_change_cash", "fx_cash", "cash_risk_prov"]), TOL_K, "EUR k"))
        checks.append(Check("Cross-statement", "Cash flow closing cash = balance sheet cash", year,
                            value(df, "cash", year), value(df, "cash_end", year), TOL_K, "EUR k"))
        checks.append(Check("Cross-statement", "Cash flow PBT = income statement PBT", year,
                            value(df, "pbt", year), value(df, "cf_pbt", year), TOL_K, "EUR k"))
        prev = f"FY{int(year[2:]) - 1}"
        if prev in YEARS:
            checks.append(Check("Cross-statement", "Opening cash = prior-year closing cash", year,
                                value(df, "cash", prev), value(df, "cash_begin", year), TOL_K, "EUR k"))
        ebit, da, ebitda = value(df, "ebit", year), value(df, "da", year), value(df, "ebitda", year)
        checks.append(Check("Company measures", "EBITDA (APM) = EBIT + D&A", year, ebitda,
                            None if ebit is None or da is None else (ebit + da) / 1000, TOL_M, "EUR m"))
        rev = value(df, "revenue", year)
        checks.append(Check("Segments", "SMB + Enterprise = IFRS revenue", year, rev,
                            _sum(df, year, ["rev_smb", "rev_ent"]), TOL_K, "EUR k"))
        checks.append(Check("Segments", "EMEA + AMERICAS + APAC = IFRS revenue", year, rev,
                            _sum(df, year, ["rev_emea", "rev_americas", "rev_apac"]), TOL_K, "EUR k"))
        for part, bs in (("_c", "fin_liab_c"), ("_nc", "fin_liab_nc")):
            checks.append(Check("Debt and leases", f"Loans + lease liabilities = balance-sheet financial liabilities ({'current' if part == '_c' else 'non-current'})",
                                year, value(df, bs, year), _sum(df, year, ["loans" + part, "lease_liab" + part]), TOL_K, "EUR k"))
        nb = net_debt_bridge(df, year)
        checks.append(Check("Debt and leases", "Company net financial liabilities = loans + leases - cash (no double count)", year,
                            value(df, "net_fin_liab", year), None if nb is None else nb["net_debt"] / 1000, TOL_M, "EUR m"))
        # FCFE: recompute from IFRS cash-flow lines using the company definition (AR2025 p.237)
        fcfe = fcfe_from_ifrs(df, year)
        reported = value(df, "levered_fcf", year)
        headline = value(df, "levered_fcf_adj", year)
        adj = value(df, "fcfe_adjustments", year)
        target = reported if reported is not None else (headline if adj is None else None)
        checks.append(Check("FCFE", "FCFE recomputed from IFRS cash-flow lines = company FCFE before adjustments", year,
                            target, None if fcfe is None else fcfe / 1000, 0.05, "EUR m"))
        if adj is not None:
            checks.append(Check("FCFE", "Unrounded FCFE before adjustments + adjustment = headline FCFE", year,
                                headline, None if fcfe is None else fcfe / 1000 + adj, 0.1, "EUR m"))
        da_split = _sum(df, year, ["da_intangibles", "da_ppe", "da_rou"])
        checks.append(Check("D&A", "Intangibles + PPE + right-of-use D&A = cash-flow D&A", year,
                            value(df, "da", year), None if da_split is None else -da_split, TOL_K, "EUR k"))
        # Net leverage: company ratio (one decimal) vs net financial liabilities / the EBITDA it names
        for ratio, denom in (("net_leverage_billings", "adj_billings_ebitda"), ("net_leverage", "adj_ebitda"),
                             ("net_leverage_pf", "pf_adj_ebitda")):
            published = value(df, ratio, year)
            if published is not None:
                checks.append(Check("Net leverage", f"Company {ratio.replace('_', ' ')} = net financial liabilities / "
                                    f"{denom.replace('_', ' ')}", year, published,
                                    net_leverage(df, year, denom), LEVERAGE_TOL, "x"))
        if value(df, "pf_revenue", year) is not None:
            for name, parts in (("SMB + Enterprise", ["pf_rev_smb", "pf_rev_ent"]),
                                ("EMEA + AMERICAS + APAC", ["pf_rev_emea", "pf_rev_americas", "pf_rev_apac"])):
                checks.append(Check("Pro forma", f"Pro forma {name} = pro forma revenue", year,
                                    value(df, "pf_revenue", year), _sum(df, year, parts), TOL_M, "EUR m"))
    rest22 = [value(df, k, "FY2022", "restated") for k in ("rev_smb", "rev_ent")]
    checks.append(Check("Restatements", "FY2022 restated SMB + Enterprise = IFRS revenue", "FY2022", value(df, "revenue", "FY2022"),
                        None if None in rest22 else sum(rest22), TOL_K, "EUR k"))
    rest23 = [value(df, k, "FY2023", "restated") for k in ("fin_assets_nc", "associates_inv")]
    checks.append(Check("Restatements", "FY2023 restated financial assets + associates = original financial assets", "FY2023",
                        value(df, "fin_assets_nc", "FY2023"), None if None in rest23 else sum(rest23), TOL_K, "EUR k"))
    # Restated FY2023 financial result must net to the original
    orig = _sum_opt(df, "FY2023", ["finance_income", "finance_costs"])
    rest = [value(df, k, "FY2023", "restated") for k in ("finance_income", "finance_costs", "associates")]
    checks.append(Check("Restatements", "FY2023 restated financial result nets to original", "FY2023", orig,
                        None if any(v is None for v in rest) else sum(rest), TOL_K, "EUR k"))
    return checks


def fcfe_from_ifrs(df: pd.DataFrame, year: str) -> float | None:
    """CALCULATED levered FCF before adjustments (EUR k), company definition (AR2025 p.237):
    operating cash flow - capex (PPE and intangibles) - lease principal - interest paid."""
    parts = [value(df, k, year) for k in ("cfo", "capex", "lease_principal", "interest_paid")]
    return None if None in parts else sum(parts)


LEVERAGE_TOL = 0.05  # ratio published to one decimal


def net_leverage(df: pd.DataFrame, year: str, denominator: str = "adj_ebitda") -> float | None:
    """CALCULATED net financial liabilities / an adjusted EBITDA measure (both EUR m, company figures).

    The denominator is explicit because the company changed it: billings-based EBITDA to FY2022,
    revenue-based from FY2023, and pro forma (1E for the full year) for FY2025.
    """
    nfl, ebitda = value(df, "net_fin_liab", year), value(df, denominator, year)
    if nfl is None or not ebitda:
        return None
    return nfl / ebitda


def net_debt_bridge(df: pd.DataFrame, year: str) -> dict | None:
    """CALCULATED net debt from reported components (EUR k).

    Lease liabilities are a component of the balance-sheet line 'Financial liabilities',
    so they are taken once from the notes split and never added to that line again.
    'Other financial liabilities' (derivatives, deferred consideration etc.) are excluded,
    matching the company's definition of net financial liabilities.
    """
    loans, leases, cash = value(df, "loans", year), value(df, "lease_liab", year), value(df, "cash", year)
    if None in (loans, leases, cash):
        return None
    return {"loans": loans, "leases": leases, "gross_debt": loans + leases, "cash": cash,
            "net_debt": loans + leases - cash, "net_debt_ex_leases": loans - cash}


def checks_frame(checks: list[Check]) -> pd.DataFrame:
    return pd.DataFrame([{
        "Group": c.group, "Check": c.name, "Year": c.year,
        "Reported": c.expected, "Recomputed": c.actual, "Difference": c.difference,
        "Unit": c.unit, "Result": c.result} for c in checks])
