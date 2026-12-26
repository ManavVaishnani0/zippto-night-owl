
import json
import pandas as pd
import numpy as np
from pathlib import Path

DATA_DIR = Path("data/cleaned")
RAW_DIR = Path("data")
OUTPUT_DIR = Path("data/analysis")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

LAUNCH_DATE = pd.Timestamp("2026-09-28")
NIGHT_STORE_COST = 2300.0
PACKAGING_COST = 7.0
GROSS_MARGIN_RATE = 0.22

# Load inputs
orders = pd.read_csv(DATA_DIR / "delivered_orders.csv")
refunds = pd.read_csv(DATA_DIR / "refund_records.csv")
stores = pd.read_csv(RAW_DIR / "stores.csv")
rider_costs = pd.read_csv(RAW_DIR / "cost_rider_by_hour.csv")

with open(RAW_DIR / "cost_sheet.json", "r") as f:
    cost_sheet = json.load(f)

GROSS_MARGIN_RATE = cost_sheet["gross_margin_on_goods"]
PACKAGING_COST = cost_sheet["packaging_cost_per_order"]
NIGHT_STORE_COST = cost_sheet[
    "night_store_cost_per_store_per_night_inr"
]

# Parse timestamps consistently
for df in [orders, refunds]:
    df["created_at_ist"] = pd.to_datetime(
        df["created_at_ist"], utc=True
    ).dt.tz_convert("Asia/Kolkata")

# Keep delivered orders since launch
orders["order_date"] = (
    orders["created_at_ist"].dt.tz_localize(None).dt.normalize()
)
orders["hour"] = orders["created_at_ist"].dt.hour
orders["is_night"] = orders["hour"].between(0, 3)

post = orders[
    orders["order_date"] >= LAUNCH_DATE
].copy()

# Link refunds to original delivered orders
refunds["original_order_id"] = (
    refunds["order_id"].astype(str).str.replace(r"-R$", "", regex=True)
)

refunds_by_order = (
    refunds.groupby("original_order_id")["gmv"]
    .sum()
    .rename("refund_gmv")
)

post = post.merge(
    refunds_by_order,
    left_on="order_id",
    right_index=True,
    how="left",
    validate="one_to_one"
)

post["refund_gmv"] = post["refund_gmv"].fillna(0)

# Net revenue:
# 22% of goods value after discounts and refunds + delivery fee
post["net_revenue"] = (
    GROSS_MARGIN_RATE
    * (post["gmv"] - post["discount"] + post["refund_gmv"])
    + post["delivery_fee"]
)

# Rider cost by order hour
rider_cost_map = rider_costs.set_index("hour")[
    "rider_cost_per_order"
].to_dict()

post["rider_cost"] = post["hour"].map(rider_cost_map)

if post["rider_cost"].isna().any():
    raise ValueError("Missing rider cost for one or more order hours.")

post["packaging_cost"] = PACKAGING_COST

# Contribution before fixed night-store costs
post["contribution_before_store_cost"] = (
    post["net_revenue"]
    - post["rider_cost"]
    - post["packaging_cost"]
)

# Standardise store city names
city_mapping = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}

stores["city"] = (
    stores["city"].astype(str).str.strip().str.lower()
    .map(city_mapping)
)

if stores["city"].isna().any():
    raise ValueError("Unmapped store city found.")

# Identify night-enabled stores
stores["night_enabled"] = (
    stores["night_enabled"].astype(str).str.lower()
    .isin(["true", "1", "yes"])
)

night_stores = stores[stores["night_enabled"]].copy()

# Build every calendar store-night from launch through the
# last date in the delivered-order dataset.
last_date = post["order_date"].max()

night_dates = pd.DataFrame({
    "order_date": pd.date_range(
        start=LAUNCH_DATE,
        end=last_date,
        freq="D"
    )
})

store_nights = (
    night_stores[["store_id", "city"]].assign(_key=1)
    .merge(night_dates.assign(_key=1), on="_key")
    .drop(columns="_key")
)

# Count delivered night orders for each store-night
night_orders = post[post["is_night"]].copy()

store_night_counts = (
    night_orders.groupby(["store_id", "order_date"])
    .size()
    .rename("night_order_count")
    .reset_index()
)

store_nights = store_nights.merge(
    store_night_counts,
    on=["store_id", "order_date"],
    how="left"
)

store_nights["night_order_count"] = (
    store_nights["night_order_count"].fillna(0).astype(int)
)

store_nights["store_night_cost"] = NIGHT_STORE_COST

