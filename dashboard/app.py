# dashboard/app.py
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from sqlalchemy import create_engine
import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DB_URL

engine = create_engine(DB_URL)

st.set_page_config(
    page_title="BI & Fraud Analytics",
    page_icon="📊",
    layout="wide"
)

# ── cached data loaders ───────────────────────────────────
@st.cache_data(ttl=300)
def load_kpis():
    return pd.read_sql("""
        SELECT
            ROUND(SUM(total_amount)::numeric,2)  AS total_revenue,
            COUNT(DISTINCT invoice_no)           AS total_orders,
            COUNT(DISTINCT customer_id)          AS total_customers,
            ROUND(AVG(total_amount)::numeric,2)  AS avg_order_value
        FROM transactions WHERE is_cancelled=FALSE
    """, engine)

@st.cache_data(ttl=300)
def load_monthly_revenue():
    return pd.read_sql("""
        SELECT TO_CHAR(DATE_TRUNC('month',invoice_date),'YYYY-MM') AS month,
               ROUND(SUM(total_amount)::numeric,2) AS revenue,
               COUNT(DISTINCT invoice_no) AS orders
        FROM transactions WHERE is_cancelled=FALSE
        GROUP BY 1 ORDER BY 1
    """, engine)

@st.cache_data(ttl=300)
def load_top_products():
    return pd.read_sql("""
        SELECT p.description,
               ROUND(SUM(t.total_amount)::numeric,2) AS revenue,
               SUM(t.quantity) AS units_sold
        FROM transactions t
        JOIN products p ON t.stock_code=p.stock_code
        WHERE t.is_cancelled=FALSE
        GROUP BY p.description
        ORDER BY revenue DESC LIMIT 10
    """, engine)

@st.cache_data(ttl=300)
def load_country_revenue():
    return pd.read_sql("""
        SELECT country,
               ROUND(SUM(total_amount)::numeric,2) AS revenue,
               COUNT(DISTINCT customer_id) AS customers
        FROM transactions WHERE is_cancelled=FALSE
        GROUP BY country ORDER BY revenue DESC
    """, engine)

@st.cache_data(ttl=300)
def load_fraud_flags():
    return pd.read_sql("""
        SELECT invoice_no, customer_id,
               ROUND(total_amount::numeric,2) AS total_amount,
               ROUND(anomaly_score::numeric,4) AS anomaly_score,
               flagged_at
        FROM fraud_flags
        ORDER BY total_amount DESC
    """, engine)

@st.cache_data(ttl=300)
def load_churn():
    return pd.read_sql("""
        SELECT c.customer_id, c.country,
               c.total_orders, c.total_spent,
               cp.churn_probability
        FROM customers c
        JOIN churn_predictions cp ON c.customer_id=cp.customer_id
        ORDER BY cp.churn_probability DESC
    """, engine)

@st.cache_data(ttl=300)
def load_daily_trend():
    return pd.read_sql("""
        SELECT DATE(invoice_date) AS date,
               ROUND(SUM(total_amount)::numeric,2) AS revenue,
               COUNT(DISTINCT invoice_no) AS orders
        FROM transactions WHERE is_cancelled=FALSE
        GROUP BY 1 ORDER BY 1
    """, engine)

# ── sidebar ───────────────────────────────────────────────
st.sidebar.image("https://img.icons8.com/fluency/96/analytics.png", width=80)
st.sidebar.title("BI & Fraud Analytics")
st.sidebar.markdown("---")
page = st.sidebar.radio("Navigation", [
    "📊 KPI Overview",
    "📈 Sales Trends",
    "🛍️ Products",
    "🌍 Geography",
    "🚨 Fraud Detection",
    "📉 Churn Analysis"
])
st.sidebar.markdown("---")
st.sidebar.info("Data refreshes every 5 minutes")

