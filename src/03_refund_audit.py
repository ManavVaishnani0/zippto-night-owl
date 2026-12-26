
import pandas as pd
from pathlib import Path

DATA_DIR = Path("data/cleaned")

orders = pd.read_csv(DATA_DIR / "orders_cleaned_all.csv")
delivered = pd.read_csv(DATA_DIR / "delivered_orders.csv")
refunds = pd.read_csv(DATA_DIR / "refund_records.csv")

print("\nREFUND RECORD SAMPLE")
print(refunds.head(15).to_string(index=False))

print("\nREFUND GMV SUMMARY")
print(refunds["gmv"].describe())

print("\nREFUND STATUS")
print(refunds["status"].value_counts(dropna=False))

print("\nREFUND GMV SIGN")
print({
    "negative": int((refunds["gmv"] < 0).sum()),
    "zero": int((refunds["gmv"] == 0).sum()),
    "positive": int((refunds["gmv"] > 0).sum())
})

print("\nREFUND ORDER ID EXAMPLES")
print(refunds["order_id"].head(20).tolist())

print("\nDELIVERED ORDER ID EXAMPLES")
print(delivered["order_id"].head(20).tolist())

print("\nREFUND COLUMNS")
print(refunds.columns.tolist())
