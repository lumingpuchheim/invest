#!/usr/bin/env python3
"""
Buffett-style screener for European, US and Hong Kong stocks.

Usage
  python screener.py run [europe|us|hk|all] # weekly screen (default: all) -> screens/screen_<market>_<date>.html
  python screener.py reject TICKER [why] # never show this company again
  python screener.py unreject TICKER     # undo a rejection
  python screener.py rejected            # list rejected companies
  python screener.py recheck TICKER      # send a checked company back to the elimination check
                                         # (e.g. after a takeover, merger or new CEO)

Data: Yahoo Finance via the free `yfinance` library (about 4 years of annual figures);
US companies are judged again on up to 10 years from their own SEC filings.
"""
import csv
import datetime as dt
import html
import json
import statistics
import sys
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from io import StringIO
from pathlib import Path

import pandas as pd

import yfinance as yf
from yfinance import EquityQuery as Q

# ---------------------------------------------------------------- settings ---
# Markets (Yahoo region codes). Remove any country you can't trade.
MARKETS = {
    "europe": ["de", "at", "ch", "fr", "nl", "be", "gb", "ie", "it", "es", "pt",
               "se", "dk", "no", "fi", "pl", "gr"],
    "us": ["us"],
    "hk": ["hk"],
}
# US: only real exchanges (Nasdaq, NYSE, NYSE American), no over-the-counter shells
US_EXCHANGES = ["NMS", "NGM", "NCM", "NYQ", "ASE"]

# Step 1: rough pre-filter on Yahoo's own screener (cheap, one request per page)
PRE_MIN_RETURN_ON_EQUITY = 10      # % return on equity, last 12 months
PRE_MIN_MARKET_CAP = 50e6          # skip tiny shells (Yahoo's units, roughly USD)

# Step 2: the real test, on several years of annual reports. Deliberately loose: the
# elimination check (AI reading the reports) does the fine sorting afterwards.
MIN_YEARS = 3                      # need at least this many annual reports
MIN_RETURN_AVG = 0.12              # average return on equity (Buffett's main test)
MIN_RETURN_WORST = 0.08            # ...and no year below this
ROE_DISTORTED_ABOVE = 1.0          # ROE above 100 % (or negative equity) usually means buybacks
                                   # have shrunk the equity; then return on capital is used:
                                   # after-tax operating profit / (equity + debt)
CHECK_FIGURES_ABOVE = 1.0          # still above 100 % on that basis: kept, but marked "check figures"
                                   # (can be real, e.g. prepaid subscriptions, or a data error)
MAX_MARGIN_SWING = 0.08            # operating margin may not swing more than 8 points (std dev)
MAX_NEGATIVE_FCF_YEARS = 1         # at most one year with negative free cash flow
MIN_FCF_TO_PROFIT = 0.60           # profit must turn into cash (free cash flow / net income)
MAX_CAPEX_SHARE = 0.30             # capital spending may eat at most 30 % of the cash the business
                                   # brings in (operating cash flow), on average
# Debt: could the company repay it from its own cash? Debt minus cash, divided by average
# yearly free cash flow. Unlike debt/equity, buybacks don't distort this.
MAX_DEBT_YEARS_OF_FCF = 4.0        # repayable within 4 years of free cash flow
MAX_SHARE_GROWTH = 0.03            # max 3 % new shares a year (no heavy dilution)
MIN_REVENUE_GROWTH = -0.02         # sales may shrink at most 2 % a year

EUROPE_COUNTRIES = {
    "Germany", "Austria", "Switzerland", "France", "Netherlands", "Belgium", "Luxembourg",
    "United Kingdom", "Ireland", "Jersey", "Guernsey", "Isle of Man", "Italy", "Spain",
    "Portugal", "Sweden", "Denmark", "Norway", "Finland", "Iceland", "Poland", "Greece",
    "Cyprus", "Malta", "Czech Republic", "Hungary", "Liechtenstein", "Monaco"}
EXCLUDED_SECTORS = {"Financial Services", "Real Estate"}  # returns mean little for banks/insurers
# Speed: annual figures change once a year, so a company's downloaded data is kept until its
# next annual report is due (fiscal year end + 15 months), then checked at most weekly.
NEW_REPORT_AFTER_DAYS = 456        # ~15 months after the last fiscal year end
RECHECK_MISSING_DAYS = 7           # how often to look again when the new report isn't out yet
DOWNLOAD_WORKERS = 4               # parallel downloads from Yahoo (lower it if Yahoo blocks you)

# US companies: Yahoo's profit and equity are compared with the official SEC filing.
# The SEC asks every program to identify itself: put your name and e-mail here once,
# e.g. "Ming Lu ming@example.com" (the same as in fetch_reports.py). Without it the check is skipped.
SEC_USER_AGENT = "PUT YOUR NAME AND E-MAIL HERE"
if "PUT YOUR" in SEC_USER_AGENT:      # not set here: use the one in fetch_reports.py, if set there
    try:
        from fetch_reports import SEC_USER_AGENT
    except Exception:
        pass
SEC_DIFF_LIMIT = 0.10              # mark the company when Yahoo and the SEC differ by more than 10 %
RECHECK_YEARS = 3                  # a company that survived the elimination check is
                                   # checked again after this many years
NOT_PROVEN_RECHECK_YEARS = 1       # "not proven" (too little material to clear it): try again
                                   # after a year, when a new annual report is out

HERE = Path(__file__).resolve().parent
REJECTED = HERE / "data" / "rejected.csv"
SEEN = HERE / "data" / "seen.json"
CACHE = HERE / "data" / "cache"
REPORTS = HERE / "screens"
VERDICTS = HERE / "elimination" / "verdicts.csv"   # results of the AI elimination check


