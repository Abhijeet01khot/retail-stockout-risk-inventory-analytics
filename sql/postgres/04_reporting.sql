-- Expand only the slices you need. Filter by store and date for exploration.
CREATE OR REPLACE VIEW warehouse.fact_hourly_sales AS
SELECT f.store_id, f.sales_date, f.product_id, h.hour_of_day, h.is_trading_hour,
       f.hourly_sales[h.hour_of_day + 1] AS sales,
       f.stockout_flags[h.hour_of_day + 1] = 1 AS out_of_stock
FROM warehouse.fact_product_day AS f
CROSS JOIN warehouse.dim_hour AS h;

-- No afternoon columns enter the list used for decisions.
CREATE OR REPLACE VIEW reporting.noon_ranking AS
SELECT store_id, sales_date, product_id, morning_sales,
       row_number() OVER (
           PARTITION BY store_id, sales_date
           ORDER BY morning_sales DESC, product_id
       ) AS sales_rank
FROM warehouse.fact_product_day
WHERE stockout_flags[12] = 0;

-- Only the historical scorecard looks at what happened later.
CREATE OR REPLACE VIEW reporting.scored_products AS
SELECT r.*, 1 = ANY(f.stockout_flags[13:18]) AS afternoon_stockout
FROM reporting.noon_ranking AS r
JOIN warehouse.fact_product_day AS f USING (store_id, sales_date, product_id);

CREATE OR REPLACE VIEW reporting.store_day AS
SELECT store_id, sales_date,
       count(*) AS eligible,
       count(*) FILTER (WHERE afternoon_stockout) AS events,
       count(*) FILTER (WHERE sales_rank <= 5) AS checks,
       count(*) FILTER (WHERE sales_rank <= 5 AND afternoon_stockout) AS hits,
       max(morning_sales) FILTER (WHERE sales_rank = 5)
           = max(morning_sales) FILTER (WHERE sales_rank = 6) AS tied
FROM reporting.scored_products
GROUP BY store_id, sales_date;

CREATE OR REPLACE VIEW reporting.benchmark AS
SELECT count(*) AS active_store_days,
       count(*) FILTER (WHERE tied) AS ties_at_cutoff,
       sum(eligible) AS eligible_product_days,
       sum(events) AS afternoon_stockouts,
       sum(checks) AS total_checks,
       sum(hits) AS bestseller_hits,
       round(sum(events * checks::numeric / eligible), 2) AS expected_random_hits,
       round(100 * sum(hits) / sum(checks), 2) AS bestseller_precision_pct,
       round(100 * sum(events * checks::numeric / eligible) / sum(checks), 2) AS random_precision_pct,
       round(100 * sum(hits) / nullif(sum(events), 0), 2) AS bestseller_recall_pct,
       sum(least(events, 5)) AS max_possible_hits,
       sum(greatest(events - 5, 0)) AS unavoidable_misses,
       round(100 * sum(least(events, 5)) / nullif(sum(events), 0), 2) AS max_recall_pct
FROM reporting.store_day;
