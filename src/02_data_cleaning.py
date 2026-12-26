
import pandas as pd
import json
from pathlib import Path

# ==========================================
# 1. PATHS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = DATA_DIR / "cleaned"

OUTPUT_DIR.mkdir(exist_ok=True)

df = pd.read_csv(DATA_DIR / "orders.csv")

raw_rows = len(df)

# ==========================================
# 2. STANDARDISE CITY NAMES
# ==========================================

city_mapping = {
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad"
}

df["city"] = (
    df["city"]
    .str.strip()
    .str.lower()
    .map(city_mapping)
)

print("Standardised cities:")
print(df["city"].value_counts(dropna=False))

# ==========================================
# 3. CONVERT TIMESTAMPS TO IST
# ==========================================

timestamp = df["created_at"].astype(str).str.strip()

# Identify UTC timestamps
is_utc = timestamp.str.endswith("Z")

utc_count = int(is_utc.sum())

# Parse UTC timestamps
utc_parsed = pd.to_datetime(
    timestamp[is_utc],
    utc=True
)

# Parse timestamps without Z.
# According to the dataset, these are already IST.
naive_parsed = pd.to_datetime(
    timestamp[~is_utc]
)

# Localise naive timestamps to IST
naive_ist = naive_parsed.dt.tz_localize(
    "Asia/Kolkata"
)

# Convert them to UTC for consistent storage
naive_utc = naive_ist.dt.tz_convert("UTC")

# Combine both timestamp groups into one UTC series
created_at_utc = pd.concat([
    utc_parsed,
    naive_utc
]).reindex(df.index)

# Convert the complete series to IST
df["created_at_ist"] = (
    created_at_utc.dt.tz_convert("Asia/Kolkata")
)

print("\nTIMESTAMP VALIDATION")
print("UTC rows converted:", utc_count)
print("IST rows retained:", len(df) - utc_count)
print("Missing timestamps:",
      df["created_at_ist"].isna().sum())

print("Timezone:",
      df["created_at_ist"].dt.tz)

# ==========================================
# 4. DUPLICATE VALIDATION
# ==========================================

exact_duplicates = int(
    df.duplicated().sum()
)

repeated_ids = int(
    df["order_id"].duplicated().sum()
)

duplicate_groups = df[
    df["order_id"].duplicated(keep=False)
].copy()

# Check whether repeated IDs represent
# the same transaction after normalisation.

check_columns = [
    col for col in df.columns
    if col not in [
        "created_at",
        "created_at_ist",
        "source_system"
    ]
]

group_variations = (
    duplicate_groups
    .groupby("order_id")[check_columns]
    .nunique(dropna=False)
)

conflicting_ids = group_variations[
    group_variations.gt(1).any(axis=1)
]

print("\nDUPLICATE AUDIT")
print("Exact duplicate rows:", exact_duplicates)
print("Repeated order ID rows:", repeated_ids)
print("Conflicting duplicate IDs:",
      len(conflicting_ids))

if len(conflicting_ids) > 0:
    raise ValueError(
        "Conflicting duplicate orders found. "
        "Investigate before removing duplicates."
    )

# Prefer the app record when two source
# representations of the same order exist.

df["_source_priority"] = (
    df["source_system"]
    .map({"app": 0, "legacy_pos": 1})
    .fillna(2)
)

test_rows_before_dedup = int(
    df["is_test"].astype(str).str.strip().str.lower()
    .isin(["true", "1", "yes"]).sum()
)

print(
    "Test orders before deduplication:",
    test_rows_before_dedup
)

df = df.sort_values(
    "_source_priority",
    kind="stable"
)

df = df.drop_duplicates(
    subset="order_id",
    keep="first"
).copy()

df = df.drop(columns="_source_priority")

test_rows_after_dedup = int(
    df["is_test"].astype(str).str.strip().str.lower()
    .isin(["true", "1", "yes"]).sum()
)

print(
    "Test orders after deduplication:",
    test_rows_after_dedup
)

print(
    "Test rows removed during deduplication:",
    test_rows_before_dedup - test_rows_after_dedup
)

removed_duplicates = raw_rows - len(df)

print("Duplicate rows removed:", removed_duplicates)

# ==========================================
# 5. REMOVE TEST ORDERS
# ==========================================

test_rows_after_dedup = int(
    df["is_test"].sum()
)

df = df[df["is_test"] == False].copy()

df = df.reset_index(drop=True)

print("\nTest orders removed:",
      test_rows_after_dedup)

# ==========================================
# 6. SEPARATE ORDER TYPES
# ==========================================

delivered = df[
    df["status"] == "DELIVERED"
].copy()

refunds = df[
    df["status"] == "REFUNDED"
].copy()

cancelled = df[
    df["status"] == "CANCELLED"
].copy()

print("\nFINAL DATASET COUNTS")
print("All cleaned records:", len(df))
print("Delivered orders:", len(delivered))
print("Refund records:", len(refunds))
print("Cancelled orders:", len(cancelled))

# ==========================================
# 7. REFUND LINKAGE AUDIT
# ==========================================

delivered_ids = set(delivered["order_id"])
refund_ids = set(refunds["order_id"])

refund_matches = len(
    delivered_ids.intersection(refund_ids)
)

print("\nRefund order IDs matching delivered IDs:",
      refund_matches)

# Preserve refunds separately.
# Do not invent an original-order link.

# ==========================================
# 8. SAVE CLEANED DATA
# ==========================================

df.to_csv(
    OUTPUT_DIR / "orders_cleaned_all.csv",
    index=False
)

delivered.to_csv(
    OUTPUT_DIR / "delivered_orders.csv",
    index=False
)

refunds.to_csv(
    OUTPUT_DIR / "refund_records.csv",
    index=False
)

cancelled.to_csv(
    OUTPUT_DIR / "cancelled_orders.csv",
    index=False
)

# ==========================================
# 9. CLEANING LOG
# ==========================================

cleaning_log = pd.DataFrame([
    ["Raw order rows", raw_rows],
    ["Exact duplicate rows detected", exact_duplicates],
    ["Repeated order rows removed", removed_duplicates],
    ["UTC timestamp rows", utc_count],
    ["Test rows removed after deduplication",
     test_rows_after_dedup],
    ["Final cleaned records", len(df)],
    ["Delivered orders", len(delivered)],
    ["Refund records", len(refunds)],
    ["Cancelled orders", len(cancelled)]
], columns=["Cleaning Step", "Row Count"])

cleaning_log.to_csv(
    OUTPUT_DIR / "cleaning_log.csv",
    index=False
)

print("\nCleaning completed successfully!")
print("Files saved in:", OUTPUT_DIR)
