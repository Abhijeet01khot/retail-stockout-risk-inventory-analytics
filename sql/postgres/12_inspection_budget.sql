-- Replay each local cap independently from the saved candidate scores.
WITH ranked AS (
    SELECT dt, store_id, event,
           row_number() OVER (
               PARTITION BY dt, store_id ORDER BY lightgbm DESC, product_id
           ) AS model_rank,
           row_number() OVER (
               PARTITION BY dt, store_id ORDER BY history DESC, product_id
           ) AS history_rank
    FROM warehouse.fact_noon_backtest
)
SELECT cap,
       count(*) FILTER (WHERE model_rank <= cap) AS checks,
       count(*) FILTER (WHERE history_rank <= cap) AS history_checks,
       count(*) FILTER (WHERE model_rank <= cap AND event) AS model_hits,
       count(*) FILTER (WHERE history_rank <= cap AND event) AS history_hits,
       count(*) FILTER (WHERE event) AS events
FROM ranked CROSS JOIN generate_series(0, 10) AS caps(cap)
GROUP BY cap
ORDER BY cap;
