# Milestone 1 methodology: assumptions and formulas

This file documents every input and every calculated figure in Milestone 1 (Operating Model, Transaction Assumptions, Sources & Uses). All three modules, and the Deal Dashboard's entry multiple, read one shared model run from `models/engine.py`.

## Run order (one direction, no circularity)

1. **Inputs** (`models/inputs.py`). Three kinds of input, labelled everywhere they appear:
   - **Sourced data**, in `data/m1_sourced_data.csv`. These are official TeamViewer documents with a page reference. The approved Phase 2 dataset, `data/historical_financials.csv`, is only read and never written to.
   - **Guidance**: company-stated outlook, also held in the sourced file.
   - **Assumptions**, in `data/assumptions/*.csv`. These are hypothetical and editable in the app. Edits live in the session only and never change the files.
2. **FY2026E build** (`models/fy2026_build.py`): 9M 2026 actuals plus the Q4 2026 forecast.
3. **Operating model** (`models/operating_model.py`): FY2025A, FY2026E and the FY2027E–FY2031E hold years.
4. **Transaction** (`models/transaction_model.py`): price, share bridge, net debt to closing, EV and debt sizing.
5. **Sources & Uses** (`models/sources_uses.py`): Sources & Uses plus eight independent validations.

## Type labels

| Type | Meaning |
|---|---|
| Actual | Company-reported figure: an audited annual report or an unaudited quarterly statement, with a page reference |
| Guidance | Company-stated outlook: the FY2026 guidance and the expected FX impact |
| Forecast | Projection calculated by the model |
| Derived | Calculated directly from reported figures, used where the company does not disclose the line |
| Assumption | Hypothetical and editable |
| Calculated | Arithmetic on the lines above |

## Missing data

`Inputs.get` returns NaN for a blank value or one marked UNAVAILABLE, and records it in `result.missing`. A missing value is never replaced with zero. Every figure that depends on it shows as "—", the related checks fail, and each page shows a "Missing input data" banner.

Four sourced rows are UNAVAILABLE on purpose, and the model does not read any of them:

- Q2 2026 SMB and Enterprise revenue. The Q2 2026 statement was not found on TeamViewer's IR hosts.
- The 9M 2026 split of SBC by plan. It is not disclosed in Q1 or Q3.
- Lease liabilities at 30 Sep 2026. They are not disclosed at Q3.

## FY2026E (entry year)

| Figure | Formula | Type |
|---|---|---|
| FY2026E revenue, reported | 767.5 × (1 + cc growth + FX pp) | Forecast |
| FY2026E revenue at cc | 767.5 × (1 + cc growth) | Calculated |
| FX in euros | 767.5 × FX pp (−2.3 pp, Q3 p.8) | Calculated |
| Q4 2026E revenue | FY2026E − 9M 2026 (550.408, Q3 p.11) | Forecast |
| 9M FX effect (check) | 550.408 − 572.9 × (1 − 1.3%) | Derived |
| Implied Q4 cc growth (check) | (FY cc revenue − 9M cc revenue) / Q4 2025 pro forma 194.6 − 1 | Calculated |
| 9M SMB revenue | Q1 126.2 (Q1 p.4) + Q2 total × Q2 SMB share (assumption) + Q3 124.2 (Q3 p.5); Q2 total = 550.408 − 183.168 − 184.490 | Actual plus Assumption |
| 9M Enterprise revenue | 9M revenue − 9M SMB | Derived |
| Q4 SMB; Q4 Enterprise | Q4 revenue × Q4 SMB share (Q3 mix); remainder | Forecast |
| FY2026E Company Adjusted EBITDA | FY2026E revenue × margin | Forecast |
| Q4 Company Adjusted EBITDA | FY2026E − 9M 240.8 (Q3 p.10) | Forecast |
| 9M SBC and special items | 240.8 − 222.8 = 18.0 | Derived |
| Q4 SBC and special items; Q4 D&A | 9M amount × factor (one third) | Forecast |
| Recurring SBC | rate × revenue; 9M part allocated by revenue | Assumption |
| Sponsor-underwritten EBITDA | Company Adjusted EBITDA − recurring SBC | Calculated |
| IFRS EBITDA | 9M 222.8 + (Q4 adjusted EBITDA − Q4 adjustments) | Actual plus Forecast |
| EBIT | IFRS EBITDA − D&A; 9M ties to 182.5 (Q3 p.11) | Calculated |
| 9M FCFE | CFO 140.6 − capex 6.0 − lease principal 13.2 − interest 33.1 (Q3 p.14) | Derived |
| Q4 2026E FCFE | Q4 2025 FCFE 81.2 × Q4E Company Adjusted EBITDA / Q4 2025 85.2 (S1 p.14, p.13) | Forecast |
| LTM pro forma Company Adjusted EBITDA at Q3 | Q4 2025 pro forma 87.0 + 9M 240.8 | Calculated |

