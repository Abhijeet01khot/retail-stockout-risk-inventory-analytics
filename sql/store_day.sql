-- Inspect all products, including those excluded from the noon ranking.
SELECT
    product_id,
    hours_stock_status[12] AS out_at_11,
    round(list_sum(hours_sale[7:12]), 6) AS morning_sales,
    hours_stock_status[13:18] AS afternoon_flags
FROM train
WHERE store_id = 86 AND dt = '2024-05-05'
ORDER BY out_at_11, morning_sales DESC, product_id;
