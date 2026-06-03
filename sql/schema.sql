-- schema.sql

CREATE TABLE IF NOT EXISTS customers (
    customer_id VARCHAR(20) PRIMARY KEY,
    country VARCHAR(50),
    first_purchase DATE,
    last_purchase DATE,
    total_orders INT DEFAULT 0,
    total_spent DECIMAL(12,2) DEFAULT 0
);

CREATE TABLE IF NOT EXISTS products (
    stock_code VARCHAR(20) PRIMARY KEY,
    description TEXT,
    unit_price DECIMAL(10,2)
);

CREATE TABLE IF NOT EXISTS transactions (
    invoice_no VARCHAR(20),
    stock_code VARCHAR(20),
    customer_id VARCHAR(20),
    quantity INT,
    unit_price DECIMAL(10,2),
    total_amount DECIMAL(12,2),
    invoice_date TIMESTAMP,
    country VARCHAR(50),
    is_cancelled BOOLEAN DEFAULT FALSE,
    PRIMARY KEY (invoice_no, stock_code)
);

CREATE TABLE IF NOT EXISTS fraud_flags (
    id SERIAL PRIMARY KEY,
    invoice_no VARCHAR(20),
    customer_id VARCHAR(20),
    total_amount DECIMAL(12,2),
    anomaly_score DECIMAL(10,6),
    flagged_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS churn_predictions (
    customer_id VARCHAR(20) PRIMARY KEY,
    churn_probability DECIMAL(5,4),
    predicted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);