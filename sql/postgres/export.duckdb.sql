-- DuckDB reads the verified Parquet. PostgreSQL text arrays use braces.
SELECT store_id, city_id, product_id, management_group_id,
       first_category_id, second_category_id, third_category_id,
       dt, holiday_flag, precpt, avg_temperature, avg_humidity, avg_wind_level,
       discount, activity_flag, sale_amount, stock_hour6_22_cnt,
       '{' || array_to_string(hours_sale, ',') || '}' AS sales,
       '{' || array_to_string(hours_stock_status, ',') || '}' AS flags
FROM train