The app checks FY2026E against guidance and flags any case outside it. The flags (cc growth inside −2% to −1%; Q4 margin within 3 pp of Q3; margin within 1 pp of 43%) are plausibility flags, and a scenario may deliberately fail them. The downside case fails the Q4 margin flag by design.

## Transaction

| Figure | Formula | Type |
|---|---|---|
| Offer price | 4.38 × (1 + premium), rounded to 3 decimals | Calculated |
| Basic shares 31 Dec 2025 | 163,500,000 − 6,533,838 | Calculated |
| Basic shares 30 Sep 2026 | + 828,432 RSUs delivered from treasury; checked against the reported 157,795k | Calculated |
| Fully diluted shares | basic + unvested RSUs (1,152,757) + 2026 grants (assumption, 0) + options (0) | Calculated |
| Equity purchase price | fully diluted shares × offer price | Calculated |
| PSU cash | 48,781 × offer price | Calculated |
| Net debt at Q3 | financial liabilities 847.871 − cash 28.919 = 818.952, compared with the reported 819.0 | Calculated |
| Loan principal at Q3 | 908.0 − 481.0 + 385.0 = 812.0 | Derived |
| Financial liabilities less loan principal | 847.871 − 812.0 = 35.9. NOT a lease balance | Derived |
| Lease liabilities at Q3 | UNAVAILABLE (not disclosed). Estimate = audited 33.057 (31 Dec 2025) − 9M principal 13.177 (Q3 p.14) + 9M additions (assumption 9.101) = 29.0. A disclosed or user-supplied value replaces it | Estimate |
| Accrued interest and other loan items at Q3 | 35.9 − lease liabilities = 6.9 (31 Dec 2025: 942.966 − 908.0 − 33.057 = 1.9) | Derived |
| Q4 2026E FCFE (**forecast**) | (Q4 2025 FCFE 81.2 × Q4E adj. EBITDA / 85.2 + run-rate lease principal 13.177 / 3) × (1 − haircut) − Q4 lease principal input | Forecast |
| Lease liabilities at closing | Q3 leases + Q4 new leases (3.034) − Q4 principal (4.392) + other (0) = 27.6, retained | Forecast |
| Cash at closing | 28.919 + Q4 FCFE + Q4 net borrowings − payouts − other investing. No separate lease deduction: lease principal is inside FCFE | Forecast |
| Net debt at closing (**projected**) | loan principal + lease liabilities + accrued interest and other − cash = 819.0 − Q4 FCFE + payouts + other investing + Q4 lease change + Q4 change in other items = 744.5 | Forecast |
| Accrued interest and other loan items at closing | Q3 remainder + Q4 change (0); settled at refinancing as a use. Cross-check: principal × ~4% × months / 12 = 2.7 | Derived |
| Retained leases | lease liabilities at closing | Forecast |
| EV | equity + PSU cash + closing net debt (leases included) | Calculated |
| EV multiples | EV / FY2026E Company Adjusted EBITDA; EV / Sponsor-underwritten EBITDA; EV / LTM; pre-IFRS 16 = (EV − leases) / (EBITDA − lease payments) | Calculated |
| Notes | notes multiple × FY2026E Company Adjusted EBITDA | Calculated |
| TLB | (case leverage − notes multiple − revolver drawn / EBITDA) × FY2026E Company Adjusted EBITDA | Calculated |
| Leverage | new debt / Company Adjusted EBITDA (sizing basis); / Sponsor-underwritten EBITDA; and incl. retained leases | Calculated |
| Fees | TLB × (fee + OID) + notes × (fee + OID) + revolver commitment × fee | Calculated |

