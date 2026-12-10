#!/usr/bin/env python3
"""
Price watch: tells you when a good company from the screener is for sale at a cheap price.

Usage
  python watch.py                  # today's prices -> screens/watch_<date>.html and screens/buy_list.html
  python watch.py --deep 20        # the same, plus up to 20 new business checks (language model)
  python watch.py --notify         # the same, plus a Windows notification when a company joins the buy list
  python watch.py add KO "note"    # watch a company the screener doesn't list
  python watch.py remove KO        # stop watching a company

The numbers decide, the language model only advises
  screens/buy_list.html  every company whose figures passed the screener and whose price is at or below
                         its buy price; the business check (deep_check.py) is shown as a note next to it
  screens/watch_<date>.html  all watched companies with price, buy price and fair value

Which companies
  Every company in the newest screen (screens/screen_all_<date>_4y.csv) that the AI check has
  not eliminated, plus the ones you added; minus the ones you removed (data/watchlist.csv).

What a company is worth (no forecasts, only what it has earned in cash)
  1. Average free cash flow over the years we have: up to 10 for US companies (SEC),
     about 4 for the others (Yahoo). One good or bad year doesn't move it much.
  2. Value = that cash, as if it grows by the company's sales growth but at most MAX_GROWTH a
     year, and you want WANTED_RETURN a year: average cash x (1 + g) / (WANTED_RETURN - g).
     With 10 % wanted and 3 % growth that is about 14.7 x the average cash.
  3. Minus the company's net debt (debt - cash, from the latest balance sheet).
  4. Buy price = value x (1 - MARGIN_OF_SAFETY).
  In plain words: at the buy price, today's money gets you about WANTED_RETURN a year in cash,
  with MARGIN_OF_SAFETY of room to be wrong.

Needs: the screener's downloaded figures (data/cache/), so run screener.py first.
"""
import csv
import datetime as dt
import html
import json
import os
import statistics
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import screener as S          # reuses the screener's cache, currency conversion and helpers

# ------------------------------------------------------------------ settings ---
WANTED_RETURN = 0.10          # the yearly return in cash you want at the buy price
MAX_GROWTH = 0.03             # growth assumed at most (even if sales grew faster)
MARGIN_OF_SAFETY = 0.30       # buy price = value x (1 - this)
CLOSE_WITHIN = 0.10           # "close" when the price is less than 10 % above the buy price
PRICE_WORKERS = 6             # parallel price downloads from Yahoo
DEEP_CHECKS_PER_RUN = 0       # new language-model checks per run without --deep (0 = only when you ask
                              # with --deep N). The check only advises: it never removes a company from
                              # the buy list. Each company is checked once per annual report.

HERE = Path(__file__).resolve().parent
WATCHLIST = HERE / "data" / "watchlist.csv"      # your additions and removals
STATE = HERE / "data" / "watch_state.json"       # who was below the buy price last time
OUT = HERE / "screens"
DEEP_DIR = HERE / "elimination" / "deep"
BUY_LIST = OUT / "buy_list.html"                 # cheap today by the numbers; the business check as a note


# ----------------------------------------------------------------- watchlist ---
def load_manual():
    if not WATCHLIST.exists():
        return {}
    with WATCHLIST.open(newline="", encoding="utf-8") as f:
        return {r["ticker"].upper(): r for r in csv.DictReader(f) if r.get("ticker")}


def save_manual(rows):
    WATCHLIST.parent.mkdir(exist_ok=True)
    with WATCHLIST.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["ticker", "action", "note", "date"])
        w.writeheader()
        for r in sorted(rows.values(), key=lambda r: r["ticker"]):
            w.writerow({k: r.get(k, "") for k in ["ticker", "action", "note", "date"]})


def newest_screen():
    """The newest all-markets screen: the 4-year overview, or an older-style screen."""
    files = sorted(OUT.glob("screen_all_*_4y.csv")) or sorted(OUT.glob("screen_all_????-??-??.csv"))
    return files[-1] if files else None


