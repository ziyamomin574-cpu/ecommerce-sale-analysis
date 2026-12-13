-- 01_create_cleaned_tables.sql
-- Builds normalized, typed dimension and fact tables in DuckDB from cleaned CSVs.

CREATE OR REPLACE TABLE dim_customers AS
SELECT
    CAST(customer_id AS BIGINT) AS customer_id,
    CAST(signup_date AS DATE) AS signup_date,
    STRFTIME(CAST(signup_date AS DATE), '%Y-%m') AS signup_month,
    CONCAT(CAST(EXTRACT(YEAR FROM CAST(signup_date AS DATE)) AS VARCHAR), '-Q', CAST(EXTRACT(QUARTER FROM CAST(signup_date AS DATE)) AS VARCHAR)) AS signup_quarter,
    TRIM(UPPER(state)) AS state,
    TRIM(LOWER(acquisition_channel)) AS acquisition_channel
FROM read_csv_auto('data/cleaned/customers_clean.csv', header = TRUE);

CREATE OR REPLACE TABLE dim_products AS
SELECT
    CAST(product_id AS BIGINT) AS product_id,
    TRIM(product_name) AS product_name,
    TRIM(category) AS category,
    ROUND(CAST(list_price AS DOUBLE), 2) AS list_price,
    ROUND(CAST(unit_cost AS DOUBLE), 2) AS unit_cost,
    ROUND(CAST(list_price AS DOUBLE) - CAST(unit_cost AS DOUBLE), 2) AS list_unit_margin,
    ROUND((CAST(list_price AS DOUBLE) - CAST(unit_cost AS DOUBLE)) / NULLIF(CAST(list_price AS DOUBLE), 0) * 100.0, 2) AS list_margin_pct
FROM read_csv_auto('data/cleaned/products_clean.csv', header = TRUE);

CREATE OR REPLACE TABLE fct_orders AS
SELECT
    CAST(order_id AS BIGINT) AS order_id,
    CAST(customer_id AS BIGINT) AS customer_id,
    CAST(order_date AS TIMESTAMP) AS order_timestamp,
    CAST(CAST(order_date AS TIMESTAMP) AS DATE) AS order_date,
    CAST(EXTRACT(YEAR FROM CAST(order_date AS TIMESTAMP)) AS INTEGER) AS order_year,
    STRFTIME(CAST(order_date AS TIMESTAMP), '%Y-%m') AS order_month,
    CONCAT(CAST(EXTRACT(YEAR FROM CAST(order_date AS TIMESTAMP)) AS VARCHAR), '-Q', CAST(EXTRACT(QUARTER FROM CAST(order_date AS TIMESTAMP)) AS VARCHAR)) AS order_quarter,
    DAYNAME(CAST(order_date AS TIMESTAMP)) AS day_of_week,
    TRIM(LOWER(status)) AS status,
    TRIM(LOWER(payment_method)) AS payment_method,
    TRIM(UPPER(discount_code)) AS discount_code,
    CAST(has_discount AS BOOLEAN) AS has_discount,
    ROUND(CAST(shipping_fee AS DOUBLE), 2) AS shipping_fee
FROM read_csv_auto('data/cleaned/orders_clean.csv', header = TRUE);

CREATE OR REPLACE TABLE fct_order_items AS
SELECT
    CAST(oi.order_id AS BIGINT) AS order_id,
    CAST(oi.product_id AS BIGINT) AS product_id,
    CAST(oi.quantity AS INTEGER) AS quantity,
    ROUND(CAST(oi.unit_price AS DOUBLE), 2) AS unit_price,
    ROUND(CAST(oi.discount_amount AS DOUBLE), 2) AS discount_amount,
    ROUND(CAST(oi.gross_revenue AS DOUBLE), 2) AS gross_revenue,
    ROUND(CAST(oi.net_revenue AS DOUBLE), 2) AS net_revenue,
    CAST(oi.unit_price_imputed AS BOOLEAN) AS unit_price_imputed,
    p.unit_cost,
    ROUND(CAST(oi.quantity AS DOUBLE) * p.unit_cost, 2) AS cogs,
    ROUND(CAST(oi.net_revenue AS DOUBLE) - (CAST(oi.quantity AS DOUBLE) * p.unit_cost), 2) AS gross_profit
FROM read_csv_auto('data/cleaned/order_items_clean.csv', header = TRUE) AS oi
INNER JOIN dim_products AS p
    ON CAST(oi.product_id AS BIGINT) = p.product_id;
