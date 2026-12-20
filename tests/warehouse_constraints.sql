-- Run with psql. All attempted writes are rolled back, even on success.
\set ON_ERROR_STOP on
BEGIN;
DO $$
BEGIN
    BEGIN
        INSERT INTO warehouse.fact_product_day
        SELECT * FROM warehouse.fact_product_day
        WHERE store_id = 86 AND sales_date = DATE '2024-05-05' AND product_id = 385;
        RAISE EXCEPTION 'The duplicate key was not rejected';
    EXCEPTION WHEN unique_violation THEN NULL;
    END;

    BEGIN
        UPDATE warehouse.fact_product_day SET product_id = -1
        WHERE store_id = 86 AND sales_date = DATE '2024-05-05' AND product_id = 385;
        RAISE EXCEPTION 'The unknown product was not rejected';
    EXCEPTION WHEN foreign_key_violation THEN NULL;
    END;

    BEGIN
        UPDATE warehouse.fact_product_day SET stockout_flags[12] = 2
        WHERE store_id = 86 AND sales_date = DATE '2024-05-05' AND product_id = 385;
        RAISE EXCEPTION 'The invalid stock flag was not rejected';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
END $$;
ROLLBACK;
