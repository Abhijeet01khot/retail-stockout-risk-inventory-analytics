-- This table belongs to the current connection and disappears on commit.
CREATE TEMP TABLE stage_daily (
    store_id integer NOT NULL,
    city_id integer NOT NULL,
    product_id integer NOT NULL,
    management_group_id integer NOT NULL,
    first_category_id integer NOT NULL,
    second_category_id integer NOT NULL,
    third_category_id integer NOT NULL,
    sales_date date NOT NULL,
    holiday boolean NOT NULL,
    precipitation double precision NOT NULL,
    temperature double precision NOT NULL,
    humidity double precision NOT NULL,
    wind_level double precision NOT NULL,
    discount double precision NOT NULL,
    promotion boolean NOT NULL,
    daily_sales numeric(9,3) NOT NULL,
    reported_stockout_hours smallint NOT NULL,
    sales numeric(9,3)[] NOT NULL,
    flags smallint[] NOT NULL
) ON COMMIT DROP;
