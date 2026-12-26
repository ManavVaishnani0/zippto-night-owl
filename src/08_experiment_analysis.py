
import json
import numpy as np
import pandas as pd
from pathlib import Path
from scipy import stats
from statsmodels.stats.proportion import proportions_ztest

DATA = Path("data")
CLEAN = DATA / "cleaned"
OUT = DATA / "analysis"
OUT.mkdir(parents=True, exist_ok=True)

LAUNCH_DATE = pd.Timestamp("2026-09-28")

# --------------------------------------------------
# 1. Load data
# --------------------------------------------------
assignment = pd.read_csv(DATA / "experiment_assignment.csv")
orders = pd.read_csv(CLEAN / "delivered_orders.csv")
refunds = pd.read_csv(CLEAN / "refund_records.csv")
rider_costs = pd.read_csv(DATA / "cost_rider_by_hour.csv")

with open(DATA / "cost_sheet.json", "r") as f:
    costs = json.load(f)

# --------------------------------------------------
# 2. Validate and prepare assignment
# --------------------------------------------------
assert assignment["customer_id"].is_unique
assert assignment["assigned_at"].notna().all()
assert set(assignment["experiment_group"].unique()) == {
    "control", "free_delivery"
}

assignment["assigned_at"] = pd.to_datetime(
    assignment["assigned_at"], errors="raise"
)

# --------------------------------------------------
# 3. Parse order timestamps and filter post-assignment
# --------------------------------------------------
orders["created_at_ist"] = pd.to_datetime(
    orders["created_at_ist"], utc=True
).dt.tz_convert("Asia/Kolkata")

orders["order_date"] = (
    orders["created_at_ist"]
    .dt.tz_localize(None)
    .dt.normalize()
)

orders["hour"] = orders["created_at_ist"].dt.hour

# All customers were assigned on launch day.
# Use the assignment date as the eligibility threshold.
orders = orders.merge(
    assignment[["customer_id", "experiment_group", "assigned_at"]],
    on="customer_id",
    how="inner",
    validate="many_to_one"
)

orders = orders[
    orders["created_at_ist"] >= pd.to_datetime(
        orders["assigned_at"], utc=True
    ).dt.tz_convert("Asia/Kolkata")
].copy()

# --------------------------------------------------
# 4. Link refunds to original delivered orders
# --------------------------------------------------
refunds["original_order_id"] = (
    refunds["order_id"].astype(str)
    .str.replace(r"-R$", "", regex=True)
)

refunds_by_order = (
    refunds.groupby("original_order_id")["gmv"]
    .sum()
    .rename("refund_gmv")
)

orders = orders.merge(
    refunds_by_order,
    left_on="order_id",
    right_index=True,
    how="left",
    validate="one_to_one"
)

orders["refund_gmv"] = orders["refund_gmv"].fillna(0)

# --------------------------------------------------
# 5. Calculate order-level variable contribution
# --------------------------------------------------
rider_costs["hour"] = pd.to_numeric(rider_costs["hour"])
rider_cost_map = rider_costs.set_index("hour")[
    "rider_cost_per_order"
].to_dict()

orders["rider_cost"] = orders["hour"].map(rider_cost_map)

if orders["rider_cost"].isna().any():
    raise ValueError("Missing rider cost for an order hour.")

orders["net_revenue"] = (
    costs["gross_margin_on_goods"]
    * (
        orders["gmv"]
        - orders["discount"]
        + orders["refund_gmv"]
    )
    + orders["delivery_fee"]
)

orders["variable_contribution"] = (
    orders["net_revenue"]
    - orders["rider_cost"]
    - costs["packaging_cost_per_order"]
)

# --------------------------------------------------
# 6. Build customer-level table, retaining zero-order users
# --------------------------------------------------
user_metrics = (
    orders.groupby("customer_id")
    .agg(
        delivered_orders=("order_id", "nunique"),
        total_gmv=("gmv", "sum"),
        total_delivery_fees=("delivery_fee", "sum"),
        total_discounts=("discount", "sum"),
        variable_contribution=("variable_contribution", "sum"),
        night_orders=("hour", lambda x: x.between(0, 3).sum())
    )
)

