-- 02_kpi_views.sql
-- Analytical marts and business KPI views built on top of cleaned tables.

CREATE OR REPLACE VIEW mart_order_enriched AS
WITH order_agg AS (
    SELECT
        order_id,
        COUNT(*) AS line_items,
        SUM(quantity) AS total_units,
        ROUND(SUM(gross_revenue), 2) AS gross_revenue,
        ROUND(SUM(discount_amount), 2) AS discount_amount,
        ROUND(SUM(net_revenue), 2) AS net_revenue,
        ROUND(SUM(cogs), 2) AS cogs,
        ROUND(SUM(gross_profit), 2) AS gross_profit
    FROM fct_order_items
    GROUP BY order_id
),
ranked_orders AS (
    SELECT
        o.*,
        ROW_NUMBER() OVER (PARTITION BY o.customer_id ORDER BY o.order_timestamp, o.order_id) AS customer_order_seq,
        COUNT(*) OVER (PARTITION BY o.customer_id) AS customer_total_orders
    FROM fct_orders AS o
)
SELECT
    r.order_id,
    r.customer_id,
    c.signup_date,
    c.signup_quarter,
    c.state,
    c.acquisition_channel,
    r.order_timestamp,
    r.order_date,
    r.order_year,
    r.order_month,
    r.order_quarter,
    r.day_of_week,
    r.status,
    r.payment_method,
    r.discount_code,
    r.has_discount,
    r.shipping_fee,
    r.customer_order_seq,
    r.customer_total_orders,
    (r.customer_order_seq > 1) AS is_repeat_order,
    oa.line_items,
    oa.total_units,
    oa.gross_revenue,
    oa.discount_amount,
    oa.net_revenue,
    oa.cogs,
    oa.gross_profit,
    ROUND(oa.net_revenue + r.shipping_fee, 2) AS total_order_value
FROM ranked_orders AS r
INNER JOIN dim_customers AS c
    ON r.customer_id = c.customer_id
INNER JOIN order_agg AS oa
    ON r.order_id = oa.order_id;


