# Plan: find the silent bottleneck

**We hunt a product that several customers are crying for, while its maker says nothing.**

The plan only finds the bottleneck. Whether to buy is a separate decision.
Everything is done by searching and reading what is published.

## Steps

**1. Collect the crying.** About 10 fresh complaints "we can't get X", from people who need X.
Any industry, last three months, in English, German, Chinese, Japanese and Korean. At most three from chips and AI.

**2. Find who makes X,** and search each maker by name. What does it say about deliveries?

| The maker says | Then |
|---|---|
| "We can deliver" | cross it out |
| "We can't get Y" | go to step 2 with Y |
| "We can't make more" | bottleneck found, but a talking one |
| nothing | **candidate: go to step 3** |

**3. Ask the neighbours of the silent maker.** Search its customers, competitors and own suppliers by name.
- Are at least two customers crying, independently of each other?
- Why can't it deliver?
  - can't make more: **this is the one**
  - misses a part itself: go to step 2 with that part
  - accident, recall, strike: drop it, it passes
- Has a customer paid in advance, invested or lent money there? That supports it.

**4. If nobody names the maker or the part,** use the network: what goes into the product, and who makes each part?
Cross out every maker that can deliver. Look at who is left.

**5. Name the result.** One maker, or "one of these", with the reason and the sources for each. Never a guess.
If the reason it can't deliver stays unknown, say so.

## After each run

- Notes in `runs/<date>.md`: every chain, where it ended and why.
- New links go into the network, so nothing is looked up twice.
- Silent makers stay on a list and are searched again in the next run.

## Silent points to look at first (from 20 Dec 2026)

1. The Japanese core part for laser machines: 40 months' wait, part and maker not named.
2. Vacuum valves for chip machines: 16 to 18 months' wait.
3. Insulators for transformer bushings.
