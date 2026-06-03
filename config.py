# config.py
DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "database": "bi_fraud_db",
    "user": "postgres",
    "password": "admin123"
}

DB_URL = "postgresql://postgres:admin123@localhost:5432/bi_fraud_db"

RAW_DATA_PATH = "data/raw/"
PROCESSED_DATA_PATH = "data/processed/"