# ══════════════════════════════════════════════════════════
# PAGE 1 – KPI OVERVIEW
# ══════════════════════════════════════════════════════════
if page == "📊 KPI Overview":
    st.title("📊 KPI Overview")
    st.markdown("High-level business performance metrics")

    kpis    = load_kpis()
    monthly = load_monthly_revenue()

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Revenue",
                f"${kpis['total_revenue'].iloc[0]:,.0f}")
    col2.metric("Total Orders",
                f"{kpis['total_orders'].iloc[0]:,}")
    col3.metric("Total Customers",
                f"{kpis['total_customers'].iloc[0]:,}")
    col4.metric("Avg Order Value",
                f"${kpis['avg_order_value'].iloc[0]:,.2f}")

    st.markdown("---")
    col1, col2 = st.columns(2)

    with col1:
        fig = px.bar(monthly, x="month", y="revenue",
                     title="Monthly Revenue",
                     color="revenue",
                     color_continuous_scale="Blues")
        fig.update_layout(showlegend=False)
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        fig = px.line(monthly, x="month", y="orders",
                      title="Monthly Orders",
                      markers=True,
                      color_discrete_sequence=["#2E75B6"])
        st.plotly_chart(fig, use_container_width=True)

    st.markdown("### Daily Revenue (Last 60 days)")
    daily = load_daily_trend().tail(60)
    fig   = px.area(daily, x="date", y="revenue",
                    color_discrete_sequence=["#1F4E79"])
    st.plotly_chart(fig, use_container_width=True)

# ══════════════════════════════════════════════════════════
# PAGE 2 – SALES TRENDS
# ══════════════════════════════════════════════════════════
elif page == "📈 Sales Trends":
    st.title("📈 Sales Trends")

    monthly = load_monthly_revenue()
    monthly["growth_pct"] = monthly["revenue"].pct_change() * 100

    col1, col2 = st.columns(2)
    with col1:
        fig = px.line(monthly, x="month", y="revenue",
                      title="Revenue Trend",
                      markers=True,
                      color_discrete_sequence=["#1F4E79"])
        fig.update_traces(line_width=3)
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        colors_list = ["red" if x < 0 else "green"
                       for x in monthly["growth_pct"].fillna(0)]
        fig = go.Figure(go.Bar(
            x=monthly["month"],
            y=monthly["growth_pct"].fillna(0),
            marker_color=colors_list,
            name="MoM Growth %"
        ))
        fig.update_layout(title="Month-over-Month Growth %",
                          xaxis_title="Month",
                          yaxis_title="Growth %")
        st.plotly_chart(fig, use_container_width=True)

    st.markdown("### Revenue Data Table")
    st.dataframe(monthly.style.format({
        "revenue":    "${:,.2f}",
        "growth_pct": "{:.1f}%"
    }), use_container_width=True)

# ══════════════════════════════════════════════════════════
# PAGE 3 – PRODUCTS
# ══════════════════════════════════════════════════════════
elif page == "🛍️ Products":
    st.title("🛍️ Product Performance")

    products = load_top_products()

    col1, col2 = st.columns(2)
    with col1:
        fig = px.bar(products, x="revenue", y="description",
                     orientation="h",
                     title="Top 10 Products by Revenue",
                     color="revenue",
                     color_continuous_scale="Blues")
        fig.update_layout(yaxis={"categoryorder": "total ascending"})
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        fig = px.pie(products, values="revenue",
                     names="description",
                     title="Revenue Share by Product")
        st.plotly_chart(fig, use_container_width=True)

    st.markdown("### Units Sold")
    fig = px.bar(products, x="description", y="units_sold",
                 title="Units Sold per Product",
                 color="units_sold",
                 color_continuous_scale="Teal")
    fig.update_layout(xaxis_tickangle=-45)
    st.plotly_chart(fig, use_container_width=True)

# ══════════════════════════════════════════════════════════
# PAGE 4 – GEOGRAPHY
# ══════════════════════════════════════════════════════════
elif page == "🌍 Geography":
    st.title("🌍 Revenue by Geography")

    country = load_country_revenue()

    col1, col2 = st.columns(2)
    with col1:
        fig = px.bar(country, x="country", y="revenue",
                     title="Revenue by Country",
                     color="revenue",
                     color_continuous_scale="Blues")
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        fig = px.pie(country, values="customers",
                     names="country",
                     title="Customer Distribution")
        st.plotly_chart(fig, use_container_width=True)

    st.markdown("### Country Summary Table")
    st.dataframe(country.style.format({
        "revenue": "${:,.2f}"
    }), use_container_width=True)

