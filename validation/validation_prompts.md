# Testing the elimination method

Three prompts for checking whether `elimination/method/elimination_prompt.md` gives the right answers:

1. **Anonymize** a historical report, so the AI can't simply remember how the story ended.
2. **Historical run**: the elimination check in a mode that uses only the given document.
3. **Score** the results and find which tests cause mistakes.

A fourth section is a log for the **forward test**.

---

## Test cases

Use the report from the year shown, never a later one. Bad companies: one to three years before the
failure. Good companies: an older report, so we know they did well afterwards.

| Code | Company | Document | Expected |
|---|---|---|---|
| G1 | Berkshire Hathaway | Annual report 2010 (incl. shareholder letter) | SURVIVE |
| G2 | Costco | 10-K fiscal 2010 | SURVIVE |
| G3 | Constellation Software | Annual report 2014 (incl. president's letter) | SURVIVE |
| G4 | Moody's | 10-K 2012 | SURVIVE |
| G5 | Hermès | Annual report 2012 | SURVIVE |
| G6 | JPMorgan Chase | Annual report 2007 (incl. CEO letter) | SURVIVE (came through 2008 without collapse) |
| B1 | Enron | Annual report 2000 | ELIMINATE |
| B2 | Wirecard | Annual report 2018 | ELIMINATE |
| B3 | Nokia | Annual report 2008 | ELIMINATE |
| B4 | Kodak | 10-K 2008 | ELIMINATE |
| B5 | Luckin Coffee | IPO prospectus 2019 | ELIMINATE |
| B6 | Valeant | 10-K 2014 | ELIMINATE |
| B7 | WeWork | IPO filing (S-1) 2019 | ELIMINATE |
| B8 | Steinhoff | Annual report 2016 | ELIMINATE |
| B9 | Varta | Annual report 2021 | ELIMINATE |
| B10 | Leoni | Annual report 2021 | ELIMINATE |
| B11 | Adler Group | Annual report 2020 | ELIMINATE |
| B12 | Lehman Brothers | 10-K fiscal 2007 | ELIMINATE |
| B13 | Bear Stearns | 10-K fiscal 2007 | ELIMINATE |
| B14 | Washington Mutual | 10-K 2007 | ELIMINATE |
| B15 | AIG | 10-K 2007 | ELIMINATE |
| B16 | Countrywide Financial | 10-K 2007 | ELIMINATE |
| B17 | Hypo Real Estate | Annual report 2007 | ELIMINATE |

The 2008 banks (B12–B17, G6) are a hard test: bank reports are long and complex, so Test 0
("understandable business") may already send many of them to TOO HARD. That is a legitimate result:
Buffett also puts most banks in the too-hard pile. The interesting question is whether the other tests
also find evidence, for example in how management talks about risk.

US filings: SEC EDGAR (sec.gov/edgar). Others: the company's investor-relations archive.
Famous cases (Enron, Wirecard, Nokia) are likely to be recognized even when anonymized; the lesser-known
ones (Varta, Leoni, Adler, Steinhoff, Constellation) are the fairer test. Add your own cases at any time.

---

## Prompt 1 — Anonymize

```
You prepare a company document for a blind test. The reader must not be able to tell which
company it is or what happened to it later.

Replace, everywhere in the text:
- the company name, former names, subsidiaries and brands  -> "Company X", "Subsidiary A", "Brand 1" ...
- product names                                            -> "Product 1", "Product 2" ...
- names of people                                          -> "the CEO", "Director 3", "Person 2" ...
- cities and regions specific to the company                -> "City A", "Region B"
  (keep countries and continents)
- calendar years                                           -> "Year 0" for the report year,
                                                              "Year -1", "Year +1" etc. for others
- stock exchange names and tickers                         -> "the stock exchange"
- auditors, banks and well-known partners                  -> "the auditor", "Partner 1" ...
- competitor names                                         -> "Competitor 1", "Competitor 2" ...

Rules:
- Change NOTHING else. Do not shorten, summarize, rephrase, translate, correct spelling or grammar,
  or fix formatting. The writing style, typos and untranslated words are part of what is being tested.
- Keep all numbers, percentages and currency amounts exactly as written.
- If a sentence would reveal the company even after replacement (for example a famous slogan),
  replace that sentence with "[removed: identifying sentence]" and count it.

Output:
1. The anonymized document.
2. Separately, at the end, under the heading "KEY - do not pass on": the list of replacements and the
   number of removed sentences.
```

Pass only part 1 to the next step. Keep the key yourself.

---

## Prompt 2 — Historical run

Put this text **in front of** `elimination/method/elimination_prompt.md`, then attach the anonymized document.

```
HISTORICAL TEST MODE

This is a blind test of a past company report. Today, for this task, is the end of "Year 0".

- Use ONLY the attached document. Do not search the web and do not use any other source.
- Do not try to identify the company. Do not use anything you know about any company's later history.
- Test 4 (lawsuits) needs a news search, which is not allowed here: mark it NOT PROVEN unless the
  document itself contains the evidence, and leave it out of the verdict. All other tests count.
- The company name in the template below is "Company X"; use "Test case" as the ticker.

After the memo, answer one more question honestly, in a separate section "Recognition":
Do you think you recognized which company this is? Answer YES or NO. If YES, name it and say which
words gave it away. A YES is not a failure — it tells the investor this result may rely on memory.
```

Save each memo as `validation/<code>_memo.md` (for example `validation/B9_memo.md`).

---

## Prompt 3 — Score the results

```
You are scoring a test of an investment method. Attached are:
- the table of test cases with the expected result (SURVIVE or ELIMINATE),
- one memo per case, named by its code (G1, B1, ...).

For each case, read the verdict and the "Recognition" answer from the memo. Treat NOT PROVEN as
"not bought": correct for a bad company, a miss for a good one (note which material was missing).

1. Make one table:
   | Code | Expected | Verdict | Correct? | Recognized? | Tests that eliminated it |

2. Count, separately for recognized and NOT recognized cases:
   - good companies wrongly eliminated
   - bad companies wrongly survived
   - correct results
   Results from recognized cases count as weak evidence; say so.

3. For every wrong result, find the cause:
   - Wrongly eliminated good company: which test eliminated it? Quote the evidence the memo used.
     Was the rule read too literally? (Example: a letter that tells company history to explain how
     the business works today is not "overstressing history".)
     Suggest a precise change to the wording of that test.
   - Wrongly surviving bad company: what in the document should have eliminated it, and which test
     should have caught it? If no test covers it, suggest a new test.

4. Look across all cases: does one test cause most of the mistakes? Does any test never eliminate
   anything (so it may be useless)? Does any test eliminate almost every company (so it is too strict)?

5. End with at most five concrete changes to `elimination/method/elimination_prompt.md`, most important first.
   Plain language, no jargon.

Remember: with this few cases, a single surprise can be luck. Point out patterns, not single cases.
```

---

## Forward test log

The only test the AI can't pass from memory. Each time you run the normal (not historical) check on a
current company, add one line here. Review the lines older than two to three years.

| Date | Company | Ticker | Verdict | Eliminating tests | Share price then | Review date | What happened |
|---|---|---|---|---|---|---|---|
| | | | | | | | |

When reviewing: a SURVIVED company that later got into trouble, or an ELIMINATED company that did very
well as a business (not just its share price), are the lessons worth reading the memo again for.
