# StockSight

**Which five products should a grocery store check at noon?**

A manager has time for five inventory checks before the afternoon rush.
Would checking recent bestsellers catch more stockouts than checking items
that often ran out in the past?

## How the comparison works

- Make one list per store per day. Only consider products marked available
  in the last complete hour before noon. Pick at most five distinct products.
- Count a hit if the product is marked out of stock at least once from noon
  up to 6 pm. A product missing for three hours still counts as one hit.
- Compare strategies on the same eligible products and dates. Report hits
  per 100 checks (precision) alongside the share of all eligible stockouts
  identified (recall). Count actual checks when fewer than five are possible.
- Build rankings from information available at noon. Full-day sales and
  stockout totals would give away part of the afternoon outcome.

Five checks and the six-hour window are operating assumptions for this case
study. Historical results can show which alerts would have identified a
problem. Measuring prevented stockouts would require a store trial.

## Data

[Dingdong's FreshRetailNet-50K](https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K)
([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)) records hourly sales
and stock status. Sales quantities are normalized. A zero during a stockout
leaves demand unknown, and the file cannot establish lost revenue.

## What the source checks established

The training file has 4,500,000 daily rows across 898 stores, 865 products
and 18 cities. Each of the 50,000 store-product pairs has a record for
every day from 28 March to 25 June 2024 (90 days). There were no duplicate
keys or incomplete hourly lists.

The sum of stockout flags from 6 am to 10 pm matched the supplier's count
on every row. This checks the hour alignment: DuckDB counts list positions
from one, so the 6 am flag is in position seven. Hourly sales summed to
daily sales within 0.000001 normalized units on all rows.

## Reproduce the audit

Run from the repository root. Tested with Python 3.14 on Windows.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/fetch_train.py
.\.venv\Scripts\python.exe scripts/query.py sql/audit.sql
```

The [downloader](scripts/fetch_train.py) verifies the publisher's SHA-256
before accepting the file, including on repeat runs. Only the training
split is needed. [DuckDB SQL](sql/audit.sql) reads the Parquet file
directly, so you can inspect the input before setting up a database.
