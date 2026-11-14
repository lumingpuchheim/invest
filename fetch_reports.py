#!/usr/bin/env python3
"""
Download the latest annual report of each company on the elimination list, so the
elimination check can read the full text instead of web summaries.

Usage
  python fetch_reports.py              # every company in elimination/report_links.csv
  python fetch_reports.py ANET KO      # only these tickers

Where the reports come from
  - US companies (ticker without a suffix, e.g. ANET, INFY): found automatically on SEC EDGAR
    (latest 10-K, or 20-F / 40-F for foreign companies, plus the latest proxy statement DEF 14A,
    which has the board biographies). No link needed.
  - Everyone else: the link in the "url" column of elimination/report_links.csv
    (Claude fills that file in before you run this).

Output
  elimination/reports/<TICKER>/<TICKER>_<file>   the downloaded report (PDF or HTML)
  elimination/reports/<TICKER>/<TICKER>.txt      plain text with page markers, for the AI
                                                 (<TICKER>_letter.txt: separate shareholder letter,
                                                  <TICKER>_governance.txt: governance report / proxy)
  elimination/reports/manifest.csv              what was downloaded, or why it failed

Needs: pip install pypdf  (only for turning PDFs into text)
"""
import csv
import datetime as dt
import gzip
import html.parser
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

# The SEC asks every program to identify itself with a name and an e-mail address.
# Put your own here once, e.g. "Ming Lu ming@example.com". Without it the SEC refuses requests.
SEC_USER_AGENT = "PUT YOUR NAME AND E-MAIL HERE"

BROWSER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                 "(KHTML, like Gecko) Chrome/130.0 Safari/537.36")
SEC_FORMS = ("10-K", "20-F", "40-F")
SEC_PROXY = ("DEF 14A",)

HERE = Path(__file__).resolve().parent
LINKS = HERE / "elimination" / "report_links.csv"
OUT = HERE / "elimination" / "reports"
MANIFEST = OUT / "manifest.csv"


