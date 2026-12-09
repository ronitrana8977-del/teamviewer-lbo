"""Browser smoke test (optional; not collected by pytest).

Requires Playwright and a Chrome/Chromium binary, and a running app:
    streamlit run app.py            # in one terminal
    pip install playwright && playwright install chromium
    python tests/ui_smoke.py        # in another terminal, from the project folder
Set CHROME_PATH to use an installed Chrome instead of Playwright's Chromium.
"""
import os
import sys
from playwright.sync_api import sync_playwright
BASE="http://localhost:8501"
SLUGS=[("","Deal Dashboard"),("financials","Company Financials"),("operating-model","Operating Model"),("assumptions","Transaction Assumptions"),
       ("sources-uses","Sources & Uses"),("debt-schedule","Debt Schedule"),("returns","LBO Returns"),("sensitivity","Sensitivity Analysis"),("ic-summary","Investment Committee Summary")]
results=[]
def rec(name, ok, detail=""):
    results.append((name, ok, detail)); print(("PASS " if ok else "FAIL ")+name+(" | "+detail if detail else ""))
ACTIVE='[role="tabpanel"]:not([hidden])'
def rowcounts(pg):
    loc=pg.locator(f'{ACTIVE} [data-testid="stDataFrame"] table[role="grid"]')
    if loc.count()==0: loc=pg.locator('[data-testid="stDataFrame"] table[role="grid"]')
    return [g.get_attribute("aria-rowcount") for g in loc.all()]
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=os.environ.get("CHROME_PATH") or None, args=["--no-sandbox"])
    pg=b.new_page(viewport={"width":1440,"height":1600}); errs=[]
    pg.on("pageerror", lambda e: errs.append(str(e)))
    for slug,title in SLUGS:
        pg.goto(f"{BASE}/{slug}"); pg.wait_for_selector(".page-title", timeout=30000); pg.wait_for_timeout(1500)
        t=pg.inner_text(".page-title"); exc=pg.locator('[data-testid="stException"]').count()
        nf=pg.get_by_text("Page not found").count(); nav=pg.locator('[data-testid="stSidebarNavLink"]').count()
        rec(f"module '{title}' loads", t==title and exc==0 and nf==0 and nav==9, f"title={t!r} exc={exc} nav={nav}")
    # page header sits fully below Streamlit's fixed top bar (desktop and mobile)
    HDR_JS = """() => { const e=document.querySelector('.eyebrow').getBoundingClientRect();
      const h=document.querySelector('[data-testid="stHeader"]'); const hb=h?h.getBoundingClientRect().bottom:0;
      const t=document.querySelector('.page-title').getBoundingClientRect();
      return {gap: e.top-hb, h: e.height, order: t.top>=e.bottom-0.5}; }"""
    for vw, vh in ((1440, 900), (390, 844)):
        hp=b.new_page(viewport={"width":vw,"height":vh})
        for slug,title in SLUGS:
            hp.goto(f"{BASE}/{slug}"); hp.wait_for_selector(".eyebrow", timeout=30000); hp.wait_for_timeout(800)
            m=hp.evaluate(HDR_JS)
            rec(f"header fully visible below top bar at {vw}px on '{title}'", m["gap"]>=8 and m["h"]>=10 and m["order"], f"gap={m['gap']:.0f}px h={m['h']:.0f}px")
        hp.close()
    # sidebar navigation by click
    pg.goto(BASE); pg.wait_for_selector(".page-title")
    pg.locator('[data-testid="stSidebarNavLink"]').nth(1).click(); pg.wait_for_timeout(2500)
    rec("sidebar click navigates to Company Financials", pg.inner_text(".page-title")=="Company Financials")
    # Company Financials tabs
    tabs=["Income statement","Balance sheet","Cash flow","Company measures (non-IFRS)","Segments","Pro forma","Validation","Data & sources"]
    for tname in tabs:
        pg.get_by_role("tab", name=tname).click(); pg.wait_for_timeout(2000)
        exc=pg.locator('[data-testid="stException"]').count(); rc=rowcounts(pg)
        rec(f"tab '{tname}' renders tables", exc==0 and len(rc)>0 and all(int(x)>1 for x in rc), f"grids rowcounts={rc}")
        links=[a.get_attribute("href") for a in pg.locator(f'{ACTIVE} a[href^="http"]').all()]
        if links:
            rec(f"tab '{tname}' source links are official PDFs", all(("eqs.com" in l or "ir.teamviewer.com/media" in l) and l.endswith(".pdf") for l in links), f"{len(links)} links")
        if tname=="Income statement":
            n=pg.locator(f'{ACTIVE} [data-testid="stPlotlyChart"]').count()
            rec("Income statement shows 2 charts", n==2, f"charts={n}")
        if tname=="Company measures (non-IFRS)":
            txt=pg.inner_text(ACTIVE)
            rec("Company measures shows net leverage table", "Net leverage" in txt and len(rowcounts(pg))==3, f"grids={rowcounts(pg)}")
    # Validation filter
    pg.get_by_role("tab", name="Validation").click(); pg.wait_for_timeout(1500)
    allc=rowcounts(pg)
    import csv as _csv
    exp={"All":int(allc[0])}
    for opt in ["PASS","FAIL","All"]:
        pg.locator(f'{ACTIVE} [data-testid="stButtonGroup"] button', has_text=opt).first.click(); pg.wait_for_timeout(4000)
        rc=rowcounts(pg); n=int(rc[0]) if rc else -1
        ok = pg.locator('[data-testid="stException"]').count()==0 and (n==exp["All"] if opt in ("All","PASS") else n<=2)
        rec(f"validation filter '{opt}'", ok, f"rowcount={n} (all={exp['All']})")
    # Data & sources basis filter
    pg.get_by_role("tab", name="Data & sources").click(); pg.wait_for_timeout(1500)
    before=rowcounts(pg)
    ms=pg.locator(f'{ACTIVE} [data-testid="stMultiSelect"]').nth(1)
    ms.click(); pg.keyboard.type("Pro forma"); pg.keyboard.press("Enter"); pg.wait_for_timeout(4000); pg.keyboard.press("Escape")
    after=rowcounts(pg)
    rec("basis filter 'Pro forma' narrows data table", bool(before and after) and int(after[-1])<int(before[-1]) and int(after[-1])==1+sum(1 for r in _csv.DictReader(open("data/historical_financials.csv")) if r["basis"].startswith("Pro forma")), f"before={before} after={after}")
    # Statement, Status and Year filters
    for idx,opt,col in ((0,"KPI","statement"),(2,"UNAVAILABLE","status"),(3,"FY2025","fiscal_year")):
        pg.get_by_role("tab", name="Data & sources").click(); pg.reload(); pg.wait_for_selector(".page-title"); pg.wait_for_timeout(1500)
        pg.get_by_role("tab", name="Data & sources").click(); pg.wait_for_timeout(1500)
        ms=pg.locator(f'{ACTIVE} [data-testid="stMultiSelect"]').nth(idx)
        ms.click(); pg.keyboard.type(opt); pg.keyboard.press("Enter"); pg.wait_for_timeout(4000); pg.keyboard.press("Escape")
        rc=rowcounts(pg); exp_n=1+sum(1 for r in _csv.DictReader(open("data/historical_financials.csv")) if r[col]==opt)
        rec(f"{col} filter '{opt}' narrows data table", bool(rc) and int(rc[-1])==exp_n, f"rowcount={rc} expected={exp_n}")
    if os.environ.get("SCREENSHOT_DIR"):
        pg.screenshot(path=os.path.join(os.environ["SCREENSHOT_DIR"], "qa_filter.png"))
    # --- Milestone 1 pages ---------------------------------------------------------------------
    def body():
        return pg.inner_text("section.main") if pg.locator("section.main").count() else pg.inner_text("body")
    def exc_count():
        return pg.locator('[data-testid="stException"]').count()
    def shot(name):
        if os.environ.get("SCREENSHOT_DIR"):
            pg.screenshot(path=os.path.join(os.environ["SCREENSHOT_DIR"], name), full_page=True)
    pg.goto(f"{BASE}/operating-model"); pg.wait_for_selector(".page-title"); pg.wait_for_timeout(3000)
    rec("Operating Model shows FY2026E revenue 738.3", "€738.3m" in body() and exc_count()==0)
    for tname in ["FY2026E build","Projection","EBITDA measures and SBC","Charts","Scenario comparison","Assumptions","Formulas and checks"]:
        pg.get_by_role("tab", name=tname).click(); pg.wait_for_timeout(1500)
        rec(f"Operating Model tab '{tname}' renders", exc_count()==0)
    pg.get_by_role("tab", name="Charts").click(); pg.wait_for_timeout(2000)
    rec("Operating Model charts render (3)", pg.locator(f'{ACTIVE} .js-plotly-plot').count()==3)
    shot("m1_operating_charts.png")
    pg.get_by_role("tab", name="FY2026E build").click(); pg.wait_for_timeout(800)
    shot("m1_operating.png")
    pg.get_by_role("radio", name="Downside").click(); pg.wait_for_timeout(3500)
    rec("scenario switch to Downside updates FY2026E revenue (734.5)", "€734.5m" in body() and exc_count()==0)
    pg.locator('[data-testid="stSidebarNavLink"]').nth(4).click(); pg.wait_for_timeout(3500)
    rec("scenario selection persists across pages (sidebar navigation)", pg.get_by_role("radio", name="Downside").get_attribute("aria-checked")=="true" and "€534.5m" in body(), "")
    pg.get_by_role("radio", name="Base").click(); pg.wait_for_timeout(3000)
    rec("Sources & Uses balances with 9/9 validations (Base, 4.0x)", "€1,830.5m" in body() and "9 / 9" in body() and "€508.6m" in body())
    rec("liability register and pro forma opening balance sheet render", "Debt-like liabilities at closing" in body() and "Pro forma opening balance sheet" in body())
    shot("m1_sources_uses.png")
    for case, eq in (("4.5x","€354.6m"),("5.0x","€200.6m")):
        pg.get_by_role("radio", name=case).click(); pg.wait_for_timeout(3000)
        rec(f"financing case {case} recalculates (equity {eq}) with warnings", eq in body() and pg.locator('[data-testid="stAlert"]').count()>=2 and exc_count()==0)
    shot("m1_sources_uses_5x.png")
    pg.get_by_role("radio", name="4.0x").click(); pg.wait_for_timeout(2500)
    pg.goto(f"{BASE}/assumptions"); pg.wait_for_selector(".page-title"); pg.wait_for_timeout(3000)
    rec("Transaction page shows EV 1,684.7 and FD shares", "€1,684.7m" in body() and "158,947,351" in body())
    for tname in ["Price and shares","Net debt","Enterprise value","Financing","Assumptions","Sourced data","Checks"]:
        pg.get_by_role("tab", name=tname).click(); pg.wait_for_timeout(1500)
        rec(f"Transaction tab '{tname}' renders", exc_count()==0)
        if tname=="Net debt":
            rec("closing net debt is labelled PROJECTED", "PROJECTED" in body())
            rec("Q3 lease balance flagged UNAVAILABLE, not taken from the 35.9 residual", "UNAVAILABLE" in body() and "is not a lease balance" in body())
            rec("lease roll-forward, component reconciliation and FCFE sensitivity render",
                "Lease liability roll-forward" in body() and "Closing reconciliation by component" in body() and "Downside sensitivity: Q4 2026E FCFE" in body())
            shot("m1_net_debt.png")
    pg.get_by_role("tab", name="Price and shares").click(); pg.wait_for_timeout(800)
    shot("m1_transaction.png")
    # edit an assumption in the browser: offer premium 35% -> 40%
    pg.goto(f"{BASE}/assumptions"); pg.wait_for_selector(".page-title"); pg.wait_for_timeout(3000)
    pg.get_by_role("tab", name="Assumptions").click(); pg.wait_for_timeout(2000)
    ed=pg.locator(f'{ACTIVE} [data-testid="stDataFrame"]').first; box=ed.bounding_box()
    pg.mouse.click(box["x"]+60, box["y"]+35+17); pg.wait_for_timeout(500)
    for _ in range(5): pg.keyboard.press("ArrowRight")
    pg.keyboard.press("Enter"); pg.wait_for_timeout(500)
    pg.keyboard.type("0.40", delay=120); pg.keyboard.press("Enter"); pg.wait_for_timeout(5000)
    rec("editing the offer premium in the browser recalculates the price (€6.132)", "€6.132" in body() and "1 assumption edit" in body())
    pg.locator('[data-testid="stSidebarNavLink"]').nth(4).click(); pg.wait_for_timeout(3500)
    rec("the edit flows to Sources & Uses (equity changes, still 9/9)", "€508.6m" not in body() and "9 / 9" in body())
    pg.locator('[data-testid="stSidebarNavLink"]').nth(3).click(); pg.wait_for_timeout(3000)
    pg.get_by_role("tab", name="Assumptions").click(); pg.wait_for_timeout(1500)
    pg.get_by_role("button", name="Reset all assumptions to defaults").click(); pg.wait_for_timeout(4000)
    rec("reset restores the defaults (€5.913)", "€5.913" in body() and "All assumptions are at their defaults" in body())
    # --- Debt schedule, returns, sensitivity, IC summary, dashboard -----------------------------
    pg.goto(BASE); pg.wait_for_selector(".page-title"); pg.wait_for_timeout(6000)
    rec("Deal Dashboard shows live KPIs (EV, leverage, equity, IRR, MOIC)",
        all(x in body() for x in ("€1,684.7m", "4.00x", "€508.6m", "28.6%", "3.51x")) and "Pending" not in body())
    n=pg.locator('.js-plotly-plot').count()
    rec("Deal Dashboard shows 5 charts", n==5, f"charts={n}")
    shot("dashboard.png")
    pg.get_by_role("radio", name="5.0x").click(); pg.wait_for_timeout(5000)
    rec("dashboard follows the financing case (5.0x: equity €200.6m)", "€200.6m" in body() and exc_count()==0)
    pg.get_by_role("radio", name="4.0x").click(); pg.wait_for_timeout(4000)
    pg.locator('[data-testid="stSidebarNavLink"]').nth(5).click(); pg.wait_for_timeout(5000)
    rec("Debt Schedule renders (opening debt €1,269.9m)", "€1,269.9m" in body() and exc_count()==0)
    for tname in ["Schedule","Interest","Credit statistics","Charts","Method and checks"]:
        pg.get_by_role("tab", name=tname).click(); pg.wait_for_timeout(1500)
        rec(f"Debt Schedule tab '{tname}' renders", exc_count()==0)
    shot("debt_schedule.png")
    pg.get_by_text("Voluntary TLB prepayment").click(); pg.wait_for_timeout(5000)
    rec("switching off voluntary prepayment changes debt at exit", "€317.5m" not in body() and exc_count()==0)
    pg.get_by_text("Voluntary TLB prepayment").click(); pg.wait_for_timeout(5000)
    rec("switching it back restores €317.5m at exit", "€317.5m" in body())
    pg.locator('[data-testid="stSidebarNavLink"]').nth(6).click(); pg.wait_for_timeout(5000)
    rec("LBO Returns renders IRR 28.6% / MOIC 3.51x", "28.6%" in body() and "3.51x" in body() and exc_count()==0)
    for tname in ["Exit and returns","Value creation","Operating performance","All cases","Cash flows and IRR check","Checks"]:
        pg.get_by_role("tab", name=tname).click(); pg.wait_for_timeout(1500)
        rec(f"Returns tab '{tname}' renders", exc_count()==0)
    shot("returns.png")
    inp=pg.get_by_label("Exit EV / FY2031E Company Adj. EBITDA")
    inp.fill("6.30"); inp.press("Enter"); pg.wait_for_timeout(5000)
    rec("editing the exit multiple in the browser recalculates returns", "28.6%" not in body() and exc_count()==0)
    pg.locator('[data-testid="stSidebarNavLink"]').nth(7).click(); pg.wait_for_timeout(12000)
    rec("Sensitivity follows the edited exit multiple (6.30x)", "exit 6.30x" in body() and exc_count()==0)
    for tname in ["Entry vs exit multiple","EBITDA growth vs exit multiple","Leverage vs exit multiple","Operating scenarios"]:
        pg.get_by_role("tab", name=tname).click(); pg.wait_for_timeout(6000)
        n=pg.locator(f'{ACTIVE} [data-testid="stDataFrame"]').count()
        rec(f"Sensitivity tab '{tname}' shows IRR and MOIC grids", exc_count()==0 and n>=2, f"grids={n}")
    shot("sensitivity.png")
    pg.locator('[data-testid="stSidebarNavLink"]').nth(3).click(); pg.wait_for_timeout(3000)
    pg.get_by_role("tab", name="Assumptions").click(); pg.wait_for_timeout(1500)
    pg.get_by_role("button", name="Reset all assumptions to defaults").click(); pg.wait_for_timeout(4000)
    pg.locator('[data-testid="stSidebarNavLink"]').nth(8).click(); pg.wait_for_timeout(6000)
    t=body()
    rec("IC Summary renders all 12 sections and the hypothetical disclaimer",
        all(h in t for h in ("Company overview","Investment thesis","Transaction overview","Entry valuation","Operating projections",
                             "Financing structure","Debt repayment","Exit valuation","Sponsor returns","Key investment risks",
                             "Downside scenario","Final investment assessment")) and "Hypothetical acquisition analysis" in t and "28.6%" in t)
    shot("ic_summary.png")
    rec("no JavaScript errors", not errs, "; ".join(errs[:3]))
    b.close()
fails=[r for r in results if not r[1]]
print(f"\n{len(results)-len(fails)}/{len(results)} UI checks passed")
sys.exit(1 if fails else 0)