def watchlist():
    """{ticker: row from the screen (or a stub for a manual addition)}."""
    out = {}
    f = newest_screen()
    if f:
        with f.open(newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if (r["status"] != "ELIMINATED" and r.get("country") not in S.EXCLUDED_COUNTRIES
                        and not r["ticker"].upper().endswith(S.EXCLUDED_SUFFIXES)):
                    out[r["ticker"].upper()] = r
    for t, r in load_manual().items():
        if r["action"] == "remove":
            out.pop(t, None)
        elif r["action"] == "add" and t not in out:
            out[t] = {"ticker": t, "name": t, "status": "added by you", "country": "", "industry": ""}
    return out, f


# --------------------------------------------------------------------- value ---
def _vals(series):
    return [v for v in (series or []) if v is not None]


def _last(series):
    v = _vals(series)
    return v[-1] if v else None


def company_value(ticker):
    """Value of the whole company (in its reporting currency), or (None, reason)."""
    f = S.CACHE / f"{ticker.replace('/', '_')}.json"
    if not f.exists():
        try:
            S.company_data(ticker)                       # e.g. a company you added by hand
        except Exception:
            return None, "no annual figures (run screener.py, or Yahoo has none)"
    c = json.loads(f.read_text())
    inc, bs, cf = S._df_from_json(c.get("inc")), S._df_from_json(c.get("bs")), S._df_from_json(c.get("cf"))
    if inc is None or bs is None or cf is None:
        return None, "no annual figures"
    fcf = _vals(S.row(cf, "Free Cash Flow"))
    revenue = S.row(inc, "Total Revenue", "Operating Revenue")
    source = f"{len(fcf)} yrs Yahoo"
    h = S.CACHE / f"{ticker}.hist.json"                 # US: the SEC history, if the screener got it
    if h.exists():
        try:
            hh = json.loads(h.read_text())
            if hh.get("cf"):
                fcf10 = _vals(S.row(S._df_from_json(hh["cf"]), "Free Cash Flow"))
                if len(fcf10) > len(fcf):
                    fcf, source = fcf10, f"{len(fcf10)} yrs SEC"
                    revenue = S.row(S._df_from_json(hh["inc"]), "Total Revenue")
        except Exception:
            pass
    if len(fcf) < 3:
        return None, "fewer than 3 years of free cash flow"
    avg = statistics.mean(fcf)
    if avg <= 0:
        return None, "average free cash flow not positive"
    growth = S.cagr(_vals(revenue))
    g = min(max(growth or 0.0, 0.0), MAX_GROWTH)
    debt = _last(S.row(bs, "Total Debt")) or 0.0
    cash = _last(S.row(bs, "Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents")) or 0.0
    value = avg * (1 + g) / (WANTED_RETURN - g) - (debt - cash)
    if value <= 0:
        return None, "debt is larger than the value of the cash flow"
    return {"value": value, "avg_fcf": avg, "growth": g, "net_debt": debt - cash, "source": source,
            "currency": c.get("financial_currency")}, None


# --------------------------------------------------------------------- price ---
def quote(ticker):
    """Today's price, its currency and the market value, from Yahoo."""
    fi = S.yf.Ticker(ticker).fast_info
    q = {"currency": fi.currency, "regularMarketPrice": float(fi.last_price),
         "sharesOutstanding": fi.shares, "marketCap": fi.market_cap}
    return q


def judge(ticker, row):
    r = {"ticker": ticker, "name": row.get("name") or ticker, "screen_status": row.get("status", ""),
         "country": row.get("country", ""), "industry": row.get("industry", "")}
    v, why = company_value(ticker)
    if not v:
        return {**r, "problem": why}
    try:
        q = quote(ticker)
    except Exception as e:
        return {**r, "problem": f"no price from Yahoo ({e.__class__.__name__})"}
    mcap = S.market_cap_in(q, v["currency"]) if v["currency"] else None
    if not mcap:
        return {**r, "problem": "no market value (currency or share count missing)"}
    price, cur = q["regularMarketPrice"], q["currency"]
    buy_value = v["value"] * (1 - MARGIN_OF_SAFETY)
    # same proportion on the share price, so ADRs and London pence need no special care
    buy_price = price * buy_value / mcap
    fair_price = price * v["value"] / mcap
    return {**r, "price": price, "currency": cur, "buy_price": buy_price, "fair_price": fair_price,
            "distance": price / buy_price - 1, "cash_yield": v["avg_fcf"] / mcap,
            "growth": v["growth"], "source": v["source"], "mcap": mcap, "avg_fcf": v["avg_fcf"],
            "quality": float(row.get("return_avg") or 0),
            "net_debt_share": v["net_debt"] / (v["value"] + v["net_debt"]) if v["value"] + v["net_debt"] else None}


# -------------------------------------------------------------------- report ---
def label(r):
    if "problem" in r:
        return "–", 3
    if r["distance"] <= 0:
        return "BELOW", 0
    if r["distance"] <= CLOSE_WITHIN:
        return "close", 1
    return "", 2


def write_page(rows, screen_file, new_below):
    day = dt.date.today().isoformat()
    path = OUT / f"watch_{day}.html"
    rows = sorted(rows, key=lambda r: (label(r)[1], r.get("distance", 9e9), r["ticker"]))
    dist = lambda v: f"{abs(v) * 100:.0f}% {'above' if v > 0 else 'below'}"
    money = lambda v, cur: "–" if v is None else f"{v:,.2f} {html.escape(cur or '')}"
    trs = []
    for r in rows:
        lab, grp = label(r)
        cls = {0: "below", 1: "close", 2: "", 3: "out"}[grp]
        flag = " ★ new" if r["ticker"] in new_below else ""
        if "problem" in r:
            cells = [lab, r["ticker"], html.escape(r["name"]),
                     "", "", "", "", "", "", "", html.escape(r["problem"])]
        else:
            cells = [lab + flag,
                     f'<a href="https://finance.yahoo.com/quote/{html.escape(r["ticker"])}">{html.escape(r["ticker"])}</a>',
                     html.escape(r["name"]),
                     money(r["price"], r["currency"]), money(r["buy_price"], r["currency"]),
                     dist(r["distance"]),
                     money(r["fair_price"], r["currency"]),
                     f'{r["cash_yield"] * 100:.1f}%', f'{r["growth"] * 100:.0f}%', r["source"],
                     html.escape(r.get("note", ""))]
        trs.append(f'<tr class="{cls}">' + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
    head = ["", "Ticker", "Company", "Price", "Buy below", "Price vs buy price",
            "Fair value", "Cash yield today", "Growth used", "Cash from", "Note"]
    n_below = sum(1 for r in rows if label(r)[1] == 0)
    n_close = sum(1 for r in rows if label(r)[1] == 1)
    page = f"""<!doctype html><meta charset="utf-8"><title>Watch {day}</title>
<style>body{{font:13px system-ui,sans-serif;margin:24px;color:#222}}table{{border-collapse:collapse}}
td,th{{padding:4px 8px;border-bottom:1px solid #ddd;text-align:right}}td:nth-child(-n+3),td:last-child,th{{text-align:left}}
th{{background:#f4f4f4;position:sticky;top:0}}tr.below td{{background:#e3f6e3;font-weight:600}}
tr.close td{{background:#fff7dc}}tr.out td{{color:#999}}p{{color:#555;max-width:950px}}</style>
<h1>Price watch — {day}</h1>
<p><b>{n_below} below the buy price, {n_close} close</b> (less than {CLOSE_WITHIN:.0%} above it), out of
{len(rows)} companies watched (from {html.escape(screen_file.name if screen_file else "no screen")} and your additions).</p>
<p>Fair value: the company's average free cash flow, worth {WANTED_RETURN:.0%} a year to you, growing at its sales
growth but at most {MAX_GROWTH:.0%} a year, minus net debt. Buy below = fair value minus a {MARGIN_OF_SAFETY:.0%}
margin of safety. "Cash yield today" = average free cash flow ÷ today's market value. A price usually falls for a reason:
read the latest report and news before buying.</p>
<table><tr>{''.join(f'<th>{h}</th>' for h in head)}</tr>{''.join(trs)}</table>"""
    path.write_text(page, encoding="utf-8")
    with path.with_suffix(".csv").open("w", newline="", encoding="utf-8") as f:
        keys = ["ticker", "name", "price", "currency", "buy_price", "distance", "fair_price",
                "cash_yield", "growth", "source", "problem"]
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)
    return path, n_below, n_close


def notify(title, text):
    """A Windows notification; elsewhere just a printed line."""
    print(f"\n*** {title}: {text}")
    if os.name != "nt":
        return
    q = lambda s: s.replace("'", "''")
    ps = ("Add-Type -AssemblyName System.Windows.Forms; Add-Type -AssemblyName System.Drawing; "
          "$n = New-Object System.Windows.Forms.NotifyIcon; $n.Icon = [System.Drawing.SystemIcons]::Information; "
          f"$n.Visible = $true; $n.ShowBalloonTip(15000, '{q(title)}', '{q(text)}', "
          "[System.Windows.Forms.ToolTipIcon]::Info); Start-Sleep -Seconds 16; $n.Dispose()")
    try:
        subprocess.run(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps], timeout=60)
    except Exception:
        pass


