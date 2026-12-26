
import pandas as pd
import numpy as np
from pathlib import Path

DATA_DIR = Path("data/cleaned")
OUTPUT_DIR = Path("data/analysis")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

LAUNCH_DATE = pd.Timestamp("2026-09-28 00:00:00")

# Load cleaned data
delivered = pd.read_csv(DATA_DIR / "delivered_orders.csv")
refunds = pd.read_csv(DATA_DIR / "refund_records.csv")

# Parse timezone-aware timestamps
delivered["created_at_ist"] = pd.to_datetime(
    delivered["created_at_ist"], utc=True
).dt.tz_convert("Asia/Kolkata")

refunds["created_at_ist"] = pd.to_datetime(
    refunds["created_at_ist"], utc=True
).dt.tz_convert("Asia/Kolkata")

# Define original order IDs for refunds
refunds["original_order_id"] = (
    refunds["order_id"].astype(str).str.replace(r"-R$", "", regex=True)
)

# Join refunds to their original delivered orders
refunds_linked = refunds.merge(
    delivered[
        ["order_id", "customer_id", "city", "created_at_ist"]
    ],
    left_on="original_order_id",
    right_on="order_id",
    how="left",
    suffixes=("_refund", "_original"),
    validate="many_to_one"
)

assert refunds_linked["created_at_ist_original"].notna().all()

# Use original order information for refund attribution
refunds_linked["city"] = refunds_linked["city_original"]
refunds_linked["original_created_at_ist"] = (
    refunds_linked["created_at_ist_original"]
)

# Add time dimensions to delivered orders
delivered["hour"] = delivered["created_at_ist"].dt.hour
delivered["week"] = delivered["created_at_ist"].dt.to_period("W").astype(str)
delivered["is_night"] = delivered["hour"].between(0, 3)
delivered["is_post_launch"] = (
    delivered["created_at_ist"].dt.tz_localize(None) >= LAUNCH_DATE
)

# Launch-period delivered orders
post = delivered[delivered["is_post_launch"]].copy()

# 1. Delivered order count across all 16 weeks
print("\n1. CLEANED DELIVERED ORDER COUNT")
print(len(delivered))

# 2. Net GMV by city since launch
launch_refunds = refunds_linked[
    refunds_linked["original_created_at_ist"].dt.tz_localize(None)
    >= LAUNCH_DATE
].copy()

city_gmv = post.groupby("city")["gmv"].sum().rename("delivered_gmv")
city_refunds = (
    launch_refunds.groupby("city")["gmv"]
    .sum()
    .rename("refund_gmv")
)

city_net = pd.concat([city_gmv, city_refunds], axis=1).fillna(0)
city_net["net_gmv"] = (
    city_net["delivered_gmv"] + city_net["refund_gmv"]
)
city_net = city_net.sort_values("net_gmv", ascending=False)

print("\n2. NET GMV BY CITY SINCE LAUNCH")
print(city_net)

# 3. Night share since launch
print("\n3. NIGHT ORDER SHARE")
print(post["is_night"].mean() * 100)

# 4. AOV by night/day
print("\n4. AOV BY NIGHT VS DAY")
print(
    post.groupby("is_night")["gmv"]
    .agg(["count", "sum", "mean"])
)

# 5. On-time percentage
post["on_time"] = (
    post["delivered_minutes"] <= post["promised_minutes"]
)

print("\n5. ON-TIME PERCENTAGE")
print(
    post.groupby("is_night")["on_time"]
    .mean() * 100
)

# 8. Night repeat rate
night_orders = post[post["is_night"]]

night_customer_counts = (
    night_orders.groupby("customer_id")["order_id"].nunique()
)

night_repeat_rate = (
    night_customer_counts.ge(2).mean() * 100
    if len(night_customer_counts) else np.nan
)

print("\n8. NIGHT REPEAT RATE")
print("Night customers:", len(night_customer_counts))
print("Repeat rate (%):", night_repeat_rate)

# 9. Refund rate by night/day, attributed to original order
launch_refunds["hour"] = (
    launch_refunds["original_created_at_ist"].dt.hour
)
launch_refunds["is_night"] = (
    launch_refunds["hour"].between(0, 3)
)

refund_gmv_by_period = (
    launch_refunds.groupby("is_night")["gmv"].sum().abs()
)

delivered_gmv_by_period = (
    post.groupby("is_night")["gmv"].sum()
)

refund_rate = (
    refund_gmv_by_period / delivered_gmv_by_period * 100
)

print("\n9. REFUND RATE BY NIGHT VS DAY (%)")
print(refund_rate)

# Save outputs
city_net.to_csv(OUTPUT_DIR / "city_net_gmv.csv")
refunds_linked.to_csv(OUTPUT_DIR / "refunds_linked.csv", index=False)

print("\nCore analysis completed.")
print("Output folder:", OUTPUT_DIR.resolve())
