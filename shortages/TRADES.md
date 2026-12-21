# Paper trades in our picks

Once a week (Tuesday), takes no input. Paper only: nothing is ever bought or sold for real.

**The rule**
- **Buy** each pick (a row of `claims.csv` with a company) at the closing price of the first trading day after `claimed_on`.
- **Sell** it at the closing price of the check day on which its bottleneck becomes `right`, `known_before` or `not_confirmed`
  (if the stock exchange was closed that day, the last trading day before). That is when our head start is gone.
- **Each pick is bought once.** After the sell it is never bought again. A new buy only comes from a new claim.
- **The result is shown separately for each reason of the sale** (right, known_before, not_confirmed): only `right` tests the method,
  the others show luck or a late start.
- **Result:** the share's change minus the change of the MSCI World ETF URTH (USD) over the same days. Fixed once sold.

**Steps**
1. `python3 score.py todo` lists the trades that are due (BUY or SELL, claim, ticker, which day's close).
2. For each line, look up that day's closing price of the share (adjusted for splits) and of URTH on the same day,
   from a price history page (Yahoo Finance, stockanalysis.com, Investing.com, the exchange). Read the date next to the price.
   A price that can't be found for that exact day: leave the trade for next week, never guess.
3. Append one row per trade to `trades.csv`: date (of the closing price), claim_id, ticker, action (buy or sell), price, currency,
   index_price (URTH), reason (for a sell: the verdict). Never change old rows.
4. `python3 score.py` refuses a second buy or sell for the same claim. It writes `score.html`.
