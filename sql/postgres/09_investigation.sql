-- 1. Is there an earlier warning than peak unavailability?
SELECT hour_of_day, previously_available, new_flags, transition_pct, stockout_pct
FROM reporting.hourly_availability
ORDER BY hour_of_day;

-- 2. Rank stores only after checking persistence across the three periods.
SELECT store_id, matched_products, products, gap_hours, gap_pp, days_over_capacity, beyond_five
FROM reporting.store_priority JOIN reporting.store_capacity USING (store_id)
WHERE blocks_above_peers = 3
ORDER BY gap_hours DESC NULLS LAST, store_id
LIMIT 5;

-- 3. Can a noon review even reach this item?
SELECT product_id, sum(stockout_hours) AS flagged_hours,
       count(*) FILTER (WHERE stockout_hours > 0) AS flagged_days,
       count(*) FILTER (WHERE stockout_hours = 16) AS full_window_days,
       count(*) FILTER (WHERE stockout_flags[12] = 0) AS eligible_at_noon,
       count(*) FILTER (WHERE stockout_flags[12] = 0
           AND 1 = ANY(stockout_flags[13:18])) AS eligible_events
FROM warehouse.fact_product_day
WHERE store_id = 564
GROUP BY product_id
ORDER BY flagged_hours DESC, product_id
LIMIT 5;

-- 4. What changes if we require several observations under each condition?
SELECT * FROM reporting.promotion_comparison ORDER BY method;

-- 5. Do flags rule out sales during those same hours?
SELECT count(*) AS full_window_days,
       count(*) FILTER (WHERE 0 < ANY(hourly_sales[7:22])) AS days_with_sales
FROM warehouse.fact_product_day
WHERE stockout_hours = 16;
