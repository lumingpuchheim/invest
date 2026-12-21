"""How good is the shortage search? Reads the tables, writes score.html. No language model involved.

    python score.py         score and score.html
    python score.py todo    the paper trades that are due now (for the trading task)

Each row of claims.csv is a part we call a bottleneck. Company filled: we say this company lives from it (a pick).
Company empty: we say no listed company lives from it.
Rules (the same as in CHECK.md):
- bottleneck: 3+ well-known news sites before the claim date -> known_before; 3+ after -> right;
  otherwise not_confirmed 6 months after the claim (two quarterly reports), before that open.
- no company, tested only once its bottleneck is right: no maker named -> open; maker listed only later -> new_listing;
  listed and the part at least 50 % of its sales -> wrong; not listed, or under 50 % -> held; listed, share unknown -> unclear.
- pick, paper trade in trades.csv: buy at the close of the first trading day after the claim, once per claim, never again.
  Sell at the close of the check day on which the bottleneck becomes right, known_before or not_confirmed.
  Result: share change minus the change of the MSCI World ETF URTH over the same days (currencies not converted).
"""
import base64, csv, html, io, sys
from collections import Counter, OrderedDict
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
TODAY = date.today().isoformat()
FINAL = ("right", "known_before", "not_confirmed")
LIMIT = 6  # months until an unconfirmed claim counts as wrong


def read(name):
    with open(HERE / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def months(a, b):
    a, b = date.fromisoformat(a), date.fromisoformat(b)
    return (b.year - a.year) * 12 + b.month - a.month - (b.day < a.day)


claims, verdicts, misses, trades = read("claims.csv"), read("verdicts.csv"), read("misses.csv"), read("trades.csv")
ids = {c["claim_id"] for c in claims}
for v in verdicts + trades:
    if v["claim_id"] not in ids:
        raise SystemExit(f"unknown claim {v['claim_id']}")
for t in trades:
    if t["action"] not in ("buy", "sell") or num(t["price"]) is None or num(t["index_price"]) is None:
        raise SystemExit(f"trades.csv: bad row {t}")
for cid, n in Counter((t["claim_id"], t["action"]) for t in trades).items():
    if n > 1:
        raise SystemExit(f"trades.csv: {cid[1]} twice for {cid[0]}")


def latest(cid, day):
    rows = [v for v in verdicts if v["claim_id"] == cid and v["checked_on"] <= day]
    return max(rows, key=lambda v: v["checked_on"]) if rows else None


def bottleneck(c, day):
    v = latest(c["claim_id"], day)
    before, after = (num(v["sites_before"]), num(v["sites_after"])) if v else (None, None)
    if before is not None and before >= 3:
        return "known_before"
    if after is not None and after >= 3:
        return "right"
    return "not_confirmed" if months(c["claimed_on"], day) >= LIMIT else "open"


def final_day(c):
    """The first check day on which the bottleneck verdict is final, or None."""
    for d in sorted({v["checked_on"] for v in verdicts if v["claim_id"] == c["claim_id"]}):
        s = bottleneck(c, d)
        if s in FINAL:
            return d, s
    return None


def none_listed(c, day):
    if bottleneck(c, day) != "right":
        return "not_tested"
    v = latest(c["claim_id"], day)
    if not v or not v["maker"]:
        return "open"
    listed, share = v["maker_listed"], num(v["maker_share_pct"])
    if listed == "later":
        return "new_listing"
    if listed == "no" or (share is not None and share < 50):
        return "held"
    if listed == "yes" and share is not None:
        return "wrong"
    return "unclear"


def trade(c):
    """(state, buy row, sell row, result in % against the market)."""
    b = next((t for t in trades if t["claim_id"] == c["claim_id"] and t["action"] == "buy"), None)
    s = next((t for t in trades if t["claim_id"] == c["claim_id"] and t["action"] == "sell"), None)
    if not b:
        return "not bought yet", None, None, None
    if not s:
        return "holding", b, None, None
    stock = num(s["price"]) / num(b["price"]) - 1
    index = num(s["index_price"]) / num(b["index_price"]) - 1
    return "sold", b, s, round(100 * ((1 + stock) / (1 + index) - 1), 1)


def todo():
    for c in claims:
        if not c["company"]:
            continue
        state, b, s, _ = trade(c)
        if state == "not bought yet":
            print(f"BUY,{c['claim_id']},{c['ticker']},close of the first trading day after {c['claimed_on']}")
        elif state == "holding":
            f = final_day(c)
            if f:
                print(f"SELL,{c['claim_id']},{c['ticker']},close of {f[0]} (or the last trading day before it),{f[1]}")
    print("done")


if len(sys.argv) > 1 and sys.argv[1] == "todo":
    todo()
    raise SystemExit

days = sorted({c["claimed_on"] for c in claims} | {v["checked_on"] for v in verdicts} | {TODAY})
B_ORDER = ["right", "known_before", "not_confirmed", "open"]
N_ORDER = ["held", "wrong", "new_listing", "unclear", "open", "not_tested"]
M_ORDER = ["found", "found_no_company", "1a", "1b", "2", "3", "not_knowable", "unclear"]
COL = {"right": "#2e7d32", "known_before": "#9e9e9e", "not_confirmed": "#c62828", "open": "#90caf9",
       "held": "#2e7d32", "wrong": "#c62828", "new_listing": "#f9a825", "unclear": "#bdbdbd", "not_tested": "#e0e0e0"}

over_time = OrderedDict((d, Counter(bottleneck(c, d) for c in claims if c["claimed_on"] <= d)) for d in days)
now_b = over_time[TODAY]
now_n = Counter(none_listed(c, TODAY) for c in claims if not c["company"])
pk = [(c, *trade(c)) for c in claims if c["company"]]
sold = [p[4] for p in pk if p[1] == "sold"]
by_reason = {}
for p in pk:
    if p[1] == "sold":
        by_reason.setdefault(p[3]["reason"] or "?", []).append(p[4])
miss = Counter(m["result"] for m in misses if m["result"] != "old_news")


def charts():
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return []
    out = []

    def done(fig, title):
        buf = io.BytesIO()
        fig.tight_layout()
        fig.savefig(buf, format="png", dpi=110)
        plt.close(fig)
        out.append((title, base64.b64encode(buf.getvalue()).decode()))

    fig, ax = plt.subplots(figsize=(8, 3.6))
    bottom = [0] * len(days)
    for s in B_ORDER:
        vals = [over_time[d][s] for d in days]
        ax.bar(days, vals, bottom=bottom, color=COL[s], label=s.replace("_", " "))
        bottom = [a + b for a, b in zip(bottom, vals)]
    ax.set_ylabel("claims"); ax.legend(fontsize=8, loc="upper left"); ax.tick_params(axis="x", labelrotation=45, labelsize=8)
    done(fig, "1. Is the part really a bottleneck? (state of all claims at each check)")

    fig, ax = plt.subplots(figsize=(8, 3.2))
    names = [f"{c['company']} ({c['ticker']})" for c, *_ in pk]
    vals = [r if r is not None else 0 for *_, r in pk]
    ax.barh(names, vals, color=["#2e7d32" if v > 0 else "#c62828" if v < 0 else "#bdbdbd" for v in vals])
    for i, (_, state, *_, r) in enumerate(pk):
        ax.text(0, i, f"  {state}" if r is None else f"  {r:+.1f} %", va="center", fontsize=8)
    ax.axvline(0, color="black", lw=0.8); ax.set_xlabel("sold: % better (+) or worse (-) than MSCI World")
    done(fig, "2. Paper trades in the picks against the market")

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(8, 3.2))
    a1.bar(N_ORDER, [now_n[s] for s in N_ORDER], color=[COL[s] for s in N_ORDER])
    a1.set_title("'no listed company' claims", fontsize=9); a1.tick_params(axis="x", labelrotation=45, labelsize=8)
    a2.bar(M_ORDER, [miss[s] for s in M_ORDER], color=["#2e7d32", "#2e7d32"] + ["#c62828"] * 4 + ["#9e9e9e"] * 2)
    a2.set_title("new big shortages: found or missed (level)", fontsize=9); a2.tick_params(axis="x", labelrotation=45, labelsize=8)
    done(fig, "3. Company claims and misses")
    return out


