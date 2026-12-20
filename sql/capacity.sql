-- How many afternoon stockouts could five checks ever identify?
WITH store_days AS (
    SELECT
        store_id,
        dt,
        count(*) AS eligible,
        count(*) FILTER (
            WHERE list_contains(hours_stock_status[13:18], 1)
        ) AS events
    FROM train
    WHERE hours_stock_status[12] = 0
    GROUP BY store_id, dt
)
SELECT
    count(*) AS active_store_days,
    count(*) FILTER (WHERE eligible < 5) AS short_lists,
    count(*) FILTER (WHERE events > 5) AS days_over_capacity,
    sum(events) AS afternoon_stockouts,
    sum(least(events, 5)) AS max_possible_hits,
    sum(greatest(events - 5, 0)) AS unavoidable_misses,
    round(100 * sum(least(events, 5)) / nullif(sum(events), 0), 2) AS max_recall_pct
FROM store_days;
