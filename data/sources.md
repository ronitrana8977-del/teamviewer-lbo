# Source register: TeamViewer historical financials (FY2021–FY2025)

Research pass 2, 9 Dec 2026. All annual reports were downloaded directly from TeamViewer investor relations, and
page numbers are the printed page numbers, which match the PDF page numbers in these reports. Every populated row in
`historical_financials.csv` records its source ID, document, URL, page, basis, status and any cross-checks. Nothing is
estimated. A blank value is always marked `UNAVAILABLE`, with the reason given.

## Source documents

| ID | Document | Audited | Role | URL |
|---|---|---|---|---|
| A21 | TeamViewer AG, Annual Report 2021 (EN) | Yes | Primary for FY2021 | [link](https://irpages2.eqs.com/download/companies/teamviewer/Hauptversammlung/11_2021_AnnualReport_TMV_AG_EN.pdf) |
| A22 | TeamViewer AG, Annual Report 2022 (EN) | Yes | Primary for FY2022; FY2021 comparatives | [link](https://irpages2.eqs.com/download/companies/teamviewer/Hauptversammlung/10_2022_AnnualReport_TMV_AG_EN.pdf) |
| A23 | TeamViewer SE, Annual Report 2023 (EN) | Yes | Primary for FY2023; FY2022 comparatives | [link](https://irpages2.eqs.com/download/companies/teamviewer/Hauptversammlung/4_2023_Annual%20Report_TMV_SE_EN.pdf) |
| A24 | TeamViewer SE, Annual Report 2024 (EN) | Yes | Primary for FY2024; FY2023 comparatives | [link](https://ir-api.eqs.com/storage/ir/2cebed/documents/73eed5fc-e3c4-406b-94d3-8e0492299479/DE000A2YN900-JA-2024-EQ-E-00.pdf) |
| A25 | TeamViewer SE, Annual Report 2025 (EN) | Yes | Primary for FY2025; FY2024 comparatives | [link](https://ir.teamviewer.com/media/document/a6ae11ba-7913-4b99-a57b-46af559f0018/assets/TeamViewer_Annual_Report_2025.pdf) |
| S1 | TeamViewer SE, Quarterly Statement Q4/FY 2025 (DE), 10 Feb 2026 | No | Cross-check for FY2025/FY2024; source for unadjusted FCFE and pro forma segment split | [link](https://ir-api.eqs.com//media/document/e778698f-f18e-423f-b1a4-383efae07265/assets/260210_TMV_Q4-FY_2025_Quarterly_statement_DE.pdf) |
| S4 | TeamViewer SE, FY 2024 results release (EN), 12 Feb 2025 | No | Cross-check (incl. FY2024 billings by segment, now sourced from S8) | [archive copy](https://cdn.financialreports.eu/financialreports/media/filings/430/2025/RNS/430_rns_2025-02-12_13e68ebd-b5f6-447a-9b71-a635d4a692f4.html) |
| S5 | TeamViewer SE, Preliminary Results Q4 & FY 2023 (EN), 7 Feb 2024 | No | Cross-check (incl. FY2023 billings by segment, now sourced from S8) | [link](https://irpages2.eqs.com/download/companies/teamviewer/Quarterly%20Reports/240207_TMV_FY2023_Results_PR_EN.pdf) |
| S6 | TeamViewer AG, Preliminary Results Q4 & FY 2022 (EN), 7 Feb 2023 | No | Cross-check | [link](https://irpages2.eqs.com/download/companies/teamviewer/Quarterly%20Reports/20230207_TMV_Q4_FY2022_PR_EN.pdf) |
| S7 | TeamViewer AG, FY 2021 results release (EN), 2 Feb 2022 | No | Cross-check | [archive copy](https://cdn.financialreports.eu/financialreports/media/filings/430/2022/RNS/430_rns_2022-02-02_18fc36d8-d394-490b-acf3-569fd496e503.html) |
| S8 | TeamViewer SE, Quarterly Statement Q4/FY 2024 (DE), 12 Feb 2025 | No | Page-referenced source for FY2023/FY2024 billings by segment (p.4); added in the Phase 2 QA audit | [link](https://irpages2.eqs.com/download/companies/teamviewer/Quarterly%20Reports/250212_TMV_Q4-FY_2024_Ergebnis_DE.pdf) |

Main page references (printed pages):

| Item | A21 | A22 | A23 | A24 | A25 |
|---|---|---|---|---|---|
| Income statement | 85 | 91 | 93 | 131 | 133 |
| Balance sheet | 86 | 92 | 94 | 132 | 134 |
| Cash flow statement | 87 | 93 | 95 | 133 | 135 |
| Financial liabilities note (loans vs leases) | 130 (Note 17) | 136 (Note 17) | 132 (Note 16) | 171 (Note 16) | 176 (Note 16) |
| Revenue by customer group and region | 145 | 152 | 146 | 185 | 190–191 |
| Intangible assets / PPE / right-of-use tables | 122 / 124 / 125 | 128 / 130 / 131 | 123 / 125 / 126 | 161 / 163 / 164 | 166 / 168 / 169 |
| Key figures ("at a glance") | 6–7 | 2 | 2 | 2 | 2 |
| PPA D&A (adjusted net income reconciliation) | – | 36 | 38 | 40 | 44 |
| EPS note (weighted shares) | 150 | 156 | 150 | 191 | 194 |

## Status definitions

| status | meaning |
|---|---|
| `VERIFIED` | From an official TeamViewer document, ties arithmetically, and the same value is printed in at least one other official document (the next annual report's comparatives or a results release). The confirming documents are listed in `cross_check`. |
| `VERIFIED_SINGLE_SOURCE` | Taken from one official document (usually the latest annual report, which has no later comparative yet) and ties arithmetically. No second confirmation is claimed. |
| `UNAVAILABLE` | Not disclosed, or the line is not presented that year. Left blank, with the reason in `notes`. |
| `RESEARCH_REQUIRED` | Not yet captured. None are left after this pass. |

## Basis categories

- **IFRS reported**: lines of the audited consolidated statements.
- **IFRS reported (notes)**: audited note disclosures (loans and lease split, D&A by asset class, 1E amortisation, share count).
- **Company adjusted (non-IFRS)**: EBITDA, adjusted EBITDA, PPA D&A, levered FCF, net financial liabilities, adjusted net income.
- **Company KPI (non-IFRS)**: billings and ARR.
- **Company segment disclosure (IFRS revenue split)**: SMB/Enterprise and EMEA/AMERICAS/APAC revenue in EUR thousand, from the operating-segment note.
- **Pro forma (company-published)**: 1E as if acquired on 1 Jan 2024. FY2024 and FY2025 only, kept in their own tab, never mixed with IFRS.

1E: the acquisition closed on 31 Jan 2025, and 1E is consolidated in IFRS from February 2025. In FY2025 1E contributed
revenue of 44,841 and a net loss of about 21,631, including 23,318 of amortisation of acquired intangibles
(EUR thousand, A25 p.155).

## Debt, leases and net debt (no double counting)

The balance-sheet line "Financial liabilities" is the sum of loans and lease liabilities. The notes split it as
follows (EUR thousand, totals):

| | FY2021 | FY2022 | FY2023 | FY2024 | FY2025 |
|---|---|---|---|---|---|
| Loans and borrowings | 847,338 | 598,044 | 500,236 | 415,657 | 909,909 |
| Lease liabilities | 30,129 | 34,598 | 29,188 | 28,976 | 33,057 |
| = Financial liabilities (balance sheet) | 877,468 | 632,641 | 529,424 | 444,633 | 942,966 |
| Other financial liabilities (separate line, excluded from net debt) | 14,680 | 14,656 | 8,138 | 2,105 | 11,077 |

The app calculates net debt as loans + leases − cash. Leases are taken once, from the notes split, and are never added
on top of the balance-sheet line. The result matches the company's reported net financial liabilities in every year:
326.9 / 471.6 / 456.6 / 389.4 / 901.4 EUR m. Net debt excluding leases is shown alongside. Current and non-current
splits are in the CSV.

## FY2025 levered free cash flow: 180.8 vs 208.3 (EUR m)

From S1 p.14: reported FCFE of **180.8**, plus 16.0 of 1E acquisition-related payments, plus 11.6 for a one-off
payment on special legal disputes, gives an adjusted FCFE of **208.3** (the printed items sum to 208.4; the difference
is rounding). The annual report (A25 p.2) shows only the adjusted 208.3 as its headline. Both figures are stored, as
separate metrics: `levered_fcf` is reported before adjustments and `levered_fcf_adj` is the company headline. For
FY2024 the equivalent figures are 212.1 reported and 215.3 adjusted (1E costs of 3.1). From FY2021 to FY2023 the
company had a single FCFE measure, so only the headline series exists.

Unrounded bridge (added in the Phase 2 QA audit). The adjustments are stored as their own metric,
`fcfe_adjustments` (A25 p.47, cross-checked with S1 p.14): 27.5 for FY2025 and 3.1 for FY2024. Recomputing FCFE
from the IFRS cash flow statement (CFO − capex − lease principal − interest paid, all in EUR k) gives:

| Year | Recomputed from IFRS (EUR k) | + adjustments (EUR m) | = bridge (EUR m) | Company headline (EUR m) | Difference |
|---|---|---|---|---|---|
| FY2025 | 180,797 | 27.5 | 208.297 | 208.3 | −0.003 |
| FY2024 | 212,144 | 3.1 | 215.244 | 215.3 | −0.056 (the 3.1 is printed to one decimal) |
| FY2023 | 198,770 | – | 198.770 | 198.8 | rounding |
| FY2022 | 171,837 | – | 171.837 | 171.8 | rounding |
| FY2021 | 157,780 | – | 157.780 | 157.8 | rounding |

S1 splits the FY2025 adjustment into 16.0 + 11.6 = 27.6, against the combined 27.5 in A25; the difference is
rounding in the split items.

## Net leverage (company-published ratios, added in QA)

Net leverage = net financial liabilities / adjusted EBITDA (LTM). The denominator changed over time, so the ratios
are stored as three metrics and never spliced:

| Metric | Year | Ratio | Denominator (EUR m) | Primary | Cross-check |
|---|---|---|---|---|---|
| `net_leverage_billings` | FY2021 | 1.3x | Adjusted (Billings) EBITDA 257.0 | A21 p.46 | A22 p.39 |
| `net_leverage_billings` | FY2022 | 1.6x | Adjusted (Billings) EBITDA 298.7 | A22 p.39 | S6 p.6 |
| `net_leverage` | FY2022 | 2.1x | Adjusted (Revenue) EBITDA 229.8 | A23 p.40 | S6 p.6 |
| `net_leverage` | FY2023 | 1.8x | Adjusted EBITDA 260.5 | A23 p.40 | A24 p.42 |
| `net_leverage` | FY2024 | 1.3x | Adjusted EBITDA 296.7 | A24 p.42 | A25 p.46; S8 p.7 |
| `net_leverage_pf` | FY2025 | 2.6x | Pro forma adjusted EBITDA 340.3 | A25 p.46 | S1 p.6 |

A25 p.46 labels the FY2025 denominator "Adjusted EBITDA (LTM)", but S1 p.6 states that it is pro forma (1E for the
full year), and it equals the stored pro forma figure of 340.3, not the IFRS-scope 325.6. The FY2025 ratio is
therefore stored under the pro forma basis. On 325.6 the ratio would be 2.77x (calculated in the app, not stored).
The 3.2x pro forma ratio at the 1E closing (31 Jan 2025, S8 p.7) is not a year-end figure and is not stored.

## Source links (fixed in QA)

The `ir.teamviewer.com/download/...` addresses for A21, A22, A23 and S6 now return the IR website's page shell
instead of the PDF. They were replaced by the same paths on `irpages2.eqs.com`; the SHA-256 hash of each download
matches the document originally transcribed. Link check on 9 Dec 2026: every primary-source URL returns a PDF.
The S4 and S7 archive copies (cdn.financialreports.eu) could not be reached from the test environment.

## Restatements and definition changes (all kept)

| Item | What changed | Treatment |
|---|---|---|
| FY2022 revenue by customer group | A22 p.152: SMB 457,897, Enterprise 107,977. A23 p.146 restates this to 467,244 and 98,631 (multi-year deals). | Both rows kept (`version` = as reported / restated). |
| FY2023 financial result | A23: finance income 1,381 and costs (16,864). A24 p.131 restates to 1,373, (16,389) and associates (467). The net is unchanged at (15,483). | Both kept. |
| FY2023 financial assets | A23: 27,280. A24 p.132 splits this into financial assets 11,866 and investments in associates 15,414. | Both kept. |
| FY2021 FX result | A21 p.85 shows FX income 20,259 and FX costs (33,723) gross. A22 shows the net (13,464). | Net stored; gross noted. |
| FY2021 liability subtotals | Preliminary release: 889,522 and 337,061. Audited A21 p.86: 889,521 and 337,062. | Audited values used. |
| FY2023 tax liabilities | The archive text of the release read "093". A23 p.94 shows 993. | Audited 993 used. |
| FY2022 G&A in A22 p.91 | Printed as "(53.475)", a typographical period. A23 p.93 and the release confirm 53,475. | Noted. |
| Adjusted EBITDA definition | Billings-based "Adjusted (Billings) EBITDA" was the headline until FY2022. It was revenue-based from FY2023. | Both series stored as separate metrics. |
| ARR | Introduced at the start of FY2023 (A22 p.21). The logic changed in FY2024: FY2023 was restated from 649.5 to 644.1, and FY2024 would have been 689.1 on the old logic. | Current-definition values stored. FY2021 and FY2022 are `UNAVAILABLE`. |
| Billings | Not reported as a KPI from FY2025. | FY2021–FY2024 only. |
| FY2022 FCFE | An earlier AI-assisted read of the FY2023 release gave 174.8. The audited A23 p.2 comparative prints 171.8. | Corrected: there is no restatement. |
| Customer counts | "Subscribers" (A24) and "customers" (A25) are defined differently. | Not loaded. |

## Validation

- `models/historicals.py` runs 154 arithmetic checks, and all pass. They cover statement subtotals, the balance
  sheet balancing, cash flow subtotals, cash linking to the balance sheet and to the prior year, PBT linking between
  statements, EBITDA = EBIT + D&A, segment and regional sums against revenue, loans + leases against balance-sheet
  financial liabilities, net debt against the company figure, D&A by class against cash-flow D&A, restated
  presentations netting to the originals, and pro forma segment sums.
- Every income statement, balance sheet and cash flow value was matched automatically against the text of the
  audited statement pages, both in its own year's report and in the next year's comparatives.
- `pytest tests/` (74 tests; the live link check runs only with `LINKCHECK=1`) checks that every value has a source and a numeric page, that blanks are flagged,
  that statuses are valid, that each VERIFIED row names a confirming document, that pro forma is never labelled
  IFRS and only appears in FY2024–FY2025, that there is one as-reported row per metric and year, that basis and unit
  are consistent per metric, that leases are not double counted, the FY2025 D&A breakdown, the unrounded FCFE
  bridge, net debt, net leverage, rounding tolerance, CSV loading and missing data, chart data, that every page
  reference exists in its document, that every source link is an official PDF, and that the app and the Company
  Financials page render without errors.
- `tests/ui_smoke.py` (optional, needs Playwright and Chrome) opens all nine modules in a browser, clicks every
  Company Financials tab and filter, and fails on any Python or JavaScript error (34 checks).

Dataset counts after the consolidated QA (9 Dec 2026): 568 rows (561 as reported, 7 restated). Of the 561
as-reported rows, 551 are populated (522 VERIFIED, 29 VERIFIED_SINGLE_SOURCE) and 10 are UNAVAILABLE. The six
rows added in the consolidated QA are the company-published net leverage ratios (see below). After the first QA
pass the counts were 562 rows and 545 populated (516 / 29). Before the audit the counts were
543 populated (512 / 31) and 10 unavailable. The change is two new `fcfe_adjustments` rows and FY2024 billings by
segment moving from single-source to VERIFIED once S8 gave a page-referenced second document. No historical value
was changed.

## Values that remain unavailable (blank on purpose)

- ARR FY2021 and FY2022: no ARR exists on the current definition (see above).
- Share of profit/loss of associates (FY2021–FY2023 as reported) and investments in associates (FY2021–FY2023 as
  reported): these lines were not presented before the FY2024 restatement.
- Cash risk provisioning line FY2024–FY2025: not presented in those cash flow statements.

## Single-source values (29 as reported)

These are mostly FY2025 note disclosures (loans and leases, D&A by class, 1E amortisation, PPA D&A), which have no
later comparative yet. The others are FCFE before adjustments (FY2024, FY2025), pro forma revenue, segment
revenue and adjusted EBITDA, FY2021 PPA D&A, FY2021 net financial liabilities, and the FY2022 as-reported customer
group split (later restated in A23). Each will gain a second confirmation when the
FY2026 annual report is published.


## Milestone 1 inputs (data/m1_sourced_data.csv)

2026 interim figures, guidance and the transaction reference data are kept in their own file, so the approved
Phase 2 dataset stays unchanged. Every row has a document, URL, page and status.

| ID | Document | Audited | Link |
|---|---|---|---|
| Q3 | TeamViewer SE, Q3 2026 Press Release and Quarterly Statement (EN), 3 Nov 2026 | No | [link](https://ir.teamviewer.com/media/document/b6a51475-64f4-4b81-b4e9-b1f58cb12756/assets/DE000A2YN900-Q3-2026-EQ-E-00.pdf) |
| Q1 | TeamViewer SE, Q1 2026 Press Release and Quarterly Statement (EN), May 2026 | No | [link](https://ir-api.eqs.com/storage/ir/2cebed/documents/d9a584d9-76da-49a1-86a9-af26029af709/DE000A2YN900-Q1-2026-EQ-E-00.pdf) |
| A25 | Annual Report 2025 (notes: debt, shares, RSU/PSU, PPA, leases) | Yes | see above |
| S1 | Quarterly Statement Q4/FY 2025 (Q4 2025 comparatives, SBC by plan) | No | see above |
| USER | Xetra reference price €4.38, 8 Dec 2026 | n/a | Supplied by the user |

Not available (blank, status UNAVAILABLE, never estimated): Q2 2026 SMB and Enterprise revenue (the Q2 2026
statement was not found on TeamViewer's IR hosts on 9 Dec 2026), the 9M 2026 split of SBC by plan (not disclosed
in Q1 or Q3), and lease liabilities at 30 Sep 2026 (not disclosed at Q3). The model uses labelled assumptions or
a derived line instead; see docs/MILESTONE1_METHODOLOGY.md.