Neither leverage measure is lender covenant EBITDA. The app says so beside every ratio.

## Lease liabilities (revised after the Milestone 1 review)

TeamViewer's FCFE deducts the capital element of lease payments. The model therefore treats a lease principal payment as two movements of the same amount, recorded once each:

1. **Cash side.** The payment is cash out, so it is already inside FCFE (company definition). Cash at closing moves by FCFE and the financing items only, with no second lease deduction.
2. **Liability side.** The same payment reduces the lease liability in the lease roll-forward.

The two cancel, so lease principal has no net effect on net debt. Net debt falls by FCFE before lease principal, and new leases raise it.

**Roll-forward.** Opening balance + additions − principal repaid + other movements = closing balance.

- **Audited balances (FY2021 to FY2025)** and reported principal payments come from the Phase 2 dataset, unchanged.
- **Additions** are not in the dataset, so they are implied as closing − opening + principal. The FY2022–FY2025 average is 12.13 a year.

**Not disclosed at 30 Sep 2026.** The lease balance is UNAVAILABLE.

- The estimate (29.0) rolls the audited 31 Dec 2025 balance forward. It is labelled Estimate and is never taken from the 35.9 residual.
- The estimate splits financial liabilities between retained leases and loan items that are settled at closing. It does not change net debt or EV.
- Cross-check: if loan items stayed at their 31 Dec 2025 level (1.9), leases would be 34.0.

**Editable Q4 inputs.**

- Lease principal (4.392 = 13.177 / 3)
- New leases (3.034 = 12.13 / 4)
- Other lease movements (0)
- Change in accrued interest and other items (0)
- Shareholder payouts (0)
- Other investing outflows (0)
- FCFE haircut (0)

**FCFE downside sensitivity.** The Net debt tab re-runs the model with haircuts of 10%, 20%, 30% and 50% on Q4 FCFE before lease principal. It adds a stress in which Q4 equals the average 9M 2026 quarter.

## Sources & Uses

| Line | Formula |
|---|---|
| Uses | equity purchase + PSU cash + loan principal + accrued interest (one month) + other loan carrying-amount items (when classified as settled) + break costs (rate × fixed-rate debt of 277 = 315 − 193 + 125 + 30) + transaction costs (rate × EV) + financing fees and OID + cash top-up |
| Sources | TLB + notes + revolver drawn + existing cash used (max(0, cash at closing − minimum cash)) + sponsor equity (balancing) |

Validations, each computed from components and not from the plug:

1. Sources equal uses.
2. Sponsor equity is positive.
3. Cash is used once and equals the minimum cash after closing.
4. Refinanced principal equals the roll-forward and contains no leases.
5. Each fee equals its rate × its base.
6. Leases appear in no source or use, and retained leases are not negative.
7. Equity + PSU + net debt = EV.
8. Shares reconcile to the reported 157,795k, and the diluted EPS count is not used.
9. Every debt-like liability is refinanced, settled, retained or excluded, once. The check rebuilds the expected totals from the transaction roll-forward and compares them item by item:
   - Net-debt items must equal financial liabilities at closing.
   - Each refinanced or settled item must match exactly one use.
   - No retained or excluded item may appear as a use.
   - Every excluded item must carry a reason.

If any liability is classified as unresolved, sponsor equity is not computed. Sources & Uses is then shown as not balanced instead of being closed by the equity plug.

