import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from sqlalchemy import create_engine
import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DB_URL
from dashboard.auth import check_login, USERS

engine = create_engine(DB_URL)

st.set_page_config(
    page_title="BI & Fraud Analytics",
    page_icon="📊",
    layout="wide"
)

# ══════════════════════════════════════════════════════════
# LOGIN SYSTEM
# ══════════════════════════════════════════════════════════
def show_login():
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.markdown("<br><br>", unsafe_allow_html=True)
        st.image("https://img.icons8.com/fluency/96/analytics.png",
                 width=80)
        st.title("BI & Fraud Analytics")
        st.markdown("---")

        # Tab switcher: Login / Sign Up
        tab1, tab2 = st.tabs(["🔑 Login", "📝 Sign Up"])

        # ── LOGIN TAB ─────────────────────────────────────
        with tab1:
            st.markdown("### Welcome back!")
            with st.form("login_form"):
                username = st.text_input("👤 Username",
                                         placeholder="Enter username")
                password = st.text_input("🔒 Password",
                                         type="password",
                                         placeholder="Enter password")
                submit = st.form_submit_button("Login",
                                               use_container_width=True,
                                               type="primary")
                if submit:
                    if not username or not password:
                        st.error("Please enter both fields")
                    else:
                        from dashboard.auth import check_login
                        success, user_data = check_login(username, password)
                        if success:
                            st.session_state["logged_in"] = True
                            st.session_state["username"]  = username
                            st.session_state["user_data"] = user_data
                            st.rerun()
                        else:
                            st.error("❌ Invalid username or password")

            st.markdown("**Demo Accounts:**")
            c1, c2, c3 = st.columns(3)
            c1.info("👑 **Admin**\nadmin / admin123")
            c2.info("📊 **Analyst**\nanalyst / analyst123")
            c3.info("👁️ **Viewer**\nviewer / viewer123")

        # ── SIGN UP TAB ───────────────────────────────────
        with tab2:
            st.markdown("### Create your account")
            st.info("New accounts get **Viewer** access by default. Ask admin to upgrade your role.")

            with st.form("signup_form"):
                new_name     = st.text_input("👤 Full Name",
                                             placeholder="John Doe")
                new_username = st.text_input("🆔 Username",
                                             placeholder="johndoe (no spaces)")
                new_password = st.text_input("🔒 Password",
                                             type="password",
                                             placeholder="Min 6 characters")
                confirm_pass = st.text_input("🔒 Confirm Password",
                                             type="password",
                                             placeholder="Repeat password")

                st.markdown("**Select Role:**")
                new_role = st.selectbox(
                    "Role",
                    ["viewer", "analyst"],
                    format_func=lambda x:
                        "👁️ Viewer — Can view KPIs, Sales, Products, Geography"
                        if x == "viewer" else
                        "📊 Analyst — Can view everything + upload data"
                )

                signup_btn = st.form_submit_button(
                    "Create Account",
                    use_container_width=True,
                    type="primary"
                )

                if signup_btn:
                    if not new_name or not new_username or not new_password:
                        st.error("All fields are required")
                    elif new_password != confirm_pass:
                        st.error("❌ Passwords do not match")
                    else:
                        from dashboard.auth import register_user
                        success, message = register_user(
                            new_username, new_name,
                            new_password, new_role
                        )
                        if success:
                            st.success(f"✅ {message}")
                            st.balloons()
                        else:
                            st.error(f"❌ {message}")

# ── Init session state ────────────────────────────────────
if "logged_in" not in st.session_state:
    st.session_state["logged_in"] = False

if not st.session_state["logged_in"]:
    show_login()
    st.stop()

# ══════════════════════════════════════════════════════════
# LOGGED IN — MAIN APP
# ══════════════════════════════════════════════════════════
user_data = st.session_state["user_data"]
username  = st.session_state["username"]
role      = user_data["role"]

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
st.sidebar.image("https://img.icons8.com/fluency/96/analytics.png",
                 width=80)
st.sidebar.title("BI & Fraud Analytics")
st.sidebar.markdown("---")

# Role badge
role_colors = {"admin": "🔴", "analyst": "🟡", "viewer": "🟢"}
st.sidebar.markdown(
    f"**{role_colors.get(role,'⚪')} {user_data['name']}**  \n"
    f"Role: `{role}`"
)
st.sidebar.markdown("---")

