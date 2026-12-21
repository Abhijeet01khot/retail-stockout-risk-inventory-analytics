# Stockout diagnostics • Phase 6

[Read the findings](../reports/phase6/README.md) · [Hourly measures](#1-read-the-clock) · [Store comparison](#2-compare-the-same-products) · [Promotions](#3-compare-promotion-days) · [Practice](#4-work-a-real-case)

## Run the investigation

With the [PostgreSQL warehouse](postgresql-warehouse.md) running, open PowerShell at the repository root. Run the loader to install the views after pulling the new version. It checks the existing snapshot and keeps the original rows. The export reads a consistent snapshot and runs 12 checks before writing six CSV files.

```powershell
.\.venv\Scripts\python.exe scripts/load_warehouse.py
.\.venv\Scripts\python.exe scripts/diagnostics.py
.\.venv\Scripts\python.exe scripts/local_pg.py psql
```

In psql, run the five example queries, then leave the client.

```sql
\i sql/postgres/09_investigation.sql
\q
```

The chart is included. To regenerate it with the project environment, install the optional plotting package and run the chart script in PowerShell.

```powershell
.\.venv\Scripts\python.exe -m pip install matplotlib==3.11.2
.\.venv\Scripts\python.exe scripts/plot_availability.py
```

## 1. Read the clock

One product at one store in one hourly slot is **one product-hour**. We have 4,500,000 daily rows × 16 slots = 72,000,000 product-hours. Phase 5 exposed 108 million across all 24 hours. The change is a narrower window.

Consider six consecutive flags for a single product.

| Hour starting | 06 | 07 | 08 | 09 | 10 | 11 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Current flag | 1 | 1 | 0 | 0 | 1 | 1 |
| Available one hour earlier within window? | Unknown | No | No | Yes | Yes | No |
| Newly flagged? | Unknown | No | No | No | Yes | No |

There are four flagged slots, two visible runs and one observed transition into stockout. The first flag counts toward run length but may have started overnight. The transition rate has only two eligible observations here, at 9 and 10, so the rate across those opportunities is 1/2. Counting all six as eligible would change the question.

![Hourly stockout measures](../reports/phase6/hourly.png)

In the full dataset at 5 pm, 1,320,335 flags divided by 4,500,000 observations gives **29.34%**. Of 3,420,569 observations available at 4 pm, 248,675 became flagged at 5 pm, giving **7.27%**. The denominators differ. Neither rate is a predicted probability for an individual product.

### [06_availability.sql](../sql/postgres/06_availability.sql)

| Line | SQL | Purpose |
| ---: | --- | --- |
| 1 | `-- All products, all days, 06:00 through 21:59. No transition across the opening boundary.` | State the window. Do not infer a new event at opening. |
| 2 | `CREATE OR REPLACE VIEW reporting.hourly_availability AS` | Save the hourly results as a view. |
| 3 | `WITH observations AS (` | Start a common table expression with the observations needed for each hour. |
| 4 | `SELECT h.hour_of_day,` | Keep the clock hour. |
| 5 | `f.stockout_flags[h.hour_of_day + 1] AS current_flag,` | PostgreSQL array positions start at one. Add one to get the current flag. |
| 6 | `CASE WHEN h.hour_of_day > 6 THEN f.stockout_flags[h.hour_of_day] END AS previous_flag` | For hours after 6, read the preceding slot. Without an ELSE the opening value is NULL. |
| 7 | `FROM warehouse.fact_product_day AS f` | Read one product-day at a time. |
| 8 | `CROSS JOIN warehouse.dim_hour AS h` | Pair it with the hour dimension. |
| 9 | `WHERE h.is_trading_hour` | Keep the 16 hours from 6 through 21. |
| 10 | `)` | Close the intermediate query. |
| 11 | `SELECT hour_of_day, count(*) AS observations,` | Count all observations per clock hour. |
| 12 | `sum(current_flag) AS flagged,` | The flags are binary. Adding them counts flagged rows. |
| 13 | `count(*) FILTER (WHERE previous_flag = 0) AS previously_available,` | Count opportunities for a new flag. The previous slot must be zero. |
| 14 | `count(*) FILTER (WHERE previous_flag = 0 AND current_flag = 1) AS new_flags,` | Require a move from zero to one. A second consecutive one cannot count again. |
| 15 | `round(100 * avg(current_flag), 2) AS stockout_pct,` | The average of zeros and ones equals their flagged share. |
| 16 | `round(100 * avg(current_flag) FILTER (WHERE previous_flag = 0), 2) AS transition_pct` | Restrict that average to previous zeros. At 6 am the result is NULL because the denominator is empty. |
| 17 | `FROM observations` | Read the paired flags. |
| 18 | `GROUP BY hour_of_day;` | Collapse to one row per clock hour. |
| 20 | `-- Count a consecutive run once. An opening flag starts a visible run,` | Explain where a run starts. |
| 21 | `-- even though the actual episode may have started before the reporting window.` | Warn that the true start time is unknown at opening. |
| 22 | `CREATE OR REPLACE VIEW reporting.availability_summary AS` | Define an overall summary. |
| 23 | `WITH totals AS (` | Combine all 16 hourly results. |
| 24 | `SELECT sum(observations) AS product_hours, sum(flagged) AS flagged_hours,` | Count the observation slots and the flagged slots. |
| 25 | `sum(new_flags) + sum(flagged) FILTER (WHERE hour_of_day = 6) AS visible_runs` | Each new transition starts one run. Include flags already present at 6 am to count all visible runs. |
| 26 | `FROM reporting.hourly_availability` | Read the hourly report. |
| 27 | `)` | Finish the aggregation. |
| 28 | `SELECT product_hours, flagged_hours, visible_runs,` | Show totals before deriving rates. |
| 29 | `round(100 * (product_hours - flagged_hours) / product_hours, 2) AS availability_pct,` | Divide unflagged hours by all product-hours. |
| 30 | `round(flagged_hours / nullif(visible_runs, 0), 2) AS mean_visible_run_hours` | Divide flags by runs. NULLIF handles a snapshot with no runs. |
| 31 | `FROM totals;` | Read the single row of totals. |
| 33 | `CREATE OR REPLACE VIEW reporting.category_availability AS` | Define a category report. |
| 34 | `SELECT p.first_category_id, count(*) AS product_days,` | Count the daily rows behind each category. |
| 35 | `sum(f.stockout_hours) AS flagged_hours,` | Sum the flags for workload. |
| 36 | `round(100 * avg(f.stockout_hours) / 16, 2) AS stockout_pct` | Divide the mean daily flag count by 16. This works because every row has a full window. |
| 37 | `FROM warehouse.fact_product_day AS f` | Read daily facts. |
| 38 | `JOIN warehouse.dim_product AS p USING (product_id)` | Join on the unique product identifier to avoid multiplying rows. |
| 39 | `GROUP BY p.first_category_id;` | Produce one row per first-level category. |
| 41 | `CREATE OR REPLACE VIEW reporting.product_recurrence AS` | Define a recurrence view. |
| 42 | `WITH pairs AS (` | Aggregate each store-product pair first. |
| 43 | `SELECT store_id, product_id, sum(stockout_hours) AS flagged_hours,` | Total observed flags over 90 days. |
| 44 | `count(*) FILTER (WHERE stockout_hours > 0) AS flagged_days,` | Count days with at least one flag. |
| 45 | `count(*) FILTER (WHERE stockout_hours = 16) AS full_days` | Count days flagged across the whole reporting window. |
| 46 | `FROM warehouse.fact_product_day` | Read daily facts. |
| 47 | `GROUP BY store_id, product_id` | Group by both identifiers. |
| 48 | `)` | Finish the pair calculation. |
| 49 | `SELECT *, round(100.0 * sum(flagged_hours) OVER (` | Start the running share of flagged hours. |
| 50 | `ORDER BY flagged_hours DESC, store_id, product_id ROWS UNBOUNDED PRECEDING` | Sort largest first, breaking ties by IDs. The window frame includes the first row through the current row. |
| 51 | `) / sum(flagged_hours) OVER (), 5) AS cumulative_pct` | Divide by total flags across all rows. Keep five decimals so the cumulative share is useful at the 80% cutoff. |
| 52 | `FROM pairs;` | Read the pair results. |

**Why test the 80/20 rule?** A running share tells us whether a small number of pairs dominates exposure. The first 10,000 pairs contributed 4,690,143 of 14,311,536 flagged slots (32.77%). A rule of thumb would have overstated the benefit of a short watchlist.

## 2. Compare the same products

Suppose three stores selling one product record 60, 30 and 50 flagged hours in the same period. For the first store the other two average (30 + 50) / 2 = 40 hours. Its gap is +20. Including itself would move the reference toward its own result. If only one store stocks the item, no comparison exists.

The verified training split has 90 days per pair. I used three 30-day periods to avoid comparing a partial March with a full April. The dates are 28 March–26 April, 27 April–26 May and 27 May–25 June. These are analytical choices for this snapshot. Change the anchor and denominator if the coverage changes.

### [07_store_priority.sql](../sql/postgres/07_store_priority.sql)

| Line | SQL | Purpose |
| ---: | --- | --- |
| 1 | `-- The audited snapshot has 90 complete days per store-product pair.` | The balanced snapshot makes raw hours comparable within each block. |
| 2 | `-- Use three equal blocks rather than partial calendar months.` | Specify equal periods. |
| 3 | `CREATE OR REPLACE VIEW reporting.store_peer_blocks AS` | Create the detailed store comparison. |
| 4 | `WITH product_blocks AS (` | Start with one row per product, store and period. |
| 5 | `SELECT store_id, product_id,` | Keep the identifiers. |
| 6 | `1 + (sales_date - DATE '2024-03-28') / 30 AS period_no,` | Date subtraction gives elapsed days. Integer division makes offsets 0–29 the first period, then add one to label it. |
| 7 | `sum(stockout_hours) AS flagged_hours` | Add all flagged hours within each product block. |
| 8 | `FROM warehouse.fact_product_day` | Read daily rows. |
| 9 | `GROUP BY store_id, product_id, period_no` | Collapse 30 days to one result per combination. |
| 10 | `), peers AS (` | Build the comparison without losing store IDs. |
| 11 | `SELECT *,` | Keep each product-block observation. |
| 12 | `(sum(flagged_hours) OVER cohort - flagged_hours)` | Compute total peer hours by removing the current store from the window sum. |
| 13 | `/ nullif(count(*) OVER cohort - 1, 0) AS other_store_hours` | Remove the store from the count too. NULLIF prevents division by zero for an exclusive product. |
| 14 | `FROM product_blocks` | Use the grouped rows. |
| 15 | `WINDOW cohort AS (PARTITION BY product_id, period_no)` | Define a reusable window over stores carrying the same product in the same period. |
| 16 | `)` | Close the comparison step. |
| 17 | `SELECT store_id, period_no, count(*) AS products,` | Count products carried in the store and period. |
| 18 | `count(other_store_hours) AS matched_products,` | COUNT(column) omits NULL. This counts products with at least one other store. |
| 19 | `sum(flagged_hours) AS flagged_hours,` | Sum all flags for the store, including products without peers. |
| 20 | `sum(flagged_hours - other_store_hours) AS gap_hours` | Subtract the other-store mean before summing. Unmatched products drop out of this difference. |
| 21 | `FROM peers` | Read the product comparisons. |
| 22 | `GROUP BY store_id, period_no;` | Keep three rows per store. |
| 24 | `-- Volume prioritizes the workload. The rate puts small and large stores in context.` | Explain why volume and rate coexist. |
| 25 | `CREATE OR REPLACE VIEW reporting.store_priority AS` | Combine periods into a store report. |
| 26 | `SELECT store_id, max(products) AS products, max(matched_products) AS matched_products,` | The assortment is stable in this snapshot. MAX avoids counting the same products three times. |
| 27 | `sum(flagged_hours) AS flagged_hours,` | Sum the 90 days of flagged hours. |
| 28 | `count(*) FILTER (WHERE gap_hours > 0) AS blocks_above_peers,` | Count how often the store exceeded its own product benchmark. |
| 29 | `round(sum(gap_hours), 2) AS gap_hours,` | Add the signed differences before rounding. A negative gap means fewer flags than peers. |
| 30 | `round(100 * sum(gap_hours) / nullif(sum(matched_products) * 30 * 16, 0), 2) AS gap_pp` | Divide the gap by the matched observation slots. Multiplication by 100 expresses the difference in percentage points. |
| 31 | `FROM reporting.store_peer_blocks` | Read period-level results. |
| 32 | `GROUP BY store_id;` | Return one row per store. |
| 34 | `-- Use all 90 store-days, including days with no eligible products.` | Keep even days with no possible noon checks. |
| 35 | `CREATE OR REPLACE VIEW reporting.store_capacity AS` | Create the staffing comparison separately. |
| 36 | `WITH days AS (` | Build a daily count. |
| 37 | `SELECT store_id, sales_date,` | Identify the local decision. |
| 38 | `count(*) FILTER (WHERE stockout_flags[12] = 0` | Require availability at 11 am, as in Phase 4. |
| 39 | `AND 1 = ANY(stockout_flags[13:18])) AS events` | Count one event per eligible item with any afternoon flag. |
| 40 | `FROM warehouse.fact_product_day` | Read the entire daily fact table. |
| 41 | `GROUP BY store_id, sales_date` | Keep a zero count when nothing qualifies. WHERE would remove those groups. |
| 42 | `)` | Close the daily step. |
| 43 | `SELECT store_id, count(*) AS days_observed,` | Count days at each location. |
| 44 | `count(*) FILTER (WHERE events > 5) AS days_over_capacity,` | How often did events outnumber the five slots? |
| 45 | `sum(greatest(events - 5, 0)) AS beyond_five` | Sum positive daily excess. A quiet Tuesday cannot free staff for the previous Monday. |
| 46 | `FROM days` | Read all store-days. |
| 47 | `GROUP BY store_id;` | Combine dates by store. |

**Check the ranking.** The peer comparison covers 49,850 of 50,000 pairs. Of 898 stores, 110 exceeded their same-product averages in all three periods. Within those 110, store 564 had the largest positive total gap. Its period gaps were approximately 1,466, 1,206 and 1,640 flagged hours. Divide the unrounded total by 94 × 90 × 16 to get +3.19 percentage points. Store 684 had a larger rate gap (+3.34 points) but fewer excess hours. Prioritizing volume is a choice.

The comparison does not adjust for local demand, opening policies or supply routes. An excess is a reason to investigate. It is not a count of preventable events. Compare that with store 235, where even picking perfectly at noon would leave 2,918 eligible events beyond capacity.

## 3. Compare promotion days

Use the activity flag as the campaign proxy. The discount factor has 34 values above one and 16,039 zeros. We preserved those rows. Assuming every discount means an active campaign would substitute a different definition.

### [08_promotions.sql](../sql/postgres/08_promotions.sql)

| Line | SQL | Purpose |
| ---: | --- | --- |
| 1 | `-- The source activity flag is our promotion indicator. Discount is a separate field.` | Document the indicator. |
| 2 | `CREATE OR REPLACE VIEW reporting.promotion_comparison AS` | Name the comparison view. |
| 3 | `WITH cells AS (` | Build groups that hold store, product and weekday constant. |
| 4 | `SELECT store_id, product_id, extract(isodow FROM sales_date) AS weekday,` | ISO day of week ranges from Monday 1 through Sunday 7. |
| 5 | `count(*) FILTER (WHERE promotion) AS on_days,` | Count promotion days. |
| 6 | `count(*) FILTER (WHERE NOT promotion) AS off_days,` | Count regular days. |
| 7 | `sum(stockout_hours) FILTER (WHERE promotion) AS on_hours,` | Add promotion-day flags. |
| 8 | `sum(stockout_hours) FILTER (WHERE NOT promotion) AS off_hours` | Add regular-day flags. |
| 9 | `FROM warehouse.fact_product_day` | Read daily records. |
| 10 | `GROUP BY store_id, product_id, weekday` | Make separate groups for each combination. |
| 11 | `), rates AS (` | Calculate two rates within each group. |
| 12 | `SELECT *, 100.0 * on_hours / (16 * nullif(on_days, 0)) AS on_pct,` | Use a decimal numerator. No promotion days means no observed rate. |
| 13 | `100.0 * off_hours / (16 * nullif(off_days, 0)) AS off_pct` | Apply the same rule to regular days. |
| 14 | `FROM cells` | Read grouped counts. |
| 15 | `), comparisons AS (` | Start the comparison table. |
| 16 | `SELECT 'pooled' AS method, count(*) AS groups_included, sum(on_days + off_days) AS product_days,` | Count all groups and daily observations. |
| 17 | `100 * sum(on_hours) / (16 * sum(on_days)) AS promo_pct,` | Total flagged hours divided by promotion hours gives the pooled rate. |
| 18 | `100 * sum(off_hours) / (16 * sum(off_days)) AS regular_pct` | Calculate its regular-day counterpart. |
| 19 | `FROM rates` | Read all groups including those with only one condition. |
| 20 | `UNION ALL` | Stack the pooled and matched results. |
| 21 | `SELECT 'matched_' \|\| minimum_days, count(*), sum(on_days + off_days),` | Use the threshold in the row label and report coverage. |
| 22 | `avg(on_pct), avg(off_pct)` | Give every included group equal weight for both conditions. |
| 23 | `FROM rates CROSS JOIN (VALUES (1), (3)) AS cutoffs(minimum_days)` | Evaluate the same calculation for thresholds of one and three days. |
| 24 | `WHERE least(on_days, off_days) >= minimum_days` | The smaller count must meet the threshold, so both conditions must qualify. |
| 25 | `GROUP BY minimum_days` | Compute one result for each threshold. |
| 26 | `)` | End the comparison. |
| 27 | `SELECT method, groups_included, product_days, round(promo_pct, 2) AS promo_pct,` | Keep counts alongside the rounded rates. |
| 28 | `round(regular_pct, 2) AS regular_pct, round(promo_pct - regular_pct, 2) AS gap_pp` | Subtract before rounding. This is a percentage point gap. |
| 29 | `FROM comparisons;` | Return the three comparisons. |

| Method | Product-days included | Promotion | Regular | Gap |
| --- | ---: | ---: | ---: | ---: |
| Pool all hours | 4,500,000 | 20.56% | 19.46% | +1.10 pp |
| Match store, product and weekday | 3,177,068 | 22.20% | 18.08% | +4.12 pp |
| Require three days each way | 1,989,704 | 21.82% | 17.92% | +3.90 pp |

The first matched calculation averages 246,997 groups covering 70.6% of daily rows. It changes both the sample and the weights. A group containing twelve regular Mondays and one promotional Monday receives the same weight as a more balanced group. The stricter cut checks sensitivity to thin comparisons. Seasonal demand and campaign targeting may still explain part of the gap.

## 4. Work a real case

### [09_investigation.sql](../sql/postgres/09_investigation.sql)

| Line | SQL | Purpose |
| ---: | --- | --- |
| 1 | `-- 1. Is there an earlier warning than peak unavailability?` | Compare timing signals. |
| 2 | `SELECT hour_of_day, previously_available, new_flags, transition_pct, stockout_pct` | Keep the counts that explain the rates. |
| 3 | `FROM reporting.hourly_availability` | Read the hourly view. |
| 4 | `ORDER BY hour_of_day;` | Show hours chronologically. |
| 6 | `-- 2. Rank stores only after checking persistence across the three periods.` | Find repeated gaps. |
| 7 | `SELECT store_id, matched_products, products, gap_hours, gap_pp, days_over_capacity, beyond_five` | Expose both product coverage and staffing pressure. |
| 8 | `FROM reporting.store_priority JOIN reporting.store_capacity USING (store_id)` | Join two store-level views on a shared key. |
| 9 | `WHERE blocks_above_peers = 3` | Require a positive gap in every period. |
| 10 | `ORDER BY gap_hours DESC NULLS LAST, store_id` | Prioritize hours of exposure. Break any ties by ID. |
| 11 | `LIMIT 5;` | Show five stores for follow-up. |
| 13 | `-- 3. Can a noon review even reach this item?` | Investigate one store in detail. |
| 14 | `SELECT product_id, sum(stockout_hours) AS flagged_hours,` | Total flagged hours by product. |
| 15 | `count(*) FILTER (WHERE stockout_hours > 0) AS flagged_days,` | Count affected days. |
| 16 | `count(*) FILTER (WHERE stockout_hours = 16) AS full_window_days,` | Count full-window days. |
| 17 | `count(*) FILTER (WHERE stockout_flags[12] = 0) AS eligible_at_noon,` | Check eligibility at the decision point. |
| 18 | `count(*) FILTER (WHERE stockout_flags[12] = 0` | Start from that same eligible set. |
| 19 | `AND 1 = ANY(stockout_flags[13:18])) AS eligible_events` | Count products later flagged during the six-hour target window. |
| 20 | `FROM warehouse.fact_product_day` | Use daily facts so a day counts once per product. |
| 21 | `WHERE store_id = 564` | Restrict the investigation to the highest priority store. |
| 22 | `GROUP BY product_id` | Group days for each product. |
| 23 | `ORDER BY flagged_hours DESC, product_id` | Order by flagged hours and ID. |
| 24 | `LIMIT 5;` | Inspect the five largest totals. |
| 26 | `-- 4. What changes if we require several observations under each condition?` | Introduce the sensitivity check. |
| 27 | `SELECT * FROM reporting.promotion_comparison ORDER BY method;` | Compare the pooled and both matched estimates. |
| 29 | `-- 5. Do flags rule out sales during those same hours?` | Check whether a stockout flag necessarily means zero recorded sales. |
| 30 | `SELECT count(*) AS full_window_days,` | Count the full-window days. |
| 31 | `count(*) FILTER (WHERE 0 < ANY(hourly_sales[7:22])) AS days_with_sales` | Count cases where any of those same 16 hours had positive sales. |
| 32 | `FROM warehouse.fact_product_day` | Read the daily observations. |
| 33 | `WHERE stockout_hours = 16;` | Keep days with 16 flagged hours. |

**Product 129 at store 564.** It was flagged in 1,075 of 1,440 slots and on 78 days. On 56 days every slot was flagged. At 11 am it was available on 26 days. Of those, 11 had an afternoon event. The other 64 days were outside the noon decision. Checking opening supply and verifying the flag definition would address a question the ranking cannot answer.

**A useful limit for Phase 7.** Across the network, 22,299 of 181,791 full-window days had some recorded sales during the window. A transaction and a stockout can occur within one hourly bucket. The data cannot tell us which minute the stock changed. Estimate unmet demand separately from observed sales and document the uncertainty.

### Practice before an interview

**1. If 40.99% were out at 9 pm, why investigate earlier?**

<details><summary>Answer</summary>

The 9 pm figure includes ongoing problems. The highest transition rate was 7.27% at 5 pm. A pilot should allow enough lead time to act before that period and measure whether the change helps.

</details>

**2. Which store would you investigate if the decision were extra staffing?**

<details><summary>Answer</summary>

Store 235 had the greatest count beyond five. Store 564 led the persistent same-product exposure ranking. A staffing case still needs check time, staffing costs and evidence that staff could intervene.

</details>

**3. Do matched results prove promotions cause stockouts?**

<details><summary>Answer</summary>

No. We held product, store and weekday constant, yet planned promotions can still coincide with unusual demand. Test a specific intervention such as extra pre-campaign stock checks, track spoilage and compare with usual practice.

</details>

**4. Which query change would turn this into a different study?**

<details><summary>Answer</summary>

Changing the start hour in the hourly view also requires changing the boundary used for previous flags, the opening count and the denominator. Changing only one would make the measures inconsistent.

</details>
