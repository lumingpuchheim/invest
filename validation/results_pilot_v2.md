# Pilot re-run with the corrected rules — 14 November 2026

**What changed:** a company is now cleared only by a search that was actually done. Each test names
the material it needs; a test is CLEAN only if that material was read and nothing was found.
Missing material means NOT PROVEN, never a pass. Verdicts: ELIMINATED, SURVIVED (every test clean)
or NOT PROVEN (too-hard pile). Same four anonymized reports as the first pilot, fresh blind agents.

| Code | Company (report) | Expected | Old verdict | New verdict | Why |
|---|---|---|---|---|---|
| G1 | Berkshire Hathaway (2010) | survive | SURVIVED | NOT PROVEN | Every test clean except Test 5: the report lists directors by job title only, no biographies |
| G3 | Constellation Software (2014) | survive | SURVIVED | NOT PROVEN | Every test clean except Test 5: no board biographies in the documents used |
| B9 | Varta (2021) | eliminate | ELIMINATED | ELIMINATED | Test 3 (profit rise from grants credited to efficiency; dividend paid with new loans), Test 10 |
| B10 | Leoni (2021) | eliminate | ELIMINATED | ELIMINATED | Test 3 (letter shows only adjusted profit, hides reported loss) |

Test 4 (lawsuits) needs a news search and is left out of historical verdicts.

## What this shows

- **The bad companies are still eliminated on the same evidence.** The stricter rule didn't weaken the
  elimination tests.
- **The good companies were clean on every test that had material.** They failed to clear only because
  of one gap: board biographies. That gap was in the test set, not the companies: biographies usually
  sit in a separate governance report or, in the US, the proxy statement, which the pilot didn't include.
- **The rule did exactly what it should:** a missing document kept the companies in the too-hard pile
  instead of passing them.

## Fixes made

- Test 5's material now explicitly includes the corporate governance report and the US proxy statement
  (DEF 14A); names with job titles only are not enough.
- `fetch_reports.py` now downloads the US proxy statement automatically, and a "governance" document
  for other companies when the link finder adds one.
- The link-finder brief asks for the governance report whenever the annual report lacks biographies.

## Still open

All four companies were recognized by the agents (as in the first pilot), so this remains weak evidence
on its own. Lesser-known controls and the forward test are still needed.

Memos: `memos_v2/`.

## Update 14 Nov 2026, evening: board test omitted

At the investor's decision, Test 5 (board without expertise) is no longer part of the check.
Without it, the four pilot verdicts become: Berkshire Hathaway SURVIVED, Constellation Software SURVIVED
(every remaining test was CLEAN), Varta ELIMINATED, Leoni ELIMINATED: 4 of 4 as expected.
The proxy-statement download was removed from `fetch_reports.py` again.