## Debt-like liabilities and the pro forma opening balance sheet

**What the 6.9 is.** The 6.9 of accrued interest and other loan items is the loans' carrying amount above nominal. At 31 Dec 2025 the same line was exactly 909.909 − 908.0 = 1.909 (A25 p.176).

- It consists of accrued interest less capitalised transaction costs. Interest payment dates are one to twelve months apart (A25 p.177).
- At 30 Sep 2026 it is a remainder: 847.871 − 812.0 − the estimated lease balance.

**How it is split.**

- One month of interest (2.7) is settled at closing.
- The other 4.2 is also settled at closing by default, because every loan is repaid and its whole carrying amount is extinguished.
- The 4.2's treatment is an editable code: 1 settled, 2 retained, 3 excluded, 0 unresolved.
- The split between this line and leases depends on the undisclosed 30 Sep lease balance.

| Item | Classification | In company net debt |
|---|---|---|
| Existing loan principal | Refinanced | Yes |
| Accrued interest (one month) | Settled at closing | Yes |
| Other loan carrying-amount items | Settled at closing (input) | Yes |
| Lease liabilities | Retained | Yes |
| Other financial liabilities (mainly the Exoprise earn-out, 10.7 at 31 Dec 2025, A25 p.184) | Retained | No (company definition) |
| Cash-settled PSUs | Settled at closing | No |
| Interest rate derivatives on refinanced loans | Excluded: fair value not disclosed; the positive hedge reserve (Q3 p.13) points to an asset | No |

**Pro forma opening balance sheet.** It covers financing and debt-like items only, with four columns: pre-close 31 Dec 2026E, refinanced or settled, new financing, and pro forma opening. The operating balance sheet is unchanged by the transaction and is not projected in Milestone 1.

Warnings appear when sponsor equity is below 20% of sources, when leverage is 4.5x or more ("elevated") and when it is 5.0x or more ("aggressive"). An error appears if sponsor equity is zero or negative.

## Operating model line formulas

| Line | Unit | Formula |
|---|---|---|
| SMB revenue | EUR m | SMB(t-1) x (1 + SMB growth) |
| Enterprise revenue | EUR m | Enterprise(t-1) x (1 + Enterprise growth) |
| Revenue | EUR m | SMB + Enterprise |
| Revenue growth | % | Revenue(t) / Revenue(t-1) - 1 |
| Adjusted cost of sales | EUR m | -Revenue x cost %; FY2027E steps halfway from the FY2026E cost ratio |
| Sales | EUR m | -Revenue x cost % |
| Marketing | EUR m | -Revenue x cost % |
| Research and development | EUR m | -Revenue x cost % |
| General and administrative | EUR m | -Revenue x cost % |
| Other, incl. bad debt | EUR m | -Revenue x cost % |
| Company Adjusted EBITDA | EUR m | Revenue + adjusted costs |
| Company Adjusted EBITDA margin | % | Company Adjusted EBITDA / revenue |
| Recurring SBC (cash-like) | EUR m | -Revenue x recurring SBC % |
| Sponsor-underwritten EBITDA | EUR m | Company Adjusted EBITDA + recurring SBC |
| Sponsor-underwritten EBITDA margin | % | Sponsor-underwritten EBITDA / revenue |
| Other special items, incl. non-recurring SBC | EUR m | -Revenue x special items % |
| IFRS EBITDA | EUR m | Sponsor-underwritten EBITDA + special items |
| PPE depreciation | EUR m | -Revenue x % |
| Right-of-use depreciation | EUR m | FY2025 13.6 (A25 p.169) x (1 + lease inflation)^n |
| Software and other amortisation (excl. PPA) | EUR m | -Revenue x % |
| Acquisition-related (PPA) amortisation | EUR m | 1E run-rate 25.4 capped at the 256.5 acquired; legacy run-off from 11.9 |
| Total D&A | EUR m | Sum of D&A lines |
| EBIT | EUR m | IFRS EBITDA + D&A |
| Unlevered cash taxes | EUR m | -Tax rate x max(0, EBIT + non-deductible PPA) |
| Capex | EUR m | -Revenue x capex % |
| Change in net working capital | EUR m | NWC(t-1) - NWC(t); NWC = receivables - payables - deferred revenue |
| Lease payments (principal + interest) | EUR m | -FY2025 13.7 (A25 p.179) x (1 + lease inflation)^n |
| Unlevered free cash flow | EUR m | Sponsor EBITDA + special items + taxes + capex + change in NWC + lease payments |
| Cash conversion | % | Unlevered FCF / Sponsor-underwritten EBITDA |

