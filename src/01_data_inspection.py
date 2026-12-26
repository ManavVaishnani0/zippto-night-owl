import pandas as pd
import json
from pathlib import Path

# ----------------------------------
# 1. PROJECT PATH
# ----------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

print("=" * 60)
print("ZIPPTO NIGHT OWL - DATA INSPECTION")
print("=" * 60)

# ----------------------------------
# 2. LOAD DATASETS
# ----------------------------------

files = {
    "orders": "orders.csv",
    "customers": "customers.csv",
    "experiment": "experiment_assignment.csv",
    "stores": "stores.csv",
    "riders": "riders.csv",
    "rider_cost": "cost_rider_by_hour.csv"
}

data = {}

for name, filename in files.items():
    filepath = DATA_DIR / filename

    if not filepath.exists():
        raise FileNotFoundError(f"Missing file: {filepath}")

    data[name] = pd.read_csv(filepath)

# Load cost sheet
with open(DATA_DIR / "cost_sheet.json", "r") as f:
    costs = json.load(f)

# ----------------------------------
# 3. DATASET DIMENSIONS
# ----------------------------------

print("\n1. DATASET SIZES")

for name, df in data.items():
    print(f"{name}: {df.shape[0]:,} rows, "
          f"{df.shape[1]} columns")

# ----------------------------------
# 4. COLUMN INFORMATION
# ----------------------------------

print("\n2. COLUMN NAMES")

for name, df in data.items():
    print(f"\n{name.upper()}")
    print(df.columns.tolist())

# ----------------------------------
# 5. MISSING VALUES
# ----------------------------------

print("\n3. MISSING VALUES")

for name, df in data.items():
    print(f"\n{name.upper()}")
    print(df.isnull().sum())

# ----------------------------------
# 6. DUPLICATE CHECKS
# ----------------------------------

orders = data["orders"]

print("\n4. DUPLICATE CHECKS")

print("Exact duplicate rows:",
      orders.duplicated().sum())

print("Repeated order IDs:",
      orders["order_id"].duplicated().sum())

print("Unique order IDs:",
      orders["order_id"].nunique())

# ----------------------------------
# 7. STATUS CHECK
# ----------------------------------

print("\n5. ORDER STATUS")

print(orders["status"].value_counts(dropna=False))

# ----------------------------------
# 8. CITY CHECK
# ----------------------------------

print("\n6. CITY SPELLINGS")

print(orders["city"].value_counts(dropna=False))

# ----------------------------------
# 9. TIMESTAMP CHECK
# ----------------------------------

print("\n7. TIMESTAMP SOURCES")

print(orders["source_system"].value_counts(dropna=False))

print("\nTimestamp examples:")
print(orders["created_at"].head(10).to_string(index=False))

utc_rows = orders["created_at"].astype(str).str.endswith(
    "Z", na=False
)

print("\nRows with trailing UTC Z:", utc_rows.sum())

# ----------------------------------
# 10. TEST ORDERS
# ----------------------------------

print("\n8. TEST ORDERS")

print(orders["is_test"].value_counts(dropna=False))

# ----------------------------------
# 11. COST INFORMATION
# ----------------------------------

print("\n9. COST SHEET")

print(json.dumps(costs, indent=4))

print("\nRIDER COST BY HOUR")
print(data["rider_cost"].to_string(index=False))

# ----------------------------------
# 12. DATA INSPECTION COMPLETE
# ----------------------------------

print("\n" + "=" * 60)
print("INITIAL DATA INSPECTION COMPLETED")
print("=" * 60)