# ------------------------------------------------------------ small helpers ---
def load_rejected():
    if not REJECTED.exists():
        return {}
    with REJECTED.open(newline="", encoding="utf-8") as f:
        return {r["ticker"].upper(): r for r in csv.DictReader(f)}


def save_rejected(rows):
    with REJECTED.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["ticker", "name", "date", "reason", "key"])
        w.writeheader()
        for r in sorted(rows.values(), key=lambda r: r["ticker"]):
            w.writerow({k: r.get(k, "") for k in ["ticker", "name", "date", "reason", "key"]})


def load_verdicts():
    """Results of the AI elimination check: elimination/verdicts.csv (one row per check)."""
    if not VERDICTS.exists():
        return []
    with VERDICTS.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def register_status(symbol, name, verdicts):
    """ELIMINATED (never show again), SURVIVED (checked recently, no need to check again),
    NOT PROVEN (too little material to clear it; tried again after a year)
    or TO CHECK (never checked, an old-method pass, sent back with `recheck`, or the check is old).
    Matches by ticker or by company name, so other listings of the same company count too."""
    key = name_key(name)
    rows = [v for v in verdicts
            if v.get("ticker", "").upper() == symbol.upper()
            or (key and name_key(v.get("name")) == key)]
    if not rows:
        return "TO CHECK", None
    # latest check wins; on the same day, the row written later wins
    last = max(enumerate(rows), key=lambda iv: (iv[1].get("checked", ""), iv[0]))[1]
    verdict = last.get("verdict", "").upper()
    if verdict.startswith("ELIMINATED"):
        return "ELIMINATED", last
    age = (dt.date.today() - dt.date.fromisoformat(last["checked"])).days / 365.25
    if verdict == "SURVIVED" and age < RECHECK_YEARS:
        return "SURVIVED", last
    if verdict == "NOT PROVEN" and age < NOT_PROVEN_RECHECK_YEARS:
        return "NOT PROVEN", last
    return "TO CHECK", last   # old-method pass, RECHECK, or old check


def row(df, *names):
    """First matching row of a yfinance statement, oldest year first, as floats/None."""
    if df is None or df.empty:
        return None
    for n in names:
        if n in df.index:
            vals = df.loc[n].iloc[::-1].tolist()  # yfinance gives newest first
            return [None if v != v else float(v) for v in vals]  # NaN -> None
    return None


def cagr(series):
    s = [v for v in (series or []) if v]
    if len(s) < 2 or s[0] <= 0 or s[-1] <= 0:
        return None
    return (s[-1] / s[0]) ** (1 / (len(s) - 1)) - 1


def fmt(v, pct=False, digits=1):
    if v is None:
        return "–"
    return f"{v * 100:.{digits}f}%" if pct else f"{v:.{digits}f}"


# ------------------------------------------------------ step 1: candidates ---
def candidates(market):
    filters = [Q("is-in", ["region", *MARKETS[market]])]
    if market == "us":
        filters.append(Q("is-in", ["exchange", *US_EXCHANGES]))
    q = Q("and", filters + [
        Q("gt", ["returnonequity.lasttwelvemonths", PRE_MIN_RETURN_ON_EQUITY]),
        Q("gt", ["intradaymarketcap", PRE_MIN_MARKET_CAP]),
    ])
    out, offset = {}, 0
    while True:
        res = yf.screen(q, offset=offset, size=250, sortField="intradaymarketcap", sortAsc=False)
        quotes = res.get("quotes", [])
        for x in quotes:
            x["_market"] = market
            out[x["symbol"]] = x
        offset += len(quotes)
        total = res.get("total", 0)
        print(f"  {market} pre-filter: {offset}/{total}", end="\r")
        if not quotes or offset >= total:
            break
        time.sleep(1)
    print()
    if not out:
        print("  Yahoo returned nothing. If this repeats, try PRE_MIN_RETURN_ON_EQUITY = 0.12 "
              "(Yahoo may expect a fraction instead of a percent) or update yfinance.")
    return out