users = assignment.merge(
    user_metrics,
    on="customer_id",
    how="left",
    validate="one_to_one"
)

numeric_cols = [
    "delivered_orders",
    "total_gmv",
    "total_delivery_fees",
    "total_discounts",
    "variable_contribution",
    "night_orders"
]

users[numeric_cols] = users[numeric_cols].fillna(0)
users["converted"] = users["delivered_orders"] > 0

# --------------------------------------------------
# 7. Group summaries
# --------------------------------------------------
summary = (
    users.groupby("experiment_group")
    .agg(
        assigned_users=("customer_id", "nunique"),
        converted_users=("converted", "sum"),
        total_orders=("delivered_orders", "sum"),
        total_gmv=("total_gmv", "sum"),
        total_delivery_fees=("total_delivery_fees", "sum"),
        total_discounts=("total_discounts", "sum"),
        total_variable_contribution=("variable_contribution", "sum"),
        total_night_orders=("night_orders", "sum")
    )
)

summary["conversion_rate"] = (
    summary["converted_users"] / summary["assigned_users"]
)

summary["orders_per_assigned_user"] = (
    summary["total_orders"] / summary["assigned_users"]
)

summary["aov"] = (
    summary["total_gmv"] / summary["total_orders"]
)

summary["variable_contribution_per_assigned_user"] = (
    summary["total_variable_contribution"]
    / summary["assigned_users"]
)

summary["variable_contribution_per_order"] = (
    summary["total_variable_contribution"]
    / summary["total_orders"]
)

summary["delivery_fee_per_order"] = (
    summary["total_delivery_fees"] / summary["total_orders"]
)

summary["night_order_share"] = (
    summary["total_night_orders"] / summary["total_orders"]
)

print("\nEXPERIMENT GROUP SUMMARY")
print(summary)

# --------------------------------------------------
# 8. Treatment lift
# --------------------------------------------------
control = summary.loc["control"]
treatment = summary.loc["free_delivery"]

def calculate_lift(treatment_value, control_value):
    if control_value == 0:
        return np.nan
    return (treatment_value / control_value - 1) * 100

print("\nTREATMENT LIFT (%)")
for metric in [
    "conversion_rate",
    "orders_per_assigned_user",
    "aov",
    "variable_contribution_per_assigned_user"
]:
    print(
        metric,
        calculate_lift(treatment[metric], control[metric])
    )

# --------------------------------------------------
# 9. Statistical tests and confidence intervals
# --------------------------------------------------
def mean_difference_test(treatment_values, control_values):
    treatment_values = np.asarray(treatment_values, dtype=float)
    control_values = np.asarray(control_values, dtype=float)

    t_stat, p_value = stats.ttest_ind(
        treatment_values,
        control_values,
        equal_var=False,
        nan_policy="omit"
    )

    n_t = len(treatment_values)
    n_c = len(control_values)

    mean_diff = treatment_values.mean() - control_values.mean()
    var_t = treatment_values.var(ddof=1)
    var_c = control_values.var(ddof=1)

    se = np.sqrt(var_t / n_t + var_c / n_c)

    df_num = (var_t / n_t + var_c / n_c) ** 2
    df_den = (
        (var_t / n_t) ** 2 / (n_t - 1)
        + (var_c / n_c) ** 2 / (n_c - 1)
    )
    degrees_freedom = df_num / df_den

    critical = stats.t.ppf(0.975, degrees_freedom)

    return {
        "treatment_mean": treatment_values.mean(),
        "control_mean": control_values.mean(),
        "difference": mean_diff,
        "ci_lower": mean_diff - critical * se,
        "ci_upper": mean_diff + critical * se,
        "p_value": p_value
    }

