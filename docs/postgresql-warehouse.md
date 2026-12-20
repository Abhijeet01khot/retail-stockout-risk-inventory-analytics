# From a Parquet file to a PostgreSQL warehouse

[Setup](#run-it-on-windows) · [Model](#what-one-row-means) · [Staging](#1-stage-the-file) · [Dimensions](#2-build-the-dimensions) · [Facts](#3-load-and-check-the-facts) · [Views](#4-rank-first-score-later) · [Worked example](#5-follow-product-385) · [Practice](#interview-practice)

The question is still **which five products should a store manager check at noon?** In [Phase 4](sql-walkthrough.md) DuckDB answered it directly from a file. Here PostgreSQL stores a validated snapshot, enforces keys and shares the same definitions across reports.

## Run it on Windows

For this machine the instance has already been initialized. From the project root:

```powershell
.\.venv\Scripts\python.exe scripts/local_pg.py status
.\.venv\Scripts\python.exe scripts/local_pg.py psql
```

If the server is stopped, run `.\.venv\Scripts\python.exe scripts/local_pg.py start` first. In the **psql** prompt, type the following. Backslash commands belong to psql. SQL statements end with a semicolon.

```sql
\dt warehouse.*
\dv reporting.*
\d warehouse.fact_product_day
\i sql/postgres/05_example.sql
SELECT * FROM reporting.benchmark;
\q
```

These commands list tables, list views, describe the main fact table, run an example file, calculate the full comparison and leave the client. The comparison reads millions of rows. Closing psql leaves the server running. After closing clients use `.\.venv\Scripts\python.exe scripts/local_pg.py stop` in PowerShell to stop just this instance.

### Reproduce on a fresh machine

1. Follow the [Python and data setup](../README.md#reproduce-the-results). Use Python 3.14 and PostgreSQL 17. The Windows helper expects the PostgreSQL binaries under `C:\Program Files\PostgreSQL\17\bin`. Set `PG_BIN` if yours are elsewhere.
2. Run `.\.venv\Scripts\python.exe scripts/local_pg.py init` **once**. This runs initdb, starts the server and creates a regular login and database, both called `stocksight`. It refuses to overwrite the local project directory. This server listens only on 127.0.0.1 port 55432. It is separate from any installed system service and starts manually after a reboot.
3. Run `.\.venv\Scripts\python.exe scripts/load_warehouse.py`. It verifies the file hash, loads the data and compares PostgreSQL with the original DuckDB queries. Expect a large temporary CSV and several minutes on the first run. Later runs check the existing snapshot and refresh the reporting definitions. They do not reload or append data.

The database files, log and generated password files stay under `%LOCALAPPDATA%\StockSight`, outside Git and OneDrive. The [helper](../scripts/local_pg.py) uses the regular login for psql. Treat that folder as private. For an existing dedicated empty database on another platform, supply a libpq connection string through `STOCKSIGHT_DSN` to the [loader](../scripts/load_warehouse.py) instead of running the Windows helper. Do not commit credentials.

## What one row means

A **database** is a named collection of objects. A **schema** groups related objects inside a database. In `warehouse.dim_store`, the schema is `warehouse` and the table is `dim_store`. A **dimension** describes something you group by. A **fact** records a measurement at a specific grain. A **view** saves the query that computes a result.

| Relation | One row per | Rows |
| --- | --- | ---: |
| dim_store | Store | 898 |
| dim_product | Product | 865 |
| dim_date | Calendar day | 90 |
| dim_hour | Hour of day | 24 |
| fact_weather | Store and day | 80,820 |
| fact_product_day | Store, date and product | 4,500,000 |
| fact_hourly_sales (view) | Store, date, product and hour | 108,000,000 |

```mermaid
flowchart LR
    S[dim_store] --> F[fact_product_day]
    P[dim_product] --> F
    D[dim_date] --> F
    S --> W[fact_weather]
    D --> W
    F --> H[Hourly sales view]
    T[dim_hour] --> H
    F --> N[Noon ranking]
    N --> R[Scored products]
    F --> R
    R --> G[Store-day totals]
    G --> B[Benchmark]
```

The product-day fact forms a star with store, date and product. A second fact shares the store and date dimensions. The arrows show information flow, including views. The **primary key** uniquely identifies a row. A **foreign key** requires the referenced row to exist. Here the source IDs are stable in the snapshot, so we can use them directly. Keeping changing product categories over time would require a separate history design.

A warehouse can hold more than one grain. Repeating a temperature on every product would give stores with more products extra weight in a weather average. Compute weather metrics from the weather table at its own grain.

## 1. Stage the file

The [loader](../scripts/load_warehouse.py) uses two SQL engines. DuckDB reads Parquet and writes a temporary CSV. Python sends that CSV in 1 MiB blocks through PostgreSQL's `COPY stage_daily FROM STDIN WITH (FORMAT CSV)`. STDIN means the client streams bytes to the server. The PostgreSQL service never needs access to your OneDrive folder.

### [01_stage.sql](../sql/postgres/01_stage.sql) · Set the types

| Line | SQL | How to read it |
| ---: | --- | --- |
| 1 | `-- This table belongs to the current connection and disappears on commit.` | Explain the lifetime of this table. |
| 2 | `CREATE TEMP TABLE stage_daily (` | CREATE TEMP TABLE creates a private work table for this connection. |
| 3 | `store_id integer NOT NULL,` | A whole number identifies a store. NOT NULL rejects a missing value. |
| 4 | `city_id integer NOT NULL,` | City describes the store. |
| 5 | `product_id integer NOT NULL,` | A product can recur at many stores. |
| 6 | `management_group_id integer NOT NULL,` | Top-level grouping of the product. |
| 7 | `first_category_id integer NOT NULL,` | First category level. |
| 8 | `second_category_id integer NOT NULL,` | Second category level. |
| 9 | `third_category_id integer NOT NULL,` | Most detailed category in this file. |
| 10 | `sales_date date NOT NULL,` | Convert the date text into a calendar date. |
| 11 | `holiday boolean NOT NULL,` | Accept a true/false holiday indicator. PostgreSQL accepts 0 and 1 as boolean input. |
| 12 | `precipitation double precision NOT NULL,` | Keep the source precipitation measurement in floating-point form. |
| 13 | `temperature double precision NOT NULL,` | Carry the daily temperature. |
| 14 | `humidity double precision NOT NULL,` | Carry the daily humidity. |
| 15 | `wind_level double precision NOT NULL,` | Carry the wind measure. |
| 16 | `discount double precision NOT NULL,` | Keep the original discount factor. Profiling found 34 above 1 and 16,039 zeros. Their causes are unknown. |
| 17 | `promotion boolean NOT NULL,` | Represent activity_flag as a boolean promotion indicator for analysis. |
| 18 | `daily_sales numeric(9,3) NOT NULL,` | NUMERIC(9,3) means nine decimal digits altogether, three after the point. The source matches thousandths within floating-point noise. |
| 19 | `reported_stockout_hours smallint NOT NULL,` | Carry the source's 6 am to 10 pm stockout-hour count for checking. |
| 20 | `sales numeric(9,3)[] NOT NULL,` | Square brackets declare a list of exact decimal quantities. |
| 21 | `flags smallint[] NOT NULL` | Store the hourly status codes as small integers. |
| 22 | `) ON COMMIT DROP;` | Discard the staging table when the transaction commits. Closing the connection also removes it. |

### [export.duckdb.sql](../sql/postgres/export.duckdb.sql) · Fill staging in the same column order

| Line | SQL | How to read it |
| ---: | --- | --- |
| 1 | `-- DuckDB reads the verified Parquet. PostgreSQL text arrays use braces.` | This file uses DuckDB SQL. The receiving database expects braces around array elements. |
| 2 | `SELECT store_id, city_id, product_id, management_group_id,` | Start with the store, city, product and management IDs. |
| 3 | `first_category_id, second_category_id, third_category_id,` | Select category IDs in hierarchy order. |
| 4 | `dt, holiday_flag, precpt, avg_temperature, avg_humidity, avg_wind_level,` | Map source date, holiday and the four weather columns by position. |
| 5 | `discount, activity_flag, sale_amount, stock_hour6_22_cnt,` | Pass through the discount, promotion flag and daily control totals. |
| 6 | `'{' \|\| array_to_string(hours_sale, ',') \|\| '}' AS sales,` | Join sales values with commas and concatenate braces. For example, {0,0.1,0.2} is PostgreSQL array syntax. |
| 7 | `'{' \|\| array_to_string(hours_stock_status, ',') \|\| '}' AS flags` | Repeat for the stock flags. CSV quoting keeps each whole array together as one field. |
| 8 | `FROM train` | Read the verified training view. The loader encloses this query inside COPY for export. |

The export file is local and temporary. The database transaction begins when the loader checks for the existing fact table. A Python exception or a PostgreSQL error rolls back this run's database changes. On a repeat run, the loader validates the existing snapshot and rebuilds the views without appending duplicate facts.

## 2. Build the dimensions

[02_dimensions.sql](../sql/postgres/02_dimensions.sql) separates each description from the repeated measurements. A table definition says which rows are legal. An INSERT supplies the rows. The SQL below runs once on a fresh database.

| Line | SQL | How to read it |
| ---: | --- | --- |
| 1 | `CREATE SCHEMA warehouse;` | Create a namespace for stored measurements and their dimensions. |
| 2 | `CREATE SCHEMA reporting;` | Group business-facing queries in a separate namespace. |
| 4 | `CREATE TABLE warehouse.dim_store (` | Define the table describing stores. |
| 5 | `store_id integer PRIMARY KEY,` | Require a unique and present ID for each store. The primary key creates a unique B-tree index. |
| 6 | `city_id integer NOT NULL` | Keep the city as a required property. Multiple stores can share a city. |
| 7 | `);` | Close the store definition. |
| 9 | `CREATE TABLE warehouse.dim_product (` | Start the product dimension. |
| 10 | `product_id integer PRIMARY KEY,` | Use the product ID as its key. |
| 11 | `management_group_id integer NOT NULL,` | Keep the product's management group. |
| 12 | `first_category_id integer NOT NULL,` | Record the broad category. |
| 13 | `second_category_id integer NOT NULL,` | Record the middle category. |
| 14 | `third_category_id integer NOT NULL` | Record the finest category. |
| 15 | `);` | Finish the product definition. |
| 17 | `CREATE TABLE warehouse.dim_date (` | Start the calendar dimension. |
| 18 | `sales_date date PRIMARY KEY,` | Use the date itself as its key. |
| 19 | `iso_weekday smallint NOT NULL CHECK (iso_weekday BETWEEN 1 AND 7),` | Constrain weekday numbers to 1 through 7, Monday through Sunday. |
| 20 | `month_start date NOT NULL,` | Store the first calendar day of the month for grouping. |
| 21 | `holiday boolean NOT NULL` | A date carries the holiday designation from the original market. |
| 22 | `);` | Finish the calendar definition. |
| 24 | `CREATE TABLE warehouse.dim_hour (` | Create a small lookup table for hourly queries. |
| 25 | `hour_of_day smallint PRIMARY KEY CHECK (hour_of_day BETWEEN 0 AND 23),` | Use integer hours from 0 through 23 as keys. |
| 26 | `is_trading_hour boolean NOT NULL` | Record whether the hour belongs to the source's 6 am to 10 pm reporting window. |
| 27 | `);` | Close the hour table. |
| 29 | `-- DISTINCT removes repeated descriptions. Conflicting descriptions fail the key.` | A warning about conflicting dimension descriptions. DISTINCT considers the full selected combination. |
| 30 | `INSERT INTO warehouse.dim_store` | Name the destination for store descriptions. |
| 31 | `SELECT DISTINCT store_id, city_id FROM stage_daily;` | Insert one row per unique store and city combination. If a store has two cities, the primary key rejects the second row. |
| 33 | `INSERT INTO warehouse.dim_product` | Name the product destination. |
| 34 | `SELECT DISTINCT product_id, management_group_id, first_category_id,` | Take the product, management group and first category together. |
| 35 | `second_category_id, third_category_id` | Include both remaining category levels in the distinct combination. |
| 36 | `FROM stage_daily;` | Use descriptions in the staged snapshot. |
| 38 | `INSERT INTO warehouse.dim_date` | Insert the calendar rows. |
| 39 | `SELECT DISTINCT sales_date, extract(isodow FROM sales_date),` | Select each date with its ISO weekday. |
| 40 | `date_trunc('month', sales_date::timestamp)::date, holiday` | Truncate the timestamp to the month's start, convert back to date and carry the holiday flag. |
| 41 | `FROM stage_daily;` | Read the stage. Different holiday flags on the same day would conflict with the key. |
| 43 | `INSERT INTO warehouse.dim_hour` | Prepare to populate the lookup table. |
| 44 | `SELECT h, h BETWEEN 6 AND 21 FROM generate_series(0, 23) AS hours(h);` | Generate all 24 hour numbers, mark 6 through 21 inclusive as trading hours for this analysis. |
| 46 | `-- Weather is observed once per store-day. It is shared by every product.` | State why weather needs a different grain. |
| 47 | `CREATE TABLE warehouse.fact_weather (` | Define one weather record per store-day. |
| 48 | `store_id integer REFERENCES warehouse.dim_store,` | Require a known store. REFERENCES with no target column uses the referenced primary key. |
| 49 | `sales_date date REFERENCES warehouse.dim_date,` | Require a known date. |
| 50 | `precipitation double precision NOT NULL,` | Store the precipitation measure. |
| 51 | `temperature double precision NOT NULL,` | Keep the day's average temperature. |
| 52 | `humidity double precision NOT NULL,` | Keep the day's humidity. |
| 53 | `wind_level double precision NOT NULL,` | Keep the wind reading. |
| 54 | `PRIMARY KEY (store_id, sales_date)` | The two columns together must be unique. Both must also be present. |
| 55 | `);` | Close this table. |
| 57 | `INSERT INTO warehouse.fact_weather` | Start the weather load. |
| 58 | `SELECT DISTINCT store_id, sales_date, precipitation, temperature, humidity, wind_level` | Keep each distinct combination of store, date and four readings. |
| 59 | `FROM stage_daily;` | Collapse the repeated copies in staging. Conflicting readings for one store-day would fail its primary key. |

**Why no separate city or category tables?** The file provides identifiers but no extra city attributes to look up. Keeping the product hierarchy together also avoids extra joins. Across this snapshot there are exactly 898 store-city pairs for 898 stores and 865 product descriptions for 865 products.

## 3. Load and check the facts

[03_facts.sql](../sql/postgres/03_facts.sql) stores one row per store, date and product. The two 24-element arrays keep the source detail. There is one important tradeoff. A query for a particular store-day can retrieve a few rows quickly, but a full hourly scan must expand all 108 million observations. For frequent hourly reporting, benchmark a physical hourly table or selected aggregates.

| Line | SQL | How to read it |
| ---: | --- | --- |
| 1 | `CREATE TABLE warehouse.fact_product_day (` | Start the main measurement table. |
| 2 | `store_id integer NOT NULL,` | Require a store identifier. |
| 3 | `sales_date date NOT NULL,` | Require the day. |
| 4 | `product_id integer NOT NULL,` | Require the product. |
| 5 | `daily_sales numeric(9,3) NOT NULL CHECK (daily_sales >= 0),` | Store nonnegative daily sales exactly to three decimal places. These quantities are normalized, not currency. |
| 6 | `discount double precision NOT NULL,` | Keep the discount as supplied. Do not assume every value lies between 0 and 1. |
| 7 | `promotion boolean NOT NULL,` | Keep the promotion flag for later diagnostics. |
| 8 | `hourly_sales numeric(9,3)[] NOT NULL,` | Preserve all 24 hourly sales values. |
| 9 | `stockout_flags smallint[] NOT NULL,` | Keep the corresponding stockout codes in the same order. |
| 10 | `stockout_hours smallint NOT NULL CHECK (stockout_hours BETWEEN 0 AND 16),` | The 16-hour reporting window allows values from zero through sixteen. |
| 11 | `morning_sales numeric(9,3) NOT NULL,` | Store a derived morning total so each ranking does not need to expand the array again. |
| 12 | `CHECK (array_dims(hourly_sales) IS NOT DISTINCT FROM '[1:24]'),` | Require exactly the one-dimensional index range 1 through 24. IS NOT DISTINCT FROM makes an empty array fail too. |
| 13 | `CHECK (array_dims(stockout_flags) IS NOT DISTINCT FROM '[1:24]'),` | Check the matching range on status codes. |
| 14 | `CHECK (array_position(hourly_sales, NULL) IS NULL AND 0 <= ALL(hourly_sales)),` | Disallow NULL elements and require every quantity to be nonnegative. NOT NULL on the column alone cannot check inside an array. |
| 15 | `CHECK (array_position(stockout_flags, NULL) IS NULL AND stockout_flags <@ ARRAY[0,1]::smallint[])` | Require every status to be present and contained in the allowed set. The cast aligns the element types. |
| 16 | `);` | End the table definition. |
| 18 | `-- Check all 24 hours in one pass before accepting each product-day.` | Describe the reconciliation step. |
| 19 | `INSERT INTO warehouse.fact_product_day` | Start the bulk insert. |
| 20 | `SELECT s.store_id, s.sales_date, s.product_id, s.daily_sales, s.discount, s.promotion,` | Read the staged identifiers, daily total, discount and activity in destination column order. |
| 21 | `s.sales, s.flags, s.reported_stockout_hours, totals.morning` | Keep the arrays and the reported count. Add the computed morning total. |
| 22 | `FROM stage_daily AS s` | Call the current staging row s. |
| 23 | `CROSS JOIN LATERAL (` | LATERAL allows this inner query to use arrays from the current row s. It returns one total row for each input record. |
| 24 | `SELECT sum(qty) AS total,` | Sum all 24 sales values. |
| 25 | `sum(qty) FILTER (WHERE slot BETWEEN 7 AND 12) AS morning,` | Sum positions 7 through 12, corresponding to hours starting at 6 through 11. |
| 26 | `sum(flag) FILTER (WHERE slot BETWEEN 7 AND 22) AS out_hours` | Sum positions 7 through 22 to count reported stockout hours. |
| 27 | `FROM unnest(s.sales, s.flags) WITH ORDINALITY AS hours(qty, flag, slot)` | Unnest both arrays side by side. WITH ORDINALITY adds a one-based position. Each output row contains one quantity, its flag and its position. |
| 28 | `) AS totals` | Call this single-row result totals. |
| 29 | `WHERE totals.total = s.daily_sales AND totals.out_hours = s.reported_stockout_hours;` | Allow only rows matching both the reported daily sales and stockout counts. |
| 31 | `-- A rejected row must fail the whole load, never silently shrink the dataset.` | Explain why the next check is necessary. |
| 32 | `DO $$` | Begin a small PostgreSQL procedural block. Double dollar signs delimit its text. |
| 33 | `BEGIN` | Open the block. |
| 34 | `IF (SELECT count(*) FROM warehouse.fact_product_day) <> (SELECT count(*) FROM stage_daily) THEN` | Compare the count inserted and the count received. The operator <> means unequal. |
| 35 | `RAISE EXCEPTION 'Hourly totals do not reconcile to the source';` | Abort the load if a single row was filtered out. |
| 36 | `END IF;` | Close the conditional. |
| 37 | `END $$;` | Finish the block. |
| 39 | `-- Validate keys in bulk after loading instead of checking each insert separately.` | Introduce the constraints applied after the bulk insert. |
| 40 | `ALTER TABLE warehouse.fact_product_day` | Change the definition of the newly populated table. |
| 41 | `ADD PRIMARY KEY (store_id, sales_date, product_id),` | Make each store-date-product key unique. Column order supports looking up a store and date together. |
| 42 | `ADD FOREIGN KEY (store_id) REFERENCES warehouse.dim_store,` | Reject store IDs absent from the store dimension. |
| 43 | `ADD FOREIGN KEY (sales_date) REFERENCES warehouse.dim_date,` | Reject dates absent from the calendar. |
| 44 | `ADD FOREIGN KEY (product_id) REFERENCES warehouse.dim_product;` | Reject products absent from the product dimension. |
| 46 | `ANALYZE warehouse.fact_product_day;` | Collect planner statistics for subsequent queries. |

**One-to-one alignment.** Separately cross joining two arrays could create 24 × 24 = 576 combinations per row. The paired unnest in line 27 produces 24 aligned observations instead. Slot 12 represents 11 am and slot 13 represents noon.

The source's daily and hourly sales agreed to three decimal places during profiling. Values like 0.1 have tiny binary floating-point errors. Exact decimals preserve the measured precision and keep equal morning totals tied. The snapshot sums to **4,493,660.787 normalized units** and **14,311,536 flagged product-hours** in the reporting window.

**Which checks run when?** The loader reconciles totals and calculates morning sales during ingestion. The primary key, foreign keys and CHECK constraints remain active afterward. An arbitrary manual edit to an hourly quantity does not automatically recalculate a stored morning total. Treat this as a fixed training snapshot.

## 4. Rank first, score later

[04_reporting.sql](../sql/postgres/04_reporting.sql) separates the information a manager could have at noon from the outcome known later. Each view is a stored SELECT statement. The views share the same underlying data. These are historical replays of a snapshot, not a live inventory feed.

| Line | SQL | How to read it |
| ---: | --- | --- |
| 1 | `-- Expand only the slices you need. Filter by store and date for exploration.` | Use a narrow filter while exploring the hourly detail. |
| 2 | `CREATE OR REPLACE VIEW warehouse.fact_hourly_sales AS` | Define or refresh the hourly view. |
| 3 | `SELECT f.store_id, f.sales_date, f.product_id, h.hour_of_day, h.is_trading_hour,` | Show the keys, clock hour and reporting-window indicator. |
| 4 | `f.hourly_sales[h.hour_of_day + 1] AS sales,` | Add one because midnight is hour 0 but occupies array slot 1. |
| 5 | `f.stockout_flags[h.hour_of_day + 1] = 1 AS out_of_stock` | Translate the corresponding integer flag into a boolean. |
| 6 | `FROM warehouse.fact_product_day AS f` | Give the product-day table the alias f. |
| 7 | `CROSS JOIN warehouse.dim_hour AS h;` | Match each product-day with all 24 hour numbers. This cross join intentionally expands the grain. |
| 9 | `-- No afternoon columns enter the list used for decisions.` | Mark the decision-time boundary. |
| 10 | `CREATE OR REPLACE VIEW reporting.noon_ranking AS` | Save a ranked list that omits afternoon outcomes. |
| 11 | `SELECT store_id, sales_date, product_id, morning_sales,` | Use only identifiers and morning sales. |
| 12 | `row_number() OVER (` | Start assigning one consecutive position per row. |
| 13 | `PARTITION BY store_id, sales_date` | Restart positions in each store on each date. |
| 14 | `ORDER BY morning_sales DESC, product_id` | Sort strongest sellers first and give ties to the smaller product ID. |
| 15 | `) AS sales_rank` | Name the result sales_rank. |
| 16 | `FROM warehouse.fact_product_day` | Start with the product-day facts. |
| 17 | `WHERE stockout_flags[12] = 0;` | Keep only products marked available at 11 am, our last completed hour at noon. |
| 19 | `-- Only the historical scorecard looks at what happened later.` | Introduce retrospective evaluation. |
| 20 | `CREATE OR REPLACE VIEW reporting.scored_products AS` | Save the ranked output with observed outcomes. |
| 21 | `SELECT r.*, 1 = ANY(f.stockout_flags[13:18]) AS afternoon_stockout` | Keep the ranking and mark true when at least one of the six afternoon slots is 1. ANY compares against each element. |
| 22 | `FROM reporting.noon_ranking AS r` | Read the decision-time list. |
| 23 | `JOIN warehouse.fact_product_day AS f USING (store_id, sales_date, product_id);` | Join back on all three keys. The primary key guarantees at most one matching fact per ranked item. |
| 25 | `CREATE OR REPLACE VIEW reporting.store_day AS` | Start the store-day summary. |
| 26 | `SELECT store_id, sales_date,` | Identify the group by store and day. |
| 27 | `count(*) AS eligible,` | Count available candidates. |
| 28 | `count(*) FILTER (WHERE afternoon_stockout) AS events,` | Count all eligible afternoon events, including products outside the top five. |
| 29 | `count(*) FILTER (WHERE sales_rank <= 5) AS checks,` | Count actual checks. Short lists can contain fewer than five. |
| 30 | `count(*) FILTER (WHERE sales_rank <= 5 AND afternoon_stockout) AS hits,` | Count picks that later ran out. Even six flagged hours yield only one hit. |
| 31 | `max(morning_sales) FILTER (WHERE sales_rank = 5)` | Extract the fifth product's sales. |
| 32 | `= max(morning_sales) FILTER (WHERE sales_rank = 6) AS tied` | Compare with the sixth. With fewer than six candidates the tie value is NULL and the tie counter ignores it. |
| 33 | `FROM reporting.scored_products` | Read the scored products. |
| 34 | `GROUP BY store_id, sales_date;` | Reduce all eligible products to one summary per active store-day. |
| 36 | `CREATE OR REPLACE VIEW reporting.benchmark AS` | Define one network-wide benchmark row. |
| 37 | `SELECT count(*) AS active_store_days,` | Count groups with candidates. |
| 38 | `count(*) FILTER (WHERE tied) AS ties_at_cutoff,` | Count exact ties crossing the selection boundary. |
| 39 | `sum(eligible) AS eligible_product_days,` | Total eligible products across all days and stores. |
| 40 | `sum(events) AS afternoon_stockouts,` | Total observed events, the recall denominator. |
| 41 | `sum(checks) AS total_checks,` | Total checks, the precision denominator. |
| 42 | `sum(hits) AS bestseller_hits,` | Total correct alerts. |
| 43 | `round(sum(events * checks::numeric / eligible), 2) AS expected_random_hits,` | Compute expected random hits locally then add them. Cast checks to numeric before division to preserve fractions. |
| 44 | `round(100 * sum(hits) / sum(checks), 2) AS bestseller_precision_pct,` | Divide hits by checks and express as a percentage. PostgreSQL SUM over a bigint count returns numeric. |
| 45 | `round(100 * sum(events * checks::numeric / eligible) / sum(checks), 2) AS random_precision_pct,` | Divide expected random hits by the same workload. |
| 46 | `round(100 * sum(hits) / nullif(sum(events), 0), 2) AS bestseller_recall_pct,` | Divide hits by all eligible events. NULLIF protects an empty event denominator. |
| 47 | `sum(least(events, 5)) AS max_possible_hits,` | Limit a hypothetical perfect ranking to five hits per store-day. |
| 48 | `sum(greatest(events - 5, 0)) AS unavoidable_misses,` | Count only events beyond local capacity. Empty slots elsewhere cannot cancel them. |
| 49 | `round(100 * sum(least(events, 5)) / nullif(sum(events), 0), 2) AS max_recall_pct` | Divide the maximum possible hits by all events to obtain the recall ceiling. |
| 50 | `FROM reporting.store_day;` | Read each active store-day once. |

**PostgreSQL division trap.** Run `SELECT 5 / 7, 5::numeric / 7;`. Integer division gives zero in the first expression. The second keeps the fraction. Dropping the cast can make the random strategy look artificially weak.

### Agreement with Phase 4

The loader computes the [baseline](../sql/baseline.sql) and [capacity](../sql/capacity.sql) independently in DuckDB using the same verified input. It compares each of the 13 PostgreSQL output fields, with the random expectation rounded to two decimal places. On any difference it raises an error before commit.

| Quantity | Both engines |
| --- | ---: |
| Active store-days | 80,785 |
| Ties at the cutoff | 31,221 |
| Eligible product-days | 3,948,454 |
| Afternoon events | 889,977 |
| Checks | 403,471 |
| Hits | 131,802 |
| Expected random hits | 89,086.34 |
| Precision | 32.67% |
| Random precision | 22.08% |
| Recall | 14.81% |
| Maximum possible hits | 356,057 |
| Unavoidable misses | 533,920 |
| Maximum recall | 40.01% |

Agreement establishes that the migration preserved these metrics. Both implementations assume the last completed hour is a usable proxy for noon availability. Agreement cannot establish whether employees could have replenished a product in time.

## 5. Follow product 385

In psql, run `\i sql/postgres/05_example.sql`. [The file](../sql/postgres/05_example.sql) contains four read-only queries for the same real case as Phase 4.

| Line | SQL | How to read it |
| ---: | --- | --- |
| 1 | `-- Follow one product from the dimensions to its individual hourly values.` | Describe the example. Each statement is independently runnable. |
| 2 | `SELECT f.sales_date, d.iso_weekday, s.city_id, f.store_id, f.product_id,` | Choose the date, weekday, city, store and product from their respective aliases. |
| 3 | `p.third_category_id, f.morning_sales, f.daily_sales, w.temperature` | Show category, morning sales, total sales and the store-day temperature. |
| 4 | `FROM warehouse.fact_product_day AS f` | Start from the product-day fact. |
| 5 | `JOIN warehouse.dim_date AS d USING (sales_date)` | USING matches the columns named sales_date on both sides. |
| 6 | `JOIN warehouse.dim_store AS s USING (store_id)` | Look up the store's city. |
| 7 | `JOIN warehouse.dim_product AS p USING (product_id)` | Look up the product's category. |
| 8 | `JOIN warehouse.fact_weather AS w ON w.store_id = f.store_id AND w.sales_date = f.sales_date` | Match one weather reading using both keys. A join on store alone would multiply this record across dates. |
| 9 | `WHERE f.store_id = 86 AND f.sales_date = DATE '2024-05-05' AND f.product_id = 385;` | Keep a specific product in one store on a typed calendar date. |
| 11 | `SELECT hour_of_day, sales, out_of_stock` | Choose the hourly observations. |
| 12 | `FROM warehouse.fact_hourly_sales` | Read the expanded view. |
| 13 | `WHERE store_id = 86 AND sales_date = DATE '2024-05-05'` | Filter to the same location and day. |
| 14 | `AND product_id = 385 AND hour_of_day BETWEEN 6 AND 17` | Keep product 385 for 12 consecutive hours, including 6 am and 5 pm. |
| 15 | `ORDER BY hour_of_day;` | Show hours in chronological order. |
| 17 | `-- Rank all candidates before selecting a specific product or rank.` | Explain why the grouping must happen before inspecting the chosen product. |
| 18 | `SELECT product_id, morning_sales, sales_rank, afternoon_stockout` | List morning information alongside rank and later outcome. |
| 19 | `FROM reporting.scored_products` | Read the scored view. |
| 20 | `WHERE store_id = 86 AND sales_date = DATE '2024-05-05'` | Keep the store-day, so all eligible competitors remain visible. |
| 21 | `ORDER BY sales_rank;` | Display bestsellers first. |
| 23 | `SELECT * FROM reporting.store_day` | Show the complete summary row. |
| 24 | `WHERE store_id = 86 AND sales_date = DATE '2024-05-05';` | Restrict to that store and date. |

On Sunday, 5 May 2024 (ISO weekday 7), product 385 in store 86 belonged to category 110 in city 3. Its normalized morning sales were 0.200 at 8 am and 0.100 at 10 am. Total morning sales were 0.300. The daily total was 0.700, which would leak information unavailable at noon.

Product 832 also sold 0.300 that morning. The lower ID put 385 in fifth place. The stockout flag was true for 385 at 5 pm and false for 832 across the afternoon. The 5 pm observation shows positive sales and a stockout flag in the same hour. Hourly data cannot establish their exact sequence or the minute inventory ran out.

| Eligible | Events | Checks | Hits | Tied at fifth | Precision | Recall |
| ---: | ---: | ---: | ---: | --- | ---: | ---: |
| 7 | 3 | 5 | 3 | Yes | 60% | 100% |

An eighth product was already flagged out at 11 am. The hourly view still contains 8 × 24 = 192 observations for the store-day. The ranking contains only seven rows.

### Check the index yourself

```sql
EXPLAIN (ANALYZE, COSTS OFF, TIMING OFF)
SELECT product_id, morning_sales
FROM warehouse.fact_product_day
WHERE store_id = 86 AND sales_date = DATE '2024-05-05';
```

On the initial load PostgreSQL reported **Index Scan using fact_product_day_pkey** and eight rows. The key starts with store and date, the two filters used here. The planner can choose a different approach for a query reading the whole chain. EXPLAIN ANALYZE actually executes its statement.

### Check the rules yourself

Run `\i tests/warehouse_constraints.sql` in psql. The [test](../tests/warehouse_constraints.sql) expects PostgreSQL to reject a duplicate key, a missing product reference and a stock flag of 2. Each deliberate violation is caught in a nested block, and the outer transaction rolls back. A successful run prints BEGIN, DO and ROLLBACK.

## Interview practice

**1. Which part of the pipeline prevents duplicate business rows?**

<details><summary>Answer</summary>

The primary key on store, date and product rejects duplicate rows. DISTINCT on the dimension loads removes repeated descriptions. It cannot enforce fact uniqueness.

</details>

**2. Why are there 80,820 weather rows but only 80,785 summary rows?**

<details><summary>Answer</summary>

Weather covers 898 stores × 90 dates. Thirty-five store-days had no available product under the 11 am rule. Those groups drop out of the ranking but their weather remains present.

</details>

**3. What happens when you join a daily sales total to all hours and sum it?**

<details><summary>Answer</summary>

Each daily value repeats 24 times. Sum hourly sales at the hourly grain, or aggregate back to one product-day before joining daily measures.

</details>

**4. How would you explain the warehouse in 30 seconds?**

<details><summary>Answer</summary>

I loaded 4.5 million product-days into PostgreSQL. I kept weather at store-day grain and gave each product-day a unique three-column key. The hourly view expands the 24 observations only when queried. I separated the noon ranking from later outcomes and compared all 13 reported measures with a second implementation in DuckDB. Both gave 32.67% precision and 14.81% recall. My next operational question is which stores repeatedly exceed the five-check budget.

</details>
