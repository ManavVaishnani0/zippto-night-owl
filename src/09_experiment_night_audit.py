
import pandas as pd
import numpy as np
from pathlib import Path
from scipy import stats

DATA = Path("data")
CLEAN = DATA / "cleaned"
OUT = DATA / "analysis"

assignment = pd.read_csv(DATA / "experiment_assignment.csv")
orders = pd.read_csv(CLEAN / "delivered_orders.csv")

orders["created_at_ist"] = pd.to_datetime(
    orders["created_at_ist"], utc=True
).dt.tz_convert("Asia/Kolkata")

orders["hour"] = orders["created_at_ist"].dt.hour
orders["is_night"] = orders["hour"].between(0, 3)

# Include only orders after the experiment assignment date
orders = orders.merge(
    assignment[["customer_id", "experiment_group", "assigned_at"]],
    on="customer_id",
    how="inner",
    validate="many_to_one"
)

orders["assigned_at"] = pd.to_datetime(orders["assigned_at"])

orders = orders[
    orders["created_at_ist"] >= pd.to_datetime(
        orders["assigned_at"], utc=True
    ).dt.tz_convert("Asia/Kolkata")
].copy()

# Customer-level night and day order counts
customer_orders = (
    orders.groupby("customer_id")
    .agg(
        total_orders=("order_id", "nunique"),
        night_orders=("is_night", "sum"),
        day_orders=("is_night", lambda x: (~x).sum())
    )
)

users = assignment.merge(
    customer_orders,
    on="customer_id",
    how="left",
    validate="one_to_one"
)

users[["total_orders", "night_orders", "day_orders"]] = (
    users[["total_orders", "night_orders", "day_orders"]]
    .fillna(0)
)

print("\nNIGHT EXPERIMENT RESULTS")

summary = users.groupby("experiment_group").agg(
    assigned_users=("customer_id", "nunique"),
    night_orders=("night_orders", "sum"),
    day_orders=("day_orders", "sum"),
    total_orders=("total_orders", "sum"),
    customers_with_night_orders=(
        "night_orders", lambda x: (x > 0).sum()
    )
)

summary["night_orders_per_assigned_user"] = (
    summary["night_orders"] / summary["assigned_users"]
)

summary["night_customer_conversion"] = (
    summary["customers_with_night_orders"]
    / summary["assigned_users"]
)

print(summary)

control = summary.loc["control", "night_orders_per_assigned_user"]
treatment = summary.loc[
    "free_delivery", "night_orders_per_assigned_user"
]

print("\nNIGHT ORDER FREQUENCY LIFT (%)")
print((treatment / control - 1) * 100)

# Customer-level statistical test for night order frequency
t = users.loc[
    users["experiment_group"] == "free_delivery", "night_orders"
].to_numpy(dtype=float)

c = users.loc[
    users["experiment_group"] == "control", "night_orders"
].to_numpy(dtype=float)

test = stats.ttest_ind(t, c, equal_var=False)

difference = t.mean() - c.mean()
se = np.sqrt(
    t.var(ddof=1) / len(t)
    + c.var(ddof=1) / len(c)
)

df_num = (
    t.var(ddof=1) / len(t)
    + c.var(ddof=1) / len(c)
) ** 2

df_den = (
    (t.var(ddof=1) / len(t)) ** 2 / (len(t) - 1)
    + (c.var(ddof=1) / len(c)) ** 2 / (len(c) - 1)
)

df = df_num / df_den
critical = stats.t.ppf(0.975, df)

print("\nNIGHT ORDER FREQUENCY SIGNIFICANCE")
print({
    "treatment_mean": t.mean(),
    "control_mean": c.mean(),
    "difference": difference,
    "ci_lower": difference - critical * se,
    "ci_upper": difference + critical * se,
    "p_value": test.pvalue
})

# Verify whether free delivery applies specifically to night orders
print("\nDELIVERY FEE BY GROUP AND TIME")
print(
    orders.groupby(
        ["experiment_group", "is_night"]
    ).agg(
        orders=("order_id", "nunique"),
        mean_delivery_fee=("delivery_fee", "mean"),
        zero_fee_share=(
            "delivery_fee", lambda x: (x == 0).mean() * 100
        )
    )
)

# Weekly night order frequency per assigned customer
orders["week"] = (
    orders["created_at_ist"]
    .dt.tz_localize(None)
    .dt.to_period("W")
    .astype(str)
)

night_orders = orders[orders["is_night"]]

weekly = (
    night_orders.groupby(["week", "experiment_group"])
    .agg(night_orders=("order_id", "nunique"))
    .reset_index()
)

group_sizes = assignment.groupby(
    "experiment_group"
)["customer_id"].nunique()

weekly["assigned_users"] = weekly["experiment_group"].map(
    group_sizes
)

weekly["night_orders_per_assigned_user"] = (
    weekly["night_orders"] / weekly["assigned_users"]
)

weekly_pivot = weekly.pivot(
    index="week",
    columns="experiment_group",
    values="night_orders_per_assigned_user"
)

weekly_pivot["lift_percent"] = (
    weekly_pivot["free_delivery"]
    / weekly_pivot["control"] - 1
) * 100

print("\nWEEKLY NIGHT ORDER FREQUENCY AND LIFT")
print(weekly_pivot)

summary.to_csv(OUT / "experiment_night_summary.csv")
weekly_pivot.to_csv(OUT / "experiment_weekly_night_lift.csv")

print("\nNight experiment audit completed.")
