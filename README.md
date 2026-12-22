# StockSight

[**Try the live simulator**](https://abhijeet01khot.github.io/retail-stockout-risk-inventory-analytics/) · [**Download Power BI**](https://raw.githubusercontent.com/Abhijeet01khot/retail-stockout-risk-inventory-analytics/main/powerbi/StockSight-Executive.pbix) · [One-page case study](output/pdf/StockSight-Case-Study.pdf) · [Portfolio](https://abhijeet-khot-portfolio.vercel.app/projects/stocksight)

**Which five products should a grocery store check at noon?**

In a historical replay of June 26 to July 2, 2024, **LightGBM identified
14,187 afternoon stockouts in 31,382 simulated checks**. That is 3,427 more
than the 28-day history rule at the same workload across 898 stores.
Precision was 45.21% and recall was 22.39%. A store trial would be needed
to measure prevention.

[**Take the 90-second tour**](docs/quick-tour.md) to see when a fifth check pays for itself.

![Weekly precision comparison](reports/phase8/precision.png)

[Read the backtest](reports/phase8/README.md) · [Follow the Python](docs/stockout-modeling.md) · [Review the selection protocol](docs/noon-protocol.md)

## Is a fifth check worth the time?

A fifth slot per store identified 2,442 additional stockouts in 6,266 checks.
At ₹5 per check and ₹60 contribution per successful intervention, staff would
need to prevent **21.38% of those events** to cover the additional labor.
These are illustrative costs. The simulation uses the historical rankings and
lets you test how the assumptions change the decision.

[Compare budgets](reports/phase9/README.md) · [Learn the Python](docs/inspection-budget.md) · [Inspect the SQL](sql/postgres/12_inspection_budget.sql)

## Explore the Power BI report

[Open the dashboard guide](docs/power-bi.md) · [Editable project](powerbi) · [Report inputs](reports/phase10)

Use the PBIX to compare cities, investigate hourly shelf availability, review
demand estimates and test the inspection budget. It includes the aggregate data
and opens offline in Power BI Desktop. The browser simulator above lets you
explore the budget without installing Desktop.

## Original training benchmark

On the training split, **checking morning bestsellers identified 32.67
afternoon stockouts per 100 checks**, compared with 22.08 expected from
random checks. Even so, the five picks covered only 14.81% of all eligible
stockouts. The checks were better targeted, but most problems went unseen.

| Noon strategy | Checks | Hits | Precision | Recall |
| --- | ---: | ---: | ---: | ---: |
| Morning bestsellers | 403,471 | 131,802 | 32.67% | 14.81% |
| Uniform random selection (expected) | 403,471 | 89,086.34 | 22.08% | 10.01% |

Of 3,948,454 eligible store-product-days, 889,977 had an afternoon stockout.
These are historical benchmarks. Phase 8 uses the separate evaluation split.

## How much could a better ranking improve recall?

Even knowing the afternoon outcomes in advance, a manager could identify at
most **356,057 of 889,977 stockouts (40.01%)**. On 57,002 store-days more
than five eligible products ran out. The five-check limit alone leaves
533,920 events out of reach. The remaining 224,255 misses are the most
a better ranking could address at this capacity.

The [capacity query](sql/capacity.sql) applies the limit separately to each
store and date. [Store 86 on 5 May](sql/store_day.sql) illustrates why the
fifth pick can matter. Two products tied, and only one later ran out.

## When should a store investigate?

Among items available the preceding hour, the largest share newly flagged
out occurred at **5 pm (7.27%)**. Overall unavailability peaked four hours
later. The [operations brief](reports/phase6/README.md) shows the hourly
pattern, priority stores and a proposed pilot. The [SQL walkthrough](docs/stockout-diagnostics.md)
explains the denominators, same-product store comparisons and promotion matching.

## How much demand might be hidden?

On 1,383,679 masked in-stock hours, the validation-selected weekday estimate
reduced **store-day WAPE from 35.19% to 18.71%** against the recorded mean.
Hourly error remained high, and LightGBM won the later test window.
The [demand study](reports/phase7/README.md) distinguishes measurable forecast
errors from scenarios for real stockouts. The [Python guide](docs/hidden-demand.md)
starts with one store, three observations and a hand calculation.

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

## A first benchmark

The [SQL query](sql/baseline.sql) ranks eligible products within each store
and date by sales from 6 am to noon, breaking ties by product ID. The last
completed hour (11 am to noon) stands in for availability at decision time.
The outcome covers hours starting at 12, 13, 14, 15, 16 and 17.

For comparison, suppose a store has 20 eligible products and four run out.
Choosing five uniformly at random gives each product a 5/20 chance of being
checked. The expected number of hits is 4 × 5/20 = 1. We add these expected
hits across store-days instead of relying on one lucky random draw.

The [worked test](tests/test_baseline.py) covers a small store, a stockout
lasting several hours and a sales spike after the cutoff.

### Does the tie-break matter?

On 31,221 of 80,785 store-days with eligible products, fifth and sixth
place had the same morning sales. We round totals to six decimal places
to avoid breaking ties on floating-point noise. In the SQL window, changing
`ORDER BY morning_sales DESC, product_id` to
`ORDER BY morning_sales DESC, product_id DESC` raised precision from
32.67% to 32.99%. The comparison with random selection holds either way.
The main result keeps the original ascending order.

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
on every row. This checks the hour alignment. DuckDB counts list positions
from one, so the 6 am flag is in position seven. Hourly sales summed to
daily sales within 0.000001 normalized units on all rows.

## PostgreSQL warehouse

The [warehouse walkthrough](docs/postgresql-warehouse.md) covers setup,
the model, each SQL statement and the measured results for product 385.
PostgreSQL stores 4.5 million product-days and 80,820 store-day weather
observations. A view exposes hourly sales without storing 108 million
additional rows. The loader checks all 13 benchmark fields against DuckDB.

## Read the SQL

[Follow one store through the queries](docs/sql-walkthrough.md). The guide
pairs each SQL line with its purpose, explains the test data and includes
a three-check scenario you can run yourself.

## Reproduce the results

For the [Phase 8 modeling and evaluation commands](docs/stockout-modeling.md#5-reproduce-the-study), use the same environment. The quick example runs with `python scripts/stockout_example.py` using the saved predictions.

### Original SQL benchmark

Run from the repository root. Tested with Python 3.14 on Windows.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/fetch_train.py
.\.venv\Scripts\python.exe scripts/query.py sql/audit.sql
.\.venv\Scripts\python.exe scripts/query.py sql/baseline.sql
.\.venv\Scripts\python.exe scripts/query.py sql/store_day.sql
.\.venv\Scripts\python.exe scripts/query.py sql/capacity.sql
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The [downloader](scripts/fetch_train.py) verifies the publisher's SHA-256
before accepting the file, including on repeat runs. The SQL benchmark needs only the training split. [DuckDB SQL](sql/audit.sql) reads the Parquet file
directly, so you can inspect the input before setting up a database.