# -------------------------------------------- step 2: annual report metrics ---
def metrics_from_statements(inc, bs, cf):
    """Pure function: turn yfinance annual statements into the numbers we judge on."""
    # Line the three statements up on the same fiscal years (newest first), so year i means
    # the same year everywhere even when one statement has an extra or missing column.
    if inc is None or bs is None or inc.empty or bs.empty:
        return None
    cols = sorted(set(inc.columns) & set(bs.columns), reverse=True)
    if not cols:
        return None
    inc, bs = inc[cols], bs[cols]
    cf = cf.reindex(columns=cols) if cf is not None and not cf.empty else cf
    revenue = row(inc, "Total Revenue", "Operating Revenue")
    ebit = row(inc, "EBIT", "Operating Income")
    net_income = row(inc, "Net Income", "Net Income Common Stockholders")
    tax_rate = row(inc, "Tax Rate For Calcs")
    ebitda = row(inc, "EBITDA", "Normalized EBITDA")
    equity = row(bs, "Stockholders Equity", "Common Stock Equity")
    debt = row(bs, "Total Debt")
    cash = row(bs, "Cash Cash Equivalents And Short Term Investments",
               "Cash And Cash Equivalents")
    shares = row(bs, "Ordinary Shares Number", "Share Issued")
    fcf = row(cf, "Free Cash Flow")
    capex = row(cf, "Capital Expenditure")
    ocf = row(cf, "Operating Cash Flow", "Cash Flow From Continuing Operating Activities")
    dep = row(cf, "Depreciation And Amortization", "Depreciation Amortization Depletion")

    if not (revenue and ebit and equity):
        return None
    n = min(len(revenue), len(ebit), len(equity))
    years = []
    for i in range(n):
        def g(s, default=None):
            return s[i] if s and i < len(s) and s[i] is not None else default
        rev, e = g(revenue), g(ebit)
        # Skip a year with missing figures instead of treating blanks as zero
        # (Yahoo often leaves the oldest year's balance sheet empty).
        if not rev or e is None or g(equity) is None or g(net_income) is None:
            continue
        tax = g(tax_rate, 0.25)
        tax = min(max(tax, 0.0), 0.5)
        # Return on equity = profit / shareholders' money. Zero or negative equity
        # (usually from buybacks funded with debt) can't be judged -> excluded.
        eq, ni = g(equity), g(net_income)
        roe = ni / eq if (eq and eq > 0 and ni is not None) else None
        capital = g(equity, 0) + g(debt, 0)
        roc = e * (1 - tax) / capital if capital > 0 else None
        years.append({
            "roe": roe,
            "roc": roc,
            "margin": e / rev,
            "fcf": g(fcf),
            "ni": g(net_income),
            "capex": abs(g(capex, 0)),
            "dep": g(dep),
            # operating cash flow; if missing, rebuild it as free cash flow + capital spending
            "ocf": g(ocf) if g(ocf) is not None else (
                g(fcf) + abs(g(capex, 0)) if g(fcf) is not None else None),
        })
    if len(years) < MIN_YEARS:
        return None

    roes = [y["roe"] for y in years]
    basis = "ROE"
    if any(r is None for r in roes) or statistics.mean(roes) > ROE_DISTORTED_ABOVE:
        basis, roes = "ROC", [y["roc"] for y in years]   # equity shrunk by buybacks
        if any(r is None for r in roes):
            return {"unmeasurable": True}
    margins = [y["margin"] for y in years]
    fcfs = [y["fcf"] for y in years if y["fcf"] is not None]
    fcf_sum = sum(fcfs)
    ni_sum = sum(y["ni"] for y in years if y["ni"] is not None and y["fcf"] is not None)
    capex_sum = sum(y["capex"] for y in years if y["dep"])
    dep_sum = sum(y["dep"] for y in years if y["dep"])
    ocf_years = [y for y in years if y["ocf"] is not None]
    ocf_sum = sum(y["ocf"] for y in ocf_years)
    capex_share = (sum(y["capex"] for y in ocf_years) / ocf_sum) if ocf_sum > 0 else None
    last = -1
    nd = (debt[last] if debt and debt[last] is not None else 0) - \
         (cash[last] if cash and cash[last] is not None else 0)
    eb = ebitda[last] if ebitda and ebitda[last] else None
    fcf_avg = statistics.mean(fcfs) if fcfs else None
    if nd <= 0:
        debt_years = 0.0                       # more cash than debt
    elif fcf_avg and fcf_avg > 0:
        debt_years = nd / fcf_avg
    else:
        debt_years = None                      # debt and no cash flow to repay it

    return {
        "years": len(years),
        "return_basis": basis,
        "return_avg": statistics.mean(roes),
        "return_min": min(roes),
        "debt_years_fcf": debt_years,
        "margin_avg": statistics.mean(margins),
        "margin_std": statistics.pstdev(margins),
        "min_margin": min(margins),
        "negative_fcf_years": sum(1 for v in fcfs if v <= 0) if fcfs else None,
        "fcf_to_profit": (fcf_sum / ni_sum) if ni_sum > 0 else None,
        "capex_to_dep": (capex_sum / dep_sum) if dep_sum > 0 else None,
        "capex_share_ocf": capex_share,
        "net_debt_to_ebitda": (nd / eb) if eb and eb > 0 else (None if nd > 0 else -1.0),
        "share_growth": cagr(shares),
        "revenue_growth": cagr(revenue),
        "fcf_last": fcfs[-1] if fcfs else None,
        # same company on several exchanges -> identical reports -> same fingerprint
        "fingerprint": f"{round(revenue[-1] or 0)}|{round(ebit[-1] or 0)}",
    }


def fails(m):
    """Return the list of tests a company fails (empty list = passes)."""
    if m.get("unmeasurable"):
        return ["capital not measurable"]
    why = []
    if m["return_avg"] < MIN_RETURN_AVG: why.append("return avg")
    if m["return_min"] < MIN_RETURN_WORST: why.append("return bad year")
    if m["debt_years_fcf"] is None or m["debt_years_fcf"] > MAX_DEBT_YEARS_OF_FCF: why.append("debt")
    if m["min_margin"] <= 0: why.append("loss year")
    if m["margin_std"] > MAX_MARGIN_SWING: why.append("unstable margin")
    if m["negative_fcf_years"] is None or m["negative_fcf_years"] > MAX_NEGATIVE_FCF_YEARS: why.append("negative FCF years")
    if m["fcf_to_profit"] is None or m["fcf_to_profit"] < MIN_FCF_TO_PROFIT: why.append("weak cash conversion")
    if m["capex_share_ocf"] is None or m["capex_share_ocf"] > MAX_CAPEX_SHARE: why.append("capital heavy")
    if m["share_growth"] is not None and m["share_growth"] > MAX_SHARE_GROWTH: why.append("dilution")
    if m["revenue_growth"] is not None and m["revenue_growth"] < MIN_REVENUE_GROWTH: why.append("shrinking sales")
    return why


def _df_to_json(df):
    return None if df is None or df.empty else df.to_json(orient="split", date_format="iso")


def _df_from_json(txt):
    return None if not txt else pd.read_json(StringIO(txt), orient="split")


def _cache_fresh(c):
    """Keep the cached data until the company's next annual report is due."""
    if "inc" not in c:
        return False                                   # old cache format
    age = (dt.date.today() - dt.date.fromisoformat(c["date"])).days
    if age < RECHECK_MISSING_DAYS:
        return True
    try:
        newest = max(json.loads(c["inc"])["columns"])  # last fiscal year end, e.g. 2025-12-31
        fye = dt.date.fromisoformat(str(newest)[:10])
    except Exception:
        return False                                   # no annual figures: try again
    return dt.date.today() < fye + dt.timedelta(days=NEW_REPORT_AFTER_DAYS)


