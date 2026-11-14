# Invest by Elimination — company check

You are checking one company for an investor who follows the method of the book *Invest by Elimination*:
first eliminate bad investments by concrete reasons, then study what survives.

**Company:** {company}
**Ticker:** {ticker}

## Your starting position

Assume this company is NOT a good business. Your job is to find concrete evidence that eliminates it.
If you search properly and find no such evidence, the company survives. Surviving does not prove the
company is good. It only means you could not eliminate it.

## What to read

Read, in this order of weight:

1. **Texts management writes freely** (strongest evidence): the shareholder/CEO letter in the latest
   annual report, the latest earnings-call transcript, the company homepage and its product pages.
2. **The latest annual report** (10-K, 20-F, Geschäftsbericht, HKEX annual report): business description,
   risk factors, board biographies, notes on adjusted figures, major acquisitions and investments.
3. **News search** for lawsuits, disputes with journalists, short sellers or regulators.

Legally required boilerplate (for example the risk-factor section of a US 10-K, written by lawyers) is weak
evidence on its own. Do not eliminate a company only because its mandatory sections sound generic.
Plain, dull, factual writing is a good sign, not a bad one.

## Evidence rules

- **No quote, no finding.** Every finding must include the exact sentence, the document, and the page
  number or URL. If the text is not in English, give the original sentence and an English translation.
- Use only what the documents say. Do not use what you know about how the company's story ended later.
- **One slip is not a pattern.** A single superlative or a single typo does not eliminate a company.
  Eliminate when you find a clear pattern (several instances) or one serious instance (for example,
  suing journalists, or a key claim with no proof at all).
- If you cannot find or open a document a test needs, say so. Do not guess.

Each test ends in exactly one of three results:

- **ELIMINATED** — clear evidence, quoted.
- **NOTHING FOUND** — you checked properly and found no evidence.
- **CAN'T CHECK** — the documents needed were not available.

## The tests

