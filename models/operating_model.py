"""Operating model: FY2025A history, FY2026E entry year and the FY2027E-FY2031E hold.

Every hold-year line is a formula of earlier lines and one assumption (see FORMULAS),
so each figure traces back in two or three steps. Amounts are EUR m; costs and cash
outflows are negative. Three EBITDA measures are carried and reconciled every year:

    IFRS EBITDA = Company Adjusted EBITDA - recurring SBC - other special items
    Sponsor-underwritten EBITDA = Company Adjusted EBITDA - recurring SBC

Unlevered FCF starts from Sponsor-underwritten EBITDA (recurring SBC already deducted
as a cash-like cost) and never adds SBC back, so SBC is counted exactly once.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from models.fy2026_build import FY2026
from models.inputs import HOLD_YEARS, Inputs

CASES = ("Downside", "Base", "Upside")
PROJECTION_YEARS = len(HOLD_YEARS)
COLUMNS = ("FY2025A", "FY2026E") + HOLD_YEARS
COST_LINES = (("cogs", "Adjusted cost of sales", "cogs_pct"), ("sales", "Sales", "sales_pct"),
              ("marketing", "Marketing", "marketing_pct"), ("rnd", "Research and development", "rnd_pct"),
              ("gna", "General and administrative", "gna_pct"), ("other", "Other, incl. bad debt", "other_pct"))

FORMULAS = {
    "smb": ("SMB revenue", "EUR m", "SMB(t-1) x (1 + SMB growth)"),
    "ent": ("Enterprise revenue", "EUR m", "Enterprise(t-1) x (1 + Enterprise growth)"),
    "rev": ("Revenue", "EUR m", "SMB + Enterprise"),
    "rev_growth": ("Revenue growth", "%", "Revenue(t) / Revenue(t-1) - 1"),
    "cogs": ("Adjusted cost of sales", "EUR m", "-Revenue x cost %; FY2027E steps halfway from the FY2026E cost ratio"),
    "sales": ("Sales", "EUR m", "-Revenue x cost %"),
    "marketing": ("Marketing", "EUR m", "-Revenue x cost %"),
    "rnd": ("Research and development", "EUR m", "-Revenue x cost %"),
    "gna": ("General and administrative", "EUR m", "-Revenue x cost %"),
    "other": ("Other, incl. bad debt", "EUR m", "-Revenue x cost %"),
    "adj_ebitda": ("Company Adjusted EBITDA", "EUR m", "Revenue + adjusted costs"),
    "adj_margin": ("Company Adjusted EBITDA margin", "%", "Company Adjusted EBITDA / revenue"),
    "rec_sbc": ("Recurring SBC (cash-like)", "EUR m", "-Revenue x recurring SBC %"),
    "sponsor_ebitda": ("Sponsor-underwritten EBITDA", "EUR m", "Company Adjusted EBITDA + recurring SBC"),
    "sponsor_margin": ("Sponsor-underwritten EBITDA margin", "%", "Sponsor-underwritten EBITDA / revenue"),
    "special": ("Other special items, incl. non-recurring SBC", "EUR m", "-Revenue x special items %"),
    "ebitda": ("IFRS EBITDA", "EUR m", "Sponsor-underwritten EBITDA + special items"),
    "ppe_dep": ("PPE depreciation", "EUR m", "-Revenue x %"),
    "rou_dep": ("Right-of-use depreciation", "EUR m", "FY2025 13.6 (A25 p.169) x (1 + lease inflation)^n"),
    "sw_amort": ("Software and other amortisation (excl. PPA)", "EUR m", "-Revenue x %"),
    "ppa": ("Acquisition-related (PPA) amortisation", "EUR m", "1E run-rate 25.4 capped at the 256.5 acquired; legacy run-off from 11.9"),
    "da": ("Total D&A", "EUR m", "Sum of D&A lines"),
    "ebit": ("EBIT", "EUR m", "IFRS EBITDA + D&A"),
    "taxes": ("Unlevered cash taxes", "EUR m", "-Tax rate x max(0, EBIT + non-deductible PPA)"),
    "capex": ("Capex", "EUR m", "-Revenue x capex %"),
    "nwc_change": ("Change in net working capital", "EUR m", "NWC(t-1) - NWC(t); NWC = receivables - payables - deferred revenue"),
    "lease_payments": ("Lease payments (principal + interest)", "EUR m", "-FY2025 13.7 (A25 p.179) x (1 + lease inflation)^n"),
    "ufcf": ("Unlevered free cash flow", "EUR m", "Sponsor EBITDA + special items + taxes + capex + change in NWC + lease payments"),
    "cash_conversion": ("Cash conversion", "%", "Unlevered FCF / Sponsor-underwritten EBITDA"),
}


@dataclass
class Projection:
    table: pd.DataFrame       # one row per line, one column per year
    values: dict              # {line: {year: value}}
    checks: list


def _year_n(year: str) -> int:
    return int(year[2:6])


def build_projection(inp: Inputs, fy: FY2026) -> Projection:
    nan = float("nan")
    f = fy.values
    v: dict = {k: {c: nan for c in COLUMNS} for k in FORMULAS}

    # FY2025A: approved Phase 2 data (read only) and S1 SBC split
    rec_sbc_25 = inp.get("sbc_rsu_psu_25") + inp.get("sbc_ltip_25")
    a = "FY2025A"
    v["smb"][a] = inp.hist("rev_smb", a.replace("A", ""), 1 / 1000)
    v["ent"][a] = inp.hist("rev_ent", "FY2025", 1 / 1000)
    v["rev"][a] = inp.hist("revenue", "FY2025", 1 / 1000)
    v["adj_ebitda"][a] = inp.hist("adj_ebitda", "FY2025")
    v["rec_sbc"][a] = -rec_sbc_25
    v["sponsor_ebitda"][a] = v["adj_ebitda"][a] - rec_sbc_25
    v["ebitda"][a] = inp.hist("ebitda", "FY2025")
    v["special"][a] = v["ebitda"][a] - v["sponsor_ebitda"][a]
    v["da"][a] = -inp.hist("da", "FY2025", 1 / 1000)
    v["ebit"][a] = inp.hist("ebit", "FY2025", 1 / 1000)
    v["capex"][a] = inp.hist("capex", "FY2025", 1 / 1000)

    # FY2026E: from the entry-year build
    e = "FY2026E"
    v["smb"][e], v["ent"][e], v["rev"][e] = f["smb"], f["ent"], f["rev"]
    v["adj_ebitda"][e] = f["adj_ebitda"]
    v["rec_sbc"][e] = -f["rec_sbc"]
    v["sponsor_ebitda"][e] = f["sponsor_ebitda"]
    v["special"][e] = -f["special"]
    v["ebitda"][e] = f["ebitda"]
    v["da"][e] = -f["da"]
    v["ebit"][e] = f["ebit"]

    targets = {key: inp.op(pid) for key, _, pid in COST_LINES}
    target_total = sum(targets.values())
    cost_ratio_26 = 1 - f["margin"]

    # NWC on FY2026E revenue with the scenario ratios (balance-sheet convention)
    def nwc(rev, adj_costs):
        return (inp.op("receivables_pct") * rev - inp.op("payables_pct") * adj_costs
                - inp.op("deferred_rev_pct") * rev)

    prev_nwc = nwc(f["rev"], f["rev"] - f["adj_ebitda"])
    ppa_1e_left = inp.get("ppa_1e_intangibles") - inp.hist("amort_1e_intangibles", "FY2025", -1 / 1000) - inp.op("ppa_1e_annual")
    legacy_left = max(0.0, inp.get("legacy_cr_25") - 2 * inp.op("legacy_ppa_annual"))
    lease25 = inp.get("lease_payments_25")
    rou25 = inp.hist("da_rou", "FY2025", -1 / 1000)
    infl = inp.op("lease_inflation")

    shift = inp.op("growth_shift")
    v["tax_base"] = {c: nan for c in COLUMNS}
    prev = e
    for i, y in enumerate(HOLD_YEARS):
        n = _year_n(y) - 2025
        v["smb"][y] = v["smb"][prev] * (1 + inp.op("smb_growth", y) + shift)
        v["ent"][y] = v["ent"][prev] * (1 + inp.op("ent_growth", y) + shift)
        rev = v["smb"][y] + v["ent"][y]
        v["rev"][y] = rev
        step = (0.5 * cost_ratio_26 / target_total + 0.5) if i == 0 else 1.0
        for key, _, _ in COST_LINES:
            v[key][y] = -rev * targets[key] * step
        costs = sum(v[key][y] for key, _, _ in COST_LINES)
        v["adj_ebitda"][y] = rev + costs
        v["rec_sbc"][y] = -rev * inp.op("recurring_sbc_pct")
        v["sponsor_ebitda"][y] = v["adj_ebitda"][y] + v["rec_sbc"][y]
        v["special"][y] = -rev * inp.op("special_items_pct")
        v["ebitda"][y] = v["sponsor_ebitda"][y] + v["special"][y]
        v["ppe_dep"][y] = -rev * inp.op("ppe_dep_pct")
        v["sw_amort"][y] = -rev * inp.op("sw_amort_pct")
        v["rou_dep"][y] = -rou25 * (1 + infl) ** n
        ppa_1e = min(inp.op("ppa_1e_annual"), max(0.0, ppa_1e_left))
        ppa_1e_left -= ppa_1e
        legacy = min(inp.op("legacy_ppa_annual"), legacy_left)
        legacy_left -= legacy
        v["ppa"][y] = -(ppa_1e + legacy)
        v["da"][y] = v["ppe_dep"][y] + v["sw_amort"][y] + v["rou_dep"][y] + v["ppa"][y]
        v["ebit"][y] = v["ebitda"][y] + v["da"][y]
        non_deductible = -v["ppa"][y] * (1 - inp.op("ppa_tax_deductible"))
        v["tax_base"][y] = v["ebit"][y] + non_deductible
        v["taxes"][y] = -inp.op("tax_rate") * max(0.0, v["tax_base"][y])
        v["capex"][y] = -rev * inp.op("capex_pct")
        cur_nwc = nwc(rev, -costs)
        v["nwc_change"][y] = prev_nwc - cur_nwc
        prev_nwc = cur_nwc
        v["lease_payments"][y] = -lease25 * (1 + infl) ** n
        v["ufcf"][y] = (v["sponsor_ebitda"][y] + v["special"][y] + v["taxes"][y] + v["capex"][y]
                        + v["nwc_change"][y] + v["lease_payments"][y])
        prev = y

    for c in COLUMNS:
        r = v["rev"][c]
        v["adj_margin"][c] = v["adj_ebitda"][c] / r if r else nan
        v["sponsor_margin"][c] = v["sponsor_ebitda"][c] / r if r else nan
        v["cash_conversion"][c] = v["ufcf"][c] / v["sponsor_ebitda"][c] if v["sponsor_ebitda"][c] else nan
    for c in COLUMNS[1:]:
        p = COLUMNS[COLUMNS.index(c) - 1]
        v["rev_growth"][c] = v["rev"][c] / v["rev"][p] - 1

    rows = []
    for key, (label, unit, formula) in FORMULAS.items():
        row = {"key": key, "Line item": label, "Unit": unit}
        row.update({c: v[key][c] for c in COLUMNS})
        row["Formula"] = formula
        rows.append(row)
    table = pd.DataFrame(rows)

    tol = 1e-6
    checks = []
    for y in COLUMNS[1:]:
        checks.append((f"{y}: SMB + Enterprise = revenue", abs(v["smb"][y] + v["ent"][y] - v["rev"][y]) < tol))
        checks.append((f"{y}: IFRS EBITDA = Company Adjusted EBITDA + recurring SBC + special items",
                       abs(v["adj_ebitda"][y] + v["rec_sbc"][y] + v["special"][y] - v["ebitda"][y]) < tol))
        checks.append((f"{y}: EBIT = IFRS EBITDA + D&A", abs(v["ebitda"][y] + v["da"][y] - v["ebit"][y]) < 0.15))
    for y in HOLD_YEARS:
        costs = sum(v[k][y] for k, _, _ in COST_LINES)
        checks.append((f"{y}: revenue + adjusted costs = Company Adjusted EBITDA", abs(v["rev"][y] + costs - v["adj_ebitda"][y]) < tol))
        parts = (v["sponsor_ebitda"][y] + v["special"][y] + v["taxes"][y] + v["capex"][y]
                 + v["nwc_change"][y] + v["lease_payments"][y])
        checks.append((f"{y}: unlevered FCF bridge sums (no SBC add-back)", abs(parts - v["ufcf"][y]) < tol))
    checks.append(("FY2025A three EBITDA measures reconcile (Phase 2 + S1 p.13)",
                   abs(v["adj_ebitda"]["FY2025A"] + v["rec_sbc"]["FY2025A"] + v["special"]["FY2025A"] - v["ebitda"]["FY2025A"]) < tol))
    return Projection(table=table, values=v, checks=checks)
