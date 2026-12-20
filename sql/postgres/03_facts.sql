CREATE TABLE warehouse.fact_product_day (
    store_id integer NOT NULL,
    sales_date date NOT NULL,
    product_id integer NOT NULL,
    daily_sales numeric(9,3) NOT NULL CHECK (daily_sales >= 0),
    discount double precision NOT NULL,
    promotion boolean NOT NULL,
    hourly_sales numeric(9,3)[] NOT NULL,
    stockout_flags smallint[] NOT NULL,
    stockout_hours smallint NOT NULL CHECK (stockout_hours BETWEEN 0 AND 16),
    morning_sales numeric(9,3) NOT NULL,
    CHECK (array_dims(hourly_sales) IS NOT DISTINCT FROM '[1:24]'),
    CHECK (array_dims(stockout_flags) IS NOT DISTINCT FROM '[1:24]'),
    CHECK (array_position(hourly_sales, NULL) IS NULL AND 0 <= ALL(hourly_sales)),
    CHECK (array_position(stockout_flags, NULL) IS NULL AND stockout_flags <@ ARRAY[0,1]::smallint[])
);

-- Check all 24 hours in one pass before accepting each product-day.
INSERT INTO warehouse.fact_product_day
SELECT s.store_id, s.sales_date, s.product_id, s.daily_sales, s.discount, s.promotion,
       s.sales, s.flags, s.reported_stockout_hours, totals.morning
FROM stage_daily AS s
CROSS JOIN LATERAL (
    SELECT sum(qty) AS total,
           sum(qty) FILTER (WHERE slot BETWEEN 7 AND 12) AS morning,
           sum(flag) FILTER (WHERE slot BETWEEN 7 AND 22) AS out_hours
    FROM unnest(s.sales, s.flags) WITH ORDINALITY AS hours(qty, flag, slot)
) AS totals
WHERE totals.total = s.daily_sales AND totals.out_hours = s.reported_stockout_hours;

-- A rejected row must fail the whole load, never silently shrink the dataset.
DO $$
BEGIN
    IF (SELECT count(*) FROM warehouse.fact_product_day) <> (SELECT count(*) FROM stage_daily) THEN
        RAISE EXCEPTION 'Hourly totals do not reconcile to the source';
    END IF;
END $$;

-- Validate keys in bulk after loading instead of checking each insert separately.
ALTER TABLE warehouse.fact_product_day
    ADD PRIMARY KEY (store_id, sales_date, product_id),
    ADD FOREIGN KEY (store_id) REFERENCES warehouse.dim_store,
    ADD FOREIGN KEY (sales_date) REFERENCES warehouse.dim_date,
    ADD FOREIGN KEY (product_id) REFERENCES warehouse.dim_product;

ANALYZE warehouse.fact_product_day;
