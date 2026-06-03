# analytics/churn.py
import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, roc_auc_score
from sklearn.preprocessing import StandardScaler
from sqlalchemy import create_engine, text
import matplotlib.pyplot as plt
import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DB_URL

engine = create_engine(DB_URL)

def build_churn_features():
    query = """
        WITH customer_stats AS (
            SELECT 
                customer_id,
                COUNT(DISTINCT invoice_no)                    AS total_orders,
                SUM(total_amount)                             AS total_spent,
                AVG(total_amount)                             AS avg_order_value,
                MAX(invoice_date)                             AS last_purchase,
                MIN(invoice_date)                             AS first_purchase,
                EXTRACT(DAY FROM 
                    NOW() - MAX(invoice_date))                AS days_since_last,
                COUNT(DISTINCT DATE_TRUNC('month',invoice_date)) AS active_months
            FROM transactions
            WHERE is_cancelled = FALSE
            GROUP BY customer_id
        )
        SELECT 
            customer_id,
            total_orders,
            ROUND(total_spent::numeric, 2)      AS total_spent,
            ROUND(avg_order_value::numeric, 2)  AS avg_order_value,
            days_since_last,
            active_months,
            CASE WHEN days_since_last > 90 
                 THEN 1 ELSE 0 END              AS churned
        FROM customer_stats
    """
    return pd.read_sql(query, engine)

def run_churn_prediction():
    print("Building churn features...")
    df = build_churn_features()
    print(f"  {len(df)} customers loaded")
    print(f"  Churned: {df['churned'].sum()} | Active: {(df['churned']==0).sum()}")

    feature_cols = [
        "total_orders", "total_spent", "avg_order_value",
        "days_since_last", "active_months"
    ]

    X = df[feature_cols].fillna(0)
    y = df["churned"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )

    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_test_s  = scaler.transform(X_test)

    print("\nTraining Random Forest classifier...")
    model = RandomForestClassifier(
        n_estimators=100,
        random_state=42,
        class_weight="balanced"
    )
    model.fit(X_train_s, y_train)

    y_pred = model.predict(X_test_s)
    y_prob = model.predict_proba(X_test_s)[:, 1]

    print(f"\n{'='*50}")
    print("CHURN PREDICTION RESULTS")
    print(f"{'='*50}")
    print(classification_report(y_test, y_pred,
      labels=[0,1],
      target_names=["Active","Churned"],
      zero_division=0))
    if len(y_test.unique()) > 1:
        print(f"ROC-AUC Score: {roc_auc_score(y_test, y_prob):.4f}")
    else:
        print("ROC-AUC Score: N/A (only one class in test set)")

    # Predict on all customers
    df["churn_probability"] = model.predict_proba(
        scaler.transform(X.fillna(0))
    )[:, 1]

    # Save to DB
    save_churn_predictions(df)

    # Feature importance plot
    plot_churn_analysis(df, model, feature_cols)

    return df

def save_churn_predictions(df):
    print("\nSaving churn predictions to database...")
    with engine.connect() as conn:
        conn.execute(text("DELETE FROM churn_predictions"))
        conn.commit()

    output = df[["customer_id","churn_probability"]].copy()
    output.to_sql("churn_predictions", engine,
                  if_exists="append", index=False)
    print(f"  Saved {len(output)} predictions")

def plot_churn_analysis(df, model, feature_cols):
    fig, axes = plt.subplots(1, 3, figsize=(16, 5))
    fig.suptitle("Customer Churn Analysis", fontsize=14, fontweight="bold")

    # 1. Churn distribution
    ax1 = axes[0]
    counts = df["churned"].value_counts()
    ax1.pie(counts.values,
            labels=["Active","Churned"],
            colors=["steelblue","tomato"],
            autopct="%1.1f%%", startangle=90)
    ax1.set_title("Churn Distribution")

    # 2. Churn probability histogram
    ax2 = axes[1]
    ax2.hist(df[df["churned"]==0]["churn_probability"],
             bins=30, color="steelblue", alpha=0.6, label="Active")
    ax2.hist(df[df["churned"]==1]["churn_probability"],
             bins=30, color="tomato",    alpha=0.6, label="Churned")
    ax2.set_xlabel("Churn Probability")
    ax2.set_ylabel("Count")
    ax2.set_title("Churn Probability Distribution")
    ax2.legend()

    # 3. Feature importance
    ax3 = axes[2]
    importance = pd.Series(model.feature_importances_, index=feature_cols)
    importance.sort_values().plot(kind="barh", ax=ax3, color="steelblue")
    ax3.set_title("Feature Importance")
    ax3.set_xlabel("Importance Score")

    plt.tight_layout()
    plt.savefig("reports/churn_analysis.png", dpi=150, bbox_inches="tight")
    print("  Chart saved to reports/churn_analysis.png")
    plt.show()

if __name__ == "__main__":
    run_churn_prediction()