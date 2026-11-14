# Buffett-style screener for European, US and Hong Kong stocks

## Setup (once)
    pip install yfinance pandas

## Every week
    python screener.py run          # all markets together
    python screener.py run europe   # only Europe
    python screener.py run us       # only US (Nasdaq, NYSE, NYSE American; no over-the-counter stocks)
    python screener.py run hk       # only Hong Kong

The first run downloads annual reports for several hundred companies and can take an hour or more (the US alone has many). Start with one market if you are in a hurry.
After that, reports are cached for 30 days, so weekly runs take a few minutes.
The result opens as `reports/screen_<market>_<date>.html`. Companies marked **NEW** weren't on any earlier list.

## Rejecting a company
    python screener.py reject KRN.DE "cyclical, depends on one customer"

It never shows up again. `python screener.py rejected` lists what you've rejected,
and `python screener.py unreject KRN.DE` undoes it.
Your rejections are kept in `rejected.csv`, so keep that file next to the script.

## What a company must pass (all of these)
| Test | Default | Why |
|---|---|---|
| Return on equity, average | ≥ 15 % | Buffett's main test: profit on shareholders' money |
| Return on equity in its worst year | ≥ 10 % | not just one lucky year |
| Return on equity, average | ≤ 100 % | higher is almost always bad data or a tiny equity base |
| Operating margin | never a loss, swings ≤ 6 points | stable, predictable business |
| Free cash flow | positive every year, ≥ 70 % of profit | profits are real cash |
| Capex ÷ depreciation | ≤ 1.5 | doesn't need heavy spending to keep going |
| Net debt ÷ EBITDA | ≤ 1 | debt minus cash at most one year of operating profit |
| Total debt ÷ equity | ≤ 0.5 | high returns must not come from borrowed money |
| New shares | ≤ 2 % a year | no dilution |
| Sales | not shrinking | |

Return on equity = net profit ÷ shareholders' equity. Debt can pump this number up, which is why
the two debt rules sit beside it: a company only passes with a high return AND little debt.
Companies with zero or negative equity (usually from buybacks paid with debt) are left out.
The same company quoted on several exchanges (e.g. Frankfurt, Vienna, Cboe) is shown only once,
under its most-traded listing, and rejecting one listing blocks all of them.

Banks, insurers and real estate are left out, because these returns mean little for them.
Survivors are ranked by return on equity. FCF yield (last year's free cash flow ÷ market value)
shows roughly how cheap each one is. It converts currencies where needed (for example a Chinese company that reports in yuan but trades in dollars or Hong Kong dollars).

You can change any of these limits at the top of `screener.py`, and the countries too (`MARKETS`). One reject list covers all markets.

## Limits
- Free Yahoo data covers only about 4 years of annual reports, not 10, and is sometimes
  wrong or missing for small companies. Treat the list as a place to start reading, not a verdict.
- It finds good economics. It can't judge the moat or management, so that's your job.
