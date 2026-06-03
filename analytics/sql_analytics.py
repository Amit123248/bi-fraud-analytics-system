# analytics/sql_analytics.py
import pandas as pd
from sqlalchemy import create_engine, text
import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DB_URL

engine = create_engine(DB_URL)

def get_kpis():
    query = """
        SELECT 
            ROUND(SUM(total_amount)::numeric, 2) AS total_revenue,
            COUNT(DISTINCT invoice_no)           AS total_orders,
            COUNT(DISTINCT customer_id)          AS total_customers,
            ROUND(AVG(total_amount)::numeric, 2) AS avg_order_value
        FROM transactions
        WHERE is_cancelled = FALSE
    """
    df = pd.read_sql(query, engine)
    return df

def get_monthly_revenue():
    query = """
        WITH monthly AS (
            SELECT 
                DATE_TRUNC('month', invoice_date) AS month,
                SUM(total_amount) AS revenue
            FROM transactions
            WHERE is_cancelled = FALSE
            GROUP BY 1
        )
        SELECT 
            TO_CHAR(month, 'YYYY-MM') AS month,
            ROUND(revenue::numeric, 2) AS revenue,
            ROUND(LAG(revenue) OVER (ORDER BY month)::numeric, 2) AS prev_month,
            ROUND((revenue - LAG(revenue) OVER (ORDER BY month))
                  / NULLIF(LAG(revenue) OVER (ORDER BY month), 0) * 100, 2) AS growth_pct
        FROM monthly
        ORDER BY month
    """
    return pd.read_sql(query, engine)

def get_top_products(n=10):
    query = f"""
        SELECT 
            t.stock_code,
            p.description,
            ROUND(SUM(t.total_amount)::numeric, 2) AS total_revenue,
            SUM(t.quantity) AS units_sold,
            RANK() OVER (ORDER BY SUM(t.total_amount) DESC) AS revenue_rank
        FROM transactions t
        JOIN products p ON t.stock_code = p.stock_code
        WHERE t.is_cancelled = FALSE
        GROUP BY t.stock_code, p.description
        ORDER BY revenue_rank
        LIMIT {n}
    """
    return pd.read_sql(query, engine)

def get_top_customers(n=10):
    query = f"""
        SELECT 
            customer_id,
            country,
            total_orders,
            ROUND(total_spent::numeric, 2) AS total_spent,
            RANK() OVER (ORDER BY total_spent DESC) AS spending_rank
        FROM customers
        WHERE total_spent > 0
        ORDER BY spending_rank
        LIMIT {n}
    """
    return pd.read_sql(query, engine)

def get_revenue_by_country():
    query = """
        SELECT 
            country,
            COUNT(DISTINCT customer_id) AS customers,
            ROUND(SUM(total_amount)::numeric, 2) AS revenue,
            ROUND(SUM(total_amount) / SUM(SUM(total_amount)) 
                  OVER () * 100, 2) AS revenue_pct
        FROM transactions
        WHERE is_cancelled = FALSE
        GROUP BY country
        ORDER BY revenue DESC
    """
    return pd.read_sql(query, engine)

if __name__ == "__main__":
    print("=" * 50)
    print("BUSINESS KPIs")
    print("=" * 50)
    kpis = get_kpis()
    print(kpis.to_string(index=False))

    print("\nMONTHLY REVENUE TREND")
    print("=" * 50)
    monthly = get_monthly_revenue()
    print(monthly.to_string(index=False))

    print("\nTOP 10 PRODUCTS")
    print("=" * 50)
    products = get_top_products()
    print(products.to_string(index=False))

    print("\nTOP 10 CUSTOMERS")
    print("=" * 50)
    customers = get_top_customers()
    print(customers.to_string(index=False))

    print("\nREVENUE BY COUNTRY")
    print("=" * 50)
    countries = get_revenue_by_country()
    print(countries.to_string(index=False))