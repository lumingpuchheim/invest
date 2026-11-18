# Deep check: PDD Holdings Inc. (PDD)

You are checking one company for a long-term, Buffett-style investor. A screener found that its past
figures are excellent and a price watch found it cheap. Your job is only to answer the three questions
below. Be short and concrete. Today is 2026-11-18.

## Facts (from the company's annual figures via Yahoo; currency CNY; fiscal years 2022, 2023, 2024, 2025)

| | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|
| Revenue | 130.6 bn CNY | 247.6 bn CNY | 393.8 bn CNY | 431.8 bn CNY |
| Operating profit | 36.5 bn CNY | 71.9 bn CNY | 132.7 bn CNY | 119.4 bn CNY |
| Net profit | 31.5 bn CNY | 60.0 bn CNY | 112.4 bn CNY | 97.8 bn CNY |
| Free cash flow | 47.9 bn CNY | 93.6 bn CNY | 121.0 bn CNY | 105.8 bn CNY |
| Dividends paid | – | – | – | – |
| Share buybacks | – | – | – | – |

Latest balance sheet (2025-12-31):
- Cash and short-term investments: 422.3 bn CNY (restricted cash: 73.8 bn CNY)
- Total debt: 5.4 bn CNY; shareholders' equity: 413.4 bn CNY
- Payables and accrued expenses: 184.4 bn CNY (accounts payable 140.1 bn CNY, other payables 4.9 bn CNY)
- Deferred revenue (current): 3.4 bn CNY; other current liabilities: 23.4 bn CNY
- All current liabilities: 213.7 bn CNY

Market value today: 748.9 bn CNY (from screen_all_2026-11-15_4y.csv); price / earnings: 7.7; dividend: none.

## What you may use
- The facts above. Do not look them up again.
- No annual report text is available.
- At most 2 web searches, only for questions 1 and 3 (for example: what the payables are; news
  that threatens the business). No other web use.

## The three questions
1. **Whose cash is it?** How much of the cash belongs to the shareholders, and how much is really owed to
   customers, merchants or suppliers (advance payments, merchant balances, deposits)? Give a number for
   the shareholders' own spare cash.
2. **Can it survive a bad year** like Covid, given its debt, dividend and real spare cash?
3. **Will it still earn about this much cash in 10 years**, or is the business shrinking, cyclical at a peak,
   threatened (law, politics, competition, technology) or being replaced?

## Answer
Reply with ONLY this JSON, nothing else:
{"verdict": "PASS" or "FAIL" or "UNSURE",
  "own_spare_cash": number in CNY (shareholders' own cash minus debt; your best estimate),
  "survives_bad_year": "yes" or "no" or "unsure",
  "cash_in_10_years": "yes" or "no" or "unsure",
  "reason": "at most three plain sentences",
  "sources": ["urls you used"]}
PASS only if questions 2 and 3 are "yes". FAIL if either is "no".