FY2027E cost lines step halfway between the FY2026E cost ratio and the FY2028E targets: each line = target × (0.5 × FY2026E cost ratio / target total + 0.5).

## Assumptions (defaults; all editable in the app)

### Operating (downside / base / upside)

| Assumption | Period | Unit | Type | Downside | Base | Upside | Source or calibration |
|---|---|---|---|---|---|---|---|
| FY2026 revenue growth vs pro forma 767.5 (constant currency) | FY2026E | ratio | ASSUMPTION | -0.020 | -0.015 | -0.010 | Inside guidance of -2% to -1% cc (Q3 p.7-8) |
| FX impact on FY2026 reported growth | FY2026E | ratio | GUIDANCE | -0.023 | -0.023 | -0.023 | Company expectation (Q3 p.8); editable |
| FY2026E Company Adjusted EBITDA margin | FY2026E | ratio | ASSUMPTION | 0.425 | 0.430 | 0.435 | Guidance around 43% (Q3 p.7-8); 9M 43.7% |
| Q2 2026 SMB share of revenue (Q2 statement not found) | FY2026E | ratio | ASSUMPTION | 0.681 | 0.681 | 0.681 | Average of Q1 2026 (68.9%) and Q3 2026 (67.3%) SMB shares |
| Q4 2026E SMB share of revenue | FY2026E | ratio | ASSUMPTION | 0.673 | 0.673 | 0.673 | Q3 2026 mix: 124.2 / 184.5 (Q3 p.5) |
| Q4 2026E SBC and special items as a share of 9M | FY2026E | ratio | ASSUMPTION | 0.3333 | 0.3333 | 0.3333 | One third of 9M adjustments of 18.0 |
| Q4 2026E D&A as a share of 9M | FY2026E | ratio | ASSUMPTION | 0.3333 | 0.3333 | 0.3333 | One third of 9M D&A of 40.3 |
| FY2026E recurring SBC | FY2026E | ratio of revenue | ASSUMPTION | 0.011 | 0.011 | 0.011 | FY2025 recurring 7.9 = 1.1% of revenue (S1 p.13); 9M split not disclosed |
| SMB revenue growth (constant currency) | FY2027E | ratio | ASSUMPTION | -0.04 | -0.01 | 0.02 | SMB ARR -3.7% cc at Q3 2026; churn stabilising (Q3 p.6) |
| SMB revenue growth (constant currency) | FY2028E | ratio | ASSUMPTION | -0.02 | 0.01 | 0.03 |  |
| SMB revenue growth (constant currency) | FY2029E | ratio | ASSUMPTION | -0.01 | 0.02 | 0.04 |  |
| SMB revenue growth (constant currency) | FY2030E | ratio | ASSUMPTION | 0.00 | 0.02 | 0.04 |  |
| SMB revenue growth (constant currency) | FY2031E | ratio | ASSUMPTION | 0.00 | 0.02 | 0.04 |  |
| Enterprise revenue growth (constant currency) | FY2027E | ratio | ASSUMPTION | 0.03 | 0.07 | 0.10 | Enterprise revenue +5.5% cc and ARR +6.7% cc in Q3 2026 (Q3 p.5) |
| Enterprise revenue growth (constant currency) | FY2028E | ratio | ASSUMPTION | 0.05 | 0.09 | 0.12 |  |
| Enterprise revenue growth (constant currency) | FY2029E | ratio | ASSUMPTION | 0.05 | 0.09 | 0.12 |  |
| Enterprise revenue growth (constant currency) | FY2030E | ratio | ASSUMPTION | 0.05 | 0.08 | 0.11 |  |
| Enterprise revenue growth (constant currency) | FY2031E | ratio | ASSUMPTION | 0.05 | 0.08 | 0.10 |  |
| Adjusted cost of sales | all | ratio of revenue | ASSUMPTION | 0.088 | 0.085 | 0.083 | FY2025 pro forma 8.4% (S1 p.13) |
| Sales | all | ratio of revenue | ASSUMPTION | 0.168 | 0.165 | 0.160 | FY2025 pro forma 16.1%; Q3 2026 18% |
| Marketing | all | ratio of revenue | ASSUMPTION | 0.135 | 0.125 | 0.120 | FY2025 pro forma 13.4%; Q3 2026 10.6% |
| Research and development | all | ratio of revenue | ASSUMPTION | 0.125 | 0.120 | 0.115 | FY2025 pro forma 11.6%; Q3 2026 14% |
| General and administrative | all | ratio of revenue | ASSUMPTION | 0.054 | 0.050 | 0.047 | FY2025 pro forma 5.4%; Q3 2026 4.9% |
| Other, incl. bad debt | all | ratio of revenue | ASSUMPTION | 0.010 | 0.015 | 0.015 | FY2025 pro forma 0.9% |
| Recurring SBC (FY2027E onwards) | all | ratio of revenue | ASSUMPTION | 0.015 | 0.011 | 0.010 | FY2025 recurring 7.9 = 1.1% of revenue |
| Other special items, incl. non-recurring SBC | all | ratio of revenue | ASSUMPTION | 0.010 | 0.005 | 0.003 | FY2021-FY2025: 0.7-4.1% |
| Capex | all | ratio of revenue | ASSUMPTION | 0.008 | 0.008 | 0.008 | FY2023-FY2025: 0.8-0.9% |
| PPE depreciation | all | ratio of revenue | ASSUMPTION | 0.007 | 0.007 | 0.007 | FY2025 note (A25 p.168) |
| Software and other amortisation (excl. PPA) | all | ratio of revenue | ASSUMPTION | 0.008 | 0.008 | 0.008 | FY2025 note |
| 1E PPA amortisation run-rate | all | EUR m | DERIVED | 25.4 | 25.4 | 25.4 | 23.3 for eleven months of FY2025 annualised (A25 p.155) |
| Legacy PPA amortisation | all | EUR m | DERIVED | 6.1 | 6.1 | 6.1 | FY2025 PPA 29.4 less 1E 23.3; runs off the 11.9 legacy balance |
| Unlevered cash tax rate | all | ratio | ASSUMPTION | 0.30 | 0.30 | 0.30 | German combined statutory rate about 30%; FY2025 effective 34.6% |
| Share of PPA amortisation deductible for tax | all | ratio | ASSUMPTION | 0.0 | 0.0 | 0.0 | Share deal; editable |
| Deferred revenue | all | ratio of revenue | ASSUMPTION | 0.50 | 0.52 | 0.53 | FY2021-FY2025: 50.0-56.8% |
| Trade receivables | all | ratio of revenue | ASSUMPTION | 0.04 | 0.04 | 0.04 | FY2021-FY2025 range |
| Trade payables | all | ratio of adjusted costs | ASSUMPTION | 0.02 | 0.02 | 0.02 | FY2021-FY2025 range |
| Lease payment and right-of-use depreciation growth | all | ratio | ASSUMPTION | 0.02 | 0.02 | 0.02 | FY2025 lease payments 13.7 (A25 p.179) |
| Shift to SMB and Enterprise growth in every hold year (sensitivity input) | all | ratio | ASSUMPTION | 0 | 0 | 0 | Zero in every scenario; used by the EBITDA growth sensitivity |