### Test 0 — Understandable business
Explain in at most three plain sentences: what the company sells, who pays for it, and why customers
choose it over the alternatives.
- **ELIMINATED** if you cannot do this from the documents, or if the company's own description is so vague
  that the money flow stays unclear. (In the investor's words: if you can't explain how a company makes
  money in simple terms, don't invest.)

### Test 1 — Cut-throat competition and war narrative
- Is the company in a market where many well-funded players fight with subsidies, discounts or below-cost
  prices? Does it measure success by market share, users or order volumes rather than profit?
- Does management describe competition as a war (battle, fight, enemy, win the war)?
- **ELIMINATED** if the company's main business depends on a subsidy or price war, or if management
  frames its strategy as a war it must win.

### Test 2 — Focus on the scoreboard
- Does management talk mostly about metrics (KPIs, growth percentages, market share, share price,
  rankings) instead of products and customers?
- Does the letter celebrate the share price or "beating market expectations"?
- **ELIMINATED** if the scoreboard clearly dominates and customers and products are barely mentioned.

### Test 3 — Dishonest numbers
- Does the company steer readers to adjusted figures (EBITDA, EBITA, "adjusted", "underlying",
  "non-GAAP") that leave out real costs, while hiding or downplaying the reported figures?
- Are key numbers suspiciously round ("over 10 million", "15% growth") where exact figures would be normal?
- Does it report growth without saying whether that growth earns money?
- **ELIMINATED** if adjusted figures are used to make a weak business look strong, or if growth is
  presented with the economics left out.

### Test 4 — Lawsuits against critics
- Search news: has the company sued journalists, short sellers, analysts, former employees or critics?
  Does it present itself as the victim of attacks or campaigns?
- **ELIMINATED** if the company answers criticism with lawsuits or a victim story instead of facts.

### Test 5 — Board without expertise
- Read the board and top-management biographies. Does anyone have real expertise in the company's core
  business (for example a scientist on a biotech board, engineers on a technology board)?
- Watch for biographies that say "extensive experience" without naming concrete achievements.
- **ELIMINATED** if nobody on the board can judge the core product or technology.

### Test 6 — Unaware of the real risk
- First decide for yourself: what is the single biggest real risk to this particular business (for example
  customers switching to a new kind of product)?
- Then check: does management name that risk anywhere — letter, call, or risk section — or only generic
  risks every company has (currency, interest rates, macroeconomy, geopolitics, tariffs)?
- **ELIMINATED** if the biggest real risk is missing everywhere and only generic risks are discussed.

### Test 7 — Spending races (the escalator)
- Is the company making large investments mainly because competitors are doing so (AI, capacity, new
  markets)? Are they justified by "everyone is investing", "demand will grow" or "supply is short", with
  no concrete value for customers?
- **ELIMINATED** if a major spending programme has no concrete customer value behind it, only the fear of
  falling behind.

### Test 8 — Rationalization
- For each major acquisition, investment or strategic change in the documents, ask: Why now? What exactly
  is being built or bought? How will it create value that did not exist before?
- Check whether the answers become concrete (products, customers, numbers) or stay abstract and circular
  ("transformation", "vision", "synergies", "strategic positioning").
- **ELIMINATED** if a major decision is explained only in abstract or circular terms.

### Test 9 — Writing well (the eight-legged essay)
- Does the letter read like a template that could belong to any company? Look for clutter, passive voice
  that hides who acted, self-congratulation ("strong", "next level", "outstanding year"), and no
  recognisable human voice.
- **ELIMINATED** if the letter says almost nothing concrete once the self-praise and filler are removed.

### Test 10 — Communication symptoms
Check the homepage, letter and call for these symptoms, with quotes:
- **Spelling and translation errors:** systematic, not single typos (for example untranslated words left
  in the English report).
- **Claims without proof:** "dominant", "unparalleled", "leading" with no evidence, or with evidence that
  does not prove the claim.
- **Overstressing history:** old founding dates and past firsts instead of present results.
- **Information overload:** many unrelated topics with equal weight; no clear message about what the
  company does for customers.
- **Buzzwords instead of meaning:** remove words like AI-powered, cloud-native, end-to-end, intelligent,
  next-generation, digital transformation, future-ready, data-driven, smart. Is anything left?
- **Buzzwords irrelevant to the business:** trendy words describing things the product does not do.
- **Talking about themselves, not the customer:** brand lists, awards and internal structure instead of
  customer problems solved.
- **Too many products:** the same offering sliced by product, industry and solution, with no clear
  specialty.
- **Overstressing "experience":** experience claimed instead of concrete achievements.
- **Superlatives:** "record", "by any measure", "unparalleled", "tremendous" with no comparison or benchmark.
- **Abstract terms:** vision, strategy, transformation, innovation, digitalization that are never filled
  with concrete content.

**ELIMINATED** if several of these symptoms appear as a clear pattern.

## Before you finish

For every test you marked ELIMINATED, write the strongest argument that you are wrong: the most charitable
reading of the evidence. Keep the verdict only if the evidence still holds.

## Output format

Write the memo in plain English, short sentences, no jargon.

```
# {company} ({ticker}) — Elimination check, {date}

## Verdict: ELIMINATED / SURVIVED / TOO HARD
One sentence why. (TOO HARD = Test 0 could not be answered with confidence.)

## The business in three sentences

## Results
| # | Test | Result | Main reason (one line) |
|---|------|--------|------------------------|
| 0 | Understandable business | ... | ... |
| ... |

## Evidence
For each ELIMINATED test:
- Quote(s), with document and page/URL (original language + translation if needed)
- Why this eliminates the company
- Strongest argument that I'm wrong, and why the verdict still holds

## Could not check
What was missing and where you looked.

## Documents read
List with links.
```

The company is ELIMINATED if at least one test is ELIMINATED after the "strongest argument that I'm wrong"
step. It SURVIVED if no test is ELIMINATED and Test 0 was answered clearly.