treatment_users = users[
    users["experiment_group"] == "free_delivery"
]
control_users = users[
    users["experiment_group"] == "control"
]

print("\nCUSTOMER-LEVEL STATISTICAL TESTS")

for metric in [
    "converted",
    "delivered_orders",
    "variable_contribution"
]:
    result = mean_difference_test(
        treatment_users[metric].astype(float),
        control_users[metric].astype(float)
    )
    print(f"\n{metric}")
    print(result)

# Conversion-specific two-proportion z-test
counts = [
    int(treatment["converted_users"]),
    int(control["converted_users"])
]
nobs = [
    int(treatment["assigned_users"]),
    int(control["assigned_users"])
]

z_stat, conversion_p = proportions_ztest(
    counts, nobs, alternative="two-sided"
)

p_t = counts[0] / nobs[0]
p_c = counts[1] / nobs[1]
difference = p_t - p_c

se = np.sqrt(
    p_t * (1 - p_t) / nobs[0]
    + p_c * (1 - p_c) / nobs[1]
)

print("\nCONVERSION TWO-PROPORTION TEST")
print({
    "treatment_conversion": p_t,
    "control_conversion": p_c,
    "difference_percentage_points": difference * 100,
    "ci_lower_percentage_points": (difference - 1.96 * se) * 100,
    "ci_upper_percentage_points": (difference + 1.96 * se) * 100,
    "z_statistic": z_stat,
    "p_value": conversion_p
})

# Order-level AOV comparison
order_aov_test = mean_difference_test(
    orders.loc[
        orders["experiment_group"] == "free_delivery", "gmv"
    ],
    orders.loc[
        orders["experiment_group"] == "control", "gmv"
    ]
)

print("\nORDER-LEVEL AOV TEST")
print(order_aov_test)

# --------------------------------------------------
# 10. Weekly novelty analysis
# --------------------------------------------------
orders["week"] = (
    orders["created_at_ist"]
    .dt.tz_localize(None)
    .dt.to_period("W")
    .astype(str)
)

weekly = (
    orders.groupby(["week", "experiment_group"])
    .agg(
        orders=("order_id", "nunique"),
        active_customers=("customer_id", "nunique"),
        gmv=("gmv", "sum"),
        variable_contribution=("variable_contribution", "sum")
    )
    .reset_index()
)

group_sizes = assignment.groupby(
    "experiment_group"
)["customer_id"].nunique()

weekly["assigned_users"] = weekly["experiment_group"].map(
    group_sizes
)

weekly["orders_per_assigned_user"] = (
    weekly["orders"] / weekly["assigned_users"]
)

weekly["weekly_conversion"] = (
    weekly["active_customers"] / weekly["assigned_users"]
)

weekly["aov"] = weekly["gmv"] / weekly["orders"]

weekly["variable_contribution_per_assigned_user"] = (
    weekly["variable_contribution"] / weekly["assigned_users"]
)

print("\nWEEKLY EXPERIMENT RESULTS")
print(weekly.to_string(index=False))

# --------------------------------------------------
# 11. Delivery-fee treatment compliance diagnostic
# --------------------------------------------------
print("\nDELIVERY FEE DIAGNOSTIC")
print(
    orders.groupby("experiment_group")
    .agg(
        orders=("order_id", "nunique"),
        mean_delivery_fee=("delivery_fee", "mean"),
        zero_delivery_fee_share=(
            "delivery_fee", lambda x: (x == 0).mean() * 100
        )
    )
)

# --------------------------------------------------
# 12. Save reproducible outputs
# --------------------------------------------------
summary.to_csv(OUT / "experiment_group_summary.csv")
users.to_csv(OUT / "experiment_customer_metrics.csv", index=False)
weekly.to_csv(OUT / "experiment_weekly_results.csv", index=False)

print("\nEXPERIMENT ANALYSIS COMPLETED")
print("Outputs saved to:", OUT.resolve())
