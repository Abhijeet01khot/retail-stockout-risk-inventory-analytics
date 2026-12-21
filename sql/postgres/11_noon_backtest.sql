-- Separate evaluation facts: the training calendar ends June 25.
CREATE TABLE IF NOT EXISTS warehouse.fact_noon_backtest (
    dt date NOT NULL CHECK (dt BETWEEN DATE '2024-06-26' AND DATE '2024-07-02'),
    store_id integer REFERENCES warehouse.dim_store,
    product_id integer REFERENCES warehouse.dim_product,
    event boolean NOT NULL,
    bestsellers double precision NOT NULL,
    history double precision NOT NULL CHECK (history BETWEEN 0 AND 1),
    logistic double precision NOT NULL CHECK (logistic BETWEEN 0 AND 1),
    lightgbm double precision NOT NULL CHECK (lightgbm BETWEEN 0 AND 1),
    bestsellers_rank integer NOT NULL CHECK (bestsellers_rank > 0),
    history_rank integer NOT NULL CHECK (history_rank > 0),
    logistic_rank integer NOT NULL CHECK (logistic_rank > 0),
    lightgbm_rank integer NOT NULL CHECK (lightgbm_rank > 0),
    PRIMARY KEY (dt, store_id, product_id)
);

CREATE TEMP TABLE stage_noon (LIKE warehouse.fact_noon_backtest) ON COMMIT DROP;

CREATE OR REPLACE VIEW reporting.noon_backtest AS
SELECT dt, store_id, count(*) AS eligible, count(*) FILTER (WHERE event) AS events,
       count(*) FILTER (WHERE lightgbm_rank <= 5) AS checks,
       count(*) FILTER (WHERE lightgbm_rank <= 5 AND event) AS model_hits,
       count(*) FILTER (WHERE history_rank <= 5 AND event) AS history_hits,
       count(*) FILTER (WHERE logistic_rank <= 5 AND event) AS logistic_hits,
       count(*) FILTER (WHERE bestsellers_rank <= 5 AND event) AS bestseller_hits
FROM warehouse.fact_noon_backtest
GROUP BY dt, store_id;
