-- The audited snapshot has 90 complete days per store-product pair.
-- Use three equal blocks rather than partial calendar months.
CREATE OR REPLACE VIEW reporting.store_peer_blocks AS
WITH product_blocks AS (
    SELECT store_id, product_id,
           1 + (sales_date - DATE '2024-03-28') / 30 AS period_no,
           sum(stockout_hours) AS flagged_hours
    FROM warehouse.fact_product_day
    GROUP BY store_id, product_id, period_no
), peers AS (
    SELECT *,
           (sum(flagged_hours) OVER cohort - flagged_hours)
           / nullif(count(*) OVER cohort - 1, 0) AS other_store_hours
    FROM product_blocks
    WINDOW cohort AS (PARTITION BY product_id, period_no)
)
SELECT store_id, period_no, count(*) AS products,
       count(other_store_hours) AS matched_products,
       sum(flagged_hours) AS flagged_hours,
       sum(flagged_hours - other_store_hours) AS gap_hours
FROM peers
GROUP BY store_id, period_no;

-- Volume prioritizes the workload. The rate puts small and large stores in context.
CREATE OR REPLACE VIEW reporting.store_priority AS
SELECT store_id, max(products) AS products, max(matched_products) AS matched_products,
       sum(flagged_hours) AS flagged_hours,
       count(*) FILTER (WHERE gap_hours > 0) AS blocks_above_peers,
       round(sum(gap_hours), 2) AS gap_hours,
       round(100 * sum(gap_hours) / nullif(sum(matched_products) * 30 * 16, 0), 2) AS gap_pp
FROM reporting.store_peer_blocks
GROUP BY store_id;

-- Use all 90 store-days, including days with no eligible products.
CREATE OR REPLACE VIEW reporting.store_capacity AS
WITH days AS (
    SELECT store_id, sales_date,
           count(*) FILTER (WHERE stockout_flags[12] = 0
               AND 1 = ANY(stockout_flags[13:18])) AS events
    FROM warehouse.fact_product_day
    GROUP BY store_id, sales_date
)
SELECT store_id, count(*) AS days_observed,
       count(*) FILTER (WHERE events > 5) AS days_over_capacity,
       sum(greatest(events - 5, 0)) AS beyond_five
FROM days
GROUP BY store_id;
