# The check: were we right, and what did we miss?

Two parts, both once a month.
Every line of leads.csv makes two claims: the part is a bottleneck, and either "this company lives from it" (company_claim "named")
or "no listed company lives from it" (company_claim "none listed found"). Both can be proven wrong.
- **Part A, false alarms:** start from our list, look in the news.
- **Part B, misses:** start from the news, look in our list.

# Part A: is the world talking about our predictions?

One check for every prediction we ever made. It takes no input: it reads leads.csv and checks every line with status "candidate".
Runs by itself once a month. By hand: write "check the candidates".

**The rule:** a real bottleneck is all over the news some months later. So search the news for each product.

## For each candidate
1. Search the web for: <missing part> shortage Reuters Bloomberg Nikkei. Also in Chinese, Japanese, Korean or German, whichever fits the product.
2. Count the different well-known news sites (general, business or technology press) that call the product scarce or a bottleneck,
   in articles written after the date in `logged_on`. Open or date-check each one.
   Not counted: blogs, stock tips, market research sellers, trade press. If all go back to one report, say so.
3. Verdict:
   - three or more sites: **right**
   - one or two: **undecided**, check again next month
   - none: **not yet**, check again next month
   - still fewer than three 12 months after `logged_on`: **not confirmed**. That doesn't prove there was no shortage.
   - the articles show three or more sites already called it scarce before `logged_on`: **known before**. Final; counts neither right nor wrong.
4. Only if there is a company: look up the share price and the change since the starting price, adjusted for splits. It doesn't decide the verdict.
5. **Company verdict**, only for company_claim "none listed found", and only once the verdict is right.
   Read the articles counted in step 2 for who makes the part. For each maker named:
   - listed on a stock market on `logged_on`, the part about half of its sales or more, and searchable by name then: **wrong: <maker>**.
     We missed a company we could have bought (like a level 2 miss in part B).
   - listed only after `logged_on`: **new listing: <maker>**. Not our mistake, but a fresh chance: say so in the report.
   - not listed, or the part is a small share of its sales: **held**.
   - share of sales can't be found: **unclear**. Never guess.
   - no maker named: **open**, look again next month; 12 months after `logged_on`: **open, no maker named**.

**Control, once per run, for both parts:** do the same search for a bottleneck everybody knows at that time. If it finds nothing,
the search isn't working: give no verdicts.

## Where the results of part A go
- `checks.csv`: one new line per candidate and run. Old lines are never changed.
- `checks.csv`: the company verdict goes in the column company_verdict.
- `leads.csv`: only when the verdict is final (right, not confirmed or known before): set status to it and fill in result_date.
  For company_claim "none listed found": fill in company_result once the company verdict is final (wrong, new listing, held, or open, no maker named). Nothing else is changed.
- The score so far, two separate counts:
  bottleneck: right, not confirmed, known before, open;
  no company: held, wrong, new listing, unclear, open.

## Tried on 20 Dec 2026
| Product | Well-known news sites |
|---|---|
| Glass cloth, a known bottleneck (control) | many: Nikkei Asia, Tom's Hardware, Macworld, BGR, all January 2026 |
| Ceramic housings for crystals | none from 2026 |
| Zinc selenide lenses | none |

# Part B: what did we miss?

## Steps
1. **Collect the shortages in the big news now.** Search: shortage bottleneck supply <month year> Reuters Bloomberg Financial Times.
   Then once for every industry that has a run in `runs/`: <industry> shortage bottleneck <month year> Reuters Bloomberg Financial Times.
   A shortage counts when three or more well-known news sites call the product scarce (same rule as in part A).
2. **Skip what is already in `misses.csv`,** also the lines marked "old news".
3. **Was it big news before 20 Dec 2026?** Then we could not be first: write it down as "old news". It never counts.
4. **Look in our notes:** `leads.csv`, `runs/`, `network/`. Then give it one of the verdicts below.

## The levels
Industry = the big one, so a tank part belongs to defence.

| Level | What happened | Verdict |
|---|---|---|
| - | It was a candidate before it became big news | **found** |
| 1a | Industry not searched (or not since the first complaint), although a survey or complaint had already named it | **miss: too slow** |
| 1b | Industry not searched, and the surveys of step 1 of the plan never named it, but other published complaints existed | **miss: blind starting point** |
| 2 | Industry searched, a complaint was published before that run, but the part isn't in our notes | **miss: overlooked** |
| 3 | The part is in our notes, but we dropped it or stopped there | **miss: judged wrong** |
| - | No survey and no complaint found from before it became big news | **not knowable** |

To decide, look for the **first complaint**: search the product by name and keep only articles dated before it became big news.
Write its date, link and language: it shows which source we should have read.
If the date can't be settled, write "unclear". Never guess a level.

Level 3 has one exception: dropped only because the company doesn't live from the product (our main product rule).
Then the bottleneck was found. Verdict "found, no company".

## Where the results of part B go
- `misses.csv`: one line per shortage, only once. Old lines are never changed.
- The score, each level separately: found, 1a, 1b, 2, 3, not knowable, unclear. Never one total number, because each level needs a different repair:
  1a run more often or in another order; 1b add a starting source; 2 more sources, languages, depth; 3 loosen a rule.
- With fewer than five misses on a level, propose no change to the plan. Never change the plan yourself.

## What part B can't see
- Shortages that never reach the big news.
- Old complaints are hard to find, so some real misses will look "not knowable".

## Tried on 20 Dec 2026
Step 1 works: it brought up circuit boards, memory chips, car chips and explosives. They are in `misses.csv` as old news.
Finding the first complaint has not been tried yet.
