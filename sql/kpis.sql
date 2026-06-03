-- sql/kpis.sql
-- ================================================
-- 1. TOTAL REVENUE (excluding cancelled orders)
-- ================================================
SELECT 
    ROUND(SUM(total_amount)::numeric, 2) AS total_revenue,
    COUNT(DISTINCT invoice_no)           AS total_orders,
    COUNT(DISTINCT customer_id)          AS total_customers
FROM transactions
WHERE is_cancelled = FALSE;


-- ================================================
-- 2. MONTHLY REVENUE TREND (window function)
-- ================================================
WITH monthly AS (
    SELECT 
        DATE_TRUNC('month', invoice_date) AS month,
        SUM(total_amount)                 AS revenue
    FROM transactions
    WHERE is_cancelled = FALSE
    GROUP BY 1
)
SELECT 
    TO_CHAR(month, 'YYYY-MM')                               AS month,
    ROUND(revenue::numeric, 2)                              AS revenue,
    ROUND(LAG(revenue) OVER (ORDER BY month)::numeric, 2)  AS prev_month,
    ROUND((revenue - LAG(revenue) OVER (ORDER BY month)) 
          / NULLIF(LAG(revenue) OVER (ORDER BY month),0) 
          * 100, 2)                                         AS growth_pct
FROM monthly
ORDER BY month;


-- ================================================
-- 3. TOP 10 PRODUCTS BY REVENUE
-- ================================================
SELECT 
    t.stock_code,
    p.description,
    SUM(t.total_amount)          AS total_revenue,
    SUM(t.quantity)              AS units_sold,
    COUNT(DISTINCT t.invoice_no) AS order_count,
    RANK() OVER (ORDER BY SUM(t.total_amount) DESC) AS revenue_rank
FROM transactions t
JOIN products p ON t.stock_code = p.stock_code
WHERE t.is_cancelled = FALSE
GROUP BY t.stock_code, p.description
ORDER BY revenue_rank
LIMIT 10;


-- ================================================
-- 4. TOP 10 CUSTOMERS BY SPENDING
-- ================================================
SELECT 
    customer_id,
    country,
    total_orders,
    ROUND(total_spent::numeric, 2)                              AS total_spent,
    RANK() OVER (ORDER BY total_spent DESC)                     AS spending_rank,
    ROUND(total_spent / SUM(total_spent) OVER () * 100, 2)     AS pct_of_revenue
FROM customers
WHERE total_spent > 0
ORDER BY spending_rank
LIMIT 10;


-- ================================================
-- 5. REVENUE BY COUNTRY
-- ================================================
SELECT 
    country,
    COUNT(DISTINCT customer_id)          AS customers,
    COUNT(DISTINCT invoice_no)           AS orders,
    ROUND(SUM(total_amount)::numeric, 2) AS revenue,
    ROUND(SUM(total_amount) / SUM(SUM(total_amount)) 
          OVER () * 100, 2)              AS revenue_pct
FROM transactions
WHERE is_cancelled = FALSE
GROUP BY country
ORDER BY revenue DESC;


-- ================================================
-- 6. CUSTOMER PURCHASE FREQUENCY (window function)
-- ================================================
WITH customer_orders AS (
    SELECT 
        customer_id,
        invoice_date,
        ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY invoice_date) AS order_num,
        LAG(invoice_date) OVER (PARTITION BY customer_id ORDER BY invoice_date) AS prev_order
    FROM transactions
    WHERE is_cancelled = FALSE
)
SELECT 
    customer_id,
    COUNT(*)                                           AS total_orders,
    ROUND(AVG(EXTRACT(DAY FROM 
          invoice_date - prev_order))::numeric, 1)    AS avg_days_between_orders
FROM customer_orders
WHERE prev_order IS NOT NULL
GROUP BY customer_id
HAVING COUNT(*) >= 3
ORDER BY avg_days_between_orders
LIMIT 20;


-- ================================================
-- 7. COHORT RETENTION (month customer first purchased)
-- ================================================
WITH first_purchase AS (
    SELECT 
        customer_id,
        DATE_TRUNC('month', MIN(invoice_date)) AS cohort_month
    FROM transactions
    WHERE is_cancelled = FALSE
    GROUP BY customer_id
),
monthly_activity AS (
    SELECT 
        t.customer_id,
        DATE_TRUNC('month', t.invoice_date)   AS activity_month,
        f.cohort_month
    FROM transactions t
    JOIN first_purchase f ON t.customer_id = f.customer_id
    WHERE t.is_cancelled = FALSE
)
SELECT 
    TO_CHAR(cohort_month, 'YYYY-MM')    AS cohort,
    TO_CHAR(activity_month, 'YYYY-MM')  AS active_month,
    COUNT(DISTINCT customer_id)         AS active_customers
FROM monthly_activity
GROUP BY cohort_month, activity_month
ORDER BY cohort_month, activity_month;


-- ================================================
-- 8. DAILY SALES SUMMARY (for stored procedure)
-- ================================================
SELECT 
    DATE(invoice_date)                   AS sale_date,
    COUNT(DISTINCT invoice_no)           AS orders,
    COUNT(DISTINCT customer_id)          AS unique_customers,
    ROUND(SUM(total_amount)::numeric, 2) AS daily_revenue,
    ROUND(AVG(total_amount)::numeric, 2) AS avg_order_value
FROM transactions
WHERE is_cancelled = FALSE
GROUP BY DATE(invoice_date)
ORDER BY sale_date DESC
LIMIT 30;