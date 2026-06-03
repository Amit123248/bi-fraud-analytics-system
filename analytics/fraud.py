# analytics/fraud.py
import pandas as pd
import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
from sqlalchemy import create_engine, text
import matplotlib.pyplot as plt
import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DB_URL

engine = create_engine(DB_URL)

def load_transaction_features():
    query = """
        SELECT 
            t.invoice_no,
            t.customer_id,
            t.total_amount,
            t.quantity,
            t.unit_price,
            EXTRACT(HOUR FROM t.invoice_date)  AS hour_of_day,
            EXTRACT(DOW  FROM t.invoice_date)  AS day_of_week,
            c.total_orders,
            c.total_spent
        FROM transactions t
        LEFT JOIN customers c ON t.customer_id = c.customer_id
        WHERE t.is_cancelled = FALSE
    """
    return pd.read_sql(query, engine)

def run_fraud_detection():
    print("Loading transaction data...")
    df = load_transaction_features()
    print(f"  Loaded {len(df)} transactions")

    # Features for anomaly detection
    feature_cols = [
        "total_amount", "quantity", "unit_price",
        "hour_of_day", "day_of_week",
        "total_orders", "total_spent"
    ]

    df[feature_cols] = df[feature_cols].fillna(0)
    X = df[feature_cols].values

    # Scale features
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    # Isolation Forest
    print("Running Isolation Forest anomaly detection...")
    model = IsolationForest(
        n_estimators=100,
        contamination=0.01,   # expects ~1% fraud
        random_state=42
    )
    df["anomaly_score"]  = model.fit_predict(X_scaled)
    df["anomaly_raw"]    = model.score_samples(X_scaled)
    df["is_fraud"]       = df["anomaly_score"] == -1

    fraudulent = df[df["is_fraud"] == True].copy()
    normal     = df[df["is_fraud"] == False].copy()

    print(f"\n{'='*50}")
    print(f"FRAUD DETECTION RESULTS")
    print(f"{'='*50}")
    print(f"Total transactions analysed : {len(df)}")
    print(f"Fraudulent transactions      : {len(fraudulent)}")
    print(f"Normal transactions          : {len(normal)}")
    print(f"Fraud rate                   : {len(fraudulent)/len(df)*100:.2f}%")
    print(f"\nTop 10 Most Suspicious Transactions:")
    print(fraudulent.nsmallest(10, "anomaly_raw")[
        ["invoice_no","customer_id","total_amount","quantity","anomaly_raw"]
    ].to_string(index=False))

    # Save fraud flags to DB
    save_fraud_flags(fraudulent)

    # Plot
    plot_fraud_analysis(df, fraudulent)

    return df, fraudulent

def save_fraud_flags(fraudulent):
    print("\nSaving fraud flags to database...")
    with engine.connect() as conn:
        conn.execute(text("DELETE FROM fraud_flags"))
        conn.commit()

    flags = fraudulent[["invoice_no","customer_id","total_amount","anomaly_raw"]].copy()
    flags.columns = ["invoice_no","customer_id","total_amount","anomaly_score"]
    flags.to_sql("fraud_flags", engine, if_exists="append", index=False)
    print(f"  Saved {len(flags)} fraud flags to DB")

def plot_fraud_analysis(df, fraudulent):
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle("Fraud Detection Analysis", fontsize=16, fontweight="bold")

    # 1. Scatter: Amount vs Quantity
    ax1 = axes[0, 0]
    normal = df[df["is_fraud"] == False]
    ax1.scatter(normal["quantity"],    normal["total_amount"],
                c="steelblue", alpha=0.4, s=10, label="Normal")
    ax1.scatter(fraudulent["quantity"], fraudulent["total_amount"],
                c="red",       alpha=0.8, s=30, label="Fraud")
    ax1.set_xlabel("Quantity")
    ax1.set_ylabel("Total Amount")
    ax1.set_title("Amount vs Quantity")
    ax1.legend()

    # 2. Histogram: Total Amount
    ax2 = axes[0, 1]
    ax2.hist(normal["total_amount"],     bins=50, color="steelblue",
             alpha=0.6, label="Normal",  density=True)
    ax2.hist(fraudulent["total_amount"], bins=20, color="red",
             alpha=0.6, label="Fraud",   density=True)
    ax2.set_xlabel("Total Amount")
    ax2.set_ylabel("Density")
    ax2.set_title("Transaction Amount Distribution")
    ax2.legend()

    # 3. Fraud by hour of day
    ax3 = axes[1, 0]
    fraud_by_hour = fraudulent.groupby("hour_of_day").size()
    ax3.bar(fraud_by_hour.index, fraud_by_hour.values, color="coral")
    ax3.set_xlabel("Hour of Day")
    ax3.set_ylabel("Fraud Count")
    ax3.set_title("Fraudulent Transactions by Hour")

    # 4. Top fraudulent customers
    ax4 = axes[1, 1]
    top_fraud_customers = (
        fraudulent.groupby("customer_id")["total_amount"]
        .sum().nlargest(10)
    )
    ax4.barh(top_fraud_customers.index,
             top_fraud_customers.values, color="tomato")
    ax4.set_xlabel("Total Fraudulent Amount")
    ax4.set_title("Top 10 Customers by Fraud Amount")

    plt.tight_layout()
    os.makedirs("reports", exist_ok=True)
    plt.savefig("reports/fraud_analysis.png", dpi=150, bbox_inches="tight")
    print("  Chart saved to reports/fraud_analysis.png")
    plt.show()

if __name__ == "__main__":
    run_fraud_detection()