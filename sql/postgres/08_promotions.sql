-- The source activity flag is our promotion indicator. Discount is a separate field.
CREATE OR REPLACE VIEW reporting.promotion_comparison AS
WITH cells AS (
    SELECT store_id, product_id, extract(isodow FROM sales_date) AS weekday,
           count(*) FILTER (WHERE promotion) AS on_days,
           count(*) FILTER (WHERE NOT promotion) AS off_days,
           sum(stockout_hours) FILTER (WHERE promotion) AS on_hours,
           sum(stockout_hours) FILTER (WHERE NOT promotion) AS off_hours
    FROM warehouse.fact_product_day
    GROUP BY store_id, product_id, weekday
), rates AS (
    SELECT *, 100.0 * on_hours / (16 * nullif(on_days, 0)) AS on_pct,
              100.0 * off_hours / (16 * nullif(off_days, 0)) AS off_pct
    FROM cells
), comparisons AS (
    SELECT 'pooled' AS method, count(*) AS groups_included, sum(on_days + off_days) AS product_days,
           100 * sum(on_hours) / (16 * sum(on_days)) AS promo_pct,
           100 * sum(off_hours) / (16 * sum(off_days)) AS regular_pct
    FROM rates
    UNION ALL
    SELECT 'matched_' || minimum_days, count(*), sum(on_days + off_days),
           avg(on_pct), avg(off_pct)
    FROM rates CROSS JOIN (VALUES (1), (3)) AS cutoffs(minimum_days)
    WHERE least(on_days, off_days) >= minimum_days
    GROUP BY minimum_days
)
SELECT method, groups_included, product_days, round(promo_pct, 2) AS promo_pct,
       round(regular_pct, 2) AS regular_pct, round(promo_pct - regular_pct, 2) AS gap_pp
FROM comparisons;
