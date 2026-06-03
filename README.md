# 🏢 Enterprise BI & Fraud Analytics System

A complete Business Intelligence and Fraud Detection system built with Python, PostgreSQL, and Machine Learning.

## 📊 Live Dashboard Preview
![Dashboard](reports/fraud_analysis.png)

## 🚀 Features

| Module | Description |
|--------|-------------|
| 📥 Data Pipeline | Automated CSV ingestion, cleaning, PostgreSQL loading |
| 🗄️ SQL Analytics | Window functions, CTEs, stored procedures, KPI queries |
| 🚨 Fraud Detection | Isolation Forest anomaly detection on 8000+ transactions |
| 📉 Churn Prediction | Random Forest classifier with feature importance |
| 📈 Sales Forecasting | Linear regression with 3-month future forecast |
| 📊 Dashboard | Interactive Streamlit dashboard with 6 pages |
| 📄 Auto Reports | Automated Excel + PDF report generation |

## 🛠️ Tech Stack

- **Language:** Python 3.14
- **Database:** PostgreSQL 16
- **ML:** Scikit-learn (Isolation Forest, Random Forest, Linear Regression)
- **Dashboard:** Streamlit + Plotly
- **Data:** Pandas, NumPy
- **Reports:** OpenPyXL, ReportLab
- **ORM:** SQLAlchemy

## 📁 Project Structure

bi_fraud_system/
├── config.py                  # DB configuration
├── data/
│   ├── raw/                   # Original CSV files
│   └── processed/             # Cleaned data
├── pipeline/
│   ├── generate_data.py       # Sample data generator
│   ├── clean.py               # Data cleaning
│   └── ingest.py              # Load data into PostgreSQL
├── sql/
│   ├── schema.sql             # Database schema
│   ├── kpis.sql               # KPI queries
│   └── procedures.sql         # Stored procedures
├── analytics/
│   ├── sql_analytics.py       # SQL-based analytics
│   ├── fraud.py               # Fraud detection
│   ├── churn.py               # Churn prediction
│   └── forecast.py            # Sales forecasting
├── reports/
│   ├── generate_reports.py    # Excel + PDF generator
│   ├── business_report.xlsx   # Generated Excel report
│   └── business_report.pdf    # Generated PDF report
└── dashboard/
└── app.py                 # Streamlit dashboard

## ⚙️ Setup Instructions

### 1. Clone the repository
```bash
git clone https://github.com/YOUR_USERNAME/bi_fraud_system.git
cd bi_fraud_system
```

### 2. Create virtual environment
```bash
python -m venv venv
venv\Scripts\activate        # Windows
source venv/bin/activate     # Mac/Linux
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Setup PostgreSQL
```bash
psql -U postgres -c "CREATE DATABASE bi_fraud_db;"
psql -U postgres -d bi_fraud_db -f sql/schema.sql
```

### 5. Update config.py with your DB password
```python
DB_CONFIG = {
    "password": "your_password_here"
}
```

### 6. Run the full pipeline
```bash
python pipeline/generate_data.py
python pipeline/clean.py
python pipeline/ingest.py
python analytics/fraud.py
python analytics/churn.py
python analytics/forecast.py
python reports/generate_reports.py
```

### 7. Launch dashboard
```bash
streamlit run dashboard/app.py
```

## 📈 Results

- **Fraud Detection:** Identified 80+ suspicious transactions worth $3M+
- **Churn Rate:** 2.2% of customers identified as high churn risk
- **Top Market:** United Kingdom with 21.4% of total revenue
- **Best Product:** Iron Candle 16 with $535,963 revenue

## 🔑 Key SQL Concepts Used

- Window functions: `ROW_NUMBER()`, `RANK()`, `LAG()`, `LEAD()`
- CTEs (Common Table Expressions)
- Stored Procedures in PL/pgSQL
- Joins across multiple tables
- Aggregations with `PARTITION BY`

## 📧 Contact

Built by Amit Agarwal | [amitagarwal47265@gmail.com] | [www.linkedin.com/in/amit-agarwal-874324300]