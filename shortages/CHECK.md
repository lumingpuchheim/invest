# The check: were we right, and what did we miss?

Once a week (Monday), takes no input. The check only writes numbers and codes into tables; `score.py` turns them into verdicts and charts
(`score.html`). Nobody reads the notes in `runs/` for the check.

## The tables
| File | One row per | Written by |
|---|---|---|
| `parts.csv` | part a run looked at, with its decision | each run |
| `claims.csv` | part we call a bottleneck; company filled = we say it lives from the part, empty = no listed company does | each run |
| `verdicts.csv` | claim and weekly check | the check |
| `misses.csv` | new big shortage | the check |

Codes in `parts.csv` decision: `candidate` (bottleneck with a company to buy), `real_no_company` (bottleneck, no listed company lives from it),
`known` (real, but already big news or the maker says so openly), `dropped_not_main`, `dropped_company` (company fails for another reason),
`dropped_no_shortage`, `dropped_no_complaint`, `open` (trail ended undecided), `not_followed`.

**Control, once per check, before anything else:** search a bottleneck everybody knows at that time the same way.
If it finds nothing, the search isn't working: write no rows.

**Counting news sites:** only well-known general, business or technology press that calls the part scarce or a bottleneck.
Open or date-check each article. Not counted: blogs, stock tips, market research sellers, trade press. Never guess a number.

# Part A: our claims
For every row of `claims.csv`, add one row to `verdicts.csv` (checked_on, claim_id, then only the columns below):

- **Bottleneck, every row**: search <part> shortage Reuters Bloomberg Nikkei, also in the language that fits (Chinese, Japanese, Korean, German).
  `sites_after` = number of sites with articles dated after `claimed_on`; `sites_before` = number before it; `links`.
  Skip this search once score.py shows it final (right, known_before, not_confirmed).
- **Company filled**: `price` (closing price, adjusted for splits), `currency`, and `index_price` = the MSCI World ETF URTH in USD, same day.
- **Company empty**: only once its bottleneck is right. Read the counted articles for who makes the part:
  `maker`, `maker_ticker`, `maker_listed` (`yes` = listed on `claimed_on`, `later` = listed after it, `no`),
  `maker_share_pct` = the part's share of the maker's sales in %. Unknown: leave empty, never guess.
  Several makers: one row each.

score.py decides: bottleneck `right` (3+ after), `known_before` (3+ before), `not_confirmed` (under 3 after 12 months), else `open`.
no company: `wrong` (listed, part 50 %+), `new_listing`, `held` (not listed or under 50 %), `unclear`, `open`, or `not_tested` while the bottleneck isn't right.
company: share price change against URTH since the start (currencies not converted).

# Part B: what did we miss?
1. Search: shortage bottleneck supply <month year> Reuters Bloomberg Financial Times; then the same once per industry in `parts.csv`.
   A shortage counts with three or more sites.
2. Skip products already in `misses.csv`.
3. Big news already before 20 Dec 2026: `result` = `old_news`. It never counts.
4. Look the product up in `parts.csv` (by part name, also parent parts) and write a row in `misses.csv`:

| result | when |
|---|---|
| `found` | in `claims.csv` with a claimed_on before it became big news |
| `found_no_company` | in `parts.csv` as `dropped_not_main` |
| `3` | in `parts.csv` with another decision (seen, but dropped or stopped) |
| `2` | not in `parts.csv`, its industry is (industry = the big one: a tank part is defence), and a complaint was published before that run |
| `1a` | industry not in `parts.csv` (or not since the first complaint), but a survey or complaint had named it |
| `1b` | industry not in `parts.csv`, the surveys never named it, but other complaints existed |
| `not_knowable` | no complaint found from before it became big news |
| `unclear` | the dates can't be settled |

Also write `part_id` (if found), `sites`, `big_news_date`, `first_complaint_date`, `first_complaint_link`, `first_complaint_language`, `links`.
The first complaint: search the product by name, keep only articles dated before it became big news. Never guess a level.
With fewer than five misses on one level, propose no change to the plan. Never change the plan yourself.

# After the check
Run `python score.py`. It writes `score.html` (open it with a double click) and prints the score.

# What the check can't see
- Shortages that never reach the big news.
- Old complaints are hard to find, so some real misses look `not_knowable`.
- Price changes are in each stock's own currency.

# Tried
- 20 Dec 2026, part A: glass cloth (control) found by Nikkei Asia, Tom's Hardware, Macworld, BGR; ceramic housings and zinc selenide: none.
- 20 Dec 2026, part B step 1: brought up circuit boards, memory chips, car chips and explosives; in `misses.csv` as old_news.
- 21 Dec 2026: score.py tested with made-up rows (right, known_before, wrong, held, new_listing, a pick); verdicts as intended.
