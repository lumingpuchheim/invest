# Buffett-style screener for European and US stocks

## How to run it

All commands run in a Command Prompt in this folder:

    cd C:\Users\user\workspace\investment

**Once:** `pip install yfinance pandas pypdf`

**1. Find good businesses by their figures (weekly)**

    python screener.py run          # all markets (Europe and US)
    python screener.py run europe   # only Europe
    python screener.py run us       # only the US

Result: `screens/screen_all_<date>_4y.html` (all markets, ~4 years of figures) and
`screens/screen_all_<date>_10y.html` (US companies on up to 10 years of SEC filings).

**2. See which of them are cheap today (any day)**

    python watch.py

Result: `screens/buy_list.html` (the companies you can buy today) and `screens/watch_<date>.html`
(every watched company with its price, buy price and fair value). To open them:

    start screens\buy_list.html
    start screens\watch_2026-12-10.html      (use today's date)

**3. Ask Claude about a business (optional, advice only)**

    python deep_check.py PDD            # ask about one company (shows the earlier answer if there is one)
    python deep_check.py PDD --again    # ask again
    python watch.py --deep 20           # the watch, plus 20 new checks for companies not yet asked
                                        # (or double-click run_deep_check.cmd)

Claude's answer is in `elimination/deep/<TICKER>.md`; its verdict and reason appear as a note on the buy list.
It never removes a company from the buy list: the numbers decide, the language model only advises.
Needs Claude Code installed and signed in (`claude`, then `/login`).

**Other commands**

    python watch.py add KO "note"                 # watch a company the screener doesn't list
    python watch.py remove KO                     # stop watching it
    python screener.py reject KRN.DE "reason"     # never show this company again
    python screener.py rejected                   # list what you've rejected
    python screener.py unreject KRN.DE            # undo a rejection
    unschedule_watch.cmd                          # remove the scheduled daily runs (double-click)

## What is where

    screener.py              finds good businesses by their figures (weekly)
    watch.py                 today's prices, buy prices and the buy list
    deep_check.py            asks Claude about one business (advice only)
    run_deep_check.cmd       double-click: the watch with 20 new business checks
    screens/                 results: screener overviews, watch pages, buy_list.html
    elimination/deep/        Claude's answers (<TICKER>.md) and their register (checks.csv)
    elimination/verdicts.csv the old elimination check's verdicts (eliminated companies stay hidden)
    data/                    the screener's own files: cache, your rejections, your watch additions
    validation/              old blind tests of the elimination method

## The screener: what a company must pass

Hong Kong companies (listed in Hong Kong, or based there) are never shown, in the screener or the watch
(`EXCLUDED_COUNTRIES` / `EXCLUDED_SUFFIXES` in `screener.py`). The first run downloads the annual figures
of about 5,000 companies and takes a few hours; after that each company's figures are kept in `data/cache/`
until its next annual report is due, so weekly runs take minutes. Both overview pages are ranked by
average return; click a column header to sort. Companies marked **NEW** weren't on any earlier list.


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


## The price watch: how the buy price is worked out

For each company, from what it has really earned in cash, no forecasts:

1. average free cash flow (up to 10 years for US companies, about 4 for the others);
2. its value if you want 10 % a year and it grows at its sales growth, but at most 3 % a year
   (about 14.7 x the average cash): the sum of all future cash flows, each shrunk for waiting;
3. plus spare cash minus debt (where Claude's business check exists: the shareholders' own spare
   cash it found, so customer money doesn't count);
4. buy price = that value minus a 30 % margin of safety. In P/E terms that's roughly buying at 9-10 times profit.

The numbers are at the top of `watch.py` (`WANTED_RETURN`, `MAX_GROWTH`, `MARGIN_OF_SAFETY`, `CLOSE_WITHIN`).
Great companies are rarely this cheap, so expect a short buy list most days. A price usually falls for a
reason, so read the latest report and news before buying.


## The old elimination check (no longer used)

Before the price watch, an AI agent read each company's annual report and judged its language
(`elimination/method/`, `elimination/runs/`, `fetch_reports.py`). Its verdicts in `elimination/verdicts.csv`
still hide companies it eliminated from the screener and the watch. `python screener.py recheck TICKER "reason"`
sends a company back.

## Limits
- Free Yahoo data covers only about 4 years of annual reports outside the US, and is sometimes
  wrong or missing for small companies. Treat the lists as a place to start reading, not a verdict.
- The programs find good economics and good prices. Whether a business will stay good is your judgment.

## Known issues

- **Growing customer money inflates the cash flow (watch).** For companies that hold customers' money
  (payment firms like Wise, platforms like PDD, contractors, travel agencies), the yearly growth of those
  balances counts as operating cash flow. Free cash flow can then be many times the profit (Wise: about
  $7.5bn against $0.5bn profit in 2026), and the watch's buy price comes out far too high. It lasts only as
  long as the customer base keeps growing, and nobody knows for how long. Treat a very low price/buy-price
  ratio for such companies with suspicion. (The deep check's spare-cash figure corrects the cash pile,
  not this yearly inflow.)
