# Plan: find the silent bottleneck

**We hunt a product that several customers are crying for, while its maker says nothing.**

The plan only finds the bottleneck. Whether to buy is a separate decision.
Everything is done by searching and reading what is published.

## One order, one result
"Run the plan for X" is the whole order. Follow every trail to its end without asking and without handing a trail back.
The answer is finished: the companies (several are fine), best first, or "nothing found", each with the reason.
Trails that end without a name go into the notes.

## Steps

**1. Collect the crying.** Nobody picks the product or the industry, the sources name it:
- surveys across all industries: US ISM (goods in short supply), ifo (industries short of material), SEMI (electronics);
- searches for the complaint only ("can't get", "production stopped, part missing"), without any product or industry,
  in English, German, Chinese, Japanese and Korean.

Follow what is new or rising compared with the month before. Last three months only. Skip what everyone already writes about.

**2. Find who makes X,** and search each maker by name. What does it say about deliveries?

| The maker says | Then |
|---|---|
| "We can deliver" | cross it out |
| "We can't get Y" | go to step 2 with Y |
| "We can't make more" | bottleneck found, but a talking one |
| nothing | **candidate: go to step 3** |

**Is X the maker's main product?** Check this first, before any further search: at least about half of its sales.
- Yes: keep going.
- No: drop the company, but follow the chain. Its supplier may be a small company that makes only the missing part.
- Not published: say so and give the best estimate with its source.
- Not listed on a stock exchange: note it, and follow the chain.

**3. Ask the neighbours of the silent maker.** Search its customers, competitors and own suppliers by name.
- Are at least two customers crying, independently of each other?
- Why can't it deliver?
  - can't make more: **this is the one**
  - misses a part itself: go to step 2 with that part
  - accident, recall, strike: drop it, it passes
- Has a customer paid in advance, invested or lent money there? That supports it.

**4. If nobody names the maker or the part,** use the network: what goes into the product, and who makes each part?
Cross out every maker that can deliver. Look at who is left.

**5. Name the result.** Only companies whose main product is the scarce one. One maker, or "one of these", with the reason and the sources for each. Never a guess.
If the reason it can't deliver stays unknown, say so.

## After each run

- Notes in `runs/<date>.md`: every chain, where it ended and why.
- New links go into the network, so nothing is looked up twice.
- Every part the run looked at: one row in `parts.csv` with its decision code (codes in `CHECK.md`).
- Every bottleneck the run claims (decision `candidate` or `real_no_company`): one row in `claims.csv`. For `candidate` with the company,
  ticker, closing price, currency, its date, and URTH's closing price that day; for `real_no_company` the company columns stay empty.
  `CHECK.md` checks the bottleneck and the company claim every month.
- Only codes and values in these tables; explanations stay in the notes.
- Silent makers stay on a list and are searched again in the next run.

## Silent points to look at first (from the third run, 20 Dec 2026)
1. Ceramic housings for crystal timing parts: is a second crystal maker waiting? How long?
2. Zinc selenide optics for CO2 lasers: who is late, and why?
3. The bought-in parts of VAT's vacuum valves: which one is short?
4. Precision motors and drivers from Japan: which maker?
5. Cover glass for satellites: is anyone really waiting?