# ---------------------------------------------------------------------- main ---
def deep_checks(results, allowed, limit=None):
    """The three questions (deep_check.py) for every watched company: earlier answers are reused
    (one check per annual report); at most DEEP_CHECKS_PER_RUN new ones per run, companies below
    the buy price first, then the best businesses. Corrects each buy price with the shareholders'
    own spare cash the check found. Returns how many companies still wait for their check."""
    import deep_check as D
    todo = sorted((r for r in results if "problem" not in r),
                  key=lambda r: (label(r)[1] != 0, -r.get("quality", 0)))
    budget, waiting = ((DEEP_CHECKS_PER_RUN if limit is None else limit) if allowed else 0), 0
    if budget:
        n_new = sum(1 for r in todo if not D.done_before(r["ticker"], D.fiscal_year_end(r["ticker"])))
        print(f"Deep check: up to {min(budget, n_new)} new companies this run ({n_new} not checked yet) ...")
    for r in todo:
        t = r["ticker"]
        try:
            d = D.done_before(t, D.fiscal_year_end(t))
            if not d and budget > 0:
                budget -= 1
                d = D.check(t)
        except D.LimitReached as e:
            print(f"  Claude's usage limit is reached, no more checks this run: {e}")
            budget, d = 0, None
        except Exception as e:
            print(f"  deep check {t} failed: {e}")
            d = None
        if not d:
            waiting += 1
            continue
        r["deep"], r["deep_reason"] = d["verdict"], d.get("reason") or ""
        r["note"] = f"business check: {d['verdict']} ({d['checked']})"
        try:
            own = float(d["own_spare_cash"])
        except (TypeError, ValueError):
            own = None
        r["buy_price_checked"] = r["buy_price"]
        if own is not None:
            # same formula as company_value(), but with the shareholders' own spare cash
            # instead of all cash minus debt (customer money no longer counts)
            g = r["growth"]
            value = r["avg_fcf"] * (1 + g) / (WANTED_RETURN - g) + own
            r["buy_price_checked"] = r["price"] * value * (1 - MARGIN_OF_SAFETY) / r["mcap"] if value > 0 else 0.0
    return waiting


