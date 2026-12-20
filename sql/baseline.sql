-- One candidate per available product. A single stockout hour is enough
-- for a hit, even if the product becomes available again later.
WITH candidates AS (
    SELECT
        store_id,
        dt,
        product_id,
        round(list_sum(hours_sale[7:12]), 6) AS morning_sales,
        list_contains(hours_stock_status[13:18], 1) AS afternoon_stockout
    FROM train
    WHERE hours_stock_status[12] = 0
),
ranked AS (
    SELECT
        *,
        row_number() OVER (
            PARTITION BY store_id, dt
            ORDER BY morning_sales DESC, product_id
        ) AS sales_rank
    FROM candidates
),
store_days AS (
    SELECT
        store_id,
        dt,
        max(morning_sales) FILTER (WHERE sales_rank = 5) AS fifth_sales,
        max(morning_sales) FILTER (WHERE sales_rank = 6) AS sixth_sales,
        count(*) AS eligible,
        count(*) FILTER (WHERE afternoon_stockout) AS events,
        count(*) FILTER (WHERE sales_rank <= 5) AS checks,
        count(*) FILTER (WHERE sales_rank <= 5 AND afternoon_stockout) AS hits
    FROM ranked
    GROUP BY store_id, dt
)
SELECT
    count(*) AS active_store_days,
    count(*) FILTER (WHERE fifth_sales = sixth_sales) AS ties_at_cutoff,
    sum(eligible) AS eligible_product_days,
    sum(events) AS afternoon_stockouts,
    sum(checks) AS total_checks,
    sum(hits) AS bestseller_hits,
    -- Each product has checks / eligible probability of being picked at random.
    sum(events * checks / eligible) AS expected_random_hits,
    round(100 * sum(hits) / sum(checks), 2) AS bestseller_precision_pct,
    round(100 * sum(events * checks / eligible) / sum(checks), 2) AS random_precision_pct,
    round(100 * sum(hits) / nullif(sum(events), 0), 2) AS bestseller_recall_pct
FROM store_days;
