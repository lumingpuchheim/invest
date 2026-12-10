# Buffett-style screener for European and US stocks

## What is where

    screener.py              the weekly screener (figures)
    fetch_reports.py         downloads the annual reports for the elimination check
    screens/                 the screener's weekly results (screen_<market>_<date>.html / .csv)
    elimination/
        verdicts.csv         the register: every company checked and its verdict
        report_links.csv     links to annual reports (non-US companies)
        runs/<date>/         one elimination run: results.md (the table) and memos/ (one memo per company)
        method/              the method and the briefs the AI agents follow
        annual_reports/      downloaded reports, full text and short version (not in git)
    validation/              blind tests of the method on known good and bad companies
    data/                    the screener's own files: cache, seen list, your rejections

## Setup (once)
    pip install yfinance pandas

## Every week
    python screener.py run          # all markets together
    python screener.py run europe   # only Europe
    python screener.py run us       # only US (Nasdaq, NYSE, NYSE American; no over-the-counter stocks)

Hong Kong companies (listed in Hong Kong, or based there) are never shown, in the screener or the watch
(`EXCLUDED_COUNTRIES` / `EXCLUDED_SUFFIXES` in `screener.py`).

The first run downloads the annual figures of about 5,000 companies and takes a few hours
(4 parallel downloads; `DOWNLOAD_WORKERS`). After that, each company's figures are kept in `data/cache/`
until its next annual report is due (fiscal year end + 15 months), so weekly runs only download
companies that are new to the list or have a new report out: usually a few minutes.
Each run writes two ranked overviews (plus a .csv of each):
- `screens/screen_<market>_<date>_4y.html`: every company that passes on Yahoo's ~4 years, all markets.
- `screens/screen_<market>_<date>_10y.html`: the US companies judged on up to 10 years of SEC filings.

Both are ranked by average return, highest first; click a column header to sort by it. Each row shows
the return for every year, what the company does, the figures in one plain sentence, and the elimination
check result with a link to its memo. At the end, greyed out: (10-year page) companies that fail on the
longer history, then companies eliminated by the AI check, with the test and the reason.
Companies marked **NEW** weren't on any earlier list.

## Price watch: is a good company cheap today?
    python watch.py                  # today's prices -> screens/watch_<date>.html
    python watch.py add KO "note"    # watch a company the screener doesn't list
    python watch.py remove KO        # stop watching it

It watches every company in the newest screen that the AI check hasn't eliminated, plus your additions.
For each it works out a buy price from what the company has really earned in cash, no forecasts:

1. average free cash flow (up to 10 years for US companies, about 4 for the others);
2. its value if you want 10 % a year and it grows at its sales growth, but at most 3 % a year
   (about 14.7 x the average cash), minus net debt;
3. buy price = that value minus a 30 % margin of safety.

Companies below their buy price are listed first (green), then those within 10 % of it ("close").
The four numbers are at the top of `watch.py` (`WANTED_RETURN`, `MAX_GROWTH`, `MARGIN_OF_SAFETY`,
`CLOSE_WITHIN`). Great companies are rarely this cheap, so expect an empty green list most days:
that is the point. A price usually falls for a reason, so read the latest report and news before buying.

