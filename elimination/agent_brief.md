# Brief for one elimination check (report mode)

You check ONE listed company for an investor, using the method in `elimination_prompt.md`.
Read that file in full first and follow it, with the changes below. Today is {date}.

**Company:** {name} — ticker {ticker} — {country} — {industry}
**Documents (full text):** every `.txt` file in {folder} — the annual report (`<TICKER>.txt`), and
where available the separate shareholder letter (`_letter.txt`) and the governance report or US proxy
statement (`_governance.txt`, needed for Test 5). Read them all.
(Page markers like `[page 12]` or, for US filings, `[part 12]` show where each passage is. Quote with them.)

## What to read

1. The documents above. The annual report is long: read every part that matters for the tests —
   the shareholder/CEO letter, the business description, the management report, the risk section,
   the board and management biographies, any "adjusted"/"non-GAAP"/"alternative performance
   measure" reconciliation, and the notes on related parties, acquisitions and debt.
   You may skim the detailed financial tables and accounting notes.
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
End it with a section "## Sources" naming the report file and any news URLs you used.
Then reply with ONE line only:
VERDICT | eliminating tests (or "none") | one-sentence reason