# Role-based navigation
if role == "admin":
    pages = ["📂 Upload Your Data", "📊 KPI Overview",
             "📈 Sales Trends",     "🛍️ Products",
             "🌍 Geography",        "🚨 Fraud Detection",
             "📉 Churn Analysis",   "👥 Manage Users"]
elif role == "analyst":
    pages = ["📊 KPI Overview",  "📈 Sales Trends",
             "🛍️ Products",      "🌍 Geography",
             "🚨 Fraud Detection","📉 Churn Analysis",
             "📂 Upload Your Data"]
else:  # viewer
    pages = ["📊 KPI Overview", "📈 Sales Trends",
             "🛍️ Products",     "🌍 Geography"]

page = st.sidebar.radio("Navigation", pages)
st.sidebar.markdown("---")
st.sidebar.info("Data refreshes every 5 minutes")

# Logout button
if st.sidebar.button("🚪 Logout", use_container_width=True):
    st.session_state.clear()
    st.rerun()

# ══════════════════════════════════════════════════════════
# PAGE: KPI OVERVIEW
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
                      title="Monthly Orders", markers=True,
                      color_discrete_sequence=["#2E75B6"])
        st.plotly_chart(fig, use_container_width=True)

    st.markdown("### Daily Revenue (Last 60 days)")
    daily = load_daily_trend().tail(60)
    fig   = px.area(daily, x="date", y="revenue",
                    color_discrete_sequence=["#1F4E79"])
    st.plotly_chart(fig, use_container_width=True)

