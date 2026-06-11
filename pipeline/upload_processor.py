# pipeline/upload_processor.py
import pandas as pd
import numpy as np
from sqlalchemy import create_engine, text
import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DB_URL

engine = create_engine(DB_URL)

REQUIRED_TRANSACTION_COLS = [
    "invoice_no", "customer_id", "stock_code",
    "quantity", "unit_price", "invoice_date", "country"
]

def validate_columns(df, required_cols):
    missing = [c for c in required_cols if c not in df.columns]
    return missing

def clean_uploaded_transactions(df):
    errors = []

    # Check columns
    missing = validate_columns(df, REQUIRED_TRANSACTION_COLS)
    if missing:
        return None, f"Missing columns: {missing}. Required: {REQUIRED_TRANSACTION_COLS}"

    original_len = len(df)

    # Clean
    df = df.copy()
    df.drop_duplicates(subset=["invoice_no", "stock_code"], inplace=True)
    df.dropna(subset=["invoice_no", "customer_id", "stock_code"], inplace=True)
    df["quantity"]     = pd.to_numeric(df["quantity"],   errors="coerce")
    df["unit_price"]   = pd.to_numeric(df["unit_price"], errors="coerce")
    df                 = df[df["quantity"]   > 0]
    df                 = df[df["unit_price"] > 0]
    df["invoice_date"] = pd.to_datetime(df["invoice_date"], errors="coerce")
    df                 = df.dropna(subset=["invoice_date"])
    df["total_amount"] = df["quantity"] * df["unit_price"]
    df["is_cancelled"] = False
    df["country"]      = df["country"].str.strip().str.title()

    removed = original_len - len(df)
    if removed > 0:
        errors.append(f"Removed {removed} invalid rows")

    return df, errors

def load_uploaded_data(transactions_df,
                       customers_df=None,
                       products_df=None):
    results = {}

    # --- Transactions ---
    with engine.connect() as conn:
        conn.execute(text("DELETE FROM transactions"))
        conn.commit()
    transactions_df.to_sql("transactions", engine,
                           if_exists="append", index=False)
    results["transactions"] = len(transactions_df)

    # --- Auto-generate customers if not provided ---
    if customers_df is None:
        customers_df = (
            transactions_df
            .groupby("customer_id")
            .agg(
                country      =("country",      "first"),
                first_purchase=("invoice_date", "min"),
                last_purchase =("invoice_date", "max"),
                total_orders  =("invoice_no",   "nunique"),
                total_spent   =("total_amount", "sum")
            )
            .reset_index()
        )
        customers_df["total_spent"] = customers_df["total_spent"].round(2)

    with engine.connect() as conn:
        conn.execute(text("DELETE FROM customers"))
        conn.commit()
    customers_df.to_sql("customers", engine,
                        if_exists="append", index=False)
    results["customers"] = len(customers_df)

    # --- Auto-generate products if not provided ---
    if products_df is None:
        products_df = (
            transactions_df
            .groupby("stock_code")
            .agg(
                description=("stock_code",  "first"),
                unit_price =("unit_price",  "mean")
            )
            .reset_index()
        )
        products_df["unit_price"] = products_df["unit_price"].round(2)

    with engine.connect() as conn:
        conn.execute(text("DELETE FROM products"))
        conn.commit()
    products_df.to_sql("products", engine,
                       if_exists="append", index=False)
    results["products"] = len(products_df)

    return results

def run_ml_on_uploaded(transactions_df):
    from sklearn.ensemble import IsolationForest, RandomForestClassifier
    from sklearn.preprocessing import StandardScaler
    import warnings
    warnings.filterwarnings("ignore")

    results = {}

    # ── Fraud Detection ──────────────────────────────────
    df = transactions_df.copy()
    df["hour_of_day"] = df["invoice_date"].dt.hour
    df["day_of_week"] = df["invoice_date"].dt.dayofweek

    feature_cols = ["total_amount", "quantity",
                    "unit_price", "hour_of_day", "day_of_week"]
    X = df[feature_cols].fillna(0)

    scaler   = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    iso = IsolationForest(n_estimators=100,
                          contamination=0.01,
                          random_state=42)
    df["anomaly_score"] = iso.fit_predict(X_scaled)
    df["anomaly_raw"]   = iso.score_samples(X_scaled)
    df["is_fraud"]      = df["anomaly_score"] == -1

    fraudulent = df[df["is_fraud"]].copy()

    # Save fraud flags
    with engine.connect() as conn:
        conn.execute(text("DELETE FROM fraud_flags"))
        conn.commit()

    if len(fraudulent) > 0:
        flags = fraudulent[["invoice_no", "customer_id",
                             "total_amount", "anomaly_raw"]].copy()
        flags.columns = ["invoice_no", "customer_id",
                         "total_amount", "anomaly_score"]
        flags.to_sql("fraud_flags", engine,
                     if_exists="append", index=False)

    results["fraud_count"] = len(fraudulent)

    # ── Churn Prediction ─────────────────────────────────
    now = df["invoice_date"].max()
    cust_stats = (
        df.groupby("customer_id")
        .agg(
            total_orders  =("invoice_no",    "nunique"),
            total_spent   =("total_amount",  "sum"),
            avg_order_value=("total_amount", "mean"),
            last_purchase =("invoice_date",  "max"),
            active_months =("invoice_date",
                            lambda x: x.dt.to_period("M").nunique())
        )
        .reset_index()
    )
    cust_stats["days_since_last"] = (
        now - cust_stats["last_purchase"]
    ).dt.days
    cust_stats["churned"] = (
        cust_stats["days_since_last"] > 90
    ).astype(int)

    feat   = ["total_orders", "total_spent",
              "avg_order_value", "days_since_last", "active_months"]
    X_c    = cust_stats[feat].fillna(0)
    y_c    = cust_stats["churned"]

    scaler2  = StandardScaler()
    X_scaled2 = scaler2.fit_transform(X_c)

    rf = RandomForestClassifier(n_estimators=100,
                                random_state=42,
                                class_weight="balanced")
    rf.fit(X_scaled2, y_c)
    cust_stats["churn_probability"] = rf.predict_proba(X_scaled2)[:, 1]

    # Save churn predictions
    with engine.connect() as conn:
        conn.execute(text("DELETE FROM churn_predictions"))
        conn.commit()

    churn_out = cust_stats[["customer_id",
                             "churn_probability"]].copy()
    churn_out.to_sql("churn_predictions", engine,
                     if_exists="append", index=False)

    results["churn_high_risk"] = int(
        (cust_stats["churn_probability"] >= 0.7).sum()
    )
    results["total_customers"] = len(cust_stats)

    return results