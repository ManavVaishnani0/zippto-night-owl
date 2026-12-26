
import pandas as pd
from pathlib import Path

DATA_DIR = Path("data/cleaned")

delivered = pd.read_csv(DATA_DIR / "delivered_orders.csv")
refunds = pd.read_csv(DATA_DIR / "refund_records.csv")

# Derive original order IDs from refund transaction IDs
refunds["original_order_id"] = (
    refunds["order_id"].astype(str).str.replace(r"-R$", "", regex=True)
)

delivered_ids = set(delivered["order_id"].astype(str))
refund_original_ids = set(refunds["original_order_id"].astype(str))

matched = refund_original_ids & delivered_ids
unmatched = refund_original_ids - delivered_ids

print("REFUND LINKAGE VALIDATION")
print("Refund records:", len(refunds))
print("Unique original order IDs:", refunds["original_order_id"].nunique())
print("Matched original order IDs:", len(matched))
print("Unmatched original order IDs:", len(unmatched))
print("Matched refund records:", refunds["original_order_id"].isin(delivered_ids).sum())
print("Unmatched refund records:", (~refunds["original_order_id"].isin(delivered_ids)).sum())

print("\nUNMATCHED EXAMPLES")
print(refunds.loc[
    ~refunds["original_order_id"].isin(delivered_ids),
    ["order_id", "original_order_id", "gmv"]
].head(10).to_string(index=False))