# Allocate each active store-night's cost equally across
# its delivered night orders. Zero-order store-nights remain
# in the total fixed-cost calculation.
store_nights["store_cost_per_order"] = np.where(
    store_nights["night_order_count"] > 0,
    store_nights["store_night_cost"]
    / store_nights["night_order_count"],
    0
)

# Attach active store-night allocations to individual orders
post = post.merge(
    store_nights[
        ["store_id", "order_date", "store_cost_per_order"]
    ],
    on=["store_id", "order_date"],
    how="left",
    validate="many_to_one"
)

post["store_cost_per_order"] = (
    post["store_cost_per_order"].fillna(0)
)

# Night-store overhead must only be allocated to night orders
post["store_cost_per_order"] = np.where(
    post["is_night"],
    post["store_cost_per_order"],
    0
)

post["contribution_after_active_store_cost"] = (
    post["contribution_before_store_cost"]
    - post["store_cost_per_order"]
)

# Fixed night-store overhead by city, including zero-order nights
city_store_cost = (
    store_nights.groupby("city")["store_night_cost"]
    .sum()
    .rename("total_night_store_cost")
)

# 1. Overall night vs day contribution margin per order
base_summary = (
    post.groupby("is_night")
    .agg(
        orders=("order_id", "nunique"),
        contribution_before_store_cost=(
            "contribution_before_store_cost", "sum"
        )
    )
)

night_total_store_cost = store_nights["store_night_cost"].sum()

base_summary["total_store_cost"] = 0.0
base_summary.loc[True, "total_store_cost"] = (
    night_total_store_cost
)

base_summary["total_contribution"] = (
    base_summary["contribution_before_store_cost"]
    - base_summary["total_store_cost"]
)

base_summary["contribution_per_order"] = (
    base_summary["total_contribution"]
    / base_summary["orders"]
)

print("\nCONTRIBUTION MARGIN: NIGHT VS DAY")
print(base_summary)

# 2. Night contribution margin by city
night_city = (
    post[post["is_night"]]
    .groupby("city")
    .agg(
        night_orders=("order_id", "nunique"),
        contribution_before_store_cost=(
            "contribution_before_store_cost", "sum"
        )
    )
    .join(city_store_cost)
    .fillna({"total_night_store_cost": 0})
)

night_city["total_contribution"] = (
    night_city["contribution_before_store_cost"]
    - night_city["total_night_store_cost"]
)

night_city["contribution_per_night_order"] = (
    night_city["total_contribution"]
    / night_city["night_orders"]
)

night_city = night_city.sort_values(
    "contribution_per_night_order"
)

print("\nNIGHT CONTRIBUTION MARGIN BY CITY")
print(night_city)

print("\nMOST NEGATIVE CITY PER NIGHT ORDER")
print(night_city["contribution_per_night_order"].idxmin())

# 3. Contribution margin by city and hour band
def hour_band(hour):
    if 0 <= hour <= 3:
        return "Night 00-03"
    elif 4 <= hour <= 5:
        return "Early morning 04-05"
    elif 6 <= hour <= 21:
        return "Day 06-21"
    return "Late 22-23"

post["hour_band"] = post["hour"].apply(hour_band)

city_hour = (
    post.groupby(["city", "hour_band"])
    .agg(
        orders=("order_id", "nunique"),
        contribution_before_store_cost=(
            "contribution_before_store_cost", "sum"
        ),
        active_store_cost_allocated=(
            "store_cost_per_order", "sum"
        )
    )
)

city_hour["contribution_after_active_store_cost"] = (
    city_hour["contribution_before_store_cost"]
    - city_hour["active_store_cost_allocated"]
)

city_hour["contribution_per_order"] = (
    city_hour["contribution_after_active_store_cost"]
    / city_hour["orders"]
)

print("\nCONTRIBUTION BY CITY AND HOUR BAND")
print(city_hour)

# 4. Store-night overhead audit
print("\nSTORE-NIGHT COST AUDIT")
print("Night-enabled stores:", len(night_stores))
print("Calendar nights:", len(night_dates))
print("Total store-nights:", len(store_nights))
print(
    "Zero-order store-nights:",
    int((store_nights["night_order_count"] == 0).sum())
)
print(
    "Total night store cost:",
    store_nights["store_night_cost"].sum()
)

# Save results
base_summary.to_csv(
    OUTPUT_DIR / "contribution_night_vs_day.csv"
)
night_city.to_csv(
    OUTPUT_DIR / "night_contribution_by_city.csv"
)
city_hour.to_csv(
    OUTPUT_DIR / "contribution_by_city_hour_band.csv"
)
store_nights.to_csv(
    OUTPUT_DIR / "store_night_cost_audit.csv",
    index=False
)

print("\nContribution analysis completed.")
print("Saved to:", OUTPUT_DIR.resolve())
