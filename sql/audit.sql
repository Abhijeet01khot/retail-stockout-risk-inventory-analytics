-- Each row should describe one product in one store on one calendar day.
WITH daily AS (
    SELECT
        store_id,
        product_id,
        city_id,
        TRY_CAST(dt AS DATE) AS sales_date,
        length(hours_sale) = 24 AND list_count(hours_sale) = 24
            AND length(hours_stock_status) = 24 AND list_count(hours_stock_status) = 24
            AS complete_hours,
        list_min(hours_sale) AS min_hourly_sale,
        list_has_all([0, 1], hours_stock_status) AS binary_flags,
        -- DuckDB lists are one-based. Hours 06 through 21 occupy slots 7 through 22.
        list_sum(hours_stock_status[7:22]) AS flagged_hours,
        stock_hour6_22_cnt AS reported_hours,
        abs(list_sum(hours_sale) - sale_amount) AS sales_gap
    FROM train
)
SELECT
    count(*) AS rows_read,
    count(DISTINCT city_id) AS cities,
    count(DISTINCT store_id) AS stores,
    count(DISTINCT product_id) AS products,
    count(DISTINCT (store_id, product_id)) AS store_products,
    min(sales_date) AS first_day,
    max(sales_date) AS last_day,
    count(DISTINCT sales_date) AS days,
    count(*) FILTER (WHERE store_id IS NULL OR product_id IS NULL OR sales_date IS NULL)
        AS invalid_keys,
    count(*) - count(DISTINCT (store_id, product_id, sales_date)) AS duplicate_rows,
    count(*) FILTER (WHERE complete_hours IS NOT TRUE) AS incomplete_days,
    count(*) FILTER (WHERE binary_flags IS NOT TRUE) AS nonbinary_days,
    count(*) FILTER (WHERE min_hourly_sale < 0) AS negative_sales_days,
    count(*) FILTER (WHERE flagged_hours IS DISTINCT FROM reported_hours)
        AS stock_count_mismatches,
    count(*) FILTER (WHERE sales_gap IS NULL) AS missing_sales_totals,
    count(*) FILTER (WHERE sales_gap > 0.000001) AS sales_total_mismatches,
    max(sales_gap) AS max_sales_gap
FROM daily;
