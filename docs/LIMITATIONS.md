# Remaining limitations

This is a hypothetical, educational LBO model. It is not an actual TeamViewer transaction, offer or
investment recommendation, and it is not affiliated with or endorsed by TeamViewer SE.

## Data gaps (flagged UNAVAILABLE in the app, never filled with invented figures)

1. **Q2 2026 quarterly statement not found** on TeamViewer IR hosts. The Q2 SMB / Enterprise revenue
   split is an assumption (average of the Q1 and Q3 2026 mix); 9M totals are sourced.
2. **9M 2026 SBC split** (recurring SBC vs other special items) is not disclosed. FY2026E recurring SBC
   uses the FY2025 ratio of 1.1% of revenue.
3. **Lease liabilities at 30 Sep 2026** are not disclosed separately. The model uses an estimate of
   €29.0m (FY2025 audited 33.057 − 9M principal 13.177 + estimated additions 9.101), labelled Estimate.
   The €35.9m residual in reported financial liabilities is never presented as leases.
4. **Interest-rate derivatives** at Q3 2026 are not disclosed; they are excluded from net debt and the
   liability register says so.
5. Four sourced-input rows remain UNAVAILABLE in `data/m1_sourced_data.csv`; ten historical
   datapoints are UNAVAILABLE in the Phase 2 dataset (`data/sources.md`).

## Forecast and modelling simplifications

6. **Q4 2026 is a forecast.** Q4E FCFE (€73.1m in the base case) drives closing net debt; the Net debt
   tab shows its sensitivity. Closing net debt of €744.5m is projected, not reported.
7. **Annual periods.** The debt schedule is annual with interest on opening balances (no circularity, no
   intra-year timing). Real facilities accrue quarterly; the difference is small but non-zero.
8. **Flat rates.** EURIBOR is flat at 2.25% with a 0% floor; no hedging, no rate path.
9. **Simplified tax.** One combined 30% rate; interest deductibility capped at 30% of IFRS EBITDA with
   no carry-forward; no tax losses, no tax structuring, PPA amortisation not deductible (share deal) unless edited.
10. **Gross returns.** IRR and MOIC are before management equity, fund fees and carry; no interim
    dividends, recapitalisations or partial exits.
11. **Exit at a single multiple** of LTM FY2031E Company Adjusted EBITDA (default 5.3x, about the entry
    multiple). No DCF or trading-comps cross-check of the exit value.
12. **Low entry multiple drives high returns.** The reference price (€4.38, 8 Dec 2026) plus a 35%
    premium values TeamViewer at about 5.3x Company Adjusted EBITDA. With steady FCF and deleveraging,
    this produces base returns of 28.6% IRR / 3.5x at 4.0x and very high returns at 5.0x leverage
    (46.2% / 6.7x base; 11.3x in the upside, because sponsor equity is only about 10% of sources).
    Those cases are mechanically correct but are not a market view; the sensitivity tables show how
    quickly they fall with a higher entry or lower exit multiple.
13. **Financing terms are illustrative.** Margins, fees, OID, the sweep grid, the €150m revolver and the
    €50m minimum cash are hypothetical; there are no financial covenants or covenant tests.
14. **Other financial liabilities** (mainly the Exoprise earn-out, €10.7m) are held flat at €11.6m to exit.
15. **Leases** grow with lease inflation only; no new-office or footprint assumptions.
16. **No FX translation** beyond the FY2026 guidance FX impact; hold-year growth is constant currency.

## Engineering

17. Sensitivity grids re-run the full model per cell (about 25 runs per table); results are cached per
    input set, so the first view of a changed table takes one to two seconds.
18. The source-link check (`LINKCHECK=1`) needs network access to the IR hosts; it is skipped offline.
19. The browser smoke test (`tests/ui_smoke.py`) needs Playwright and a Chrome binary and a running app.
20. No git repository or deployment target has been created yet (by design: you decide where it goes).
