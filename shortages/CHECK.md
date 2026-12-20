# The check: is the world talking about it?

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
4. Look up the share price and the change since the starting price, adjusted for splits. It doesn't decide the verdict.

**Control, once per run:** do the same search for a bottleneck everybody knows at that time. If it finds nothing,
the search isn't working: give no verdicts.

## Where the results go
- `checks.csv`: one new line per candidate and run. Old lines are never changed.
- `leads.csv`: only when the verdict is final (right or not confirmed): set status to it and fill in result_date. Nothing else is changed.
- The score so far: how many right, how many not confirmed, how many open.

## Tried on 20 Dec 2026
| Product | Well-known news sites |
|---|---|
| Glass cloth, a known bottleneck (control) | many: Nikkei Asia, Tom's Hardware, Macworld, BGR, all January 2026 |
| Ceramic housings for crystals | none from 2026 |
| Zinc selenide lenses | none |