def cached(symbol):
    f = CACHE / f"{symbol.replace('/', '_')}.json"
    if f.exists():
        try:
            c = json.loads(f.read_text())
            if _cache_fresh(c):
                return c
        except Exception:
            pass
    return None


def company_data(symbol, quote_name=""):
    """Raw annual reports + company info for one ticker, cached on disk until the next annual
    report is due. The raw reports are cached (not the results), so changing a formula needs no
    re-download."""
    CACHE.mkdir(exist_ok=True)
    f = CACHE / f"{symbol.replace('/', '_')}.json"
    c = cached(symbol)
    if c:
        return c
    t = yf.Ticker(symbol)
    try:
        info = t.info or {}
    except Exception:
        info = {}
    c = {
        "date": dt.date.today().isoformat(),
        "name": quote_name or info.get("longName") or symbol,
        "sector": info.get("sector"),
        "industry": info.get("industry"),
        "country": info.get("country"),
        "financial_currency": info.get("financialCurrency"),
        "summary": (info.get("longBusinessSummary") or "")[:400],
        "inc": _df_to_json(t.income_stmt),
        "bs": _df_to_json(t.balance_sheet),
        "cf": _df_to_json(t.cashflow),
    }
    f.write_text(json.dumps(c))
    time.sleep(0.5)  # be polite to Yahoo
    return c


def company_metrics(c):
    return metrics_from_statements(_df_from_json(c["inc"]), _df_from_json(c["bs"]),
                                   _df_from_json(c["cf"]))


def name_key(name):
    """'Rightmove plc' and 'RIGHTMOVE PLC LS-,01' -> 'rightmove'."""
    n = re.sub(r"[^a-z0-9 ]", " ", (name or "").lower())
    stop = {"inc", "corp", "corporation", "co", "plc", "ag", "se", "sa", "nv", "ltd",
            "limited", "group", "holding", "holdings", "the", "class", "cl", "a", "b",
            "adr", "ads", "spa", "ab", "asa", "oyj", "as", "gmbh", "kgaa", "reg", "registered"}
    words = [w for w in n.split() if w not in stop and not w.isdigit() and len(w) > 1]
    return " ".join(words[:2])


def liquidity(q):
    """Rough daily money traded -> picks the main listing among duplicates."""
    price = q.get("regularMarketPrice") or 0
    if q.get("currency") in ("GBp", "GBX"):
        price /= 100
    return (q.get("averageDailyVolume3Month") or 0) * price


def dedupe(quotes):
    """Keep only the most-traded listing of each company (by name)."""
    best = {}
    for sym, q in quotes.items():
        k = name_key(q.get("longName") or q.get("shortName")) or sym
        if k not in best or liquidity(q) > liquidity(quotes[best[k]]):
            best[k] = sym
    return {s: quotes[s] for s in best.values()}


# ---------------------------------------------------------- SEC cross-check ---
def _sec_get(url):
    import gzip
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": SEC_USER_AGENT, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = r.read()
        if r.headers.get("Content-Encoding") == "gzip":
            data = gzip.decompress(data)
    time.sleep(0.15)                      # the SEC allows about 10 requests a second
    return json.loads(data)


def _sec_ciks():
    f = CACHE / "_sec_tickers.json"
    if f.exists() and (time.time() - f.stat().st_mtime) < 30 * 86400:
        return json.loads(f.read_text())
    raw = _sec_get("https://www.sec.gov/files/company_tickers.json")
    m = {v["ticker"].upper(): int(v["cik_str"]) for v in raw.values()}
    f.write_text(json.dumps(m))
    return m


def _sec_value(cik, concepts, fye, currency, duration):
    """The value the company itself filed for fiscal year end `fye` (annual filings only)."""
    for taxonomy, concept in concepts:
        try:
            raw = _sec_get(f"https://data.sec.gov/api/xbrl/companyconcept/CIK{cik:010d}/{taxonomy}/{concept}.json")
        except Exception:
            continue                      # concept not filed under this name: try the next one
        units = raw.get("units", {})
        entries = units.get(currency) or next(iter(units.values()), [])
        best = None
        for e in entries:
            if e.get("form", "").split("/")[0] not in ("10-K", "20-F", "40-F"):
                continue
            end = dt.date.fromisoformat(e["end"])
            if abs((end - fye).days) > 7:
                continue
            if duration:                  # profit: must cover about one year
                if "start" not in e or not 340 <= (end - dt.date.fromisoformat(e["start"])).days <= 380:
                    continue
            if best is None or e.get("filed", "") > best.get("filed", ""):
                best = e
        if best:
            return float(best["val"])
    return None


