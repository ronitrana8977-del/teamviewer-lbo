# Model assumptions summary

Generated from `data/assumptions/*.csv` (the defaults the app loads). Every row is editable in the app
(Operating Model, Transaction Assumptions, Debt Schedule and LBO Returns pages); edits apply to all nine
modules through the shared engine. Type: USER = your decision; GUIDANCE = company guidance; DERIVED =
computed from sourced data; ASSUMPTION = hypothetical modelling choice. All forward-looking values are
hypothetical and are not TeamViewer guidance unless typed GUIDANCE.

Sourced 2026 inputs (9M actuals, share count, Q3 net debt, reference price) are in
`data/m1_sourced_data.csv` with document and page references; historical FY2021-FY2025 data is in
`data/historical_financials.csv`.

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