# ══════════════════════════════════════════════════════════
# PAGE: SALES TRENDS
# ══════════════════════════════════════════════════════════
elif page == "📈 Sales Trends":
    st.title("📈 Sales Trends")
    monthly = load_monthly_revenue()
    monthly["growth_pct"] = monthly["revenue"].pct_change() * 100

    col1, col2 = st.columns(2)
    with col1:
        fig = px.line(monthly, x="month", y="revenue",
                      title="Revenue Trend", markers=True,
                      color_discrete_sequence=["#1F4E79"])
        fig.update_traces(line_width=3)
        st.plotly_chart(fig, use_container_width=True)
    with col2:
        bar_colors = ["red" if x < 0 else "green"
                      for x in monthly["growth_pct"].fillna(0)]
        fig = go.Figure(go.Bar(
            x=monthly["month"],
            y=monthly["growth_pct"].fillna(0),
            marker_color=bar_colors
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
# PAGE: PRODUCTS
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
        fig.update_layout(yaxis={"categoryorder":"total ascending"})
        st.plotly_chart(fig, use_container_width=True)
    with col2:
        fig = px.pie(products, values="revenue",
                     names="description",
                     title="Revenue Share by Product")
        st.plotly_chart(fig, use_container_width=True)

    fig = px.bar(products, x="description", y="units_sold",
                 title="Units Sold per Product",
                 color="units_sold",
                 color_continuous_scale="Teal")
    fig.update_layout(xaxis_tickangle=-45)
    st.plotly_chart(fig, use_container_width=True)

# ══════════════════════════════════════════════════════════
# PAGE: GEOGRAPHY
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

    st.dataframe(country.style.format({
        "revenue": "${:,.2f}"
    }), use_container_width=True)

# ══════════════════════════════════════════════════════════
# PAGE: FRAUD DETECTION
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
        fig = px.histogram(fraud, x="total_amount", nbins=20,
                           title="Fraud Amount Distribution",
                           color_discrete_sequence=["#C00000"])
        st.plotly_chart(fig, use_container_width=True)
    with col2:
        top_fc = (fraud.groupby("customer_id")["total_amount"]
                  .sum().nlargest(10).reset_index())
        fig = px.bar(top_fc, x="total_amount", y="customer_id",
                     orientation="h",
                     title="Top 10 Customers by Fraud Amount",
                     color_discrete_sequence=["#C00000"])
        st.plotly_chart(fig, use_container_width=True)

    st.markdown("### Flagged Transactions")
    st.dataframe(fraud.style.format({
        "total_amount":  "${:,.2f}",
        "anomaly_score": "{:.4f}"
    }).background_gradient(subset=["total_amount"], cmap="Reds"),
                 use_container_width=True)

# ══════════════════════════════════════════════════════════
# PAGE: CHURN ANALYSIS
# ══════════════════════════════════════════════════════════
elif page == "📉 Churn Analysis":
    st.title("📉 Customer Churn Analysis")
    churn = load_churn()

    high   = churn[churn["churn_probability"] >= 0.7]
    medium = churn[(churn["churn_probability"] >= 0.3) &
                   (churn["churn_probability"] <  0.7)]
    low    = churn[churn["churn_probability"] <  0.3]

    col1, col2, col3 = st.columns(3)
    col1.metric("🔴 High Risk",   len(high))
    col2.metric("🟡 Medium Risk", len(medium))
    col3.metric("🟢 Low Risk",    len(low))

    st.markdown("---")
    col1, col2 = st.columns(2)
    with col1:
        risk_df = pd.DataFrame({
            "Risk":  ["High","Medium","Low"],
            "Count": [len(high), len(medium), len(low)]
        })
        fig = px.pie(risk_df, values="Count", names="Risk",
                     title="Customer Risk Distribution",
                     color_discrete_map={
                         "High":   "#C00000",
                         "Medium": "#ED7D31",
                         "Low":    "#70AD47"
                     })
        st.plotly_chart(fig, use_container_width=True)
    with col2:
        fig = px.histogram(churn, x="churn_probability", nbins=30,
                           title="Churn Probability Distribution",
                           color_discrete_sequence=["#2E75B6"])
        st.plotly_chart(fig, use_container_width=True)

    st.markdown("### High Risk Customers")
    if len(high) > 0:
        st.dataframe(high.style.format({
            "total_spent":       "${:,.2f}",
            "churn_probability": "{:.2%}"
        }).background_gradient(subset=["churn_probability"],
                               cmap="Reds"),
                     use_container_width=True)
    else:
        st.info("No high risk customers found.")

    fig = px.scatter(churn, x="total_orders",
                     y="churn_probability",
                     color="churn_probability",
                     size="total_spent",
                     hover_data=["customer_id","country"],
                     title="Churn Probability vs Order Count",
                     color_continuous_scale="RdYlGn_r")
    st.plotly_chart(fig, use_container_width=True)

# ══════════════════════════════════════════════════════════
# PAGE: UPLOAD DATA
# ══════════════════════════════════════════════════════════
elif page == "📂 Upload Your Data":
    st.title("📂 Upload Your Own Data")
    st.markdown("Upload your CSV and the system cleans, analyses, and shows results instantly.")

    with st.expander("📋 What format should my CSV be in?"):
        sample = pd.DataFrame({
            "invoice_no":   ["INV001","INV002"],
            "customer_id":  ["C001","C002"],
            "stock_code":   ["P001","P002"],
            "quantity":     [5, 3],
            "unit_price":   [29.99, 49.99],
            "invoice_date": ["2024-01-15 10:30:00",
                             "2024-01-16 14:00:00"],
            "country":      ["India","Germany"]
        })
        st.dataframe(sample, use_container_width=True)
        st.download_button("⬇️ Download Sample Template",
                           sample.to_csv(index=False),
                           "sample_transactions.csv", "text/csv")

    st.markdown("---")
    transactions_file = st.file_uploader(
        "Upload transactions.csv", type=["csv"])
    customers_file = st.file_uploader(
        "Upload customers.csv (optional)", type=["csv"])
    products_file  = st.file_uploader(
        "Upload products.csv (optional)",  type=["csv"])

    if transactions_file:
        raw_df = pd.read_csv(transactions_file)
        st.dataframe(raw_df.head(10), use_container_width=True)

        from pipeline.upload_processor import (
            clean_uploaded_transactions,
            load_uploaded_data,
            run_ml_on_uploaded
        )
        cleaned_df, errors = clean_uploaded_transactions(raw_df)

        if isinstance(errors, str):
            st.error(f"❌ {errors}")
            st.stop()
        if errors:
            for e in errors:
                st.warning(f"⚠️ {e}")

        st.success(f"✅ {len(cleaned_df):,} clean rows ready")

        customers_df = pd.read_csv(customers_file) if customers_file else None
        products_df  = pd.read_csv(products_file)  if products_file  else None

        if st.button("🚀 Run Full Analysis", type="primary",
                     use_container_width=True):
            with st.spinner("Loading data..."):
                r = load_uploaded_data(cleaned_df,
                                       customers_df, products_df)
            with st.spinner("Running ML models..."):
                ml = run_ml_on_uploaded(cleaned_df)
            st.cache_data.clear()

            col1, col2, col3 = st.columns(3)
            col1.metric("Transactions", f"{r['transactions']:,}")
            col2.metric("Fraud Flags",  f"{ml['fraud_count']:,}")
            col3.metric("High Churn Risk",
                        f"{ml['churn_high_risk']:,}")
            st.success("🎉 Done! Use the left menu to explore.")
            st.balloons()
    else:
        st.info("👆 Upload your transactions.csv to get started.")

# ══════════════════════════════════════════════════════════
# PAGE: MANAGE USERS (admin only)
# ══════════════════════════════════════════════════════════
elif page == "👥 Manage Users":
    st.title("👥 Manage Users")
    st.markdown("Admin-only panel — manage all user accounts")

    from dashboard.auth import load_users, save_users, delete_user

    users = load_users()

    # ── Current Users Table ───────────────────────────────
    st.markdown("### All Users")
    users_df = pd.DataFrame([
        {
            "Username": u,
            "Name":     d["name"],
            "Role":     d["role"],
            "Access":   "Full" if d["role"] == "admin"
                        else "Analytics" if d["role"] == "analyst"
                        else "View Only"
        }
        for u, d in users.items()
    ])
    st.dataframe(users_df, use_container_width=True)

    st.markdown("---")

    # ── Change Role ───────────────────────────────────────
    st.markdown("### Change User Role")
    col1, col2, col3 = st.columns(3)

    non_admin = [u for u in users if u != "admin"]

    with col1:
        target_user = st.selectbox("Select User", non_admin)
    with col2:
        new_role = st.selectbox("New Role",
                                ["viewer", "analyst", "admin"])
    with col3:
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("Update Role", use_container_width=True):
            users[target_user]["role"] = new_role
            save_users(users)
            st.success(f"✅ {target_user}'s role updated to {new_role}")
            st.rerun()

    st.markdown("---")

    # ── Delete User ───────────────────────────────────────
    st.markdown("### Delete User")
    col1, col2 = st.columns(2)
    with col1:
        del_user = st.selectbox("Select User to Delete", non_admin,
                                key="del_select")
    with col2:
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("🗑️ Delete User", use_container_width=True,
                     type="primary"):
            success, msg = delete_user(del_user)
            if success:
                st.success(f"✅ {msg}")
                st.rerun()
            else:
                st.error(f"❌ {msg}")

    st.markdown("---")

    # ── Role Permissions Table ────────────────────────────
    st.markdown("### Role Permissions")
    perms = pd.DataFrame({
        "Page":        ["KPI Overview","Sales Trends","Products",
                        "Geography","Fraud Detection","Churn Analysis",
                        "Upload Data","Manage Users"],
        "👑 Admin":    ["✅","✅","✅","✅","✅","✅","✅","✅"],
        "📊 Analyst":  ["✅","✅","✅","✅","✅","✅","✅","❌"],
        "👁️ Viewer":   ["✅","✅","✅","✅","❌","❌","❌","❌"],
    })
    st.dataframe(perms, use_container_width=True)

    st.markdown("---")

    # ── Change Own Password ───────────────────────────────
    st.markdown("### Change Password")
    with st.form("change_pass_form"):
        cp_user    = st.selectbox("User", list(users.keys()))
        old_pass   = st.text_input("Current Password", type="password")
        new_pass   = st.text_input("New Password",     type="password")
        confirm_np = st.text_input("Confirm New Password", type="password")
        if st.form_submit_button("Change Password", type="primary"):
            if new_pass != confirm_np:
                st.error("Passwords do not match")
            else:
                from dashboard.auth import change_password
                ok, msg = change_password(cp_user, old_pass, new_pass)
                if ok:
                    st.success(f"✅ {msg}")
                else:
                    st.error(f"❌ {msg}")
    