"""How good is the shortage search? Reads the tables, writes score.html. No language model involved.

    python score.py

Rules (the same as in CHECK.md):
- bottleneck claim: 3+ well-known news sites before the claim date -> known_before; 3+ after -> right;
  otherwise not_confirmed 12 months after the claim, before that open.
- none_listed claim, tested only once its bottleneck is right: no maker named -> open; maker listed only later -> new_listing;
  listed and the part at least 50 % of its sales -> wrong; not listed, or under 50 % -> held; listed, share unknown -> unclear.
- pick: share price change against the MSCI World ETF (URTH, in USD) since the start price. Currencies are not converted.
"""
import base64, csv, html, io
from collections import Counter, OrderedDict
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
TODAY = date.today().isoformat()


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


claims, verdicts, misses = read("claims.csv"), read("verdicts.csv"), read("misses.csv")
ids = {c["claim_id"] for c in claims}
for v in verdicts:
    if v["claim_id"] not in ids:
        raise SystemExit(f"verdicts.csv: unknown claim {v['claim_id']}")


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
    return "not_confirmed" if months(c["claimed_on"], day) >= 12 else "open"


def partner(c, kind):
    return next(x for x in claims if x["part_id"] == c["part_id"] and x["claim"] == kind)


def none_listed(c, day):
    if bottleneck(partner(c, "bottleneck"), day) != "right":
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


def pick(c, day):
    v = next((v for v in sorted(verdicts, key=lambda v: v["checked_on"], reverse=True)
              if v["claim_id"] == c["claim_id"] and v["checked_on"] <= day and num(v["price"]) and num(v["index_price"])), None)
    if not v:
        return None, None
    stock = num(v["price"]) / num(c["start_price"]) - 1
    index = num(v["index_price"]) / num(c["index_start"]) - 1
    return round(100 * stock, 1), round(100 * ((1 + stock) / (1 + index) - 1), 1)


days = sorted({c["claimed_on"] for c in claims} | {v["checked_on"] for v in verdicts} | {TODAY})
B_ORDER = ["right", "known_before", "not_confirmed", "open"]
N_ORDER = ["held", "wrong", "new_listing", "unclear", "open", "not_tested"]
M_ORDER = ["found", "found_no_company", "1a", "1b", "2", "3", "not_knowable", "unclear"]
COL = {"right": "#2e7d32", "known_before": "#9e9e9e", "not_confirmed": "#c62828", "open": "#90caf9",
       "held": "#2e7d32", "wrong": "#c62828", "new_listing": "#f9a825", "unclear": "#bdbdbd", "not_tested": "#e0e0e0"}

bott = [c for c in claims if c["claim"] == "bottleneck"]
over_time = OrderedDict((d, Counter(bottleneck(c, d) for c in bott if c["claimed_on"] <= d)) for d in days)
now_b = over_time[TODAY]
now_n = Counter(none_listed(c, TODAY) for c in claims if c["claim"] == "none_listed")
pk = [(c, *pick(c, TODAY)) for c in claims if c["claim"] == "pick"]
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
    names = [f"{c['company']} ({c['ticker']})" for c, _, _ in pk]
    vals = [x if x is not None else 0 for _, _, x in pk]
    ax.barh(names, vals, color=["#2e7d32" if v > 0 else "#c62828" if v < 0 else "#bdbdbd" for v in vals])
    for i, (_, _, x) in enumerate(pk):
        ax.text(0, i, "  no price checked yet" if x is None else f"  {x:+.1f} %", va="center", fontsize=8)
    ax.axvline(0, color="black", lw=0.8); ax.set_xlabel("% better (+) or worse (-) than MSCI World since the claim")
    done(fig, "2. Company picks against the market")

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
        if c["claim"] == "bottleneck":
            s = bottleneck(c, TODAY)
        elif c["claim"] == "none_listed":
            s = none_listed(c, TODAY)
        else:
            _, stock, rel = next(p for p in pk if p[0] is c)
            s = "no price checked yet" if rel is None else f"share {stock:+.1f} %, vs market {rel:+.1f} %"
        rows.append(f"<tr><td>{c['claim_id']}</td><td>{c['claimed_on']}</td><td>{html.escape(c['industry'])}</td>"
                    f"<td>{html.escape(c['part'])}</td><td>{c['claim']}</td><td>{html.escape(c['company'])}</td><td>{s}</td></tr>")
    return "\n".join(rows)


def line(counter, order):
    return ", ".join(f"{s.replace('_', ' ')} {counter[s]}" for s in order if counter[s]) or "nothing yet"


imgs = "".join(f"<h2>{html.escape(t)}</h2><img src='data:image/png;base64,{b}'>" for t, b in charts())
page = f"""<!doctype html><meta charset="utf-8"><title>Shortage search: score</title>
<style>body{{font-family:Segoe UI,Arial,sans-serif;max-width:900px;margin:24px auto;color:#222}}
table{{border-collapse:collapse;font-size:13px}}td,th{{border-bottom:1px solid #ddd;padding:3px 8px;text-align:left}}
h2{{font-size:16px;margin-top:28px}}img{{max-width:100%}}</style>
<h1>Shortage search: how good are we?</h1>
<p>Made {TODAY} by score.py from claims.csv, verdicts.csv and misses.csv.</p>
<p><b>Bottleneck claims:</b> {line(now_b, B_ORDER)}.<br>
<b>'No listed company' claims:</b> {line(now_n, N_ORDER)}.<br>
<b>Misses:</b> {line(miss, M_ORDER)}.</p>
<p>Most claims only get a verdict after some months; a real hit rate needs about a year.</p>
{imgs}<h2>All claims</h2><table><tr><th>id</th><th>date</th><th>industry</th><th>part</th><th>claim</th><th>company</th><th>now</th></tr>
{table()}</table>"""
(HERE / "score.html").write_text(page, encoding="utf-8")
print("bottleneck:", line(now_b, B_ORDER))
print("no listed company:", line(now_n, N_ORDER))
print("misses:", line(miss, M_ORDER))
print("written:", HERE / "score.html")
