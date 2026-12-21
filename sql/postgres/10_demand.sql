-- A row represents one flagged store-product-hour in the historical test window.
CREATE TABLE IF NOT EXISTS warehouse.fact_demand_estimates (
    store_id integer NOT NULL,
    sales_date date NOT NULL CHECK (sales_date BETWEEN DATE '2024-06-12' AND DATE '2024-06-25'),
    product_id integer NOT NULL,
    hour_of_day smallint NOT NULL CHECK (hour_of_day BETWEEN 6 AND 21),
    available_days smallint NOT NULL CHECK (available_days BETWEEN 0 AND 28),
    recorded_mean double precision NOT NULL CHECK (recorded_mean >= 0),
    weekday double precision NOT NULL CHECK (weekday >= 0),
    lightgbm double precision NOT NULL CHECK (lightgbm >= 0),
    PRIMARY KEY (store_id, sales_date, product_id, hour_of_day),
    FOREIGN KEY (store_id, sales_date, product_id)
        REFERENCES warehouse.fact_product_day (store_id, sales_date, product_id)
);

CREATE TEMP TABLE stage_estimates (LIKE warehouse.fact_demand_estimates) ON COMMIT DROP;

-- Keep actuals in the source fact. Negative differences must survive aggregation.
CREATE OR REPLACE VIEW reporting.demand_scenarios AS
SELECT e.*, f.hourly_sales[e.hour_of_day + 1] AS observed,
       f.stockout_flags[e.hour_of_day + 1] = 1 AS flagged,
       f.stockout_hours = 16 AS full_window,
       e.weekday - f.hourly_sales[e.hour_of_day + 1] AS weekday_gap
FROM warehouse.fact_demand_estimates AS e
JOIN warehouse.fact_product_day AS f USING (store_id, sales_date, product_id);