CREATE OR REPLACE VIEW kpi_executive_summary AS
WITH customer_stats AS (
    SELECT
        COUNT(DISTINCT c.customer_id) AS total_registered_customers,
        COUNT(DISTINCT CASE WHEN o.order_id IS NOT NULL THEN c.customer_id END) AS customers_with_orders,
        COUNT(DISTINCT CASE WHEN o.status = 'completed' THEN c.customer_id END) AS customers_with_completed_orders
    FROM dim_customers AS c
    LEFT JOIN fct_orders AS o
        ON c.customer_id = o.customer_id
),
repeat_stats AS (
    SELECT
        COUNT(*) AS repeat_buyers_all,
        COUNT(CASE WHEN completed_cnt >= 2 THEN 1 END) AS repeat_buyers_completed
    FROM (
        SELECT
            customer_id,
            COUNT(*) AS all_cnt,
            SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) AS completed_cnt
        FROM fct_orders
        GROUP BY customer_id
        HAVING COUNT(*) >= 2
    )
)
SELECT
    COUNT(*) AS total_orders,
    SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) AS completed_orders,
    SUM(CASE WHEN status = 'returned' THEN 1 ELSE 0 END) AS returned_orders,
    SUM(CASE WHEN status = 'canceled' THEN 1 ELSE 0 END) AS canceled_orders,
    ROUND(SUM(CASE WHEN status = 'returned' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS return_rate_pct,
    ROUND(SUM(CASE WHEN status = 'canceled' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS cancel_rate_pct,
    ROUND(SUM(CASE WHEN status = 'completed' THEN gross_revenue ELSE 0 END), 2) AS completed_gross_revenue,
    ROUND(SUM(CASE WHEN status = 'completed' THEN discount_amount ELSE 0 END), 2) AS completed_discounts,
    ROUND(SUM(CASE WHEN status = 'completed' THEN net_revenue ELSE 0 END), 2) AS completed_net_revenue,
    ROUND(SUM(CASE WHEN status = 'completed' THEN shipping_fee ELSE 0 END), 2) AS completed_shipping_revenue,
    ROUND(SUM(CASE WHEN status = 'completed' THEN cogs ELSE 0 END), 2) AS completed_cogs,
    ROUND(SUM(CASE WHEN status = 'completed' THEN gross_profit ELSE 0 END), 2) AS completed_gross_profit,
    ROUND(
        SUM(CASE WHEN status = 'completed' THEN gross_profit ELSE 0 END) * 100.0
        / NULLIF(SUM(CASE WHEN status = 'completed' THEN net_revenue ELSE 0 END), 0),
        2
    ) AS completed_gross_margin_pct,
    ROUND(AVG(CASE WHEN status = 'completed' THEN net_revenue END), 2) AS completed_aov,
    ROUND(SUM(CASE WHEN status = 'returned' THEN net_revenue ELSE 0 END), 2) AS returned_net_revenue,
    ROUND(SUM(CASE WHEN status = 'canceled' THEN net_revenue ELSE 0 END), 2) AS canceled_net_revenue,
    cs.total_registered_customers,
    cs.customers_with_orders,
    cs.customers_with_completed_orders,
    rs.repeat_buyers_all,
    rs.repeat_buyers_completed,
    ROUND(rs.repeat_buyers_all * 100.0 / NULLIF(cs.customers_with_orders, 0), 2) AS repeat_buyer_rate_all_pct,
    ROUND(rs.repeat_buyers_completed * 100.0 / NULLIF(cs.customers_with_completed_orders, 0), 2) AS repeat_buyer_rate_completed_pct
FROM mart_order_enriched
CROSS JOIN customer_stats AS cs
CROSS JOIN repeat_stats AS rs
GROUP BY
    cs.total_registered_customers,
    cs.customers_with_orders,
    cs.customers_with_completed_orders,
    rs.repeat_buyers_all,
    rs.repeat_buyers_completed;


CREATE OR REPLACE VIEW kpi_monthly_performance AS
SELECT
    order_month,
    order_year,
    COUNT(*) AS total_orders,
    SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) AS completed_orders,
    SUM(CASE WHEN status = 'returned' THEN 1 ELSE 0 END) AS returned_orders,
    SUM(CASE WHEN status = 'canceled' THEN 1 ELSE 0 END) AS canceled_orders,
    ROUND(SUM(CASE WHEN status = 'returned' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS return_rate_pct,
    ROUND(SUM(CASE WHEN status = 'canceled' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS cancel_rate_pct,
    ROUND(SUM(CASE WHEN status = 'completed' THEN gross_revenue ELSE 0 END), 2) AS gross_revenue,
    ROUND(SUM(CASE WHEN status = 'completed' THEN discount_amount ELSE 0 END), 2) AS discount_amount,
    ROUND(SUM(CASE WHEN status = 'completed' THEN net_revenue ELSE 0 END), 2) AS net_revenue,
    ROUND(SUM(CASE WHEN status = 'completed' THEN cogs ELSE 0 END), 2) AS cogs,
    ROUND(SUM(CASE WHEN status = 'completed' THEN gross_profit ELSE 0 END), 2) AS gross_profit,
    ROUND(
        SUM(CASE WHEN status = 'completed' THEN gross_profit ELSE 0 END) * 100.0
        / NULLIF(SUM(CASE WHEN status = 'completed' THEN net_revenue ELSE 0 END), 0),
        2
    ) AS gross_margin_pct,
    ROUND(AVG(CASE WHEN status = 'completed' THEN net_revenue END), 2) AS aov,
    COUNT(DISTINCT CASE WHEN status = 'completed' THEN customer_id END) AS active_customers,
    SUM(CASE WHEN status = 'completed' AND NOT is_repeat_order THEN 1 ELSE 0 END) AS new_customer_orders,
    SUM(CASE WHEN status = 'completed' AND is_repeat_order THEN 1 ELSE 0 END) AS repeat_customer_orders
FROM mart_order_enriched
GROUP BY order_month, order_year
ORDER BY order_month;


CREATE OR REPLACE VIEW kpi_category_performance AS
SELECT
    p.category,
    COUNT(DISTINCT oi.order_id) AS total_orders,
    COUNT(DISTINCT CASE WHEN o.status = 'completed' THEN oi.order_id END) AS completed_orders,
    SUM(CASE WHEN o.status = 'completed' THEN oi.quantity ELSE 0 END) AS completed_units,
    ROUND(SUM(CASE WHEN o.status = 'completed' THEN oi.gross_revenue ELSE 0 END), 2) AS gross_revenue,
    ROUND(SUM(CASE WHEN o.status = 'completed' THEN oi.discount_amount ELSE 0 END), 2) AS discount_amount,
    ROUND(SUM(CASE WHEN o.status = 'completed' THEN oi.net_revenue ELSE 0 END), 2) AS net_revenue,
    ROUND(SUM(CASE WHEN o.status = 'completed' THEN oi.cogs ELSE 0 END), 2) AS cogs,
    ROUND(SUM(CASE WHEN o.status = 'completed' THEN oi.gross_profit ELSE 0 END), 2) AS gross_profit,
    ROUND(
        SUM(CASE WHEN o.status = 'completed' THEN oi.gross_profit ELSE 0 END) * 100.0
        / NULLIF(SUM(CASE WHEN o.status = 'completed' THEN oi.net_revenue ELSE 0 END), 0),
        2
    ) AS gross_margin_pct,
    ROUND(
        COUNT(DISTINCT CASE WHEN o.status = 'returned' THEN oi.order_id END) * 100.0
        / NULLIF(COUNT(DISTINCT oi.order_id), 0),
        2
    ) AS order_return_rate_pct,
    ROUND(
        COUNT(DISTINCT CASE WHEN o.status = 'canceled' THEN oi.order_id END) * 100.0
        / NULLIF(COUNT(DISTINCT oi.order_id), 0),
        2
    ) AS order_cancel_rate_pct
FROM fct_order_items AS oi
INNER JOIN dim_products AS p
    ON oi.product_id = p.product_id
INNER JOIN fct_orders AS o
    ON oi.order_id = o.order_id
GROUP BY p.category
ORDER BY net_revenue DESC;


CREATE OR REPLACE VIEW kpi_product_performance AS
SELECT
    p.product_id,
    p.product_name,
    p.category,
    p.list_price,
    p.unit_cost,
    COUNT(DISTINCT oi.order_id) AS total_orders,
    SUM(CASE WHEN o.status = 'completed' THEN oi.quantity ELSE 0 END) AS completed_units,
    ROUND(SUM(CASE WHEN o.status = 'completed' THEN oi.net_revenue ELSE 0 END), 2) AS net_revenue,
    ROUND(SUM(CASE WHEN o.status = 'completed' THEN oi.gross_profit ELSE 0 END), 2) AS gross_profit,
    ROUND(
        SUM(CASE WHEN o.status = 'completed' THEN oi.gross_profit ELSE 0 END) * 100.0
        / NULLIF(SUM(CASE WHEN o.status = 'completed' THEN oi.net_revenue ELSE 0 END), 0),
        2
    ) AS gross_margin_pct,
    ROUND(
        COUNT(DISTINCT CASE WHEN o.status = 'returned' THEN oi.order_id END) * 100.0
        / NULLIF(COUNT(DISTINCT oi.order_id), 0),
        2
    ) AS return_rate_pct,
    ROUND(
        COUNT(DISTINCT CASE WHEN o.status = 'canceled' THEN oi.order_id END) * 100.0
        / NULLIF(COUNT(DISTINCT oi.order_id), 0),
        2
    ) AS cancel_rate_pct
FROM fct_order_items AS oi
INNER JOIN dim_products AS p
    ON oi.product_id = p.product_id
INNER JOIN fct_orders AS o
    ON oi.order_id = o.order_id
GROUP BY p.product_id, p.product_name, p.category, p.list_price, p.unit_cost
ORDER BY net_revenue DESC;


CREATE OR REPLACE VIEW kpi_channel_performance AS
WITH cust_base AS (
    SELECT
        acquisition_channel,
        COUNT(*) AS signed_up_customers
    FROM dim_customers
    GROUP BY acquisition_channel
),
buyer_stats AS (
    SELECT
        acquisition_channel,
        COUNT(DISTINCT customer_id) AS ordering_customers,
        COUNT(DISTINCT CASE WHEN status = 'completed' THEN customer_id END) AS completed_buyers,
        COUNT(DISTINCT CASE WHEN customer_total_orders >= 2 THEN customer_id END) AS repeat_customers,
        COUNT(*) AS total_orders,
        SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) AS completed_orders,
        SUM(CASE WHEN status = 'returned' THEN 1 ELSE 0 END) AS returned_orders,
        SUM(CASE WHEN status = 'canceled' THEN 1 ELSE 0 END) AS canceled_orders,
        ROUND(SUM(CASE WHEN status = 'completed' THEN net_revenue ELSE 0 END), 2) AS completed_net_revenue,
        ROUND(SUM(CASE WHEN status = 'completed' THEN gross_profit ELSE 0 END), 2) AS completed_gross_profit,
        ROUND(AVG(CASE WHEN status = 'completed' THEN net_revenue END), 2) AS completed_aov
    FROM mart_order_enriched
    GROUP BY acquisition_channel
)
SELECT
    cb.acquisition_channel,
    cb.signed_up_customers,
    COALESCE(bs.ordering_customers, 0) AS ordering_customers,
    COALESCE(bs.completed_buyers, 0) AS completed_buyers,
    ROUND(COALESCE(bs.ordering_customers, 0) * 100.0 / cb.signed_up_customers, 2) AS buyer_conversion_pct,
    COALESCE(bs.repeat_customers, 0) AS repeat_customers,
    ROUND(COALESCE(bs.repeat_customers, 0) * 100.0 / NULLIF(bs.ordering_customers, 0), 2) AS repeat_rate_pct,
    COALESCE(bs.total_orders, 0) AS total_orders,
    COALESCE(bs.completed_orders, 0) AS completed_orders,
    ROUND(COALESCE(bs.returned_orders, 0) * 100.0 / NULLIF(bs.total_orders, 0), 2) AS return_rate_pct,
    ROUND(COALESCE(bs.canceled_orders, 0) * 100.0 / NULLIF(bs.total_orders, 0), 2) AS cancel_rate_pct,
    COALESCE(bs.completed_net_revenue, 0) AS completed_net_revenue,
    COALESCE(bs.completed_gross_profit, 0) AS completed_gross_profit,
    ROUND(
        COALESCE(bs.completed_gross_profit, 0) * 100.0 / NULLIF(bs.completed_net_revenue, 0),
        2
    ) AS gross_margin_pct,
    COALESCE(bs.completed_aov, 0) AS completed_aov,
    ROUND(COALESCE(bs.completed_net_revenue, 0) / NULLIF(bs.completed_buyers, 0), 2) AS revenue_per_buyer,
    ROUND(COALESCE(bs.completed_net_revenue, 0) / cb.signed_up_customers, 2) AS revenue_per_signed_up_customer
FROM cust_base AS cb
LEFT JOIN buyer_stats AS bs
    ON cb.acquisition_channel = bs.acquisition_channel
ORDER BY completed_net_revenue DESC;


CREATE OR REPLACE VIEW kpi_customer_retention_cohorts AS
WITH cohort_sizes AS (
    SELECT
        signup_quarter AS cohort_quarter,
        COUNT(*) AS cohort_customers
    FROM dim_customers
    GROUP BY signup_quarter
),
customer_activity AS (
    SELECT DISTINCT
        c.signup_quarter AS cohort_quarter,
        o.order_quarter AS activity_quarter,
        c.customer_id,
        (
            (EXTRACT(YEAR FROM o.order_date) - EXTRACT(YEAR FROM c.signup_date)) * 4
            + (EXTRACT(QUARTER FROM o.order_date) - EXTRACT(QUARTER FROM c.signup_date))
        ) AS quarter_offset
    FROM dim_customers AS c
    INNER JOIN fct_orders AS o
        ON c.customer_id = o.customer_id
    WHERE o.status = 'completed'
),
activity_revenue AS (
    SELECT
        c.signup_quarter AS cohort_quarter,
        (
            (EXTRACT(YEAR FROM o.order_date) - EXTRACT(YEAR FROM c.signup_date)) * 4
            + (EXTRACT(QUARTER FROM o.order_date) - EXTRACT(QUARTER FROM c.signup_date))
        ) AS quarter_offset,
        ROUND(SUM(o.net_revenue), 2) AS cohort_net_revenue
    FROM dim_customers AS c
    INNER JOIN mart_order_enriched AS o
        ON c.customer_id = o.customer_id
    WHERE o.status = 'completed'
    GROUP BY 1, 2
)
SELECT
    ca.cohort_quarter,
    cs.cohort_customers,
    CAST(ca.quarter_offset AS INTEGER) AS quarter_offset,
    COUNT(DISTINCT ca.customer_id) AS active_customers,
    ROUND(COUNT(DISTINCT ca.customer_id) * 100.0 / cs.cohort_customers, 2) AS retention_pct,
    COALESCE(ar.cohort_net_revenue, 0) AS cohort_net_revenue
FROM customer_activity AS ca
INNER JOIN cohort_sizes AS cs
    ON ca.cohort_quarter = cs.cohort_quarter
LEFT JOIN activity_revenue AS ar
    ON ca.cohort_quarter = ar.cohort_quarter
   AND ca.quarter_offset = ar.quarter_offset
WHERE ca.quarter_offset >= 0
GROUP BY ca.cohort_quarter, cs.cohort_customers, ca.quarter_offset, ar.cohort_net_revenue
ORDER BY ca.cohort_quarter, ca.quarter_offset;


CREATE OR REPLACE VIEW kpi_state_performance AS
SELECT
    state,
    COUNT(DISTINCT customer_id) AS active_customers,
    COUNT(*) AS total_orders,
    SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) AS completed_orders,
    ROUND(SUM(CASE WHEN status = 'completed' THEN net_revenue ELSE 0 END), 2) AS completed_net_revenue,
    ROUND(SUM(CASE WHEN status = 'completed' THEN gross_profit ELSE 0 END), 2) AS completed_gross_profit,
    ROUND(AVG(CASE WHEN status = 'completed' THEN net_revenue END), 2) AS completed_aov,
    ROUND(SUM(CASE WHEN status = 'returned' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS return_rate_pct
FROM mart_order_enriched
GROUP BY state
ORDER BY completed_net_revenue DESC;


CREATE OR REPLACE VIEW kpi_discount_performance AS
SELECT
    discount_code,
    COUNT(*) AS total_orders,
    SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) AS completed_orders,
    ROUND(SUM(CASE WHEN status = 'returned' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS return_rate_pct,
    ROUND(SUM(CASE WHEN status = 'canceled' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS cancel_rate_pct,
    ROUND(SUM(CASE WHEN status = 'completed' THEN gross_revenue ELSE 0 END), 2) AS completed_gross_revenue,
    ROUND(SUM(CASE WHEN status = 'completed' THEN discount_amount ELSE 0 END), 2) AS completed_discounts,
    ROUND(SUM(CASE WHEN status = 'completed' THEN net_revenue ELSE 0 END), 2) AS completed_net_revenue,
    ROUND(SUM(CASE WHEN status = 'completed' THEN gross_profit ELSE 0 END), 2) AS completed_gross_profit,
    ROUND(
        SUM(CASE WHEN status = 'completed' THEN gross_profit ELSE 0 END) * 100.0
        / NULLIF(SUM(CASE WHEN status = 'completed' THEN net_revenue ELSE 0 END), 0),
        2
    ) AS gross_margin_pct,
    ROUND(AVG(CASE WHEN status = 'completed' THEN net_revenue END), 2) AS completed_aov
FROM mart_order_enriched
GROUP BY discount_code
ORDER BY completed_net_revenue DESC;


CREATE OR REPLACE VIEW kpi_payment_method_performance AS
SELECT
    payment_method,
    COUNT(*) AS total_orders,
    SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) AS completed_orders,
    ROUND(SUM(CASE WHEN status = 'completed' THEN net_revenue ELSE 0 END), 2) AS completed_net_revenue,
    ROUND(AVG(CASE WHEN status = 'completed' THEN net_revenue END), 2) AS completed_aov,
    ROUND(SUM(CASE WHEN status = 'returned' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS return_rate_pct,
    ROUND(SUM(CASE WHEN status = 'canceled' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS cancel_rate_pct
FROM mart_order_enriched
GROUP BY payment_method
ORDER BY completed_net_revenue DESC;
