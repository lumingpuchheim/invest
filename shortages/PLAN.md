# Shortage search: plan

Status: **stopped on 20 Dec 2026, weekly task paused.** Replaced by the draft in `METHOD.md`. Kept as a record.

## The idea

Find companies that make something buyers can't get, before the shortage shows in quarterly reports.
The possible edge is covering many dull industries every week, which few people bother to do.
That is a guess until the log proves it. **Paper only: no money until the test below is passed.**

## Each week

One group of industries, so each group comes back every four weeks and is compared with its own last run.

| Group | Industries |
|---|---|
| 1 | power grid, cables, heavy electrical |
| 2 | chemicals, plastics, glass, ceramics |
| 3 | machines, castings, bearings, aircraft and defence parts |
| 4 | medical, food, farming, building materials |

**Which group is next:** the one after the group on the last line of `leads.csv`; after 4 comes 1; with an empty
log, start with 1. A missed week therefore skips nothing.

1. Read the log: what was already known, and which leads are open.
2. Search the early sources for this week's industries, in English, German and Chinese.
3. Keep only specific complaints: a named part, a longer wait, no easy substitute.
4. Drop what was already there four weeks ago, unless it got clearly worse.
5. Go one or two steps deeper: what can the maker of the missing part not get, and who makes that?
6. Put what is left through the tests below.
7. Recheck every open lead.
8. Write the results to the log and commit.

**One run a day at most.** If `runs/<today>.md` already exists, stop at once and write nothing.
On 20 Dec 2026 only the run started by hand counts (its start message says "manual first run");
the scheduled 9:40 run that day stops at once without searching or writing.

**At most one new lead a week. "Nothing found" is a normal result and is logged too.**

## Sources

**Early sources find leads:**

| Source | Look for |
|---|---|
| EU tenders (TED) | no bids, deadlines extended again and again, fewer bidders than a year ago |
| Trade magazines, published supplier letters | delivery delays, rationed orders |
| Public engineering forums | "is anyone else waiting for...", "what can replace..." |
| Job ads | people hired to find or approve a second supplier |
| Government and lab studies | the part with the longest wait |

**Late sources only test leads we already have:**

| Source | Use |
|---|---|
| Customers' own reports | confirm that they can't get the part |
| US and German factory surveys (ISM, ifo) | is the item new on the list? |
| Taiwan monthly sales, Korean exports | does the shortage already show in sales? |
| Customers paying in advance | are we too late? |

Not used: LinkedIn, WeChat and other closed groups.

## Tests a lead must pass

**Is it real?**
- Two buyers who have nothing to do with each other complain about the same part.
- The maths works: announced projects x material per unit is more than all makers can produce.
- What a company predicts about its own demand doesn't count. Only reported facts, or what hurts the speaker to admit.

**Are we too late?** Two or more of these and the lead is dropped; one is written down as a warning.
- Articles already call it the hidden bottleneck.
- The maker's stock has already doubled in the last 12 months.
- The makers are already building new factories.

**Can it be bought?**
- The maker is listed, can be traded in Europe, and the part is big enough to change its profit.
- Not listed in or based in Hong Kong, and not a company already rejected in the screener.
- Out if it praises its demand while selling new shares, or while its managers sell theirs.

**Is the price right?**
- The company must be worth its price even if the shortage never comes.
  Use normal-year profit, not shortage profit, and the buy price from `watch.py` where there is one.

## The log

`leads.csv`, one line per lead, plus one line for each run with nothing found (status `none`).
The `industry` column starts with the group number, e.g. `1 power grid`.

`runs/<date>.md` holds each run's notes: every specific complaint found, with the waiting time, source and date,
what was dropped and why. The next run of the same group compares against it.

The estimated chance and the reason are written **before** the result is known and never changed afterwards.

- **The bet:** within 12 months of the log date the stock, dividends included, beats the MSCI World
  by at least 10 percentage points, both measured in euros.
- `chance_pct` is the estimated chance of exactly that.
- **Status:** `open`, `won`, `lost`, or `none`. A bankrupt or delisted company counts with what
  shareholders actually got. A lead that turns out wrong stays in the log until its 12 months are over.
- Leads that fail a test aren't logged as bets, only named in that run's notes.

## From paper to money

1. Wait for about 30 finished leads. With at most one a week and 12 months each,
   that is **July 2028 at the earliest**, probably later.
2. Compare the estimates with what happened: of the leads given 60 %, did about 60 % win?
   Check too whether the gains of the winners paid for the losers.
3. If yes, bet a quarter of what Kelly says: `(p - (1 - p) / b) / 4`
   where `p` is the chance corrected by the log and `b` is average gain of winners / average loss of losers.
   If that is zero or less, don't bet.
4. Leads with the same cause count as one bet: five AI shortages are one horse, not five.
5. If no, drop the idea.

## Still open

- **TED works through normal web search and page reading, no setting needed** (tested 20 Dec 2026: notices with
  "no tenders received" can be found and read). The search is incomplete: it can't count all bids or compare
  bidder numbers with last year. That would need TED's own search service (`api.ted.europa.eu`), only worth
  setting up if TED turns out to give good leads.
- **The weekly run needs this computer on, with the Claude app open.** If it is off, the run is late or skipped.