def table():
    rows = []
    for c in claims:
        b = bottleneck(c, TODAY)
        if not c["company"]:
            s = none_listed(c, TODAY)
        else:
            state, buy, sell, r = next(p[1:] for p in pk if p[0] is c)
            s = {"not bought yet": "not bought yet", "holding": f"holding since {buy['date'] if buy else ''}"}.get(
                state, f"sold {sell['date'] if sell else ''}: {r:+.1f} % vs market" if r is not None else state)
        rows.append(f"<tr><td>{c['claim_id']}</td><td>{c['claimed_on']}</td><td>{html.escape(c['industry'])}</td>"
                    f"<td>{html.escape(c['part'])}</td><td>{b}</td><td>{html.escape(c['company']) or 'none listed'}</td><td>{s}</td></tr>")
    return "\n".join(rows)


def line(counter, order):
    return ", ".join(f"{s.replace('_', ' ')} {counter[s]}" for s in order if counter[s]) or "nothing yet"


trade_line = (f"{len(sold)} sold, on average {sum(sold) / len(sold):+.1f} % against the market"
              + "".join(f" ({r}: {len(v)}, {sum(v) / len(v):+.1f} %)" for r, v in sorted(by_reason.items())) + "; "
              if sold else "none sold yet; ") + \
             f"{sum(p[1] == 'holding' for p in pk)} holding, {sum(p[1] == 'not bought yet' for p in pk)} not bought yet"
imgs = "".join(f"<h2>{html.escape(t)}</h2><img src='data:image/png;base64,{b}'>" for t, b in charts())
page = f"""<!doctype html><meta charset="utf-8"><title>Shortage search: score</title>
<style>body{{font-family:Segoe UI,Arial,sans-serif;max-width:900px;margin:24px auto;color:#222}}
table{{border-collapse:collapse;font-size:13px}}td,th{{border-bottom:1px solid #ddd;padding:3px 8px;text-align:left}}
h2{{font-size:16px;margin-top:28px}}img{{max-width:100%}}</style>
<h1>Shortage search: how good are we?</h1>
<p>Made {TODAY} by score.py from claims.csv, verdicts.csv, trades.csv and misses.csv.</p>
<p><b>Bottleneck claims:</b> {line(now_b, B_ORDER)}.<br>
<b>Paper trades:</b> {trade_line}.<br>
<b>'No listed company' claims:</b> {line(now_n, N_ORDER)}.<br>
<b>Misses:</b> {line(miss, M_ORDER)}.</p>
<p>Most claims only get a verdict after some months; a real hit rate needs about a year.</p>
{imgs}<h2>All claims</h2><table><tr><th>id</th><th>date</th><th>industry</th><th>part</th><th>bottleneck</th><th>company</th><th>company result</th></tr>
{table()}</table>"""
(HERE / "score.html").write_text(page, encoding="utf-8")
print("bottleneck:", line(now_b, B_ORDER))
print("paper trades:", trade_line)
print("no listed company:", line(now_n, N_ORDER))
print("misses:", line(miss, M_ORDER))
print("written:", HERE / "score.html")
