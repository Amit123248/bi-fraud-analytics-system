-- sql/procedures.sql

-- ================================================
-- STORED PROCEDURE: Daily Revenue Summary
-- ================================================
CREATE OR REPLACE PROCEDURE generate_daily_summary()
LANGUAGE plpgsql
AS $$
BEGIN
    -- Create summary table if not exists
    CREATE TABLE IF NOT EXISTS daily_summary (
        summary_date   DATE PRIMARY KEY,
        total_orders   INT,
        unique_customers INT,
        daily_revenue  DECIMAL(12,2),
        avg_order_value DECIMAL(10,2),
        created_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );

    -- Delete today's existing record
    DELETE FROM daily_summary 
    WHERE summary_date = CURRENT_DATE;

    -- Insert fresh summary
    INSERT INTO daily_summary (
        summary_date, total_orders, unique_customers,
        daily_revenue, avg_order_value
    )
    SELECT 
        CURRENT_DATE,
        COUNT(DISTINCT invoice_no),
        COUNT(DISTINCT customer_id),
        ROUND(SUM(total_amount)::numeric, 2),
        ROUND(AVG(total_amount)::numeric, 2)
    FROM transactions
    WHERE is_cancelled = FALSE
      AND DATE(invoice_date) = CURRENT_DATE;

    RAISE NOTICE 'Daily summary generated for %', CURRENT_DATE;
END;
$$;


-- ================================================
-- STORED PROCEDURE: Flag Suspicious Transactions
-- ================================================
CREATE OR REPLACE PROCEDURE flag_large_transactions(threshold DECIMAL DEFAULT 10000)
LANGUAGE plpgsql
AS $$
DECLARE
    flagged_count INT;
BEGIN
    INSERT INTO fraud_flags (invoice_no, customer_id, total_amount, anomaly_score)
    SELECT 
        invoice_no,
        customer_id,
        total_amount,
        total_amount / (SELECT AVG(total_amount) FROM transactions) AS anomaly_score
    FROM transactions
    WHERE total_amount > threshold
      AND is_cancelled = FALSE
      AND invoice_no NOT IN (SELECT invoice_no FROM fraud_flags);

    GET DIAGNOSTICS flagged_count = ROW_COUNT;
    RAISE NOTICE 'Flagged % suspicious transactions', flagged_count;
END;
$$;