def write_buy_list(results):
    """The buy list: every watched company that is cheap by the numbers (price at or below the buy
    price). The language model's business check is shown as a note only: it advises, it doesn't decide.
    Where a check exists, the buy price uses the shareholders' own spare cash it found."""
    day = dt.date.today().isoformat()
    buy = []
    for r in results:
        if "problem" in r:
            continue
        r["buy_used"] = r.get("buy_price_checked", r["buy_price"])
        if r["buy_used"] > 0 and r["price"] <= r["buy_used"]:
            buy.append(r)
    buy.sort(key=lambda r: r["price"] / r["buy_used"])

    def check_cell(r):
        if not r.get("deep"):
            return '<span style="color:#999">not checked</span>'
        color = {"PASS": "#080", "FAIL": "#b00"}.get(r["deep"], "#a60")
        memo = DEEP_DIR / f"{r['ticker']}.md"
        link = f' <a href="../elimination/deep/{html.escape(memo.name)}">answer</a>' if memo.exists() else ""
        return (f'<b style="color:{color}">{html.escape(r["deep"])}</b>{link}'
                f'<br><small>{html.escape(r.get("deep_reason", ""))}</small>')

    trs = "".join(
        f'<tr><td><a href="https://finance.yahoo.com/quote/{html.escape(r["ticker"])}">{html.escape(r["ticker"])}</a></td>'
        f'<td>{html.escape(r["name"])}</td><td>{r["price"]:,.2f} {html.escape(r["currency"])}</td>'
        f'<td>{r["buy_used"]:,.2f} {html.escape(r["currency"])}</td>'
        f'<td>{(1 - r["price"] / r["buy_used"]) * 100:.0f}% below</td><td>{check_cell(r)}</td></tr>' for r in buy)
    BUY_LIST.write_text(f"""<!doctype html><meta charset="utf-8"><title>Buy list {day}</title>
<style>body{{font:15px system-ui,sans-serif;margin:32px;color:#222}}table{{border-collapse:collapse}}
td,th{{padding:6px 14px;border-bottom:1px solid #ddd;text-align:left;vertical-align:top}}th{{background:#f4f4f4}}
td:nth-child(6){{max-width:520px}}small{{color:#666}}p{{color:#666;max-width:900px}}</style>
<h1>Buy list — {day}</h1>
<p>Companies whose figures passed the screener and whose price is at or below the buy price. The business
check is the language model's opinion, for you to read or ignore; it doesn't remove anyone from this list.</p>
<table><tr><th>Ticker</th><th>Company</th><th>Price</th><th>Buy below</th><th></th><th>Business check (advice)</th></tr>{trs}</table>
{"" if buy else "<p>None today.</p>"}""", encoding="utf-8")
    return buy


