#!/usr/bin/env python3
"""
Deep check: asks Claude one open question about a company, the way you would ask it yourself:
"Check <company> like Buffett. Is it a good company?" (the price is the screener's job)
Nothing is handed over and nothing is ruled out: the model searches as it sees fit. Only the last
line of its answer has a fixed form (verdict, the shareholders' own spare cash, a reason), so the
watch can sort the companies and correct the buy price.

Usage
  python deep_check.py PDD            # ask (needs Claude Code installed and signed in)
  python deep_check.py PDD --brief    # only write the question, don't ask
  python deep_check.py PDD --again    # ask again even if already answered for this annual report

Output
  elimination/deep/<TICKER>.md          the full answer, to read
  elimination/deep/<TICKER>.json        the verdict line and the usage
  elimination/deep/checks.csv           the register: one company asked once per annual report
                                        (a PASS from the old narrow three questions is asked again)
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
MODEL = "opus"            # the model to ask; "sonnet" is faster and uses less of your plan
METHOD = "chat"           # asked like the chat: your question, research instructions instead of
                          # Claude Code's programming ones (2026-11-19)
_OLD_METHOD = "open2"          # the open "like Buffett" question, verdict on the business only (2026-11-19)
                          # older rows: "open" (verdict let a cheap price count) and the narrow 3 questions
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


import re
_LEGAL = re.compile(r"[,.]?\s+(inc|corp|corporation|company|co|plc|ltd|limited|ag|se|sa|s\.a|asa|ab|nv|n\.v|"
                    r"spa|s\.p\.a|holdings?|group|nyrt|oyj|a/s|gmbh|kgaa|s\.a\.p\.i\. de c\.v)\.?$", re.I)


def common_name(name):
    """'American Express Company' -> 'American Express', 'Waberer's International Nyrt.' -> 'Waberer's International'."""
    n = (name or "").strip()
    while True:
        m = _LEGAL.sub("", n)
        if m == n:
            return n
        n = m.strip()


def brief(ticker, f):
    """Your question, as you would type it in the chat."""
    country = f.get("country")
    return (f"Check the company {common_name(f['name'])}{' (' + country + ')' if country else ''} like Buffett. "
            f"Is it a good company?\n")


def system_prompt(f):
    """Replaces Claude Code's own (programming) instructions, so it works like the chat:
    research the company, answer in plain language, and end with one line for the program."""
    cur = f["currency"]
    return f"""You are Claude, answering a private investor's question about a listed company.
Today is {dt.date.today().isoformat()}. Research the company on the web as you see fit (current news,
its reports, its owners and management), then answer in plain language, the way a knowledgeable
analyst would talk to a friend. Be concise.

After your answer, add one line of JSON in exactly this form, so a program can read it:
{{"verdict": "<PASS, FAIL or UNSURE>", "own_spare_cash": <number>, "reason": "<text>"}}
- verdict: judge the business only. Leave the share price out of your answer: a program checks it.
  "PASS" if Buffett would want to own this business, whatever its price; "FAIL" if not (a cheap
  but ordinary business is "FAIL"); "UNSURE" if you cannot tell.
- own_spare_cash: the shareholders' own cash minus all debt, in {cur} (the currency of its annual
  reports), as a plain number; negative if the debt is larger. Money that belongs to customers does not count.
- reason: one or two plain sentences.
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
    found = None
    for r in csv.DictReader(REGISTER.open(encoding="utf-8")):
        if r["ticker"] != ticker or r["fiscal_year_end"] != fye:
            continue
        # a PASS from the old narrow questions is not trusted: ask again with the open question
        if r.get("method") == METHOD or r["verdict"] != "PASS":
            found = r                       # the latest row counts
        else:
            found = None
    return found


FIELDS = ["ticker", "name", "checked", "fiscal_year_end", "verdict", "own_spare_cash", "currency",
          "survives_bad_year", "cash_in_10_years", "reason", "tokens", "method"]


def record(ticker, f, answer, tokens):
    rows = list(csv.DictReader(REGISTER.open(encoding="utf-8"))) if REGISTER.exists() else []
    rows.append({"ticker": ticker, "name": f["name"], "checked": dt.date.today().isoformat(),
                 "fiscal_year_end": f["fiscal_year_end"], "verdict": answer.get("verdict"),
                 "own_spare_cash": answer.get("own_spare_cash"), "currency": f["currency"],
                 "reason": answer.get("reason"), "tokens": tokens, "method": METHOD})
    with REGISTER.open("w", newline="", encoding="utf-8") as fh:   # rewritten: adds the method column
        w = csv.DictWriter(fh, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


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
    sp = DEEP / "_system_prompt.md"
    sp.write_text(system_prompt(f), encoding="utf-8")
    print(f"Asking Claude ({MODEL}): {b.read_text(encoding='utf-8').strip()}")
    t0 = dt.datetime.now()
    p = subprocess.run([exe, "-p", "--output-format", "json", "--model", MODEL,
                        "--system-prompt-file", str(sp), "--allowedTools", "WebSearch,WebFetch"],
                       input=b.read_text(encoding="utf-8"), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=1800)
    seconds = (dt.datetime.now() - t0).seconds
    print(f"  answered in {seconds // 60} min {seconds % 60} s")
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
        start = text.rfind('{"verdict"')
        answer = json.loads(text[start:text.find("}", start) + 1])
    except ValueError:
        print("Claude's reply was not the JSON asked for:\n" + p.stdout[:2000])
        return None
    u = out.get("usage", {})
    tokens = sum(u.get(k, 0) for k in ("input_tokens", "output_tokens", "cache_read_input_tokens",
                                        "cache_creation_input_tokens"))
    (DEEP / f"{ticker}.md").write_text(text, encoding="utf-8")      # the full answer, to read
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
