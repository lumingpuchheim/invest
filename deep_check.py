#!/usr/bin/env python3
"""
Deep check: a short, fixed language-model check for a company the watch finds cheap.
Experiment. The facts are collected for free from the screener's downloaded figures; the language
model only answers three fixed questions, with at most two web searches.

Usage
  python deep_check.py PDD            # write the brief (free) and, if Claude Code is installed, run it
  python deep_check.py PDD --brief    # only write the brief, don't call the language model

Output
  elimination/deep/<TICKER>_brief.md    the facts and the three questions (what the model reads)
  elimination/deep/<TICKER>.json        the model's answer
  elimination/deep/checks.csv           one line per check (the register: asked once per annual report)
"""
import csv
import datetime as dt
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE = HERE / "data" / "cache"
DEEP = HERE / "elimination" / "deep"
REGISTER = DEEP / "checks.csv"
SCREENS = HERE / "screens"
REPORTS = HERE / "elimination" / "annual_reports"
MAX_SEARCHES = 2


class LimitReached(Exception):
    """Claude's five-hour or weekly usage limit is reached: stop asking until it resets."""


# -------------------------------------------------------------- the figures ---
def table(c, key):
    """{row name: [values oldest -> newest]}, years oldest -> newest, from the screener's cache."""
    raw = c.get(key)
    if not raw:
        return {}, []
    d = json.loads(raw)
    cols = [x[:10] for x in d["columns"]]
    order = sorted(range(len(cols)), key=lambda i: cols[i])
    out = {}
    for name, vals in zip(d["index"], d["data"]):
        out[name] = [vals[i] for i in order]
    return out, [cols[i] for i in order]


def last(t, *names):
    for n in names:
        for v in reversed(t.get(n) or []):
            if v is not None:
                return float(v)
    return None


def series(t, *names):
    for n in names:
        if t.get(n):
            return [None if v is None else float(v) for v in t[n]]
    return []


def market_value(ticker, currency):
    """Today's market value in the reporting currency: Yahoo if available, else from the newest screen."""
    try:
        import screener as S
        fi = S.yf.Ticker(ticker).fast_info
        q = {"currency": fi.currency, "regularMarketPrice": float(fi.last_price),
             "sharesOutstanding": fi.shares, "marketCap": fi.market_cap}
        m = S.market_cap_in(q, currency)
        if m:
            return m, "Yahoo, today"
    except Exception:
        pass
    for f in sorted(SCREENS.glob("screen_all_*_4y.csv"), reverse=True):
        for r in csv.DictReader(f.open(encoding="utf-8")):
            if r["ticker"].upper() == ticker and r.get("fcf_yield") and r.get("fcf_last"):
                return float(r["fcf_last"]) / float(r["fcf_yield"]), f"from {f.name}"
    return None, "unknown"


def facts(ticker):
    c = json.loads((CACHE / f"{ticker}.json").read_text())
    inc, years = table(c, "inc")
    bs, _ = table(c, "bs")
    cf, cf_years = table(c, "cf")
    cur = c.get("financial_currency") or "?"
    ni = series(inc, "Net Income", "Net Income Common Stockholders")
    rev = series(inc, "Total Revenue", "Operating Revenue")
    ebit = series(inc, "EBIT", "Operating Income")
    # the cash-flow table can have other years than the income table: line them up by year
    on_years = lambda vals: [dict(zip(cf_years, vals)).get(y) for y in years] if vals else []
    fcf_all = on_years(series(cf, "Free Cash Flow"))
    fcf = [v for v in fcf_all if v is not None]
    divs = on_years(series(cf, "Cash Dividends Paid", "Common Stock Dividend Paid"))
    buybacks = on_years(series(cf, "Repurchase Of Capital Stock", "Common Stock Payments"))
    mcap, mcap_src = market_value(ticker, cur)
    f = {
        "name": c.get("name"), "country": c.get("country"), "industry": c.get("industry"),
        "currency": cur, "years": years,
        "revenue": rev, "operating_profit": ebit, "net_profit": ni,
        "free_cash_flow": fcf_all,
        "dividends_paid": divs, "buybacks": buybacks,
        "cash_and_short_term_investments": last(bs, "Cash Cash Equivalents And Short Term Investments",
                                                "Cash And Cash Equivalents"),
        "restricted_cash": last(bs, "Restricted Cash"),
        "total_debt": last(bs, "Total Debt"),
        # liabilities that are often other people's money (customers, merchants, suppliers)
        "payables_and_accrued": last(bs, "Payables And Accrued Expenses"),
        "accounts_payable": last(bs, "Accounts Payable"),
        "other_payable": last(bs, "Other Payable"),
        "deferred_revenue_current": last(bs, "Current Deferred Revenue"),
        "other_current_liabilities": last(bs, "Other Current Liabilities"),
        "current_liabilities": last(bs, "Current Liabilities"),
        "equity": last(bs, "Stockholders Equity", "Common Stock Equity"),
        "market_value": mcap, "market_value_source": mcap_src,
    }
    n_last = next((v for v in reversed(ni) if v), None)
    f["price_to_earnings"] = (mcap / n_last) if mcap and n_last and n_last > 0 else None
    f["payout_ratio_last"] = (abs(divs[-1]) / ni[-1]) if divs and divs[-1] and ni and ni[-1] and ni[-1] > 0 else 0.0
    f["avg_free_cash_flow"] = sum(fcf) / len(fcf) if fcf else None
    f["fiscal_year_end"] = years[-1] if years else None
    return f


