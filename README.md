# TEAMVIEWER — LEVERAGED BUYOUT ANALYSIS

A standalone financial modelling application that simulates a hypothetical private equity
acquisition of TeamViewer SE: entry on 31 Dec 2026 (FY2026E entry year), a five-year hold
(FY2027E–FY2031E), exit on 31 Dec 2031, and sponsor returns (IRR, MOIC) across three operating
scenarios and three leverage cases.

> **Hypothetical transaction for analytical and educational purposes only.** This is not an actual
> TeamViewer transaction, offer or investment recommendation. Not affiliated with or endorsed by
> TeamViewer SE. Not investment advice.

## Modules

All nine modules run off one shared financial model (`models/engine.py`). The scenario
(Downside / Base / Upside) and financing case (4.0x / 4.5x / 5.0x) selected in the sidebar apply to
every page, and every assumption edit flows through the whole chain.

| # | Module | What it shows |
|---|---|---|
| 1 | Deal Dashboard | 12 KPIs (FY2026E revenue, Company Adjusted and Sponsor-underwritten EBITDA, entry EV and multiple, opening leverage, funded debt, sponsor equity, exit EV, IRR, MOIC); revenue/EBITDA, debt repayment, capital structure, returns and scenario charts |
| 2 | Company Financials | FY2021–FY2025 audited IFRS statements, company measures, segments, pro forma; every figure page-referenced |
| 3 | Operating Model | FY2026E (9M actuals + Q4E) and FY2027E–FY2031E projection; three EBITDA measures |
| 4 | Transaction Assumptions | Offer price, dated fully diluted share bridge, net debt to closing (explicit lease roll-forward), EV, debt sizing |
| 5 | Sources & Uses | Sources & Uses, liability register, pro forma opening balance sheet, nine validations |
| 6 | Debt Schedule | TLB, senior secured notes, revolver; mandatory amortisation, cash sweep, voluntary prepayment, interest, fees and OID, minimum cash, leverage and cover |
| 7 | LBO Returns | Exit valuation (editable exit multiple), exit equity bridge, IRR / MOIC, value attribution, all 9 cases |
| 8 | Sensitivity Analysis | Live IRR and MOIC grids: entry vs exit multiple, EBITDA growth vs exit, leverage vs exit, scenario comparison |
| 9 | Investment Committee Summary | Dynamic IC memo (overview, thesis, transaction, projections, financing, exit, returns, risks, downside, assessment), downloadable |

## Run locally

Requires Python 3.11+ (tested on 3.13).

```bash
cd teamviewer-lbo
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

The app opens at http://localhost:8501. No network access or API keys are needed at runtime: all
data ships in `data/`.

## Tests

```bash
pip install pytest
pytest tests/                    # 244 tests: 243 run offline, the source-link check is skipped unless LINKCHECK=1
LINKCHECK=1 pytest tests/        # also fetch every source link and confirm it is a PDF

# Browser smoke test of all nine modules (app must be running on port 8501)
pip install playwright
CHROME_PATH=/path/to/chrome python tests/ui_smoke.py      # 106 checks; SCREENSHOT_DIR=... saves screenshots
```

Results of the final run are in `qa/final/`.

## Project structure

```
teamviewer-lbo/
├── app.py                     Entry point, page routing
├── requirements.txt
├── .streamlit/config.toml     Theme (navy / charcoal / white, restrained blue)
├── data/
│   ├── historical_financials.csv   Phase 2 dataset, FY2021-FY2025 (read only)
│   ├── m1_sourced_data.csv         2026 interim, guidance and reference inputs, page-referenced
│   ├── assumptions/                operating.csv, transaction.csv, financing.csv (editable defaults)
│   └── sources.md                  Source rules, status flags, research log
├── docs/
│   ├── MILESTONE1_METHODOLOGY.md   FY2026E build, transaction, leases, Sources & Uses, assumption tables
│   ├── DEBT_RETURNS_METHODOLOGY.md Debt schedule, returns, sensitivity, integrity checks
│   ├── MODEL_ASSUMPTIONS.md        Every default assumption (generated from the CSVs)
│   └── LIMITATIONS.md              Data gaps and simplifications
├── models/                    Financial logic (no Streamlit imports)
│   ├── engine.py              Shared model: inputs -> FY2026E -> operating -> transaction -> S&U -> debt -> returns
│   ├── inputs.py              Sourced data, assumptions, overrides, missing-data handling
│   ├── fy2026_build.py        FY2026E = 9M actuals + Q4 forecast
│   ├── operating_model.py     FY2025A, FY2026E, FY2027E-FY2031E projection
│   ├── transaction_model.py   Price, share bridge, net debt to closing, leases, EV, debt sizing
│   ├── sources_uses.py        Sources & Uses, liability register, pro forma balance sheet, validations
│   ├── debt_schedule.py       Five-year debt schedule and cash waterfall
│   ├── lbo_returns.py         Exit valuation, IRR / MOIC, attribution
│   ├── sensitivity.py         Two-way grids; every cell re-runs the engine
│   └── historicals.py         Historical data, statement views, validation checks
├── components/
│   ├── sidebar.py             Module registry, navigation, scenario / case selection
│   ├── charts.py              Plotly house style
│   ├── tables.py              KPI cards, data tags, tables
│   ├── financials_view.py     Company Financials
│   ├── m1_views.py            Operating Model, Transaction Assumptions, Sources & Uses
│   ├── m2_views.py            Dashboard, Debt Schedule, LBO Returns, Sensitivity, IC Summary
│   └── model_state.py         Shared selection, assumption editors, cached runs
├── utils/                     Formatting (€m, %, x; blanks shown as "—"), safe maths
├── tests/                     pytest suite + ui_smoke.py (Playwright)
└── qa/final/                  Final test outputs and screenshots
```

## Key base-case outputs (Base scenario, 4.0x, default assumptions)

| | |
|---|---|
| FY2026E revenue / Company Adjusted EBITDA / Sponsor-underwritten EBITDA | €738.3m / €317.5m / €309.4m |
| Offer price / equity value | €5.913 (€4.38 × 1.35) / €939.9m |
| Projected closing net debt (incl. leases) / entry EV | €744.5m / €1,684.7m (5.31x) |
| New funded debt / sponsor equity | €1,269.9m (4.0x) / €508.6m (27.8% of sources) |
| Funded debt at exit / exit EV (5.3x) | €317.5m (TLB fully repaid) / €2,060.1m |
| Exit equity / gross MOIC / gross IRR | €1,785.9m / 3.51x / 28.6% |

## Modelling standards

- No historical figure is entered without a source document and page reference (`data/sources.md`);
  unavailable figures stay blank and flagged, never estimated silently.
- Every figure is tagged Reported, Calculated, Forecast, Estimate or Assumption.
- IFRS reported, company-adjusted, pro forma and interim figures are kept in separate rows (`basis`).
- Debt is sized on Company Adjusted EBITDA; Sponsor-underwritten leverage is shown alongside. Recurring
  SBC is deducted once.
- Leases are retained, never refinanced, and counted once in net debt.
- Sources & Uses must balance and does not balance through sponsor equity while any liability is unresolved.
- Interest is calculated on opening balances: no circular references.
