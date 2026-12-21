-- All products, all days, 06:00 through 21:59. No transition across the opening boundary.
CREATE OR REPLACE VIEW reporting.hourly_availability AS
WITH observations AS (
    SELECT h.hour_of_day,
           f.stockout_flags[h.hour_of_day + 1] AS current_flag,
           CASE WHEN h.hour_of_day > 6 THEN f.stockout_flags[h.hour_of_day] END AS previous_flag
    FROM warehouse.fact_product_day AS f
    CROSS JOIN warehouse.dim_hour AS h
    WHERE h.is_trading_hour
)
SELECT hour_of_day, count(*) AS observations,
       sum(current_flag) AS flagged,
       count(*) FILTER (WHERE previous_flag = 0) AS previously_available,
       count(*) FILTER (WHERE previous_flag = 0 AND current_flag = 1) AS new_flags,
       round(100 * avg(current_flag), 2) AS stockout_pct,
       round(100 * avg(current_flag) FILTER (WHERE previous_flag = 0), 2) AS transition_pct
FROM observations
GROUP BY hour_of_day;

-- Count a consecutive run once. An opening flag starts a visible run,
-- even though the actual episode may have started before the reporting window.
CREATE OR REPLACE VIEW reporting.availability_summary AS
WITH totals AS (
    SELECT sum(observations) AS product_hours, sum(flagged) AS flagged_hours,
           sum(new_flags) + sum(flagged) FILTER (WHERE hour_of_day = 6) AS visible_runs
    FROM reporting.hourly_availability
)
SELECT product_hours, flagged_hours, visible_runs,
       round(100 * (product_hours - flagged_hours) / product_hours, 2) AS availability_pct,
       round(flagged_hours / nullif(visible_runs, 0), 2) AS mean_visible_run_hours
FROM totals;

CREATE OR REPLACE VIEW reporting.category_availability AS
SELECT p.first_category_id, count(*) AS product_days,
       sum(f.stockout_hours) AS flagged_hours,
       round(100 * avg(f.stockout_hours) / 16, 2) AS stockout_pct
FROM warehouse.fact_product_day AS f
JOIN warehouse.dim_product AS p USING (product_id)
GROUP BY p.first_category_id;

CREATE OR REPLACE VIEW reporting.product_recurrence AS
WITH pairs AS (
    SELECT store_id, product_id, sum(stockout_hours) AS flagged_hours,
           count(*) FILTER (WHERE stockout_hours > 0) AS flagged_days,
           count(*) FILTER (WHERE stockout_hours = 16) AS full_days
    FROM warehouse.fact_product_day
    GROUP BY store_id, product_id
)
SELECT *, round(100.0 * sum(flagged_hours) OVER (
           ORDER BY flagged_hours DESC, store_id, product_id ROWS UNBOUNDED PRECEDING
       ) / sum(flagged_hours) OVER (), 5) AS cumulative_pct
FROM pairs;
