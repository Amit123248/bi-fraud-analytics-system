# pipeline/clean.py
import pandas as pd
import os

def clean_customers():
    print("Cleaning customers...")
    df = pd.read_csv("data/raw/customers.csv")
    
    df.drop_duplicates(subset=["customer_id"], inplace=True)
    df.dropna(subset=["customer_id"], inplace=True)
    df["country"] = df["country"].str.strip().str.title()
    df["first_purchase"] = pd.to_datetime(df["first_purchase"])
    
    os.makedirs("data/processed", exist_ok=True)
    df.to_csv("data/processed/customers_clean.csv", index=False)
    print(f"  customers: {len(df)} rows cleaned")
    return df

def clean_products():
    print("Cleaning products...")
    df = pd.read_csv("data/raw/products.csv")
    
    df.drop_duplicates(subset=["stock_code"], inplace=True)
    df.dropna(subset=["stock_code", "unit_price"], inplace=True)
    df = df[df["unit_price"] > 0]
    df["description"] = df["description"].str.strip()
    
    df.to_csv("data/processed/products_clean.csv", index=False)
    print(f"  products: {len(df)} rows cleaned")
    return df

def clean_transactions():
    print("Cleaning transactions...")
    df = pd.read_csv("data/raw/transactions.csv")
    
    df.drop_duplicates(subset=["invoice_no", "stock_code"], inplace=True)
    df.dropna(subset=["invoice_no", "customer_id", "stock_code"], inplace=True)
    df = df[df["quantity"] > 0]
    df = df[df["unit_price"] > 0]
    df = df[df["total_amount"] > 0]
    df["invoice_date"] = pd.to_datetime(df["invoice_date"])
    df["is_cancelled"] = df["is_cancelled"].astype(bool)
    df["country"] = df["country"].str.strip().str.title()
    
    df.to_csv("data/processed/transactions_clean.csv", index=False)
    print(f"  transactions: {len(df)} rows cleaned")
    return df

if __name__ == "__main__":
    clean_customers()
    clean_products()
    clean_transactions()
    print("\nAll data cleaned and saved to data/processed/")