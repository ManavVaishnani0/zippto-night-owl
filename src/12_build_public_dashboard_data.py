
from pathlib import Path
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "Data"
OUT = ROOT / "public_data"

OUT.mkdir(exist_ok=True)
LAUNCH = pd.Timestamp("2026-09-28", tz="Asia/Kolkata")


def read(folder, filename):
    path = folder / filename
    if not path.exists():
        raise FileNotFoundError(path)
    return pd.read_csv(path)


def find_col(df, candidates):
    lookup = {str(c).lower().strip(): c for c in df.columns}
    for candidate in candidates:
        if candidate.lower() in lookup:
            return lookup[candidate.lower()]
    raise ValueError(f"Missing column. Tried: {candidates}")


# Load original private data
orders = read(DATA / "cleaned", "delivered_orders.csv")
experiment = read(DATA / "analysis", "experiment_customer_metrics.csv")
customers = read(DATA, "customers.csv")
refunds = read(DATA / "analysis", "refunds_linked.csv")
store = read(DATA / "analysis", "store_night_cost_audit.csv")
rider = read(DATA, "cost_rider_by_hour.csv")

# Parse order timestamps
orders["created_at_ist"] = pd.to_datetime(
    orders["created_at_ist"], errors="coerce", utc=True
).dt.tz_convert("Asia/Kolkata")

orders = orders.dropna(subset=["created_at_ist"]).copy()
orders = orders[orders["created_at_ist"] >= LAUNCH].copy()

orders["hour"] = orders["created_at_ist"].dt.hour
orders["order_date"] = (
    orders["created_at_ist"]
    .dt.tz_localize(None)
    .dt.normalize()
)

orders["hour_band"] = np.select(
    [
        orders["hour"].between(0, 3),
        orders["hour"].between(4, 5),
        orders["hour"].between(6, 21),
        orders["hour"].between(22, 23),
    ],
    ["Night 00-03", "Early 04-05", "Day 06-21", "Late 22-23"],
    default="Unknown",
)

orders["is_night"] = orders["hour"].between(0, 3)
orders["week"] = (
    orders["created_at_ist"]
    .dt.tz_localize(None)
    .dt.to_period("W-SUN")
    .dt.start_time.dt.strftime("%Y-%m-%d")
)

# Attach experiment group and city to orders
experiment["customer_id"] = experiment["customer_id"].astype(str)
customers["customer_id"] = customers["customer_id"].astype(str)
orders["customer_id"] = orders["customer_id"].astype(str)

group_col = find_col(experiment, ["experiment_group"])
city_col = find_col(customers, ["city"])

assignment = (
    experiment[["customer_id", group_col]]
    .drop_duplicates("customer_id")
    .merge(
        customers[["customer_id", city_col]].drop_duplicates("customer_id"),
        on="customer_id",
        how="left",
    )
    .rename(columns={
        group_col: "experiment_group",
        city_col: "city",
    })
)

orders = orders.merge(
    assignment[["customer_id", "experiment_group"]],
    on="customer_id",
    how="left",
    validate="many_to_one",
)

# Refund attribution
refund_key = find_col(
    refunds, ["original_order_id", "order_id"]
)
refund_amount = find_col(
    refunds, ["refund_gmv", "refund_amount", "gmv", "refund_value"]
)

refund_data = refunds.copy()
refund_data[refund_key] = refund_data[refund_key].astype(str)

if refund_key.lower() == "order_id":
    refund_data["original_order_id"] = (
        refund_data[refund_key].str.replace(r"-R$", "", regex=True)
    )
    refund_key = "original_order_id"

refund_data["refund_value"] = -pd.to_numeric(
    refund_data[refund_amount], errors="coerce"
).fillna(0).abs()

refund_totals = refund_data.groupby(
    refund_key
)["refund_value"].sum()

orders["refund_gmv"] = (
    orders["order_id"].astype(str)
    .map(refund_totals)
    .fillna(0)
)

# Numeric fields
for col in [
    "gmv", "discount", "delivery_fee",
    "delivered_minutes", "promised_minutes"
]:
    orders[col] = pd.to_numeric(orders[col], errors="coerce")

