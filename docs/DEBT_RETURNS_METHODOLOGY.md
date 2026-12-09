# Debt schedule, returns and sensitivity: methodology

This extends `docs/MILESTONE1_METHODOLOGY.md` (FY2026E build, transaction, net debt to closing,
Sources & Uses). Everything below is computed by the same shared engine (`models/engine.py`), in
one direction, after Sources & Uses:

```
inputs -> FY2026E build -> operating model -> transaction -> Sources & Uses -> debt schedule -> returns
                                                                                   ^ sensitivity re-runs the whole chain per cell
```

All financing and exit assumptions are hypothetical and editable (`docs/MODEL_ASSUMPTIONS.md`).

## Timeline

- Closing 31 Dec 2026. FY2026E is the entry year; the FY2026E column of the debt schedule is the
  closing position (from Sources & Uses).
- Hold FY2027E–FY2031E. Exit 31 Dec 2031 on FY2031E (LTM) Company Adjusted EBITDA. Exactly five years.

## Capital structure at closing

| Tranche | Sizing | Pricing | Repayment |
|---|---|---|---|
| Term Loan B | case leverage − notes multiple, × FY2026E Company Adjusted EBITDA (balancing tranche) | EURIBOR (floored) + margin, floating | 1% of original principal a year, ECF sweep, voluntary prepayment at par |
| Senior secured notes | 1.0x Company Adjusted EBITDA | fixed coupon | bullet (8 years, non-call 2): nothing repaid in the hold |
| Revolver | €150m commitment, undrawn at closing | EURIBOR + margin when drawn; commitment fee on undrawn | drawn only to hold minimum cash; repaid first |
| Leases | retained, not refinanced | inside IFRS 16 EBITDA and unlevered FCF | outside the funded debt schedule |

Debt is sized on Company Adjusted EBITDA. Leverage on Sponsor-underwritten EBITDA (adjusted minus
recurring SBC) is shown alongside it; neither is called covenant EBITDA.

## Annual cash flow waterfall (each hold year)

1. **Unlevered FCF** from the operating model: Company Adjusted EBITDA − recurring SBC (cash-settled,
   deducted once) − special items − capex − Δ working capital − lease payments − unlevered taxes.
2. **Interest on opening balances** (no circularity): TLB at max(EURIBOR, floor) + margin; notes at the
   coupon; revolver margin on opening drawn + commitment fee on undrawn; interest income on opening cash.
3. **Tax shield** = tax rate × deductible interest. Deductible interest = cash interest + fee/OID
   amortisation − interest income, capped at 30% of IFRS EBITDA (simplified interest barrier, no carry-forward).
4. **Levered FCF** = unlevered FCF − cash interest + tax shield.
5. **Mandatory amortisation**: 1% of original TLB principal (never more than the balance).
6. **Revolver**: any opening drawn balance is repaid first from surplus; if cash would fall below the
   €50m minimum, the revolver is drawn for the shortfall.
7. **Excess cash flow sweep** on the TLB (switchable): 50% when opening net leverage (net funded debt /
   prior-year Company Adjusted EBITDA) is above 3.5x, 25% between 3.0x and 3.5x, 0% below 3.0x.
8. **Voluntary prepayment** (switchable): any cash above the minimum then prepays the TLB at par.
   The notes are bullet and are not prepaid. Once the TLB is gone, cash accumulates.
9. Closing cash = opening cash + levered FCF − total repayment + revolver draws.

Fees and OID are paid at closing (Sources & Uses) and amortised straight line over each tranche's
maturity as **non-cash** interest: they reduce P&L interest and add to the tax shield, never cash flow again.

## Leases

Lease payments are already inside unlevered FCF (company FCFE definition). The retained closing lease
liability (€27.6m estimate) grows with lease inflation (new leases replace those repaid) and is carried
outside funded debt. Net debt incl. leases = funded debt + leases − cash, on the same basis as entry.

## Returns

```
Exit EV            = exit multiple × FY2031E Company Adjusted EBITDA         (default 5.3x ≈ entry 5.31x)
Exit equity value  = exit EV − TLB − notes − revolver − leases + cash
                     − other financial liabilities (earn-out, 11.567, held flat) − exit costs (1% of EV)
MOIC               = exit equity / sponsor equity (Sources & Uses)
IRR                = MOIC^(1/5) − 1   (single outflow at close, single inflow at exit)
```

Returns are gross (before management equity, fund fees and carry). No interim dividends or recaps.
A bisection solver (`lbo_returns.irr`) recomputes IRR from the cash flow vector, and the tests add an
independent Newton solver and an independent rebuild of exit equity.

**Value attribution**: EBITDA growth at the entry multiple; multiple expansion on exit EBITDA; net
debt reduction incl. leases and cash build; fees, costs and other leakage as the residual. The four sum
exactly to value created.

## Sensitivity

Every cell re-runs the full engine with the flexed inputs passed as overrides (the same mechanism as
the assumption editors). Nothing is hard-coded; the current case cell equals the headline result.

| Table | Rows | Columns | How the row input is applied |
|---|---|---|---|
| Entry vs exit multiple | entry EV / FY2026E adj. EBITDA, ±0.25x and ±0.5x | exit multiple ±0.5x and ±1.0x | offer premium solved so EV hits the entry multiple; debt fixed by leverage, equity absorbs |
| EBITDA growth vs exit multiple | −4pp, −2pp, 0, +2pp, +4pp shift to SMB and Enterprise growth every hold year (label shows the resulting EBITDA CAGR) | exit multiple | `growth_shift` operating override |
| Leverage vs exit multiple | selected case ±0.5x and ±1.0x total opening leverage (3.0x–5.0x around 4.0x) | exit multiple | `total_leverage` financing override |
| Scenario comparison | Downside / Base / Upside | 4.0x / 4.5x / 5.0x, and exit multiple | full scenario switch |

Cells where sponsor equity would be zero or negative show "n/m".

## Integrity checks (105 engine checks per run including the Milestone 1 checks; all pass in all nine scenario × case combinations)

Debt schedule, every hold year: TLB opening − mandatory − sweep = closing; opening = prior closing for
every tranche and cash; cash roll-forward ties; cash ≥ minimum; no negative balances; revolver within
commitment; interest on opening balances; fees and OID non-cash only. Once: closing funded debt =
Sources & Uses new debt; opening cash = minimum cash; notes bullet; leases never in funded debt.

Returns: exit EV = multiple × EBITDA; exit equity bridge sums; closed-form IRR = solved IRR; MOIC =
proceeds / equity; attribution sums to value created; debt at exit = debt schedule FY2031E closing.
