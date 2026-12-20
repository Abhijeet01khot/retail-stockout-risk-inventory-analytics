CREATE SCHEMA warehouse;
CREATE SCHEMA reporting;

CREATE TABLE warehouse.dim_store (
    store_id integer PRIMARY KEY,
    city_id integer NOT NULL
);

CREATE TABLE warehouse.dim_product (
    product_id integer PRIMARY KEY,
    management_group_id integer NOT NULL,
    first_category_id integer NOT NULL,
    second_category_id integer NOT NULL,
    third_category_id integer NOT NULL
);

CREATE TABLE warehouse.dim_date (
    sales_date date PRIMARY KEY,
    iso_weekday smallint NOT NULL CHECK (iso_weekday BETWEEN 1 AND 7),
    month_start date NOT NULL,
    holiday boolean NOT NULL
);

CREATE TABLE warehouse.dim_hour (
    hour_of_day smallint PRIMARY KEY CHECK (hour_of_day BETWEEN 0 AND 23),
    is_trading_hour boolean NOT NULL
);

-- DISTINCT removes repeated descriptions. Conflicting descriptions fail the key.
INSERT INTO warehouse.dim_store
SELECT DISTINCT store_id, city_id FROM stage_daily;

INSERT INTO warehouse.dim_product
SELECT DISTINCT product_id, management_group_id, first_category_id,
                second_category_id, third_category_id
FROM stage_daily;

INSERT INTO warehouse.dim_date
SELECT DISTINCT sales_date, extract(isodow FROM sales_date),
                date_trunc('month', sales_date::timestamp)::date, holiday
FROM stage_daily;

INSERT INTO warehouse.dim_hour
SELECT h, h BETWEEN 6 AND 21 FROM generate_series(0, 23) AS hours(h);

-- Weather is observed once per store-day. It is shared by every product.
CREATE TABLE warehouse.fact_weather (
    store_id integer REFERENCES warehouse.dim_store,
    sales_date date REFERENCES warehouse.dim_date,
    precipitation double precision NOT NULL,
    temperature double precision NOT NULL,
    humidity double precision NOT NULL,
    wind_level double precision NOT NULL,
    PRIMARY KEY (store_id, sales_date)
);

INSERT INTO warehouse.fact_weather
SELECT DISTINCT store_id, sales_date, precipitation, temperature, humidity, wind_level
FROM stage_daily;