# ----------------------------------------------------------------- the brief ---
def money(v, cur):
    if v is None:
        return "–"
    return f"{v / 1e9:,.1f} bn {cur}" if abs(v) >= 1e9 else f"{v / 1e6:,.0f} m {cur}"


def brief(ticker, f):
    cur = f["currency"]
    yrs = ", ".join(y[:4] for y in f["years"])
    row = lambda label, vals: f"| {label} | " + " | ".join(money(v, cur) for v in vals) + " |"
    head = "| | " + " | ".join(y[:4] for y in f["years"]) + " |\n|" + "---|" * (len(f["years"]) + 1)
    pe = f"{f['price_to_earnings']:.1f}" if f["price_to_earnings"] else "–"
    payout = "none" if not f["payout_ratio_last"] else f"{f['payout_ratio_last'] * 100:.0f}% of last year's profit"
    short = REPORTS / ticker / f"{ticker}_short.txt"
    report_line = (f"- The short version of its latest annual report is at `{short}`. Read it if you need to.\n"
                   if short.exists() else "- No annual report text is available.\n")
    return f"""# Deep check: {f['name']} ({ticker})

You are checking one company for a long-term, Buffett-style investor. A screener found that its past
figures are excellent and a price watch found it cheap. Your job is only to answer the three questions
below. Be short and concrete. Today is {dt.date.today().isoformat()}.

## Facts (from the company's annual figures via Yahoo; currency {cur}; fiscal years {yrs})

{head}
{row("Revenue", f["revenue"])}
{row("Operating profit", f["operating_profit"])}
{row("Net profit", f["net_profit"])}
{row("Free cash flow", f["free_cash_flow"])}
{row("Dividends paid", f["dividends_paid"] or [None] * len(f["years"]))}
{row("Share buybacks", f["buybacks"] or [None] * len(f["years"]))}

Latest balance sheet ({f["fiscal_year_end"]}):
- Cash and short-term investments: {money(f["cash_and_short_term_investments"], cur)} (restricted cash: {money(f["restricted_cash"], cur)})
- Total debt: {money(f["total_debt"], cur)}; shareholders' equity: {money(f["equity"], cur)}
- Payables and accrued expenses: {money(f["payables_and_accrued"], cur)} (accounts payable {money(f["accounts_payable"], cur)}, other payables {money(f["other_payable"], cur)})
- Deferred revenue (current): {money(f["deferred_revenue_current"], cur)}; other current liabilities: {money(f["other_current_liabilities"], cur)}
- All current liabilities: {money(f["current_liabilities"], cur)}

Market value today: {money(f["market_value"], cur)} ({f["market_value_source"]}); price / earnings: {pe}; dividend: {payout}.

## What you may use
- The facts above. Do not look them up again.
{report_line}- At most {MAX_SEARCHES} web searches, only for questions 1 and 3 (for example: what the payables are; news
  that threatens the business). No other web use.

## The three questions
1. **Whose cash is it?** How much of the cash belongs to the shareholders, and how much is really owed to
   customers, merchants or suppliers (advance payments, merchant balances, deposits)? Give a number for
   the shareholders' own spare cash.
2. **Can it survive a bad year** like Covid, given its debt, dividend and real spare cash?
3. **Will it still earn about this much cash in 10 years**, or is the business shrinking, cyclical at a peak,
   threatened (law, politics, competition, technology) or being replaced?

## Answer
Reply with ONLY this JSON, nothing else:
{{"verdict": "PASS" or "FAIL" or "UNSURE",
  "own_spare_cash": number in {cur} (shareholders' own cash minus debt; your best estimate),
  "survives_bad_year": "yes" or "no" or "unsure",
  "cash_in_10_years": "yes" or "no" or "unsure",
  "reason": "at most three plain sentences",
  "sources": ["urls you used"]}}
PASS only if questions 2 and 3 are "yes". FAIL if either is "no".
"""