# ----------------------------------------------------------------- download ---
def get(url, agent=BROWSER_AGENT, timeout=60):
    req = urllib.request.Request(url, headers={
        "User-Agent": agent, "Accept": "*/*", "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read()
        if r.headers.get("Content-Encoding") == "gzip":
            data = gzip.decompress(data)
        return data, r.headers.get("Content-Type", ""), r.geturl()


def is_us(ticker):
    return "." not in ticker and "-" not in ticker


_SEC_TICKERS = None


def sec_latest_annual(ticker, forms=SEC_FORMS):
    """URL of the latest filing of one of `forms` (default: 10-K / 20-F / 40-F) on SEC EDGAR."""
    global _SEC_TICKERS
    if "PUT YOUR" in SEC_USER_AGENT:
        raise RuntimeError("set SEC_USER_AGENT at the top of fetch_reports.py first")
    if _SEC_TICKERS is None:
        raw, _, _ = get("https://www.sec.gov/files/company_tickers.json", SEC_USER_AGENT)
        _SEC_TICKERS = {v["ticker"].upper(): int(v["cik_str"]) for v in json.loads(raw).values()}
        time.sleep(0.2)
    cik = _SEC_TICKERS.get(ticker.upper())
    if not cik:
        return None, None
    raw, _, _ = get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json", SEC_USER_AGENT)
    recent = json.loads(raw)["filings"]["recent"]
    for form, acc, doc, rdate in zip(recent["form"], recent["accessionNumber"],
                                     recent["primaryDocument"], recent["reportDate"]):
        if form in forms:
            url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-', '')}/{doc}"
            return url, f"{form} {rdate}"
    return None, None


# ------------------------------------------------------------- text extract ---
class _HTMLText(html.parser.HTMLParser):
    BLOCK = {"p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6", "table", "section"}

    def __init__(self):
        super().__init__()
        self.parts, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1
        elif tag in self.BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.skip:
            self.skip -= 1
        elif tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def html_to_text(data):
    p = _HTMLText()
    p.feed(data.decode("utf-8", errors="replace"))
    text = re.sub(r"[ \t\xa0]+", " ", "".join(p.parts))
    text = re.sub(r"\n\s*\n+", "\n\n", text).strip()
    # HTML filings have no pages: add a marker every ~4000 characters so quotes can be located
    out, pos, part = [], 0, 1
    while pos < len(text):
        end = text.find("\n", pos + 4000)
        end = len(text) if end == -1 else end
        out.append(f"\n\n[part {part}]\n" + text[pos:end])
        pos, part = end, part + 1
    return "".join(out)


def pdf_to_text(path):
    try:
        import pypdf
    except ImportError:
        return None
    reader = pypdf.PdfReader(str(path))
    return "".join(f"\n\n[page {i}]\n" + (p.extract_text() or "")
                   for i, p in enumerate(reader.pages, 1))


# --------------------------------------------------------------------- main ---
def load_links():
    if not LINKS.exists():
        return []
    with LINKS.open(newline="", encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r.get("ticker")]


def write_manifest(rows):
    OUT.mkdir(parents=True, exist_ok=True)
    old = {}
    if MANIFEST.exists():
        with MANIFEST.open(newline="", encoding="utf-8") as f:
            old = {r["ticker"]: r for r in csv.DictReader(f)}
    old.update({r["ticker"]: r for r in rows})
    fields = ["ticker", "status", "file", "text", "source", "url", "date"]
    with MANIFEST.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in sorted(old.values(), key=lambda r: r["ticker"]):
            w.writerow({k: r.get(k, "") for k in fields})


def _kind(doc):
    d = (doc or "").lower()
    if "letter" in d:
        return "_letter"
    if any(w in d for w in ("governance", "proxy", "board")):
        return "_governance"
    return ""


def fetch_one(link):
    t = link["ticker"].upper()
    url, source = (link.get("url") or "").strip(), (link.get("doc") or "").strip()
    kind = _kind(source)   # "", "_letter" or "_governance"
    rec = {"ticker": t + kind, "date": dt.date.today().isoformat()}
    try:
        if not url and is_us(t):
            url, source = sec_latest_annual(t, SEC_PROXY if kind == "_governance" else SEC_FORMS)
            if not url:
                return {**rec, "status": "FAILED: not found on SEC EDGAR"}
            data, ctype, final = get(url, SEC_USER_AGENT)
            time.sleep(0.2)
        elif not url:
            return {**rec, "status": "FAILED: no link in report_links.csv"}
        else:
            data, ctype, final = get(url)
    except Exception as e:
        return {**rec, "url": url, "status": f"FAILED: {e}"}

    folder = OUT / t
    folder.mkdir(parents=True, exist_ok=True)
    name = Path(urllib.parse.urlparse(final).path).name or "report"
    if data[:5] == b"%PDF-":
        ext = ".pdf"
    elif b"<html" in data[:2000].lower() or "html" in ctype:
        ext = ".htm"
    else:
        return {**rec, "url": url, "status": f"FAILED: not a PDF or web page ({ctype})"}
    if ext == ".htm" and not is_us(t) and len(data) < 200_000:
        # a company site returning a small web page instead of the PDF is usually an error page
        return {**rec, "url": url, "status": "FAILED: got a web page, not the report PDF"}
    file = folder / f"{t}{kind}_{Path(name).stem[:60]}{ext}"
    file.write_bytes(data)

    text = pdf_to_text(file) if ext == ".pdf" else html_to_text(data)
    txt = folder / f"{t}{kind}.txt"
    if text:
        txt.write_text(text, encoding="utf-8")
    status = "OK" if text and len(text) > 20_000 else (
        "OK (no text: pip install pypdf)" if text is None else "CHECK: very little text (scanned PDF?)")
    return {**rec, "status": status, "file": str(file.relative_to(HERE)),
            "text": str(txt.relative_to(HERE)) if text else "", "source": source, "url": url}


def main(argv):
    links = load_links()
    wanted = {a.upper() for a in argv[1:]}
    if wanted:
        known = {l["ticker"].upper() for l in links}
        links = [l for l in links if l["ticker"].upper() in wanted] + \
                [{"ticker": t} for t in wanted - known]
    if not links:
        print(f"Nothing to do: {LINKS.relative_to(HERE)} is empty or missing."); return
    # US companies: also fetch the proxy statement (board biographies), unless a row already asks for it
    for t in sorted({l["ticker"].upper() for l in links if is_us(l["ticker"])}):
        if not any(l["ticker"].upper() == t and _kind(l.get("doc")) == "_governance" for l in links):
            links.append({"ticker": t, "doc": "proxy statement"})
    results = []
    for i, link in enumerate(links, 1):
        r = fetch_one(link)
        results.append(r)
        print(f"{i:>3}/{len(links)} {r['ticker']:<12} {r['status']}")
    write_manifest(results)
    ok = sum(1 for r in results if r["status"].startswith("OK"))
    print(f"\n{ok} of {len(results)} reports downloaded. Details: {MANIFEST.relative_to(HERE)}")


if __name__ == "__main__":
    main(sys.argv)