def sec_check(rows):
    """Mark US companies whose Yahoo profit or equity differs from their own SEC filing."""
    us = [r for r in rows if r.get("market") == "us"]
    if not us:
        return
    if "PUT YOUR" in SEC_USER_AGENT:
        print("  SEC check skipped: set SEC_USER_AGENT at the top of screener.py")
        return
    try:
        ciks = _sec_ciks()
    except Exception as e:
        print(f"  SEC check skipped: {e}")
        return
    print(f"  comparing {len(us)} US companies with their SEC filings ...")
    for i, r in enumerate(us, 1):
        print(f"  SEC {i}/{len(us)}", end="\r")
        c = r.pop("cache")
        cik = ciks.get(r["symbol"].upper().replace("-", "."), ciks.get(r["symbol"].upper()))
        if not cik:
            continue
        f = CACHE / f"{r['symbol']}.sec.json"
        try:
            inc, bs = _df_from_json(c["inc"]), _df_from_json(c["bs"])
            cols = sorted(set(inc.columns) & set(bs.columns), reverse=True)
            fye = cols[0].date()
            y_ni = row(inc[cols], "Net Income", "Net Income Common Stockholders")[-1]
            y_eq = row(bs[cols], "Stockholders Equity", "Common Stock Equity")[-1]
            cur = c.get("financial_currency") or "USD"
            saved = json.loads(f.read_text()) if f.exists() else {}
            if saved.get("fye") != str(fye):
                saved = {"fye": str(fye),
                         "ni": _sec_value(cik, [("us-gaap", "NetIncomeLoss"), ("ifrs-full", "ProfitLossAttributableToOwnersOfParent"), ("ifrs-full", "ProfitLoss")], fye, cur, True),
                         "eq": _sec_value(cik, [("us-gaap", "StockholdersEquity"), ("ifrs-full", "EquityAttributableToOwnersOfParent"), ("ifrs-full", "Equity")], fye, cur, False)}
                f.write_text(json.dumps(saved))
        except Exception:
            continue
        notes = []
        for label, y, s_ in (("profit", y_ni, saved.get("ni")), ("equity", y_eq, saved.get("eq"))):
            if y is not None and s_ is not None and abs(y - s_) > SEC_DIFF_LIMIT * max(abs(s_), 1):
                notes.append(f"{label}: Yahoo {y / 1e6:,.0f}m vs SEC {s_ / 1e6:,.0f}m")
        if notes:
            r["check"] = "; ".join(filter(None, [r["check"], "SEC differs: " + ", ".join(notes)]))
    print()


# ------------------------------------------------ US: 10 years from the SEC ---
# Yahoo gives only about 4 years of annual figures. US companies file every 10-K in a
# machine-readable form, so for them the screener judges the same rules on up to
# SEC_HISTORY_YEARS years instead. Companies that pass on 4 years but fail on 10 are dropped.
SEC_HISTORY_YEARS = 10

# What we need, and the names companies file it under (the first name that has a value wins,
# year by year, because companies switch names over time, e.g. for revenue in 2018).
_GAAP = {
    "revenue": ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet",
                "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueGoodsNet"],
    "ebit": ["OperatingIncomeLoss"],
    "net_income": ["NetIncomeLoss", "ProfitLoss"],
    "tax": ["IncomeTaxExpenseBenefit"],
    "pretax": ["IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
               "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments"],
    "interest": ["InterestExpense"],
    "ocf": ["NetCashProvidedByUsedInOperatingActivities",
            "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"],
    "capex": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets",
              "PaymentsToAcquireOtherPropertyPlantAndEquipment"],
    "dep": ["DepreciationDepletionAndAmortization", "DepreciationAndAmortization",
            "DepreciationAmortizationAndAccretionNet", "Depreciation"],
    "shares": ["WeightedAverageNumberOfDilutedSharesOutstanding", "WeightedAverageNumberOfSharesOutstandingBasic"],
    "equity": ["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"],
    "debt_total": ["LongTermDebt", "LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities"],
    "debt_long": ["LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations"],
    "debt_current": ["LongTermDebtCurrent", "LongTermDebtAndCapitalLeaseObligationsCurrent", "DebtCurrent"],
    "debt_short": ["ShortTermBorrowings", "CommercialPaper", "OtherShortTermBorrowings"],
    "cash": ["CashAndCashEquivalentsAtCarryingValue",
             "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"],
    "investments": ["ShortTermInvestments", "MarketableSecuritiesCurrent",
                    "AvailableForSaleSecuritiesDebtSecuritiesCurrent"],
}
_FLOWS = {"revenue", "ebit", "net_income", "tax", "pretax", "interest", "ocf", "capex", "dep", "shares"}


def _sec_series(facts, concepts, flow):
    """{fiscal year end: value} from 10-K filings. Flows must cover one year (10-Ks also
    contain quarters); the latest filing wins, so restated figures replace the original."""
    gaap = facts.get("facts", {}).get("us-gaap", {})
    out = {}
    for concept in concepts:
        units = gaap.get(concept, {}).get("units", {})
        entries = units.get("USD") or units.get("shares") or next(iter(units.values()), [])
        best = {}
        for e in entries:
            if e.get("form", "").split("/")[0] != "10-K":
                continue
            end = dt.date.fromisoformat(e["end"])
            if flow:
                if "start" not in e:
                    continue
                if not 340 <= (end - dt.date.fromisoformat(e["start"])).days <= 380:
                    continue
            if end not in best or e.get("filed", "") > best[end][1]:
                best[end] = (float(e["val"]), e.get("filed", ""))
        for end, (val, _) in best.items():
            # a year another (earlier-listed) name already covers keeps that value
            if not any(abs((end - k).days) <= 10 for k in out):
                out[end] = val
    return out


def _on(series, fye):
    """The value for fiscal year end `fye` (52/53-week years end a few days apart)."""
    for k, v in series.items():
        if abs((k - fye).days) <= 10:
            return v
    return None