# ------------------------------------------------------------------ register ---
def fiscal_year_end(ticker):
    """End of the latest fiscal year in the screener's figures (no download)."""
    c = json.loads((CACHE / f"{ticker}.json").read_text())
    _, years = table(c, "inc")
    return years[-1] if years else None


def done_before(ticker, fye):
    if not REGISTER.exists():
        return None
    for r in csv.DictReader(REGISTER.open(encoding="utf-8")):
        if r["ticker"] == ticker and r["fiscal_year_end"] == fye:
            return r
    return None


def record(ticker, f, answer, tokens):
    new = not REGISTER.exists()
    with REGISTER.open("a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["ticker", "name", "checked", "fiscal_year_end", "verdict", "own_spare_cash", "currency",
                        "survives_bad_year", "cash_in_10_years", "reason", "tokens"])
        w.writerow([ticker, f["name"], dt.date.today().isoformat(), f["fiscal_year_end"], answer.get("verdict"),
                    answer.get("own_spare_cash"), f["currency"], answer.get("survives_bad_year"),
                    answer.get("cash_in_10_years"), answer.get("reason"), tokens])


def check(ticker, again=False, brief_only=False):
    """Run the deep check for one company (or return the earlier answer for the same annual
    report). Returns the register row as a dict, or None when there is no answer."""
    ticker = ticker.upper()
    DEEP.mkdir(parents=True, exist_ok=True)
    f = facts(ticker)
    old = done_before(ticker, f["fiscal_year_end"])
    if old and not again:
        return old
    b = DEEP / f"{ticker}_brief.md"
    b.write_text(brief(ticker, f), encoding="utf-8")
    print(f"Brief: {b}")
    if brief_only:
        return None
    exe = shutil.which("claude")
    if not exe:
        print("Claude Code is not installed, so the brief was written but not sent.")
        return None
    # The brief goes in through standard input: on Windows `claude` is a .cmd file, and a
    # multi-line prompt passed as an argument gets cut at the first line break.
    print(f"Asking Claude about {ticker} (a minute or two) ...")
    p = subprocess.run([exe, "-p", "--output-format", "json", "--allowedTools", "WebSearch,Read"],
                       input=b.read_text(encoding="utf-8"), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=900)
    if p.returncode != 0 or not p.stdout.strip():
        msg = p.stdout or p.stderr or ""
        try:
            msg = json.loads(p.stdout).get("result", msg)
        except (ValueError, AttributeError):
            pass
        if "limit" in msg.lower():
            raise LimitReached(msg.strip()[:300])
        print(f"Claude did not answer (exit code {p.returncode}).")
        print((p.stderr or p.stdout or "no message").strip()[:2000])
        print("If it asks you to sign in: run `claude` once in a terminal, then /login.")
        return None
    try:
        out = json.loads(p.stdout)
        text = out.get("result", "")
        answer = json.loads(text[text.find("{"):text.rfind("}") + 1])
    except ValueError:
        print("Claude's reply was not the JSON asked for:\n" + p.stdout[:2000])
        return None
    u = out.get("usage", {})
    tokens = sum(u.get(k, 0) for k in ("input_tokens", "output_tokens", "cache_read_input_tokens",
                                        "cache_creation_input_tokens"))
    (DEEP / f"{ticker}.json").write_text(json.dumps({"answer": answer, "usage": u,
                                                      "cost_usd": out.get("total_cost_usd")}, indent=1))
    record(ticker, f, answer, tokens)
    return done_before(ticker, f["fiscal_year_end"])


def main(argv):
    if len(argv) < 2:
        print(__doc__); return
    ticker = argv[1].upper()
    r = check(ticker, again="--again" in argv, brief_only="--brief" in argv)
    if r:
        print(f"{ticker} ({r['fiscal_year_end']} report, checked {r['checked']}): {r['verdict']}. "
              f"{r['reason']}  ({int(float(r['tokens'] or 0)):,} tokens)")


if __name__ == "__main__":
    main(sys.argv)
