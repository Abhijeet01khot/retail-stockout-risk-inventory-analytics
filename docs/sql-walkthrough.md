# How StockSight chooses five products at noon

Start with [one store](#one-store-one-day), then work through the [source audit](#source-audit), [ranking](#ranking-and-scoring), and [capacity](#the-five-check-limit). Finish with the [practice questions](#interview-practice). Each table pairs the actual line of DuckDB SQL with its purpose. Line numbers refer to the linked files.

## Getting started

SQL lets you ask for data in the form of a table. A **row** is one observation. A **column** describes one aspect of it. **Grain** means what one row represents. Here, one input row means one product in one store on one date. The same product can appear on many dates and at many stores.

Run the examples from the repository folder in PowerShell after [setup](../README.md#reproduce-the-results).

```powershell
.\.venv\Scripts\python.exe scripts/query.py sql/store_day.sql
.\.venv\Scripts\python.exe scripts/query.py sql/audit.sql
.\.venv\Scripts\python.exe scripts/query.py sql/baseline.sql
.\.venv\Scripts\python.exe scripts/query.py sql/capacity.sql
```

The [runner](../scripts/query.py#L20) verifies the file, then sends this SQL to DuckDB.

```sql
CREATE VIEW train AS SELECT * FROM 'data/raw/train.parquet'
```

- `CREATE VIEW train` gives a query a name in this connection. The name disappears when the program closes.
- `AS` introduces the query that defines the view. `SELECT *` returns every column. `FROM` identifies the source file. DuckDB can read Parquet, a column-based file format, directly.
- In later queries, `FROM train` reads that view. Nothing here changes the source file.

To try your own query, save this in a local file named `practice.sql` and run `.\.venv\Scripts\python.exe scripts/query.py practice.sql`.

```sql
SELECT product_id, sale_amount AS daily_sales
FROM train
WHERE store_id = 86 AND dt = '2024-05-05'
ORDER BY product_id
LIMIT 3;
```

Read it as **source → rows → columns → order → limit**. Start with the view. Keep rows where both conditions are true. Show two columns, renaming the second for display. Sort by ID, smallest first. Return the first three products (4, 44 and 188). Commas separate expressions. Single quotes mark text. A semicolon ends a statement. The file stores dates as text.

## One store, one day

[Open store_day.sql](../sql/store_day.sql). Cover the afternoon column while choosing the five products. At noon that column belongs to the future.

| List position | Clock time | Use |
| --- | --- | --- |
| 1 | Midnight to 1 am | First entry of the 24-hour list |
| 7 through 12 | 6 am to noon | Morning sales |
| 12 | 11 am to noon | Latest completed availability observation |
| 13 through 18 | Noon to 6 pm | Score the picks afterward |

DuckDB list positions start at **1** and slices include both endpoints. Slot 12 represents the hour starting at 11. Slot 13 starts at noon. A stock flag of 1 means out of stock and 0 means available. We assume the 11 am flag can stand in for availability at noon.

| Line | SQL | What it does |
| ---: | --- | --- |
| 1 | `-- Inspect all products, including those excluded from the noon ranking.` | Two dashes start a comment. This query keeps even the unavailable products so you can see the exclusions. |
| 2 | `SELECT` | Choose the columns to display. |
| 3 | `product_id,` | Identify each item. |
| 4 | `hours_stock_status[12] AS out_at_11,` | Take one flag from the list. AS gives it a shorter heading. |
| 5 | `round(list_sum(hours_sale[7:12]), 6) AS morning_sales,` | Take six hourly sales amounts, add them within this row, then round to six decimal places. Quantities are normalized. |
| 6 | `hours_stock_status[13:18] AS afternoon_flags` | Show the six afternoon flags without adding them together. |
| 7 | `FROM train` | Read the training view. |
| 8 | `WHERE store_id = 86 AND dt = '2024-05-05'` | Keep exactly one store and one date. AND requires both comparisons to succeed. |
| 9 | `ORDER BY out_at_11, morning_sales DESC, product_id;` | Sort by availability flag ascending (0 first), then highest sales first, then lowest product ID first. DESC means descending. Unspecified direction is ascending. |

### Work through 5 May 2024 at store 86

| Product | Out at 11 | Morning sales | Afternoon flags | Decision |
| ---: | ---: | ---: | --- | --- |
| 188 | 0 | 0.8 | 000000 | Check 1 |
| 580 | 0 | 0.6 | 000111 | Check 2, hit |
| 836 | 0 | 0.5 | 000000 | Check 3 |
| 44 | 0 | 0.4 | 000111 | Check 4, hit |
| 385 | 0 | 0.3 | 000001 | Check 5, hit |
| 832 | 0 | 0.3 | 000000 | Below cutoff |
| 4 | 0 | 0.0 | 000000 | Below cutoff |
| 834 | 1 | 0.0 | 111111 | Already unavailable, exclude |

Product 580 was flagged at 3, 4 and 5 pm. One check covered one product, so that counts as **one hit**. Products 4 and 834 both sold zero in the morning. Only 4 was eligible. A sales figure alone cannot tell you whether stock was available.

Five checks caught all three eligible events. Precision = 3/5 = **60%**. Recall = 3/3 = **100%**. Reversing the ID tie-break would choose 832 instead of 385, leaving two hits. Precision would be 40% and recall 66.67%. This is one day, not an estimate of chain-wide performance.

## Source audit

[Open audit.sql](../sql/audit.sql). Before ranking products, establish whether each input row can be trusted. A **CTE** (common table expression) gives a result a temporary name within one SQL statement. Here `daily` has a row for each original record. The final query reduces all 4.5 million records to one summary.

### Compute checks on each row

| Line | SQL | What it does |
| ---: | --- | --- |
| 1 | `-- Each row should describe one product in one store on one calendar day.` | Document the expected grain. One store-product pair repeats across dates. |
| 2 | `WITH daily AS (` | WITH introduces the CTE named daily. Its definition is inside the parentheses. |
| 3 | `SELECT` | Start listing output columns. SQL evaluates each expression for the current input row. |
| 4 | `store_id,` | Keep the store identifier. |
| 5 | `product_id,` | Keep the product identifier. Together with store and date it identifies the expected row. |
| 6 | `city_id,` | Keep the city so the outer query can measure geographic coverage. |
| 7 | `TRY_CAST(dt AS DATE) AS sales_date,` | Convert date text into a DATE. TRY_CAST returns NULL for unparseable text so the audit can count bad dates. The second AS names the result. |
| 8 | `length(hours_sale) = 24 AND list_count(hours_sale) = 24` | Require exactly 24 slots and 24 present sales values. length counts slots while list_count skips NULL values. |
| 9 | `AND length(hours_stock_status) = 24 AND list_count(hours_stock_status) = 24` | Require the same for stock flags. AND combines these requirements with the previous line. |
| 10 | `AS complete_hours,` | Name the combined true/false result complete_hours. |
| 11 | `list_min(hours_sale) AS min_hourly_sale,` | Find the smallest sale inside this row. One negative hour would make this minimum negative. |
| 12 | `list_has_all([0, 1], hours_stock_status) AS binary_flags,` | Check that every present status belongs to the allowed set {0, 1}. The separate completeness check catches missing entries. |
| 13 | `-- DuckDB lists are one-based. Hours 06 through 21 occupy slots 7 through 22.` | Explain why the slice starts one position after the clock hour. |
| 14 | `list_sum(hours_stock_status[7:22]) AS flagged_hours,` | Sum the sixteen flags for hours starting at 6 through 21. Since each is 0 or 1, the sum counts stockout hours. |
| 15 | `stock_hour6_22_cnt AS reported_hours,` | Keep the supplier's total for the same window, ready for comparison. |
| 16 | `abs(list_sum(hours_sale) - sale_amount) AS sales_gap` | Compare all 24 hourly sales with the daily total. abs removes the sign so an error in either direction is visible. |
| 17 | `FROM train` | Use the training view as the input. |
| 18 | `)` | Close daily. No rows have been grouped yet. |

**Why both length checks?** For `[0, NULL, 1]`, length is 3 and list_count is 2. A NULL represents missing information. Zero is a recorded value. A list with 24 slots can still hide an unrecorded hour.

### Combine the row checks into one report

An **aggregate** combines many rows into one value. Here there is no `GROUP BY`, so the report has a single row. `COUNT(*)` counts rows, `COUNT(column)` counts present values, and `COUNT(DISTINCT column)` counts different present values.

| Line | SQL | What it does |
| ---: | --- | --- |
| 19 | `SELECT` | Begin the final report. It reads the daily CTE named on line 39. |
| 20 | `count(*) AS rows_read,` | Count every row, including ones with missing fields. The count is 4,500,000. |
| 21 | `count(DISTINCT city_id) AS cities,` | Count different city IDs. The count is 18. |
| 22 | `count(DISTINCT store_id) AS stores,` | Count different store IDs. The count is 898. |
| 23 | `count(DISTINCT product_id) AS products,` | Count different product IDs. The count is 865. |
| 24 | `count(DISTINCT (store_id, product_id)) AS store_products,` | Count unique pairs of IDs. Extra parentheses make each pair one value. There are 50,000 pairs. |
| 25 | `min(sales_date) AS first_day,` | Find the earliest parsed date, 28 March 2024. |
| 26 | `max(sales_date) AS last_day,` | Find the latest parsed date, 25 June 2024. |
| 27 | `count(DISTINCT sales_date) AS days,` | Count distinct dates, 90. First and last dates alone could conceal gaps. |
| 28 | `count(*) FILTER (WHERE store_id IS NULL OR product_id IS NULL OR sales_date IS NULL)` | Restrict this count to rows missing any key component. OR means any of the three conditions suffices. IS NULL checks for missing values. |
| 29 | `AS invalid_keys,` | Label the count from line 28. The result is zero. |
| 30 | `count(*) - count(DISTINCT (store_id, product_id, sales_date)) AS duplicate_rows,` | Subtract distinct keys from the row count. A key repeated three times contributes two extra rows. There were none. |
| 31 | `count(*) FILTER (WHERE complete_hours IS NOT TRUE) AS incomplete_days,` | Count false or unknown completeness checks. IS NOT TRUE includes NULL as well as false. |
| 32 | `count(*) FILTER (WHERE binary_flags IS NOT TRUE) AS nonbinary_days,` | Count rows that failed the binary flag check or whose result was unknown. |
| 33 | `count(*) FILTER (WHERE min_hourly_sale < 0) AS negative_sales_days,` | Count product-days with at least one negative hourly sale. |
| 34 | `count(*) FILTER (WHERE flagged_hours IS DISTINCT FROM reported_hours)` | Compare reconstructed and reported stockout hours. IS DISTINCT FROM treats a missing value on only one side as a difference. Two NULLs compare equal. |
| 35 | `AS stock_count_mismatches,` | Name the count of disagreements. All daily counts reconciled. |
| 36 | `count(*) FILTER (WHERE sales_gap IS NULL) AS missing_sales_totals,` | Count rows where a sales comparison could not be computed. |
| 37 | `count(*) FILTER (WHERE sales_gap > 0.000001) AS sales_total_mismatches,` | Count gaps above an absolute tolerance of one millionth of a normalized unit. This avoids flagging tiny arithmetic rounding differences. |
| 38 | `max(sales_gap) AS max_sales_gap` | Find the largest absolute gap. It was about 1.42 × 10⁻¹⁴, well below the tolerance. |
| 39 | `FROM daily;` | Read the row-level checks from daily and end the statement. |

**What the evidence supports.** The 50,000 pairs across 90 dates allow at most 4,500,000 distinct keys. The audited count reaches that maximum with no duplicates or invalid keys. Every observed pair therefore covers all 90 dates. This check says nothing about items absent from the dataset entirely.

**Three different ways to add values.** For one row containing `[0.1, 0.2]`, `list_sum` adds entries inside the row. Across two rows containing 2 and 3 hits, `sum(hits)` returns 5. A window function like `row_number()` keeps both rows and assigns a position to each.

## Ranking and scoring

[Open baseline.sql](../sql/baseline.sql). A baseline is a simple rule you can compare later ideas against. Ask what one row means after each step.

| Step | One row means | Count |
| --- | --- | ---: |
| train | Product, store, date | 4,500,000 |
| candidates | Eligible product, store, date | 3,948,454 |
| ranked | Same eligible row with a rank | 3,948,454 |
| store_days | One store and date with at least one eligible item | 80,785 |
| Final SELECT | All store-days combined | 1 |

### 1. Who can we check?

| Line | SQL | What it does |
| ---: | --- | --- |
| 1 | `-- One candidate per available product. A single stockout hour is enough` | Explain the unit of analysis. An item can contribute one event on this store-day. |
| 2 | `-- for a hit, even if the product becomes available again later.` | Finish the comment. Later restocking does not erase an earlier afternoon stockout. |
| 3 | `WITH candidates AS (` | Name the first CTE candidates. |
| 4 | `SELECT` | Choose the fields needed to rank and evaluate each product. |
| 5 | `store_id,` | Keep the store so products compete locally. |
| 6 | `dt,` | Keep the date so each day gets its own list. |
| 7 | `product_id,` | Keep the product ID for identification and tie-breaking. |
| 8 | `round(list_sum(hours_sale[7:12]), 6) AS morning_sales,` | Add morning sales from 6 am through the hour starting at 11. Round to six decimals so tiny floating-point errors do not decide ties. |
| 9 | `list_contains(hours_stock_status[13:18], 1) AS afternoon_stockout` | Set the outcome to true if any flag for noon through 5 pm equals 1. This column is used only for scoring. |
| 10 | `FROM train` | Read the training view. |
| 11 | `WHERE hours_stock_status[12] = 0` | Exclude products already flagged out in the last completed hour. WHERE removes those rows from every later step. |
| 12 | `),` | Close the first CTE. The comma signals another named result follows. |

**Is line 9 data leakage?** Leakage occurs when future information influences a decision. The outcome travels alongside each historical row for evaluation. The eligibility rule on line 11 and the ordering on line 18 never read that outcome. Ordering by full-day sales or filtering to afternoon stockouts before ranking would leak future information.

### 2. Who gets the five checks?

| Line | SQL | What it does |
| ---: | --- | --- |
| 13 | `ranked AS (` | Name the second CTE ranked. The original WITH covers all three CTEs. |
| 14 | `SELECT` | Start the output list. |
| 15 | `*,` | Carry forward all candidate columns, including the outcome. |
| 16 | `row_number() OVER (` | Assign consecutive numbers starting at 1. OVER introduces the window, the group and order used in the calculation. |
| 17 | `PARTITION BY store_id, dt` | Restart numbering for each store and date. Without dt, products from different dates would compete for the same five checks. |
| 18 | `ORDER BY morning_sales DESC, product_id` | Higher morning sales come first. For equal sales, smaller product IDs win. This is reproducible and gives no special business meaning to lower IDs. |
| 19 | `) AS sales_rank` | Close the window and call the new integer sales_rank. |
| 20 | `FROM candidates` | Rank eligible candidates only. |
| 21 | `),` | Close ranked and continue to the next CTE. |

At store 86, sales were 0.8, 0.6, 0.5, 0.4, 0.3, 0.3 and 0.0. `ROW_NUMBER()` gives 1, 2, 3, 4, 5, 6, 7. If we ranked by sales alone with `RANK()`, the positions would be 1, 2, 3, 4, 5, 5, 7. Filtering to five could select six products. With the unique ID also in the ordering, that particular tie disappears. The window assigns positions; use a final `ORDER BY` if you also need sorted display.

### 3. What happened in each store?

| Line | SQL | What it does |
| ---: | --- | --- |
| 22 | `store_days AS (` | Name the final CTE store_days. |
| 23 | `SELECT` | Start a grouped summary. |
| 24 | `store_id,` | Identify the store. |
| 25 | `dt,` | Identify the date. Together these two columns define the group. |
| 26 | `max(morning_sales) FILTER (WHERE sales_rank = 5) AS fifth_sales,` | Keep the fifth product's morning sales. Only one row has rank 5, so MAX extracts its single value. If no fifth row exists, MAX returns NULL. |
| 27 | `max(morning_sales) FILTER (WHERE sales_rank = 6) AS sixth_sales,` | Repeat for rank 6. Comparing positions 5 and 6 reveals whether an equal-sales tie crosses the cutoff. |
| 28 | `count(*) AS eligible,` | Count every eligible product in this group. |
| 29 | `count(*) FILTER (WHERE afternoon_stockout) AS events,` | Count all eligible products that ran out in the afternoon, even those ranked below fifth. |
| 30 | `count(*) FILTER (WHERE sales_rank <= 5) AS checks,` | Count the rows actually selected. A store with three eligible products uses three checks. |
| 31 | `count(*) FILTER (WHERE sales_rank <= 5 AND afternoon_stockout) AS hits` | Count rows satisfying both conditions. A selected product must also run out to be a hit. |
| 32 | `FROM ranked` | Read all ranked rows, including the unselected ones. |
| 33 | `GROUP BY store_id, dt` | Collapse rows sharing the same store and date into a single summary. Unlike PARTITION BY, GROUP BY changes the number of rows here. |
| 34 | `)` | End the last CTE. The next SELECT returns the report. |

**Why FILTER instead of WHERE?** A `WHERE sales_rank <= 5` before grouping would erase every unselected stockout. The event count would equal the hit count, producing 100% recall whenever there was a hit. `FILTER` changes only the aggregate it is attached to. It preserves the denominator for recall.

For store 86 on 5 May the group has 7 eligible products, 3 events, 5 checks and 3 hits. Both cutoff values are 0.3.

### 4. How well did the rule perform?

| Line | SQL | What it does |
| ---: | --- | --- |
| 35 | `SELECT` | Combine the store-day summaries into one report. |
| 36 | `count(*) AS active_store_days,` | Count groups with at least one eligible item. The 35 store-days with no eligible products disappeared at line 11. |
| 37 | `count(*) FILTER (WHERE fifth_sales = sixth_sales) AS ties_at_cutoff,` | Count equal sales at ranks 5 and 6. If either is absent the comparison is unknown and is skipped. There were 31,221 ties. |
| 38 | `sum(eligible) AS eligible_product_days,` | Add eligible counts to get 3,948,454 product-day opportunities across stores. |
| 39 | `sum(events) AS afternoon_stockouts,` | Add all eligible stockouts to get 889,977. This is the recall denominator. |
| 40 | `sum(checks) AS total_checks,` | Add all selections to get 403,471 checks. This is the precision denominator. |
| 41 | `sum(hits) AS bestseller_hits,` | Add selected products that ran out to get 131,802. This numerator is common to both metrics. |
| 42 | `-- Each product has checks / eligible probability of being picked at random.` | Explain the uniform random comparison. Each eligible product is equally likely to be selected within its store-day. |
| 43 | `sum(events * checks / eligible) AS expected_random_hits,` | Calculate expected random hits per group, then sum them. The result of 89,086.34 is an average across possible draws, so it can be fractional. |
| 44 | `round(100 * sum(hits) / sum(checks), 2) AS bestseller_precision_pct,` | Of all checks, what percentage identified a stockout? Multiply by 100 and round to two decimal places. Precision is 32.67%. |
| 45 | `round(100 * sum(events * checks / eligible) / sum(checks), 2) AS random_precision_pct,` | Repeat using expected random hits and the same number of checks. Random precision is 22.08%. |
| 46 | `round(100 * sum(hits) / nullif(sum(events), 0), 2) AS bestseller_recall_pct` | Of all eligible stockouts, what percentage did we identify? Recall is 14.81%. NULLIF changes a zero denominator to NULL because recall would be undefined. |
| 47 | `FROM store_days;` | Read the store-day totals and finish. |

Each product at store 86 had a 5/7 chance of a random check. With three events, expected hits were 3 × 5/7 ≈ 2.14. Do that calculation **inside each store-day first**. Pooling all stores would let a quiet store donate unused checks to a busy one.

The full comparison is **10.59 percentage points** higher precision, or about **48% relative improvement** over random. Neither number measures sales recovered. Adding up hits and dividing by total checks gives each check equal weight. Averaging store percentages would give a day with one check the same weight as a day with five.

## The five-check limit

[Open capacity.sql](../sql/capacity.sql). How much recall is even possible? Give a hypothetical manager perfect hindsight. With eight products running out, the manager could flag at most five. With two running out, even a perfect list would have only two hits.

| Line | SQL | What it does |
| ---: | --- | --- |
| 1 | `-- How many afternoon stockouts could five checks ever identify?` | State the question. This is a retrospective upper bound, never a usable noon prediction. |
| 2 | `WITH store_days AS (` | Start a store-day CTE. |
| 3 | `SELECT` | Choose the grouping fields and counts. |
| 4 | `store_id,` | Keep the store ID. |
| 5 | `dt,` | Keep the date. |
| 6 | `count(*) AS eligible,` | Count the available products. |
| 7 | `count(*) FILTER (` | Begin a separate conditional count. |
| 8 | `WHERE list_contains(hours_stock_status[13:18], 1)` | Keep afternoon stockouts for that count, using the same six-hour outcome as the baseline. |
| 9 | `) AS events` | Call the count events. |
| 10 | `FROM train` | Read the training view. |
| 11 | `WHERE hours_stock_status[12] = 0` | Use the same eligibility rule as the baseline. |
| 12 | `GROUP BY store_id, dt` | Produce one record per store and date with at least one eligible product. |
| 13 | `)` | End the CTE. |
| 14 | `SELECT` | Start the overall summary. |
| 15 | `count(*) AS active_store_days,` | Count all 80,785 active store-days. |
| 16 | `count(*) FILTER (WHERE eligible < 5) AS short_lists,` | Count 212 store-days with fewer than five products available to check. |
| 17 | `count(*) FILTER (WHERE events > 5) AS days_over_capacity,` | Count 57,002 store-days with more events than slots. A store can contribute multiple dates. |
| 18 | `sum(events) AS afternoon_stockouts,` | Count the same 889,977 events as the benchmark. A different count would signal an inconsistent comparison. |
| 19 | `sum(least(events, 5)) AS max_possible_hits,` | Take the smaller of events and five for each store-day. Sum those local limits to get 356,057 possible hits. |
| 20 | `sum(greatest(events - 5, 0)) AS unavoidable_misses,` | Take the larger of excess events and zero so a quiet day cannot cancel another day's misses. This gives 533,920 unavoidable misses. |
| 21 | `round(100 * sum(least(events, 5)) / nullif(sum(events), 0), 2) AS max_recall_pct` | Divide maximum hits by all events and express as a percentage. Even perfect foresight tops out at 40.01% recall. |
| 22 | `FROM store_days;` | Read the grouped records and finish. |

### Explain the limit with two stores

| Store | Events | Checks allowed | Best possible hits | Unavoidable misses |
| --- | ---: | ---: | ---: | ---: |
| A | 8 | 5 | 5 | 3 |
| B | 2 | 5 | 2 | 0 |
| Total | 10 | 10 | 7 | 3 |

Taking the minimum **after** summing suggests 10 hits. The local limits permit only 7. The SQL therefore uses `sum(least(events, 5))`.

Our real data reconcile exactly. 131,802 hits + 224,255 additional hits possible with perfect hindsight + 533,920 beyond capacity = 889,977 eligible events. A better ranking could help with some of the 224,255. To investigate the remaining misses, test additional checks or a different allocation of staff. Costs, feasibility and actual prevention would require operational evidence.

## Why the test uses eight made-up rows

[Open the test](../tests/test_baseline.py#L16). These inputs exist only in the test connection. Making the expected answer easy to calculate by hand lets us check for time leakage and counting mistakes independently of the large file.

| Line | SQL | What it does |
| ---: | --- | --- |
| 16 | `db.execute("""` | Python calls DuckDB with a multi-line SQL statement. |
| 17 | `CREATE VIEW train AS` | Give a small example the same view name that the real query expects. |
| 18 | `SELECT` | Build the five columns read by the baseline. |
| 19 | `store_id, product_id, DATE '2024-04-02' AS dt,` | Keep two identifiers and add a date literal shared by these rows. |
| 20 | `[CASE WHEN h = 10 THEN morning WHEN h = 12 THEN later` | Build a list with a CASE expression. Use the morning amount at 10 am and the later amount at noon. |
| 21 | `ELSE 0 END FOR h IN range(24)] AS hours_sale,` | All other hours get zero. The loop uses hour labels 0 through 23. Those become list positions 1 through 24. |
| 22 | `[IF(list_contains(missing, h), 1, 0) FOR h IN range(24)]` | For each hour label h, put 1 in the list if h is in the missing-hours list, otherwise 0. |
| 23 | `AS hours_stock_status` | Name that result hours_stock_status. |
| 24 | `FROM (VALUES` | VALUES creates rows directly in SQL. Line 33 supplies their column names. |
| 25 | `(1, 1, 6,   0, [12, 13, 14]),` | Store 1, product 1 sells six in the morning. Three afternoon hours out still count as one hit. |
| 26 | `(1, 2, 5,   0, [17]),` | Product 2 goes out at 5 pm. This is the last included hour. |
| 27 | `(1, 3, 4,   0, [18]),` | Product 3 goes out at 6 pm. The window has ended, so this is a miss for the selected product. |
| 28 | `(1, 4, 3,   0, []),` | Product 4 stays available. The empty list means no stockout hours. |
| 29 | `(1, 5, 2,   0, []),` | Product 5 wins the two-unit tie with product 6 because its ID is lower. |
| 30 | `(1, 6, 2, 100, [16]),` | Product 6 has 100 in sales at noon. It must stay sixth. The 4 pm stockout is an event the picks miss. |
| 31 | `(1, 7, 9,   0, [11, 12]),` | Product 7 has the strongest morning but was already unavailable at 11 am. It is excluded. |
| 32 | `(2, 1, 1,   0, [13])` | Store 2 has a single product. Both strategies must check it and earn a hit. |
| 33 | `) AS items(store_id, product_id, morning, later, missing)` | Name the example table items and assign the five column names to its values. |

The test runs the original SQL against this view. Store 1 gives 5 checks and 2 hits. Store 2 gives 1 check and 1 hit. Together that is 6 checks, 3 hits and 4 eligible events. Expected random hits are 3 × 5/6 + 1 = 3.5. A simple rule can lose on a tiny example even when it wins across the training set.

## Interview practice

Use a copy named `practice.sql` for experiments. Run it with the same command as the first example. Predict the result before opening each answer.

**1. Change the date in the store-day query to 2024-05-23. Who is excluded, and which products are hits?**

<details>
<summary>Check your reasoning</summary>

Product 44 was already out. The five checks go to 834, 4, 580, 188 and 385. Products 834, 4 and 385 run out. Product 385 was selected even with zero morning sales because the three zero-sales products tied and 385 had the lowest ID.

</details>

**2. Suppose the budget falls to three. What happens to precision and recall?**

In a copy of the baseline, change both `sales_rank <= 5` conditions to `sales_rank <= 3`. Move the boundary comparison from positions 5 and 6 to 3 and 4 and rename the two sales aliases consistently. For the ceiling, change the budget from 5 to 3 in the capacity query.

<details>
<summary>Check the measured results</summary>

The first three picks produced 80,453 hits across 242,226 checks. Precision rose to 33.21% while recall fell to 9.04%. With three checks the best possible recall was 25.53%. That is why precision alone cannot decide the budget.

</details>

**3. Why would an interviewer object to calling 131,802 alerts “prevented stockouts”?**

<details>
<summary>Explain what the evidence shows</summary>

We replayed historic decisions. The outcome tells us a selected product later went out of stock. We have no record of an employee acting on these alerts or whether replenishment was possible. Measuring prevention would require a trial comparing outcomes under the alert policy and normal practice.

</details>

**4. Explain the project in 30 seconds without naming any software.**

<details>
<summary>One possible answer</summary>

I asked which five products a manager should check before the afternoon rush. I ranked products available in the last hour before noon by morning sales, then used the afternoon only to score the choices. About 33 in 100 checks identified a later stockout, compared with 22 expected from random selection. The rule caught about 15% of all eligible stockouts. With five checks per store, even perfect choices could cover only 40%. I would test both a better ranking and the value of extra checks.

</details>
