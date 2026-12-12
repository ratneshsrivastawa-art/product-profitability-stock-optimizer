import sqlite3
import pandas as pd

# 1. Load the CSV dataset
print("Loading CSV dataset...")
df = pd.read_csv("retail_store_inventory.csv")

# 2. Standardize column names to snake_case for SQL queries
df.columns = [
    "date", "store_id", "product_id", "category", "region",
    "inventory_level", "units_sold", "units_ordered", "demand_forecast",
    "price", "discount", "weather_condition", "holiday_promotion",
    "competitor_pricing", "seasonality"
]

# 3. Data Cleaning: Clip negative demand forecast values to 0
df["demand_forecast"] = df["demand_forecast"].clip(lower=0)

# 4. Feature Engineering: Calculate Cost Price, Effective Price, Revenue, and Profit
cost_ratios = {
    "Groceries": 0.78,
    "Electronics": 0.70,
    "Furniture": 0.65,
    "Clothing": 0.55,
    "Toys": 0.50
}

df["cost_price"] = (df["price"] * df["category"].map(cost_ratios)).round(2)
df["effective_price"] = (df["price"] * (1 - df["discount"] / 100)).round(2)
df["revenue"] = (df["effective_price"] * df["units_sold"]).round(2)
df["total_cost"] = (df["cost_price"] * df["units_sold"]).round(2)
df["profit"] = (df["revenue"] - df["total_cost"]).round(2)

# Calculate Profit Margin % safely (avoiding division by zero)
df["profit_margin_pct"] = df.apply(
    lambda r: round((r["profit"] / r["revenue"]) * 100, 2) if r["revenue"] > 0 else 0.0,
    axis=1
)

# 5. Save processed data to SQLite Database
conn = sqlite3.connect("retail_major.db")
df.to_sql("inventory_records", conn, if_exists="replace", index=False)

# Create SQL indexes for faster querying across 73,100 rows
cursor = conn.cursor()
cursor.execute("CREATE INDEX IF NOT EXISTS idx_date ON inventory_records(date)")
cursor.execute("CREATE INDEX IF NOT EXISTS idx_product ON inventory_records(product_id)")
cursor.execute("CREATE INDEX IF NOT EXISTS idx_store ON inventory_records(store_id)")
cursor.execute("CREATE INDEX IF NOT EXISTS idx_category ON inventory_records(category)")
conn.commit()

# Verification
row_count = cursor.execute("SELECT COUNT(*) FROM inventory_records").fetchone()[0]
total_profit = cursor.execute("SELECT ROUND(SUM(profit), 2) FROM inventory_records").fetchone()[0]
conn.close()

print(f"Success! {row_count} rows saved to 'retail_major.db'.")
print(f"Total Calculated Profit: ₹{total_profit:,.2f}")