# pipeline/generate_data.py
import pandas as pd
import numpy as np
from faker import Faker
import random
import os

fake = Faker()
np.random.seed(42)
random.seed(42)

print("Generating sample retail data...")

# --- Customers ---
num_customers = 500
customer_ids = [f"C{str(i).zfill(4)}" for i in range(1, num_customers + 1)]
countries = ["United Kingdom", "Germany", "France", "India", "USA", "Australia"]

customers = pd.DataFrame({
    "customer_id": customer_ids,
    "country": [random.choice(countries) for _ in range(num_customers)],
    "first_purchase": [fake.date_between(start_date="-2y", end_date="-1y") for _ in range(num_customers)],
})

# --- Products ---
num_products = 100
stock_codes = [f"P{str(i).zfill(3)}" for i in range(1, num_products + 1)]
product_names = [
    "Vintage Lamp", "Wooden Clock", "Ceramic Vase", "Metal Frame",
    "Silk Cushion", "Glass Bowl", "Cotton Towel", "Leather Wallet",
    "Steel Mug", "Bamboo Tray", "Paper Notebook", "Plastic Bottle",
    "Iron Candle", "Bronze Statue", "Silver Ring", "Gold Pen",
    "Wool Scarf", "Denim Bag", "Canvas Print", "Stone Coaster"
]

products = pd.DataFrame({
    "stock_code": stock_codes,
    "description": [random.choice(product_names) + f" {random.randint(1,50)}" for _ in range(num_products)],
    "unit_price": [round(random.uniform(1.5, 150.0), 2) for _ in range(num_products)]
})

# --- Transactions ---
records = []
invoice_counter = 10000

for _ in range(8000):
    customer_id = random.choice(customer_ids)
    stock_code = random.choice(stock_codes)
    product_row = products[products["stock_code"] == stock_code].iloc[0]
    quantity = random.randint(1, 20)
    unit_price = product_row["unit_price"]
    total = round(quantity * unit_price, 2)
    date = fake.date_time_between(start_date="-1y", end_date="now")
    is_cancelled = random.random() < 0.05

    records.append({
        "invoice_no": f"INV{invoice_counter}",
        "stock_code": stock_code,
        "customer_id": customer_id,
        "quantity": quantity,
        "unit_price": unit_price,
        "total_amount": total,
        "invoice_date": date,
        "country": customers[customers["customer_id"] == customer_id]["country"].values[0],
        "is_cancelled": is_cancelled
    })
    invoice_counter += 1

# Add fraud-like records
for _ in range(50):
    customer_id = random.choice(customer_ids)
    stock_code = random.choice(stock_codes)
    records.append({
        "invoice_no": f"INV{invoice_counter}",
        "stock_code": stock_code,
        "customer_id": customer_id,
        "quantity": random.randint(500, 2000),
        "unit_price": random.uniform(200, 1000),
        "total_amount": round(random.uniform(50000, 200000), 2),
        "invoice_date": fake.date_time_between(start_date="-1y", end_date="now"),
        "country": random.choice(countries),
        "is_cancelled": False
    })
    invoice_counter += 1

transactions = pd.DataFrame(records)
transactions.drop_duplicates(subset=["invoice_no", "stock_code"], inplace=True)

# Save to CSV
os.makedirs("data/raw", exist_ok=True)
customers.to_csv("data/raw/customers.csv", index=False)
products.to_csv("data/raw/products.csv", index=False)
transactions.to_csv("data/raw/transactions.csv", index=False)

print(f"customers.csv     → {len(customers)} rows")
print(f"products.csv      → {len(products)} rows")
print(f"transactions.csv  → {len(transactions)} rows")
print("Done! Files saved in data/raw/")