def sec_statements(facts):
    """SEC company facts -> (income, balance, cash flow) tables shaped like yfinance's,
    newest year first, so metrics_from_statements() can judge them unchanged."""
    s = {k: _sec_series(facts, v, k in _FLOWS) for k, v in _GAAP.items()}
    fyes = sorted(s["net_income"], reverse=True)[:SEC_HISTORY_YEARS]
    if len(fyes) < MIN_YEARS:
        return None
    # Stock splits: the SEC restates only the years in the newest 10-K, so older share counts
    # are on the old basis. A jump of 1.8x or more between two years is a split: rescale.
    shares = {fye: _on(s["shares"], fye) for fye in fyes}
    factor = 1.0
    for newer, older in zip(fyes, fyes[1:]):
        a, b = shares[newer], shares[older]
        if a and b:
            ratio = a / (b * factor)
            if ratio >= 1.8 or ratio <= 0.55:
                factor *= ratio
        if b:
            shares[older] = b * factor
    inc, bs, cf = {}, {}, {}
    for fye in fyes:
        v = {k: _on(s[k], fye) for k in s}
        ebit = v["ebit"]
        if ebit is None and v["pretax"] is not None:       # no operating income filed
            ebit = v["pretax"] + (v["interest"] or 0)
        tax_rate = (v["tax"] / v["pretax"]) if v["tax"] is not None and v["pretax"] else None
        debt = v["debt_total"]
        if debt is None and (v["debt_long"] is not None or v["debt_current"] is not None):
            debt = (v["debt_long"] or 0) + (v["debt_current"] or 0)
        debt = (debt or 0) + (v["debt_short"] or 0)
        cash = None if v["cash"] is None else v["cash"] + (v["investments"] or 0)
        capex = v["capex"]
        col = pd.Timestamp(fye)
        inc[col] = {"Total Revenue": v["revenue"], "Operating Income": ebit,
                    "Net Income": v["net_income"], "Tax Rate For Calcs": tax_rate,
                    "EBITDA": (ebit + v["dep"]) if ebit is not None and v["dep"] is not None else None}
        bs[col] = {"Stockholders Equity": v["equity"], "Total Debt": debt,
                   "Cash And Cash Equivalents": cash, "Ordinary Shares Number": shares[fye]}
        cf[col] = {"Operating Cash Flow": v["ocf"],
                   "Capital Expenditure": -capex if capex is not None else None,
                   "Free Cash Flow": (v["ocf"] - capex) if v["ocf"] is not None and capex is not None else None,
                   "Depreciation And Amortization": v["dep"]}
    frame = lambda d: pd.DataFrame(d, dtype="float64")
    return frame(inc), frame(bs), frame(cf)


def sec_history(symbol, cik):
    """10 years of annual figures from the SEC, cached until the next 10-K is due."""
    f = CACHE / f"{symbol}.hist.json"
    if f.exists():
        try:
            h = json.loads(f.read_text())
            age = (dt.date.today() - dt.date.fromisoformat(h["date"])).days
            fye = dt.date.fromisoformat(h["fye"]) if h.get("fye") else None
            if age < RECHECK_MISSING_DAYS or (fye and dt.date.today() < fye + dt.timedelta(days=NEW_REPORT_AFTER_DAYS)):
                return h
        except Exception:
            pass
    facts = _sec_get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json")
    st = sec_statements(facts)
    h = {"date": dt.date.today().isoformat(), "fye": None, "inc": None, "bs": None, "cf": None}
    if st:
        h.update(fye=str(max(st[0].columns).date()),
                 inc=_df_to_json(st[0]), bs=_df_to_json(st[1]), cf=_df_to_json(st[2]))
    f.write_text(json.dumps(h))
    return h


def sec_long_history(rows):
    """Judge US companies again on up to 10 years of SEC figures. Returns the rows that still
    pass; the others are printed with the rule they fail."""
    us = [r for r in rows if r.get("market") == "us"]
    if not us:
        return rows
    if "PUT YOUR" in SEC_USER_AGENT:
        print("  10-year check skipped: set SEC_USER_AGENT at the top of screener.py or fetch_reports.py")
        return rows
    try:
        ciks = _sec_ciks()
    except Exception as e:
        print(f"  10-year check skipped: {e}")
        return rows
    print(f"Step 3: checking {len(us)} US companies on up to {SEC_HISTORY_YEARS} years of SEC filings ...")
    dropped = []
    for i, r in enumerate(us, 1):
        print(f"  SEC history {i}/{len(us)}", end="\r")
        cik = ciks.get(r["symbol"].upper().replace("-", "."), ciks.get(r["symbol"].upper()))
        if not cik:
            continue
        try:
            h = sec_history(r["symbol"], cik)
            m = metrics_from_statements(_df_from_json(h["inc"]), _df_from_json(h["bs"]),
                                        _df_from_json(h["cf"])) if h.get("inc") else None
        except Exception:
            continue                        # SEC data unusable: keep the Yahoo verdict
        if not m or m.get("unmeasurable") or m["years"] <= r["m"]["years"]:
            continue                        # no longer history than Yahoo's: keep Yahoo's figures
        if m["fcf_to_profit"] is None or m["capex_share_ocf"] is None or m["negative_fcf_years"] is None:
            continue                        # cash-flow lines missing in the SEC data: keep Yahoo's
        # Debt is a test of today's balance sheet: Yahoo's is more complete (it includes leases).
        m["debt_years_fcf"] = r["m"]["debt_years_fcf"]
        m["net_debt_to_ebitda"] = r["m"]["net_debt_to_ebitda"]
        why = fails(m)
        if why:
            r["dropped"] = f"fails on {m['years']} years: {', '.join(why)}"
            dropped.append(r)
            continue
        m["fingerprint"] = r["m"]["fingerprint"]
        if r.get("mcap") and m["fcf_last"] is not None:
            r["fcf_yield"] = m["fcf_last"] / r["mcap"]
        r["check"] = "; ".join(x for x in r["check"].split("; ")
                               if x and not x.startswith("check figures: return above"))
        if m["return_avg"] > CHECK_FIGURES_ABOVE:
            r["check"] = "; ".join(filter(None, [r["check"], "check figures: return above 100 %"]))
        r["m"] = m
    print()
    if dropped:
        print(f"  {len(dropped)} US companies pass on Yahoo's 4 years but not on the longer SEC history:")
        for r in sorted(dropped, key=lambda r: r["symbol"]):
            print(f"    {r['symbol']:<8} {r['name'][:40]:<40} {r['dropped']}")
    gone = {id(r) for r in dropped}
    return [r for r in rows if id(r) not in gone]


# ------------------------------------------------------------------- report ---
_FX = {}