# ══════════════════════════════════════════════════════════
# PAGE 5 – FRAUD DETECTION
# ══════════════════════════════════════════════════════════
elif page == "🚨 Fraud Detection":
    st.title("🚨 Fraud Detection")

    fraud = load_fraud_flags()

    col1, col2, col3 = st.columns(3)
    col1.metric("Flagged Transactions", len(fraud))
    col2.metric("Total Fraud Amount",
                f"${fraud['total_amount'].sum():,.0f}")
    col3.metric("Avg Anomaly Score",
                f"{fraud['anomaly_score'].mean():.4f}")

    st.markdown("---")
    col1, col2 = st.columns(2)

    with col1:
        fig = px.histogram(fraud, x="total_amount",
                           nbins=20,
                           title="Fraud Amount Distribution",
                           color_discrete_sequence=["#C00000"])
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        top_fraud_cust = (fraud.groupby("customer_id")["total_amount"]
                          .sum().nlargest(10).reset_index())
        fig = px.bar(top_fraud_cust,
                     x="total_amount", y="customer_id",
                     orientation="h",
                     title="Top 10 Customers by Fraud Amount",
                     color_discrete_sequence=["#C00000"])
        st.plotly_chart(fig, use_container_width=True)

    st.markdown("### Flagged Transactions")
    st.dataframe(fraud.style.format({
        "total_amount":  "${:,.2f}",
        "anomaly_score": "{:.4f}"
    }).background_gradient(subset=["total_amount"],
                           cmap="Reds"),
                 use_container_width=True)

# ══════════════════════════════════════════════════════════
# PAGE 6 – CHURN ANALYSIS
# ══════════════════════════════════════════════════════════
elif page == "📉 Churn Analysis":
    st.title("📉 Customer Churn Analysis")

    churn = load_churn()

    high_risk   = churn[churn["churn_probability"] >= 0.7]
    medium_risk = churn[(churn["churn_probability"] >= 0.3) &
                        (churn["churn_probability"] <  0.7)]
    low_risk    = churn[churn["churn_probability"] <  0.3]

    col1, col2, col3 = st.columns(3)
    col1.metric("🔴 High Risk",   len(high_risk))
    col2.metric("🟡 Medium Risk", len(medium_risk))
    col3.metric("🟢 Low Risk",    len(low_risk))

    st.markdown("---")
    col1, col2 = st.columns(2)

    with col1:
        risk_df = pd.DataFrame({
            "Risk Level": ["High Risk", "Medium Risk", "Low Risk"],
            "Count":      [len(high_risk), len(medium_risk), len(low_risk)]
        })
        fig = px.pie(risk_df, values="Count", names="Risk Level",
                     title="Customer Risk Distribution",
                     color_discrete_map={
                         "High Risk":   "#C00000",
                         "Medium Risk": "#ED7D31",
                         "Low Risk":    "#70AD47"
                     })
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        fig = px.histogram(churn, x="churn_probability",
                           nbins=30,
                           title="Churn Probability Distribution",
                           color_discrete_sequence=["#2E75B6"])
        st.plotly_chart(fig, use_container_width=True)

    st.markdown("### High Risk Customers")
    if len(high_risk) > 0:
        st.dataframe(high_risk.style.format({
            "total_spent":        "${:,.2f}",
            "churn_probability":  "{:.2%}"
        }).background_gradient(subset=["churn_probability"],
                               cmap="Reds"),
                     use_container_width=True)
    else:
        st.info("No high risk customers found.")

    st.markdown("### All Customers — Churn Probability")
    fig = px.scatter(churn, x="total_orders",
                     y="churn_probability",
                     color="churn_probability",
                     size="total_spent",
                     hover_data=["customer_id","country"],
                     title="Churn Probability vs Order Count",
                     color_continuous_scale="RdYlGn_r")
    st.plotly_chart(fig, use_container_width=True)