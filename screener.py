#!/usr/bin/env python3
"""
Buffett-style screener for European, US and Hong Kong stocks.

Usage
  python screener.py run [europe|us|hk|all] # weekly screen (default: all) -> reports/screen_<market>_<date>.html
  python screener.py reject TICKER [why] # never show this company again
  python screener.py unreject TICKER     # undo a rejection
  python screener.py rejected            # list rejected companies

Data: Yahoo Finance via the free `yfinance` library (about 4 years of annual figures).
"""
import csv
import datetime as dt
import html
import json
import statistics
import sys
import re
import time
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
PRE_MIN_RETURN_ON_EQUITY = 12      # % return on equity, last 12 months
PRE_MIN_MARKET_CAP = 50e6          # skip tiny shells (Yahoo's units, roughly USD)

# Step 2: the real test, on several years of annual reports
MIN_YEARS = 3                      # need at least this many annual reports
MIN_ROE_AVG = 0.15                 # average return on equity (Buffett's main test)
MIN_ROE_WORST = 0.10               # ...and not one bad year below this
MAX_ROE_AVG = 1.0                  # above 100 % is almost always a data error or a tiny
                                   # equity base -> left out rather than ranked first
MAX_MARGIN_SWING = 0.06            # operating margin may not swing more than 6 points (std dev)
MIN_FCF_TO_PROFIT = 0.70           # profit must turn into cash (free cash flow / net income)
MAX_CAPEX_TO_DEPRECIATION = 1.5    # capital-light: spending not far above wear and tear
# Debt: return on equity only counts if it isn't bought with borrowed money.
MAX_NET_DEBT_TO_EBITDA = 1.0       # debt minus cash: at most 1 year of operating profit
MAX_DEBT_TO_EQUITY = 0.5           # total debt at most half of shareholders' equity
MAX_SHARE_GROWTH = 0.02            # max 2 % new shares a year (no dilution)
MIN_REVENUE_GROWTH = 0.0           # sales not shrinking (per year)

EUROPE_COUNTRIES = {
    "Germany", "Austria", "Switzerland", "France", "Netherlands", "Belgium", "Luxembourg",
    "United Kingdom", "Ireland", "Jersey", "Guernsey", "Isle of Man", "Italy", "Spain",
    "Portugal", "Sweden", "Denmark", "Norway", "Finland", "Iceland", "Poland", "Greece",
    "Cyprus", "Malta", "Czech Republic", "Hungary", "Liechtenstein", "Monaco"}
EXCLUDED_SECTORS = {"Financial Services", "Real Estate"}  # returns mean little for banks/insurers
CACHE_DAYS = 30                    # annual reports change rarely; re-download monthly
TOP_N = 40                         # how many to show