def fx(src, dst):
    """How many `dst` one unit of `src` buys (e.g. USD->CNY ~ 7.1). None if unknown."""
    src, dst = src.upper(), dst.upper()
    if src == dst:
        return 1.0
    if (src, dst) not in _FX:
        rate = None
        try:
            t = yf.Ticker(f"{src}{dst}=X")
            try:
                rate = float(t.fast_info.last_price)
            except Exception:
                rate = float(t.history(period="5d")["Close"].iloc[-1])
        except Exception:
            pass
        _FX[(src, dst)] = rate if rate and rate > 0 else None
    return _FX[(src, dst)]


def market_cap_in(quote, fin_currency):
    """Market value in the currency of the annual reports (e.g. a US-listed Chinese
    company: dollars on the exchange, yuan in the reports). None if unknown."""
    cur = quote.get("currency") or ""
    price, shares = quote.get("regularMarketPrice"), quote.get("sharesOutstanding")
    if cur in ("GBp", "GBX"):              # London quotes in pence
        mcap, cur = (price * shares / 100 if price and shares else None), "GBP"
    else:
        # Yahoo's own market cap already accounts for ADR ratios (1 ADR = n shares),
        # so prefer it over price x share count.
        mcap = quote.get("marketCap") or (price * shares if price and shares else None)
    if not (mcap and cur and fin_currency):
        return None
    rate = fx(cur, fin_currency)
    return mcap * rate if rate else None


