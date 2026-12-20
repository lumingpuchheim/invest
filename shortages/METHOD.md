# Finding shortages early: new method (draft, 20 Dec 2026)

Status: design only, steps 1 to 4. Not tested. The alarm rule is not fixed yet. The old weekly task is paused.

## 1. Why the earlier attempts failed

- Fixed release dates: you had to know the branch already.
- One company's sales jump: the report was already out.
- Searching for complaints: the search engine shows what many people already read.
- One or two steps deep: there was no rule for where a chain ends.
- Forums and tenders: old posts, pages that don't open.

**Common cause: each one needed somebody to notice the shortage and write about it.** By then it is known.

## 2. The method: prices first, words last

When something is short, buyers pay more for it and don't get more of it. That shows in official records that
cover thousands of products every month, whether anyone finds them interesting or not.

**What is watched (all products, no choice of branch)**

| Source | What it shows | Delay | Checked 20 Dec 2026 |
|---|---|---|---|
| US producer prices (BLS, commodity series) | what makers get for their product; over 4,000 indexes | about 2 weeks after the month | description read, data not loaded |
| Japanese exports, 9-digit products | value and quantity, so price per kg | about 4 weeks | release calendar read, data not loaded |
| EU trade, detailed product codes (Eurostat Comext) | value and quantity, so price per kg | not checked | guide read, data not loaded |

**How often:** once a month, after the US prices come out. Weekly makes no sense, the data is monthly.

**What raises an alarm:** a product's price rises much faster than (a) its own past and (b) similar products,
for several months. Where there is a quantity, the quantity must not rise along with it.

**How the chain is followed:** look at the prices of what goes INTO the product.
- An input is rising just as fast: the cause is deeper. Go there and repeat.
- No input is rising: stop. **The bottleneck is the deepest product whose price rises while its own inputs don't.**
  That is also where the extra profit stays.

**Only then words:** search that product by name, in its makers' languages. Why is it rising: shortage, tariff, tax,
accident, one big order? Who makes it, and are they building more? Text explains an alarm, it never raises one.

**Too late if:** the maker's stock has already run up, or new capacity arrives within about a year.
**Then the usual rules:** listed, tradable in Europe, worth its price without the shortage.

## 3. What it will miss

- **Narrow high-tech materials.** T-glass or indium phosphide sit inside broad product groups and disappear in the average.
  So it would probably have missed exactly the AI examples we started with.
- Shortages where makers let customers wait instead of raising prices. Waiting time then moves first.
- Products under long contracts: the price moves late.
- Makers that are private, or where the product is a small part of the business.

How we would notice: once a year, list the shortages that became famous and check which ones never raised an alarm.

## 4. Attack on this method

1. **It is not "first".** A price rise in January is visible in mid-February. Waiting three months to be sure means April,
   just before the first-quarter reports. It can only be early for the quarters after that, if the shortage lasts.
2. **The data is public** and professionals have it. For copper, steel or chemicals there is surely no edge.
   If there is one, it is in dull manufactured products.
3. **Many false alarms.** With 4,000 products, a rule that is wrong 2 % of the time gives 80 false alarms a month.
   Tariffs alone will cause many.
4. **Price per kg is not a price.** If buyers switch to a better version, it rises without any shortage.
   US producer prices don't have this problem to the same degree, so they come first and trade data only confirms.
5. **An alarm can mark the top.** Polysilicon was dearest just before it collapsed.
6. **From product to company is still judgement,** and that is where mistakes will creep in.

**Verdict:** points 1 and 3 could kill it. It doesn't deliver "know it before everyone". It might deliver
"notice dull, long shortages that few people follow". Whether that is worth money is unknown.

**Why it is still better than the old one: it can be proven wrong quickly.** The records go back many years for
thousands of products. A fixed rule can be run over all of them by a program, every alarm counted, good or bad.
Nobody's memory of famous cases can influence the result, unlike a test on six cases picked by hand.

## Next, only after Ming agrees

5. Fix the alarm rule and the pass mark in writing, commit.
6. Run it over the old US prices. First question: after an alarm, does the price stay high for another year more often than
   for similar products without an alarm? If not, stop. Only if yes: did the makers' stocks follow?

The data sites are blocked from Claude's own workspaces, so the test would be a script here, started by a double-click
like `run_deep_check.cmd`.

Sources: https://download.bls.gov/pub/time.series/wp/wp.txt ,
https://www.customs.go.jp/toukei/calendar/calend_e.htm ,
https://ec.europa.eu/eurostat/web/user-guides/data-browser/api-data-access/api-getting-started/comext-database ,
https://www.bls.gov/mxp/data/unit-values-import-export-price-indexes.pdf (why price per kg misleads)