HERE = Path(__file__).resolve().parent
REJECTED = HERE / "rejected.csv"
SEEN = HERE / "seen.json"
CACHE = HERE / "cache"
REPORTS = HERE / "reports"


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
    dep = row(cf, "Depreciation And Amortization", "Depreciation Amortization Depletion")

    if not (revenue and ebit and equity):
        return None
    n = min(len(revenue), len(ebit), len(equity))
    years = []
    for i in range(n):
        def g(s, default=None):
            return s[i] if s and i < len(s) and s[i] is not None else default
        rev, e = g(revenue), g(ebit)
        if not rev or e is None:
            continue
        tax = g(tax_rate, 0.25)
        tax = min(max(tax, 0.0), 0.5)
        # Return on equity = profit / shareholders' money. Zero or negative equity
        # (usually from buybacks funded with debt) can't be judged -> excluded.
        eq, ni = g(equity), g(net_income)
        roe = ni / eq if (eq and eq > 0 and ni is not None) else None
        years.append({
            "roe": roe,
            "margin": e / rev,
            "fcf": g(fcf),
            "ni": g(net_income),
            "capex": abs(g(capex, 0)),
            "dep": g(dep),
        })
    if len(years) < MIN_YEARS:
        return None

    if any(y["roe"] is None for y in years):
        return {"unmeasurable": True}
    roes = [y["roe"] for y in years]
    margins = [y["margin"] for y in years]
    fcfs = [y["fcf"] for y in years if y["fcf"] is not None]
    fcf_sum = sum(fcfs)
    ni_sum = sum(y["ni"] for y in years if y["ni"] is not None and y["fcf"] is not None)
    capex_sum = sum(y["capex"] for y in years if y["dep"])
    dep_sum = sum(y["dep"] for y in years if y["dep"])
    last = -1
    nd = (debt[last] if debt and debt[last] is not None else 0) - \
         (cash[last] if cash and cash[last] is not None else 0)
    eb = ebitda[last] if ebitda and ebitda[last] else None
    d_last = debt[last] if debt and debt[last] is not None else 0

    return {
        "years": len(years),
        "roe_avg": statistics.mean(roes),
        "roe_min": min(roes),
        "debt_to_equity": d_last / equity[-1],
        "margin_avg": statistics.mean(margins),
        "margin_std": statistics.pstdev(margins),
        "min_margin": min(margins),
        "fcf_all_positive": bool(fcfs) and all(v > 0 for v in fcfs),
        "fcf_to_profit": (fcf_sum / ni_sum) if ni_sum > 0 else None,
        "capex_to_dep": (capex_sum / dep_sum) if dep_sum > 0 else None,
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
        return ["no positive equity"]
    why = []
    if m["roe_avg"] < MIN_ROE_AVG: why.append("ROE avg")
    if m["roe_avg"] > MAX_ROE_AVG: why.append("ROE implausibly high")
    if m["roe_min"] < MIN_ROE_WORST: why.append("ROE bad year")
    if m["debt_to_equity"] > MAX_DEBT_TO_EQUITY: why.append("debt vs equity")
    if m["min_margin"] <= 0: why.append("loss year")
    if m["margin_std"] > MAX_MARGIN_SWING: why.append("unstable margin")
    if not m["fcf_all_positive"]: why.append("negative FCF year")
    if m["fcf_to_profit"] is None or m["fcf_to_profit"] < MIN_FCF_TO_PROFIT: why.append("weak cash conversion")
    if m["capex_to_dep"] is not None and m["capex_to_dep"] > MAX_CAPEX_TO_DEPRECIATION: why.append("capital heavy")
    if m["net_debt_to_ebitda"] is None or m["net_debt_to_ebitda"] > MAX_NET_DEBT_TO_EBITDA: why.append("debt")
    if m["share_growth"] is not None and m["share_growth"] > MAX_SHARE_GROWTH: why.append("dilution")
    if m["revenue_growth"] is not None and m["revenue_growth"] < MIN_REVENUE_GROWTH: why.append("shrinking sales")
    return why


def _df_to_json(df):
    return None if df is None or df.empty else df.to_json(orient="split", date_format="iso")


def _df_from_json(txt):
    return None if not txt else pd.read_json(StringIO(txt), orient="split")


def company_data(symbol, quote_name=""):
    """Raw annual reports + company info for one ticker, cached on disk for CACHE_DAYS.
    The raw reports are cached (not the results), so changing a formula needs no re-download."""
    CACHE.mkdir(exist_ok=True)
    f = CACHE / f"{symbol.replace('/', '_')}.json"
    if f.exists():
        c = json.loads(f.read_text())
        fresh = (dt.date.today() - dt.date.fromisoformat(c["date"])).days < CACHE_DAYS
        if fresh and "inc" in c:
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


def write_report(rows, stats, market):
    REPORTS.mkdir(exist_ok=True)
    day = dt.date.today().isoformat()
    path = REPORTS / f"screen_{market}_{day}.html"
    head = ["", "Ticker", "Company", "Country", "Industry", "ROE avg", "ROE worst",
            "Op. margin", "FCF / profit", "Capex / depr.", "Net debt / EBITDA",
            "Debt / equity", "Shares / yr", "Sales / yr", "FCF yield"]
    trs = []
    for r in rows:
        m = r["m"]
        cells = [
            "NEW" if r["new"] else "",
            f'<a href="https://finance.yahoo.com/quote/{html.escape(r["symbol"])}">{html.escape(r["symbol"])}</a>',
            f'<span title="{html.escape(r["summary"])}">{html.escape(r["name"])}</span>',
            html.escape(r["country"] or ""), html.escape(r["industry"] or ""),
            fmt(m["roe_avg"], True), fmt(m["roe_min"], True), fmt(m["margin_avg"], True),
            fmt(m["fcf_to_profit"], True, 0), fmt(m["capex_to_dep"]),
            "net cash" if (m["net_debt_to_ebitda"] or 0) < 0 else fmt(m["net_debt_to_ebitda"]),
            fmt(m["debt_to_equity"]), fmt(m["share_growth"], True), fmt(m["revenue_growth"], True),
            fmt(r["fcf_yield"], True),
        ]
        trs.append("<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
    page = f"""<!doctype html><meta charset="utf-8"><title>Screen {day}</title>
<style>body{{font:14px system-ui,sans-serif;margin:24px;color:#222}}
table{{border-collapse:collapse}}td,th{{padding:4px 8px;border-bottom:1px solid #ddd;text-align:right}}
td:nth-child(-n+5),th:nth-child(-n+5){{text-align:left}}td:first-child{{color:#c60;font-weight:600}}
th{{background:#f4f4f4;position:sticky;top:0}}p{{color:#555;max-width:900px}}</style>
<h1>Buffett-style screen ({market}) — {day}</h1>
<p>{stats}. Hover a company name for its business description.
To drop a company for good: <code>python screener.py reject TICKER "reason"</code></p>
<table><tr>{''.join(f'<th>{h}</th>' for h in head)}</tr>{''.join(trs)}</table>"""
    path.write_text(page, encoding="utf-8")
    with (REPORTS / f"screen_{market}_{day}.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["new", "ticker", "name", "country", "industry", *[k for k in rows[0]["m"]] , "fcf_yield"] if rows else ["empty"])
        for r in rows:
            w.writerow([r["new"], r["symbol"], r["name"], r["country"], r["industry"], *r["m"].values(), r["fcf_yield"]])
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
    passed, checked, errors = {}, 0, 0
    for i, (sym, q) in enumerate(pool.items(), 1):
        print(f"  {i}/{len(pool)} {sym:<12}", end="\r")
        try:
            c = company_data(sym, q.get("longName") or q.get("shortName") or "")
            m = company_metrics(c)
        except Exception:  # network hiccup, odd data: skip this one, keep going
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
        r = {
            "symbol": sym, "name": q.get("longName") or q.get("shortName") or sym,
            "country": c["country"], "industry": c["industry"], "summary": c["summary"],
            "m": m, "fcf_yield": fy, "new": sym not in seen, "liq": liquidity(q),
        }
        # second duplicate check: identical annual reports = same company
        other = passed.get(m["fingerprint"])
        if other is None or r["liq"] > other["liq"]:
            passed[m["fingerprint"]] = r
    print()
    passed = list(passed.values())

    passed.sort(key=lambda r: r["m"]["roe_avg"], reverse=True)
    shown = passed[:TOP_N]
    today = dt.date.today().isoformat()
    for r in shown:
        seen.setdefault(r["symbol"], today)
    SEEN.write_text(json.dumps(seen, indent=1))

    stats = (f"{len(pool)} candidates, {checked} checked, {len(passed)} passed all tests, "
             f"showing top {len(shown)} by return on equity; {errors} skipped (data errors)")
    path = write_report(shown, stats, market)
    print(stats)
    for r in shown:
        print(f"  {'NEW ' if r['new'] else '    '}{r['symbol']:<10} {r['name'][:38]:<38} "
              f"ROE {fmt(r['m']['roe_avg'], True):>6}  FCF yield {fmt(r['fcf_yield'], True):>6}")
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
    elif cmd == "rejected":
        for r in load_rejected().values():
            print(f"{r['ticker']:<12} {r['date']}  {r['reason']}")
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv)
