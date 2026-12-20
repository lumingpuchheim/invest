# Fast test: do quiet inputs follow a product that has jumped?

Rule written on 20 Dec 2026, **before any price data was loaded.** It is not changed after the results are seen.
If it turns out that something can't be computed as written, the change and the reason are added at the bottom.

**Idea tested:** the product that has already moved shows where to look; the one to buy is an input that hasn't moved yet.

**Data:** US producer prices, monthly, not seasonally adjusted, all product series with at least 5 years of history.

**Definitions**
- *Extra rise* of a product over some months: its price change in % minus the middle (median) change of all products
  in the same months. This takes out general inflation.
- *Jump:* extra rise over 6 months of at least 10 points, and no jump of the same product in the 24 months before.
- *Quiet input:* goes into the product that jumped, and its own extra rise over the same 6 months is below 3 points.
- *Follows:* at some point in the next 12 months the input's extra rise since the jump reaches 10 points.
- *Head start:* months from the jump until the input reaches 10 points, minus 1, because prices are published a month later.

**Links (what goes into what):** written from technical knowledge, using product names only, and committed
before the prices are opened.

**Comparison:** in the same month, all other quiet products of the same main group as the input, not linked to the product.
Without this, a general rise in metals would look like a success.

**The method passes only if all four are true**
1. Linked inputs follow at least 1.5 times as often as the comparison products.
2. This beats at least 95 % of 1,000 tries with randomly chosen inputs from the same main groups.
3. The typical (median) head start is at least 3 months.
4. Points 1 and 3 also hold without the jumps of 2020 to 2022, when nearly everything rose.

With fewer than 50 cases the result counts as "not enough data", not as a pass.

A pass shows only that prices travel down the chain in time. Whether the makers' stocks follow is the next test.
