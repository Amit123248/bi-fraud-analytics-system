# analytics/forecast.py
import pandas as pd
import numpy as np
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, r2_score
from sqlalchemy import create_engine
import matplotlib.pyplot as plt
import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DB_URL

engine = create_engine(DB_URL)

def get_monthly_sales():
    query = """
        SELECT 
            DATE_TRUNC('month', invoice_date) AS month,
            SUM(total_amount)                 AS revenue,
            COUNT(DISTINCT invoice_no)        AS orders,
            COUNT(DISTINCT customer_id)       AS customers
        FROM transactions
        WHERE is_cancelled = FALSE
        GROUP BY 1
        ORDER BY 1
    """
    df = pd.read_sql(query, engine)
    df["month"] = pd.to_datetime(df["month"])
    return df

def run_forecast():
    print("Loading monthly sales data...")
    df = get_monthly_sales()
    print(f"  {len(df)} months of data loaded")

    # Create numeric time index
    df["month_num"] = np.arange(len(df))
    df["revenue"]   = df["revenue"].astype(float)

    # Add lag features
    df["lag_1"] = df["revenue"].shift(1)
    df["lag_2"] = df["revenue"].shift(2)
    df["rolling_3"] = df["revenue"].shift(1).rolling(3).mean()
    df = df.dropna()

    feature_cols = ["month_num", "lag_1", "lag_2", "rolling_3"]
    X = df[feature_cols]
    y = df["revenue"]

    # Train on 80%, test on 20%
    split = int(len(df) * 0.8)
    X_train, X_test = X.iloc[:split], X.iloc[split:]
    y_train, y_test = y.iloc[:split], y.iloc[split:]

    model = LinearRegression()
    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)

    print(f"\n{'='*50}")
    print("SALES FORECAST RESULTS")
    print(f"{'='*50}")
    print(f"MAE    : {mean_absolute_error(y_test, y_pred):,.2f}")
    print(f"R²     : {r2_score(y_test, y_pred):.4f}")

    # Forecast next 3 months
    print("\nNext 3 Month Forecast:")
    print("-" * 35)
    last_row  = df.iloc[-1]
    forecasts = []
    prev_vals = list(df["revenue"].values[-3:])

    for i in range(1, 4):
        next_month_num = last_row["month_num"] + i
        lag1      = prev_vals[-1]
        lag2      = prev_vals[-2]
        rolling3  = np.mean(prev_vals[-3:])
        X_future  = pd.DataFrame([[next_month_num, lag1, lag2, rolling3]],
                                  columns=feature_cols)
        pred = model.predict(X_future)[0]
        pred = max(pred, 0)
        forecasts.append(pred)
        prev_vals.append(pred)
        future_month = df["month"].iloc[-1] + pd.DateOffset(months=i)
        print(f"  {future_month.strftime('%Y-%m')} → Revenue: {pred:>12,.2f}")

    plot_forecast(df, y_test, y_pred, forecasts)
    return df, forecasts

def plot_forecast(df, y_test, y_pred, forecasts):
    fig, axes = plt.subplots(1, 2, figsize=(16, 5))
    fig.suptitle("Sales Forecasting", fontsize=14, fontweight="bold")

    # 1. Actual vs Predicted
    ax1 = axes[0]
    ax1.plot(df["month"], df["revenue"],
             label="Actual", color="steelblue", linewidth=2)
    test_months = df["month"].iloc[-len(y_test):]
    ax1.plot(test_months, y_pred,
             label="Predicted", color="orange",
             linewidth=2, linestyle="--")
    ax1.set_xlabel("Month")
    ax1.set_ylabel("Revenue")
    ax1.set_title("Actual vs Predicted Revenue")
    ax1.legend()
    ax1.tick_params(axis="x", rotation=45)

    # 2. Future forecast
    ax2 = axes[1]
    ax2.plot(df["month"], df["revenue"],
             label="Historical", color="steelblue", linewidth=2)
    last_month    = df["month"].iloc[-1]
    future_months = [last_month + pd.DateOffset(months=i) for i in range(1, 4)]
    ax2.plot(future_months, forecasts,
             label="Forecast", color="green",
             linewidth=2, linestyle="--", marker="o")
    ax2.axvline(x=last_month, color="gray",
                linestyle=":", label="Forecast start")
    ax2.set_xlabel("Month")
    ax2.set_ylabel("Revenue")
    ax2.set_title("3-Month Revenue Forecast")
    ax2.legend()
    ax2.tick_params(axis="x", rotation=45)

    plt.tight_layout()
    os.makedirs("reports", exist_ok=True)
    plt.savefig("reports/forecast.png", dpi=150, bbox_inches="tight")
    print("\n  Chart saved to reports/forecast.png")
    plt.show()

if __name__ == "__main__":
    run_forecast()