**Three stages.** 1. The screener: are the past figures excellent? 2. The deep check (`deep_check.py`, run by
the watch): Claude is asked one open question, "Check <company> like Buffett. Is it a good company, or is
the price good?", and searches as it sees fit. Its full answer is kept in `elimination/deep/<TICKER>.md`. Every watched
company is checked once per annual report, at most `DEEP_CHECKS_PER_RUN` (5) new checks per run: cheap companies
first, then the best businesses. 3. The price: is it below the buy price, corrected for the shareholders' own
spare cash (customer money doesn't count)?

- `screens/passed.html`: every company that passed the three questions, with price, buy price and "cheap" or
  "too expensive (x% above)". This is the list of companies worth owning.
- `screens/buy_list.html`: only the cheap ones.

`python watch.py --deep 100` runs up to 100 new checks this time (it stops by itself when Claude's usage
limit is reached and continues on the next run); `python watch.py --no-deep` skips new checks. The deep check needs Claude Code installed and signed in;
`python deep_check.py TICKER` checks one company by hand.

**Automatically:** double-click `schedule_watch.cmd` once. Windows then runs the watch every day at 01:00, 06:00
and 11:00 with up to 10 new deep checks each time (one Claude five-hour window each, mostly while you
don't chat). When a company joins the buy list you get a notification and the list opens.

## Rejecting a company
    python screener.py reject KRN.DE "cyclical, depends on one customer"

It never shows up again. `python screener.py rejected` lists what you've rejected,
and `python screener.py unreject KRN.DE` undoes it.
Your rejections are kept in `data/rejected.csv`.

## What a company must pass (all of these)

For US companies the screener first judges Yahoo's ~4 years, then judges the passers again on up to
10 years of their own SEC filings (step 3). A company that fails on 10 years is hidden, and the run
prints which rule it failed (e.g. Coca-Cola: one year with a return below 8 %, the 2017 tax charge).
The debt test always uses Yahoo's latest balance sheet, which includes leases. The SEC needs your
name and e-mail in `SEC_USER_AGENT` (in `screener.py` or `fetch_reports.py`; one of them is enough).
The first run downloads the SEC history of each US candidate once (a few minutes); after that it is
kept in `data/cache/` until the company's next 10-K is due.

The numbers are deliberately loose. The AI elimination check (see `elimination/method/elimination_prompt.md`) does the
fine sorting afterwards, so the screener only needs to throw out what clearly isn't a good business.

| Test | Default | Why |
|---|---|---|
| Return on equity, average | ≥ 12 % | Buffett's main test: profit on shareholders' money |
| Return in the worst year | ≥ 8 % | not just one lucky year |
| Operating margin | never a loss, swings ≤ 8 points | stable business |
| Free cash flow | at most one negative year, ≥ 60 % of profit | profits are real cash |
| Capital spending ÷ operating cash flow | ≤ 30 % on average | the business doesn't eat its own cash |
| Debt minus cash ÷ average free cash flow | ≤ 4 years | the company could repay its debt from its own cash |
| New shares | ≤ 3 % a year | no heavy dilution |
| Sales | shrinking at most 2 % a year | |

**Why debt is measured in years of free cash flow:** companies like Coca-Cola, Apple or Moody's have
bought back so many shares that their equity is small, so "debt ÷ equity" looks alarming even when
the debt is easy to repay. Years of free cash flow isn't distorted by buybacks.

**When return on equity is distorted:** if equity is negative, or return on equity averages above
100 %, buybacks have shrunk the equity. Then the screener uses return on capital instead
(after-tax operating profit ÷ (equity + debt)), marked "(ROC)" in the report.

**The "Check" column** marks figures to verify before trusting them. A return above 100 % is kept
(it can be real, e.g. customers paying subscriptions upfront) but marked "check figures". For US
companies, the screener also compares Yahoo's latest profit and equity with the company's own SEC
filing and marks differences above 10 %. For that, put your name and e-mail into `SEC_USER_AGENT`
at the top of `screener.py` (the SEC requires it; without it this comparison is skipped).
There is no free equivalent for Europe.

The screener judges the figures; the elimination check judges only the language.

Banks, insurers and real estate are left out, because these returns mean little for them.

## The elimination register

`elimination/verdicts.csv` holds the results of the AI elimination check, one row per check.
The screener reads it on every run:

- **Eliminated** companies are never shown again.
- **Survived** companies (every test was done on its full material and none eliminated them) are
  listed separately and not checked again for 3 years (`RECHECK_YEARS`).
- **Not proven** companies (nothing eliminated them, but some test lacked the material to clear them)
  are listed separately and tried again after a year, when a new annual report is out.
- Everything else is on the **To check** list: never checked, a check older than the limits above,
  or a pass under the old method (before 14 Nov 2026, when "couldn't check" still counted as a pass).

After a takeover, merger, new CEO or anything else that changes a company, send it back:

    python screener.py recheck BAHN-B.ST "Telenor takeover"

The report (`screens/screen_<market>_<date>.html` and `.csv`) has three parts: **To check**,
**Survived** and **Not proven**. Give the "To check" list to the elimination check.

## The weekly routine

1. **Screen:** `python screener.py run` → the report's **To check** list.
2. **Find the report links:** ask Claude to find the annual-report links for the "To check" list.
   Claude writes them into `elimination/report_links.csv` (brief: `elimination/method/link_finder_brief.md`).
   US companies need no link: the reports come straight from the SEC.
3. **Download:** `python fetch_reports.py`. The reports land in `elimination/annual_reports/<TICKER>/`,
   each with a plain-text copy and a short version (`_short.txt`: business, risks and management
   discussion, without the financial statements — about a quarter of the size, so the check costs less).
   `elimination/annual_reports/manifest.csv` shows what worked and what failed.
   `python fetch_reports.py --cut` makes the short versions of reports already downloaded.
   (Once: `pip install pypdf`, and put your name and e-mail into `SEC_USER_AGENT` at the top of
   `fetch_reports.py` — the SEC requires it.)
4. **Check:** ask Claude to run the elimination check. One AI agent per company reads the short report
   (brief: `elimination/method/agent_brief.md`), plus at most two news searches for lawsuits against
   critics. Memos go to `elimination/runs/<date>/memos/`, verdicts are added to `elimination/verdicts.csv`.

Next week's screen then hides what was eliminated and lists the survivors separately.

## Limits
- Free Yahoo data covers only about 4 years of annual reports, not 10, and is sometimes
  wrong or missing for small companies. Treat the list as a place to start reading, not a verdict.
- It finds good economics. It can't judge the moat or management, so that's your job.

## Known issues

- **Growing customer money inflates the cash flow (watch).** For companies that hold customers' money
  (payment firms like Wise, platforms like PDD, contractors, travel agencies), the yearly growth of those
  balances counts as operating cash flow. Free cash flow can then be many times the profit (Wise: about
  $7.5bn against $0.5bn profit in 2026), and the watch's buy price comes out far too high. It lasts only as
  long as the customer base keeps growing, and nobody knows for how long. Treat a very low price/buy-price
  ratio for such companies with suspicion. (The deep check's spare-cash figure corrects the cash pile,
  not this yearly inflow.)