orders["discount"] = orders["discount"].fillna(0)
orders["delivery_fee"] = orders["delivery_fee"].fillna(0)

# Rider costs
rider_hour = find_col(rider, ["hour"])
rider_amount = find_col(
    rider,
    ["rider_cost_per_order", "cost_per_order", "rider_cost"]
)

rider_map = dict(zip(
    pd.to_numeric(rider[rider_hour], errors="coerce"),
    pd.to_numeric(rider[rider_amount], errors="coerce"),
))

orders["rider_cost"] = orders["hour"].map(rider_map)

if orders["rider_cost"].isna().any():
    raise ValueError("Missing rider cost for one or more order hours.")

orders["contribution"] = (
    0.22 * (
        orders["gmv"] - orders["discount"] + orders["refund_gmv"]
    )
    + orders["delivery_fee"]
    - orders["rider_cost"]
    - 7.0
)

valid = (
    orders["delivered_minutes"].notna()
    & orders["promised_minutes"].notna()
)

orders["valid_delivery"] = valid.astype(int)
orders["on_time_count"] = (
    (
        orders["delivered_minutes"]
        <= orders["promised_minutes"]
    ) & valid
).astype(int)

# Publish aggregate order metrics only.
dimensions = [
    "city", "week", "hour_band", "experiment_group"
]

public_orders = orders.groupby(
    dimensions, dropna=False
).agg(
    orders=("order_id", "size"),
    gmv=("gmv", "sum"),
    discount=("discount", "sum"),
    delivery_fee=("delivery_fee", "sum"),
    refund_gmv=("refund_gmv", "sum"),
    rider_cost=("rider_cost", "sum"),
    contribution=("contribution", "sum"),
    valid_deliveries=("valid_delivery", "sum"),
    on_time_orders=("on_time_count", "sum"),
).reset_index()

# Assigned-user denominator by city and experiment group.
public_assignment = assignment.groupby(
    ["city", "experiment_group"]
)["customer_id"].nunique().reset_index(name="assigned_users")

# Aggregate repeat metrics. No customer identifiers are exported.
night_orders = orders[orders["is_night"]].copy()

customer_night_counts = night_orders.groupby(
    ["city", "experiment_group", "customer_id"]
).size().reset_index(name="night_orders")

public_repeat = customer_night_counts.groupby(
    ["city", "experiment_group"]
).agg(
    night_customers=("customer_id", "size"),
    repeat_customers=("night_orders", lambda x: int((x >= 2).sum())),
).reset_index()

public_repeat["repeat_rate"] = (
    public_repeat["repeat_customers"]
    / public_repeat["night_customers"]
)

# Store-night overhead, including zero-order store-nights.
store_city = find_col(store, ["city"])
store_date = find_col(store, ["order_date", "date", "night_date"])
store_amount = find_col(
    store, ["store_night_cost", "night_store_cost"]
)

store_public = store.copy()
store_public["city"] = store_public[store_city]
store_public["order_date"] = pd.to_datetime(
    store_public[store_date], errors="coerce"
).dt.normalize()
store_public["store_night_cost"] = pd.to_numeric(
    store_public[store_amount], errors="coerce"
).fillna(0)

store_public["week"] = (
    store_public["order_date"]
    .dt.to_period("W-SUN")
    .dt.start_time.dt.strftime("%Y-%m-%d")
)

public_store = store_public.groupby(
    ["city", "week"], as_index=False
).agg(
    store_night_cost=("store_night_cost", "sum")
)

# Write only aggregate outputs.
public_orders.to_csv(OUT / "dashboard_metrics.csv", index=False)
public_assignment.to_csv(OUT / "assignment_metrics.csv", index=False)
public_repeat.to_csv(OUT / "repeat_metrics.csv", index=False)
public_store.to_csv(OUT / "store_cost_metrics.csv", index=False)

print("Public dashboard data created successfully.")
print("Aggregated order cells:", len(public_orders))
print("Assignment aggregate rows:", len(public_assignment))
print("Repeat aggregate rows:", len(public_repeat))
print("Store cost aggregate rows:", len(public_store))
print("Output folder:", OUT)
print("No customer IDs or order IDs were exported.")