### Transaction and exit

| Assumption | Unit | Type | Value | Source or calibration |
|---|---|---|---|---|
| Closing date | date | USER | 2026-12-31 | Your decision |
| Exit date | date | USER | 2031-12-31 | Your decision (M2) |
| Offer premium on the Xetra reference price | ratio | USER | 0.35 | Your decision |
| RSUs granted in 2026 (not disclosed) | shares | ASSUMPTION | 0 | Flagged; held at zero until the FY2026 annual report |
| Unvested RSUs vest on change of control (1 = yes) | flag | ASSUMPTION | 1 | Plan terms not modelled |
| Q4 2026 net borrowings (+) or repayments (-) | EUR m | ASSUMPTION | 0 | Leaves net debt unchanged; changes loans and cash equally |
| Q4 2026 shareholder payouts (dividends and buybacks) | EUR m | ASSUMPTION | 0 | Zero: no dividend policy and no Q4 buyback announced in the Q3 statement; editable |
| Q4 2026 other investing outflows | EUR m | ASSUMPTION | 0 | 9M: financial assets 4.3 and acquisitions 1.3 (Q3 p.14) |
| 9M 2026 new leases and other lease movements (estimate; not disclosed) | EUR m | ASSUMPTION | 9.101 | 0.75 x average implied FY2022-FY2025 additions and other movements of 12.13 a year (closing - opening + principal; Phase 2 dataset) |
| Q4 2026 lease principal repaid (inside Q4 FCFE) | EUR m | ASSUMPTION | 4.392 | Run-rate: 9M 2026 capital element 13.177 / 3 (Q3 p.14); FY2025 12.598 |
| Q4 2026 new leases (estimate) | EUR m | ASSUMPTION | 3.034 | Quarterly average of implied FY2022-FY2025 additions and other movements (12.13 / 4) |
| Q4 2026 other lease movements (FX; modifications; disposals) | EUR m | ASSUMPTION | 0 | No basis to forecast; editable |
| Q4 2026 change in accrued interest and other loan items | EUR m | ASSUMPTION | 0 | Held flat to closing; settled at refinancing |
| Downside haircut to Q4 2026E FCFE before lease principal | ratio | ASSUMPTION | 0 | Sensitivity input; 0 = forecast |
| Months of accrued interest settled at closing (first loan-items line) | months | ASSUMPTION | 1 | Average rate around 4% (Q3 p.7) |
| Loan carrying-amount items above that interest: 1 settled / 2 retained / 3 excluded / 0 unresolved | code | ASSUMPTION | 1 | Settled: every loan is repaid at closing so its whole carrying amount is extinguished (A25 p.176-177) |
| Minimum cash after closing | EUR m | ASSUMPTION | 50 | Hypothetical |
| Transaction costs | ratio of EV | ASSUMPTION | 0.02 | Hypothetical |
| Break costs on fixed-rate Schuldschein and private placements | ratio | ASSUMPTION | 0.005 | Hypothetical |
| Warn when sponsor equity is below this share of sources | ratio | ASSUMPTION | 0.20 | Design control |
| Exit EV / FY2031E Company Adjusted EBITDA | x | USER | 5.3 | Default: about the 5.31x entry multiple (no multiple expansion); editable |
| Exit transaction costs | ratio of exit EV | ASSUMPTION | 0.01 | Hypothetical |
| Interest deductible up to this share of IFRS EBITDA | ratio | ASSUMPTION | 0.30 | Simplified German interest barrier (30% of tax EBITDA); no carry-forward modelled |
| Other financial liabilities outstanding at exit (Exoprise earn-out and other) | EUR m | ASSUMPTION | 11.567 | Held at the 30 Sep 2026 balance (Q3 p.13); deducted from exit equity as a debt-like item |

