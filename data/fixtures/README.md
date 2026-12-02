# Test fixtures

`online_retail_sample.csv` is a **small synthetic fixture** that mimics the
column structure of the real UCI Online Retail II `.xlsx` (same headers:
`Invoice, StockCode, Description, Quantity, InvoiceDate, Price, Customer ID,
Country`). It is **not** real UCI data — it is hand-written so tests stay
offline and deterministic, and it is safe to commit.

It deliberately includes edge cases the profiler must handle: a cancellation
(`Invoice` starting with `C`), a missing `Customer ID`, a non-positive quantity
and price, and an exact duplicate row.