def _table(rows, extra_head, extra_cell):
    head = ["", "Ticker", "Company", "Country", "Industry", "Return avg", "Return worst",
            "Op. margin", "FCF / profit", "Capex / op. cash", "Debt (years of FCF)",
            "Shares / yr", "Sales / yr", "FCF yield", "Check", extra_head]
    trs = []
    for r in rows:
        m = r["m"]
        basis = "" if m["return_basis"] == "ROE" else " (ROC)"
        dy = m["debt_years_fcf"]
        cells = [
            "NEW" if r["new"] else "",
            f'<a href="https://finance.yahoo.com/quote/{html.escape(r["symbol"])}">{html.escape(r["symbol"])}</a>',
            f'<span title="{html.escape(r["summary"])}">{html.escape(r["name"])}</span>',
            html.escape(r["country"] or ""), html.escape(r["industry"] or ""),
            fmt(m["return_avg"], True) + basis, fmt(m["return_min"], True), fmt(m["margin_avg"], True),
            fmt(m["fcf_to_profit"], True, 0), fmt(m["capex_share_ocf"], True, 0),
            "net cash" if dy == 0 else fmt(dy), fmt(m["share_growth"], True),
            fmt(m["revenue_growth"], True), fmt(r["fcf_yield"], True),
            f'<span style="color:#b00">{html.escape(r["check"])}</span>', extra_cell(r),
        ]
        trs.append("<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
    return f"<table><tr>{''.join(f'<th>{h}</th>' for h in head)}</tr>{''.join(trs)}</table>"


def write_report(to_check, survived, not_proven, stats, market):
    REPORTS.mkdir(exist_ok=True)
    day = dt.date.today().isoformat()
    path = REPORTS / f"screen_{market}_{day}.html"
    note = lambda r: html.escape((r["verdict_row"] or {}).get("verdict", "") or "never checked")
    checked = lambda r: html.escape((r["verdict_row"] or {}).get("checked", ""))
    page = f"""<!doctype html><meta charset="utf-8"><title>Screen {day}</title>
<style>body{{font:14px system-ui,sans-serif;margin:24px;color:#222}}
table{{border-collapse:collapse;margin-bottom:32px}}td,th{{padding:4px 8px;border-bottom:1px solid #ddd;text-align:right}}
td:nth-child(-n+5),th:nth-child(-n+5){{text-align:left}}td:first-child{{color:#c60;font-weight:600}}
th{{background:#f4f4f4;position:sticky;top:0}}p{{color:#555;max-width:900px}}</style>
<h1>Buffett-style screen ({market}) — {day}</h1>
<p>{stats}. Hover a company name for its business description. "(ROC)" = return on capital
is shown because buybacks have shrunk the equity. "Check": figures to verify before trusting them
(a return above 100 %, or, for US companies, Yahoo's profit or equity differing from the SEC filing). Companies eliminated by the AI check are not shown.</p>
<h2>To check ({len(to_check)}) — not yet through the elimination check</h2>
{_table(to_check, "Last check", note)}
<h2>Survived the elimination check ({len(survived)}) — no need to check again before {RECHECK_YEARS} years</h2>
{_table(survived, "Checked on", checked)}
<h2>Not proven ({len(not_proven)}) — too little material to clear them; tried again after {NOT_PROVEN_RECHECK_YEARS} year</h2>
{_table(not_proven, "Checked on", checked)}"""
    path.write_text(page, encoding="utf-8")
    everyone = to_check + survived + not_proven
    keys = list(everyone[0]["m"]) if everyone else []
    with (REPORTS / f"screen_{market}_{day}.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["status", "new", "ticker", "name", "country", "industry", *keys, "fcf_yield", "check"])
        for status, rows in (("TO CHECK", to_check), ("SURVIVED", survived), ("NOT PROVEN", not_proven)):
            for r in rows:
                w.writerow([status, r["new"], r["symbol"], r["name"], r["country"], r["industry"],
                            *[r["m"].get(k) for k in keys], r["fcf_yield"], r["check"]])
    return path


# --------------------------------------------------------------------- main ---
def run(market):
    rejected = load_rejected()
    seen = json.loads(SEEN.read_text()) if SEEN.exists() else {}
    print(f"Step 1: asking Yahoo for {market} companies with decent returns ...")
    found = {}
    for mk in (MARKETS if market == "all" else [market]):
        found.update(candidates(mk))
    rejected_keys = {r.get("key") for r in rejected.values() if r.get("key")}
    rejected_names = {name_key(r.get("name")) for r in rejected.values() if r.get("name")}
    pool = {s: q for s, q in found.items() if s.upper() not in rejected}
    pool = {s: q for s, q in dedupe(pool).items()
            if name_key(q.get("longName") or q.get("shortName")) not in rejected_names}
    print(f"  {len(pool)} companies (duplicate listings and the {len(rejected)} you rejected removed)")

    print("Step 2: checking several years of annual reports (first run is slow, then cached) ...")
    verdicts = load_verdicts()
    passed, checked, errors, eliminated = {}, 0, 0, 0
    data = {s: cached(s) for s in pool}
    todo = [s for s, c in data.items() if c is None]
    print(f"  {len(pool) - len(todo)} from the local cache, {len(todo)} to download")
    if todo:
        with ThreadPoolExecutor(max_workers=DOWNLOAD_WORKERS) as ex:
            futs = {ex.submit(company_data, s, pool[s].get("longName") or pool[s].get("shortName") or ""): s
                    for s in todo}
            for i, fut in enumerate(as_completed(futs), 1):
                print(f"  downloaded {i}/{len(todo)}", end="\r")
                try:
                    data[futs[fut]] = fut.result()
                except Exception:   # network hiccup, Yahoo limit: skip this one, keep going
                    pass
        print()
    for sym, q in pool.items():
        try:
            c = data.get(sym)
            if c is None:
                raise ValueError("no data")
            m = company_metrics(c)
        except Exception:  # odd data: skip this one, keep going
            errors += 1
            continue
        checked += 1
        if not m or c["sector"] in EXCLUDED_SECTORS or fails(m):
            continue
        if q.get("_market") == "europe" and c["country"] not in EUROPE_COUNTRIES:
            continue  # e.g. a US company also quoted in Frankfurt
        if m["fingerprint"] in rejected_keys:
            continue
        mcap = market_cap_in(q, c["financial_currency"])
        fy = (m["fcf_last"] / mcap) if (mcap and m["fcf_last"] is not None) else None
        name = q.get("longName") or q.get("shortName") or sym
        status, vrow = register_status(sym, name, verdicts)
        if status == "ELIMINATED":
            eliminated += 1
            continue
        r = {
            "symbol": sym, "name": name, "status": status, "verdict_row": vrow,
            "country": c["country"], "industry": c["industry"], "summary": c["summary"],
            "m": m, "fcf_yield": fy, "new": sym not in seen, "liq": liquidity(q),
            "check": "check figures: return above 100 %" if m["return_avg"] > CHECK_FIGURES_ABOVE else "",
            "market": q.get("_market"),
            "mcap": mcap,
            "cache": c,
        }
        # second duplicate check: identical annual reports = same company
        other = passed.get(m["fingerprint"])
        if other is None or r["liq"] > other["liq"]:
            passed[m["fingerprint"]] = r
    print()
    passed = list(passed.values())
    before = len(passed)
    passed = sec_long_history(passed)
    longer = before - len(passed)
    sec_check(passed)

    passed.sort(key=lambda r: r["m"]["return_avg"], reverse=True)
    to_check = [r for r in passed if r["status"] == "TO CHECK"]
    survived = [r for r in passed if r["status"] == "SURVIVED"]
    not_proven = [r for r in passed if r["status"] == "NOT PROVEN"]
    today = dt.date.today().isoformat()
    for r in passed:
        seen.setdefault(r["symbol"], today)
    SEEN.write_text(json.dumps(seen, indent=1))

    stats = (f"{len(pool)} candidates, {checked} checked, {len(passed) + longer + eliminated} passed the numbers; "
             f"{longer} US companies of those failed on their 10-year SEC history and are hidden; "
             f"{eliminated} of those were already eliminated by the AI check and are hidden; "
             f"{errors} skipped (data errors)")
    path = write_report(to_check, survived, not_proven, stats, market)
    print(stats)
    print(f"  {len(to_check)} to check, {len(survived)} survived the elimination check, "
          f"{len(not_proven)} not proven")
    print(f"\nReport: {path}")


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "run"
    if cmd == "run":
        market = argv[2].lower() if len(argv) > 2 else "all"
        if market not in (*MARKETS, "all"):
            print("market must be: europe, us, hk or all"); return
        run(market)
    elif cmd == "reject" and len(argv) >= 3:
        rows, t = load_rejected(), argv[2].upper()
        name, key = "", ""
        f = CACHE / f"{t.replace('/', '_')}.json"
        if f.exists():  # remember the company itself, so its other listings are blocked too
            c = json.loads(f.read_text())
            name = c.get("name", "")
            try:
                m = company_metrics(c)
                key = (m or {}).get("fingerprint", "")
            except Exception:
                pass
        rows[t] = {"ticker": t, "name": name, "date": dt.date.today().isoformat(),
                   "reason": " ".join(argv[3:]), "key": key}
        save_rejected(rows)
        print(f"{t} rejected — it won't appear again.")
    elif cmd == "unreject" and len(argv) >= 3:
        rows = load_rejected()
        print("removed" if rows.pop(argv[2].upper(), None) else "not in list")
        save_rejected(rows)
    elif cmd == "recheck" and len(argv) >= 3:
        t = argv[2].upper()
        rows = load_verdicts()
        match = [v for v in rows if v.get("ticker", "").upper() == t]
        if not match:
            print(f"{t} is not in {VERDICTS.name}; it will be checked anyway."); return
        last = max(match, key=lambda v: v.get("checked", ""))
        new = {k: "" for k in rows[0]}
        new.update(ticker=t, name=last.get("name", ""), country=last.get("country", ""),
                   checked=dt.date.today().isoformat(), verdict="RECHECK",
                   reason="sent back for a new check: " + " ".join(argv[3:]))
        with VERDICTS.open("a", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=list(rows[0])).writerow(new)
        print(f"{t} will be on the 'to check' list next run.")
    elif cmd == "rejected":
        for r in load_rejected().values():
            print(f"{r['ticker']:<12} {r['date']}  {r['reason']}")
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv)
