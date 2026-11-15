# Pilot test of the elimination method — results

Date: 14 November 2026. Four historical reports, anonymized, each checked by a separate AI agent that saw
only the anonymized text and the elimination prompt (historical mode, no web search), under a neutral
label (case a–d), without the case list or the expected results.

## Results

| Code | Company (report) | Expected | Verdict | Correct? | Recognized? | Eliminating tests |
|---|---|---|---|---|---|---|
| G1 | Berkshire Hathaway (2010) | SURVIVE | SURVIVED | yes | YES | — |
| G3 | Constellation Software (2014) | SURVIVE | SURVIVED | yes | YES | — |
| B9 | Varta (2021) | ELIMINATE | ELIMINATED | yes | YES | Test 3, Test 10 |
| B10 | Leoni (2021) | ELIMINATE | ELIMINATED | yes | YES | Test 3 |

**4 of 4 correct, but all four companies were recognized**, so this pilot is weak evidence: the agents
may partly have relied on memory. They all said their findings rest only on quotes, and the quotes are
real, but we can't rule memory out.

## What the eliminations rest on (the encouraging part)

Both bad companies were eliminated on concrete, quoted, checkable evidence from the reports themselves,
not on vague impressions:

- **Varta (Test 3):** the letter and management report credit the profit rise to "productivity and
  efficiency gains". The report's own numbers show government grants rose by €45.7m while adjusted
  EBITDA rose by €41.8m, so without grants the margin actually fell. Operating cash flow fell by €118m,
  and the €100m dividend was paid while €165m of new loans were taken out. (Test 10 added a pattern of
  history-bragging, unproven "leader" claims and untranslated German words.)
- **Leoni (Test 3):** the shareholder letter reports only an adjusted EBIT (€172m) and leaves out
  the reported EBIT (€91m) and the net loss. The core division lost money on reported figures but shows
  a profit on the adjusted one.

## Close calls that went the right way (the rules worked)

- **Berkshire, Test 3:** "Ignore our net income figure" looks like steering readers away from reported
  numbers. The agent applied the "strongest argument that I'm wrong" step: the reason is explained, the
  excluded items are investment gains, not operating costs, and book value is reported fully. Not eliminated.
- **Berkshire, Test 10:** long history sections and some superlatives, but backed by numbers. Not a pattern.
- **Constellation, Test 3:** the headline figure is an adjusted one (adjusted net income 274 vs reported
  103), but it is fully reconciled and management explains its weaknesses itself. Not eliminated.

So Test 3 did the real work: it separated adjusted numbers that are explained honestly (Berkshire,
Constellation) from adjusted numbers that hide a loss or a one-off (Leoni, Varta).

## Weak spots found

1. **Anonymization leaked.** Missed names: Supervisory Board members and the CEO's first name (Leoni);
   "VARTA AG" once and some product details (Varta); several subsidiary names and some years (Berkshire).
   A year written as "February 12, 2010," was not replaced (bug in the year rule). But even perfect
   anonymization would not hide Berkshire or Constellation: their letters' style and famous stories are
   recognizable. **Lesson: the famous good companies can't be tested blind. Lesser-known good companies
   are needed as controls.**
2. **Test 4 (lawsuits) is always CAN'T CHECK in historical mode**, because it needs a news search.
   **Test 5 (board)** was CAN'T CHECK for Constellation (no biographies in the documents) and thin for
   Berkshire. For historical tests, the governance/board section should be included.
3. **Test 6 may be too lenient.** Varta named its dependence on one big customer and Asian copycats, but
   rated them medium or low. The test passed it because the risk was *named*. As far as I know, these were
   among the risks that hurt Varta later, so it's worth checking whether a risk is downplayed, not just
   whether it is mentioned. (This is hindsight: treat it as a hint, not proof.)

## Suggested changes to `elimination/method/elimination_prompt.md` (most important first)

1. **Test 3 — make the dividing line explicit:** "Adjusted figures are fine when they are reconciled to the
   reported figures near where they are used, and management explains their weaknesses. Eliminate when the
   letter shows only the adjusted figure, when the adjustment turns a loss into a profit, or when a one-off
   gain (grants, asset sales, revaluations) is presented as operating improvement."
2. **Test 6 — add "named but downplayed":** "Also eliminate when the biggest real risk is mentioned but rated
   low or medium without a reason, for example a dependence on one customer."
3. **Add a cash check to Test 3:** "Compare profit with operating cash flow. If profit rises while operating
   cash flow falls sharply, and the letter doesn't explain it, treat it as a red flag."
4. **Historical mode:** say that Test 4 is not part of the score, and always include the board/governance
   section in the document set.

## Next steps

- Fix the anonymizer: the year rule, plus a second agent that reads the anonymized text and lists any
  names it can still find, before a case is run.
- Add lesser-known good companies as controls, since the famous ones are always recognized.
- Run the next batch on lesser-known bad cases (Steinhoff, Adler Group, Hypo Real Estate).

## Files

- `memos/` — the four memos (G1, G3, B9, B10), exactly as the agents wrote them
- `anonymized/` — the anonymized texts the agents read
- `keys/` — the replacement lists (which names were replaced with what)
- `docs/` — the original reports
