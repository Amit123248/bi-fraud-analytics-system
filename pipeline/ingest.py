# pipeline/ingest.py
import pandas as pd
from sqlalchemy import create_engine, text
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DB_URL

engine = create_engine(DB_URL)

def load_customers():
    print("Loading customers into DB...")
    df = pd.read_csv("data/processed/customers_clean.csv")
    df["first_purchase"] = pd.to_datetime(df["first_purchase"])
    df["last_purchase"] = df["first_purchase"]
    df["total_orders"] = 0
    df["total_spent"] = 0.0

    with engine.connect() as conn:
        conn.execute(text("DELETE FROM customers"))
        conn.commit()

    df.to_sql("customers", engine, if_exists="append", index=False)
    print(f"  Loaded {len(df)} customers")

def load_products():
    print("Loading products into DB...")
    df = pd.read_csv("data/processed/products_clean.csv")

    with engine.connect() as conn:
        conn.execute(text("DELETE FROM products"))
        conn.commit()

    df.to_sql("products", engine, if_exists="append", index=False)
    print(f"  Loaded {len(df)} products")

def load_transactions():
    print("Loading transactions into DB...")
    df = pd.read_csv("data/processed/transactions_clean.csv")
    df["invoice_date"] = pd.to_datetime(df["invoice_date"])
    df["is_cancelled"] = df["is_cancelled"].astype(bool)

    with engine.connect() as conn:
        conn.execute(text("DELETE FROM transactions"))
        conn.commit()

    df.to_sql("transactions", engine, if_exists="append", index=False)
    print(f"  Loaded {len(df)} transactions")

def update_customer_stats():
    print("Updating customer stats...")
    query = text("""
        UPDATE customers c
        SET 
            total_orders = t.order_count,
            total_spent  = t.spent,
            last_purchase = t.last_date
        FROM (
            SELECT 
                customer_id,
                COUNT(DISTINCT invoice_no) AS order_count,
                SUM(total_amount)          AS spent,
                MAX(invoice_date)          AS last_date
            FROM transactions
            WHERE is_cancelled = FALSE
            GROUP BY customer_id
        ) t
        WHERE c.customer_id = t.customer_id
    """)
    with engine.connect() as conn:
        conn.execute(query)
        conn.commit()
    print("  Customer stats updated")

if __name__ == "__main__":
    load_customers()
    load_products()
    load_transactions()
    update_customer_stats()
    print("\nAll data loaded into PostgreSQL successfully!")