### Financing (4.0x / 4.5x / 5.0x; all hypothetical)

| Assumption | Unit | Type | 4.0x | 4.5x | 5.0x | Note |
|---|---|---|---|---|---|---|
| Total opening leverage (new funded debt / FY2026E Company Adjusted EBITDA) | x | USER | 4.0 | 4.5 | 5.0 | Your three cases |
| Senior secured notes | x | ASSUMPTION | 1.0 | 1.0 | 1.0 | Hypothetical |
| Revolver commitment (undrawn) | EUR m | ASSUMPTION | 150 | 150 | 150 | Hypothetical |
| Revolver drawn at closing | EUR m | ASSUMPTION | 0 | 0 | 0 | Hypothetical |
| 3-month EURIBOR (flat) | ratio | ASSUMPTION | 0.0225 | 0.0225 | 0.0225 | Hypothetical; 0% floor |
| TLB margin | ratio | ASSUMPTION | 0.0375 | 0.0400 | 0.0450 | Hypothetical |
| TLB EURIBOR floor | ratio | ASSUMPTION | 0.0 | 0.0 | 0.0 | Hypothetical |
| Senior secured notes fixed coupon | ratio | ASSUMPTION | 0.0725 | 0.0775 | 0.0850 | Hypothetical |
| Revolver margin when drawn | ratio | ASSUMPTION | 0.035 | 0.035 | 0.035 | Hypothetical |
| TLB upfront fee | ratio | ASSUMPTION | 0.02 | 0.02 | 0.02 | Hypothetical |
| TLB original issue discount | ratio | ASSUMPTION | 0.01 | 0.01 | 0.01 | Hypothetical (issued at 99.0) |
| Notes upfront fee | ratio | ASSUMPTION | 0.02 | 0.02 | 0.02 | Hypothetical |
| Notes original issue discount | ratio | ASSUMPTION | 0.0 | 0.0 | 0.0 | Hypothetical (par) |
| Revolver upfront fee (on commitment) | ratio | ASSUMPTION | 0.01 | 0.01 | 0.01 | Hypothetical |
| Revolver commitment fee (share of margin) | ratio | ASSUMPTION | 0.35 | 0.35 | 0.35 | Hypothetical |
| TLB mandatory amortisation (share of original principal a year) | ratio | ASSUMPTION | 0.01 | 0.01 | 0.01 | Hypothetical |
| TLB excess cash flow sweep (above 3.5x) | ratio | ASSUMPTION | 0.50 | 0.50 | 0.50 | Hypothetical; 25% below 3.5x, 0% below 3.0x |
| TLB maturity | years | ASSUMPTION | 7 | 7 | 7 | Hypothetical (31 Dec 2033) |
| Notes maturity | years | ASSUMPTION | 8 | 8 | 8 | Hypothetical (31 Dec 2034), non-call 2 |
| Revolver maturity | years | ASSUMPTION | 6 | 6 | 6 | Hypothetical (31 Dec 2032) |
| Apply the excess cash flow sweep (1 = yes; 0 = no optional prepayment) | flag | ASSUMPTION | 1 | 1 | 1 | Optional sweep; switch off to accumulate cash |
| Leverage above which the full sweep applies | x | ASSUMPTION | 3.5 | 3.5 | 3.5 | Hypothetical (opening net leverage on prior-year Company Adjusted EBITDA) |
| Leverage below which no sweep applies | x | ASSUMPTION | 3.0 | 3.0 | 3.0 | Hypothetical |
| Sweep between the two steps | ratio | ASSUMPTION | 0.25 | 0.25 | 0.25 | Hypothetical |
| Interest earned on cash | ratio | ASSUMPTION | 0.01 | 0.01 | 0.01 | Hypothetical; on opening cash |
| Prepay the TLB at par with all cash above the minimum after the sweep (1 = yes) | flag | ASSUMPTION | 1 | 1 | 1 | Hypothetical: TLB prepayable at par; notes are non-call and bullet |

The TLB is the balancing tranche: TLB multiple = case leverage − notes multiple.
