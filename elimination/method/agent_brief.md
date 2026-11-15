# Brief for one elimination check (report mode)

You check ONE listed company for an investor, using the method in `elimination/method/elimination_prompt.md`.
Read that file in full first and follow it, with the changes below. Today is {date}.

**Company:** {name} — ticker {ticker} — {country} — {industry}
**Documents:** in {folder} — the short version of the annual report (`<TICKER>_short.txt`: business,
risks and management discussion, without the financial statements) and, where available, the separate
shareholder letter (`<TICKER>_letter.txt`). Read both in full. Read the full report (`<TICKER>.txt`)
only if there is no `_short.txt`; then skip the financial statements and notes.
(Page markers like `[page 12]` or, for US filings, `[part 12]` show where each passage is. Quote with them.)

## What to read

1. The documents above, and nothing else from the folder. This check is about language;
   the figures are checked by the screener. Do not search the full report for more material.
   Where the short version says "[... rest of this section left out ...]", judge on what you have.
2. **Test 4 only:** at most 2 web searches for lawsuits, disputes with journalists, short sellers
   or regulators, and at most 2 fetches of news articles they turn up. No other web use.

Do not read the homepage. In Test 10, judge only the writing in the letter and the report.

If a document is missing, empty or clearly not the latest one, do not look for
other sources: mark the affected tests NOT PROVEN.

## Rules on top of the method

- Every quote must be copied exactly from the text file, with its page or part marker.
- If the report has no shareholder letter (common for US 10-K filings), judge Tests 2 and 9 on the
  management's discussion (MD&A) and say so.
- Do not use the screener numbers below as evidence. They are only context: {context}
- Plain English, short sentences, no jargon.

## Output

Write the memo, in the format the method prescribes, to: {memo_path}
Keep it short: at most 500 words. For CLEAN tests, the one line in the table is enough — no extra
notes. Write evidence only for ELIMINATED tests, and at most one "watch" line for the closest call.
End it with a section "## Sources" naming the report file and any news URLs you used.
Then reply with ONE line only:
VERDICT | eliminating tests (or "none") | one-sentence reason
