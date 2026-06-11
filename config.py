# config.py
import os

def get_db_url():
    # On Streamlit Cloud — uses secrets
    try:
        import streamlit as st
        url = st.secrets["DB_URL"]
        return url
    except Exception:
        pass

    # Local fallback
    return os.getenv(
        "DB_URL",
        "postgresql://postgres.ptoatpeqrkqzfxmciqid:Admin@123456@aws-0-ap-southeast-1.pooler.supabase.com:5432/postgres"
    )

DB_URL = get_db_url()

RAW_DATA_PATH       = "data/raw/"
PROCESSED_DATA_PATH = "data/processed/"