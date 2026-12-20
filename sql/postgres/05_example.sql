-- Follow one product from the dimensions to its individual hourly values.
SELECT f.sales_date, d.iso_weekday, s.city_id, f.store_id, f.product_id,
       p.third_category_id, f.morning_sales, f.daily_sales, w.temperature
FROM warehouse.fact_product_day AS f
JOIN warehouse.dim_date AS d USING (sales_date)
JOIN warehouse.dim_store AS s USING (store_id)
JOIN warehouse.dim_product AS p USING (product_id)
JOIN warehouse.fact_weather AS w ON w.store_id = f.store_id AND w.sales_date = f.sales_date
WHERE f.store_id = 86 AND f.sales_date = DATE '2024-05-05' AND f.product_id = 385;

SELECT hour_of_day, sales, out_of_stock
FROM warehouse.fact_hourly_sales
WHERE store_id = 86 AND sales_date = DATE '2024-05-05'
  AND product_id = 385 AND hour_of_day BETWEEN 6 AND 17
ORDER BY hour_of_day;

-- Rank all candidates before selecting a specific product or rank.
SELECT product_id, morning_sales, sales_rank, afternoon_stockout
FROM reporting.scored_products
WHERE store_id = 86 AND sales_date = DATE '2024-05-05'
ORDER BY sales_rank;

SELECT * FROM reporting.store_day
WHERE store_id = 86 AND sales_date = DATE '2024-05-05';