def run(notify_me, allow_deep=True, deep_limit=None):
    companies, screen_file = watchlist()
    if not companies:
        print("Nothing to watch: run screener.py first, or add a company: python watch.py add KO")
        return
    print(f"Checking today's prices of {len(companies)} companies ...")
    results = []
    with ThreadPoolExecutor(max_workers=PRICE_WORKERS) as ex:
        for i, r in enumerate(ex.map(lambda kv: judge(*kv), companies.items()), 1):
            print(f"  {i}/{len(companies)}", end="\r")
            results.append(r)
    print()
    below = {r["ticker"] for r in results if label(r)[1] == 0}
    old = json.loads(STATE.read_text()) if STATE.exists() else {}
    new_below = below - set(old.get("below", []))
    waiting = deep_checks(results, allow_deep, deep_limit)
    path, n_below, n_close = write_page(results, screen_file, new_below)
    buy = write_buy_list(results)
    tickers = sorted(r["ticker"] for r in buy)
    new_buy = set(tickers) - set(old.get("buy", []))
    STATE.write_text(json.dumps({"date": dt.date.today().isoformat(), "below": sorted(below),
                                 "buy": tickers}, indent=1))
    print(f"{n_below} below the buy price, {n_close} close. All companies: {path}")
    print(f"\nBuy list ({len(buy)}): {BUY_LIST}")
    for r in buy:
        print(f"  {r['ticker']:<10} {r['name'][:40]:<40} {r['price']:,.2f} {r['currency']}  "
              f"buy below {r['buy_used']:,.2f}   business check: {r.get('deep', 'not checked')}")
    if notify_me and new_buy:
        notify("New on your buy list", ", ".join(sorted(new_buy)[:5]) + (" ..." if len(new_buy) > 5 else ""))
        if os.name == "nt":
            os.startfile(BUY_LIST)                  # open the list in the browser


def main(argv):
    if len(argv) >= 3 and argv[1] in ("add", "remove"):
        rows, t = load_manual(), argv[2].upper()
        rows[t] = {"ticker": t, "action": argv[1], "note": " ".join(argv[3:]), "date": dt.date.today().isoformat()}
        save_manual(rows)
        print(f"{t}: {'watched' if argv[1] == 'add' else 'not watched any more'}")
        return
    limit = None
    if "--deep" in argv:
        try:
            limit = int(argv[argv.index("--deep") + 1])
        except (IndexError, ValueError):
            print("--deep needs a number, e.g. python watch.py --deep 100"); return
    run("--notify" in argv, allow_deep="--no-deep" not in argv, deep_limit=limit)


if __name__ == "__main__":
    main(sys.argv)
