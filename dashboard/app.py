
from pathlib import Path
import pandas as pd
import numpy as np
import streamlit as st
import plotly.express as px

# ============================================================
# ZIPPTO NIGHT OWL ANALYTICS DASHBOARD
# Project folders:
# Data/cleaned/
# Data/analysis/
# Data/cost_rider_by_hour.csv
# Data/customers.csv
# dashboard/app.py
# ============================================================

st.set_page_config(
    page_title="Zippto | Night Owl Analytics",
    page_icon="🌙",
    layout="wide",
)

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "Data"
CLEAN = DATA / "cleaned"
ANALYSIS = DATA / "analysis"
LAUNCH = pd.Timestamp("2026-09-28", tz="Asia/Kolkata")

# -------------------- Helpers -------------------------------

@st.cache_data
def read_csv(path):
    return pd.read_csv(path)

def load_csv(folder, filename, required=True):
    path = folder / filename
    if not path.exists():
        if required:
            st.error(f"File not found: {path}")
            st.stop()
        return None
    return read_csv(path)

def find_column(df, candidates):
    lookup = {str(c).lower().strip(): c for c in df.columns}
    for candidate in candidates:
        if candidate.lower() in lookup:
            return lookup[candidate.lower()]
    return None

def money(value):
    return f"₹{value:,.2f}"

def safe_rate(numerator, denominator):
    return numerator / denominator if denominator else np.nan

def format_pct(value):
    return "—" if pd.isna(value) else f"{value:.1%}"

# -------------------- Load files ----------------------------

orders = load_csv(CLEAN, "delivered_orders.csv")
experiment_users = load_csv(ANALYSIS, "experiment_customer_metrics.csv")
refunds = load_csv(ANALYSIS, "refunds_linked.csv")
store_costs = load_csv(ANALYSIS, "store_night_cost_audit.csv")
rider_costs = load_csv(DATA, "cost_rider_by_hour.csv")
customers = load_csv(DATA, "customers.csv")

# -------------------- Validate columns ---------------------

required_order_cols = [
    "order_id", "customer_id", "store_id", "city",
    "gmv", "discount", "delivery_fee",
    "created_at_ist", "delivered_minutes", "promised_minutes"
]

missing = [c for c in required_order_cols if c not in orders.columns]
if missing:
    st.error(f"Missing columns in delivered_orders.csv: {missing}")
    st.stop()

# -------------------- Prepare orders ------------------------

orders["customer_id"] = orders["customer_id"].astype(str)
orders["store_id"] = orders["store_id"].astype(str)
orders["order_id"] = orders["order_id"].astype(str)

orders["created_at_ist"] = pd.to_datetime(
    orders["created_at_ist"], errors="coerce", utc=True
).dt.tz_convert("Asia/Kolkata")

orders = orders.dropna(subset=["created_at_ist"]).copy()
orders = orders[orders["created_at_ist"] >= LAUNCH].copy()

for col in ["gmv", "discount", "delivery_fee",
            "delivered_minutes", "promised_minutes"]:
    orders[col] = pd.to_numeric(orders[col], errors="coerce")

orders["discount"] = orders["discount"].fillna(0)
orders["delivery_fee"] = orders["delivery_fee"].fillna(0)

orders["hour"] = orders["created_at_ist"].dt.hour
orders["order_date"] = (
    orders["created_at_ist"].dt.tz_localize(None).dt.normalize()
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

orders["week_start"] = (
    orders["created_at_ist"]
    .dt.tz_localize(None)
    .dt.to_period("W-SUN")
    .dt.start_time
)
orders["week"] = orders["week_start"].dt.strftime("%Y-%m-%d")

# -------------------- Experiment assignment -----------------

experiment_users["customer_id"] = (
    experiment_users["customer_id"].astype(str)
)

group_col = find_column(
    experiment_users,
    ["experiment_group"]
)

if group_col is None:
    st.error("experiment_customer_metrics.csv needs experiment_group.")
    st.stop()

# Use customer table to attach city to assigned users.
customers["customer_id"] = customers["customer_id"].astype(str)

customer_city_col = find_column(customers, ["city"])
if customer_city_col is None:
    st.error("customers.csv needs a city column.")
    st.stop()

assignment = experiment_users[["customer_id", group_col]].drop_duplicates(
    "customer_id"
).merge(
    customers[["customer_id", customer_city_col]].drop_duplicates("customer_id"),
    on="customer_id",
    how="left",
)

assignment = assignment.rename(columns={
    group_col: "experiment_group",
    customer_city_col: "city",
})

orders = orders.merge(
    assignment[["customer_id", "experiment_group"]],
    on="customer_id",
    how="left",
    validate="many_to_one",
)

# -------------------- Refund attribution --------------------

refund_order_col = find_column(
    refunds, ["original_order_id", "order_id"]
)
refund_amount_col = find_column(
    refunds, ["refund_gmv", "refund_amount", "gmv", "refund_value"]
)

orders["refund_gmv"] = 0.0

if refund_order_col and refund_amount_col:
    refund_data = refunds.copy()
    refund_data[refund_order_col] = (
        refund_data[refund_order_col].astype(str)
    )
    refund_data[refund_amount_col] = pd.to_numeric(
        refund_data[refund_amount_col], errors="coerce"
    ).fillna(0)

    # If original_order_id is unavailable, remove the -R suffix.
    if refund_order_col.lower() == "order_id":
        refund_data["original_order_id"] = (
            refund_data[refund_order_col].str.replace(
                r"-R$", "", regex=True
            )
        )
        refund_key = "original_order_id"
    else:
        refund_key = refund_order_col

    refund_data["refund_gmv"] = -refund_data[
        refund_amount_col
    ].abs()

    refund_totals = refund_data.groupby(
        refund_key, as_index=False
    )["refund_gmv"].sum()

    orders = orders.merge(
        refund_totals,
        left_on="order_id",
        right_on=refund_key,
        how="left",
        suffixes=("", "_linked"),
    )

    if "refund_gmv_linked" in orders.columns:
        orders["refund_gmv"] = (
            orders["refund_gmv_linked"].fillna(0)
        )
        orders.drop(columns=["refund_gmv_linked"], inplace=True)

    if refund_key in orders.columns and refund_key != "order_id":
        orders.drop(columns=[refund_key], inplace=True)

# -------------------- Rider cost ----------------------------

rider_hour_col = find_column(rider_costs, ["hour"])
rider_amount_col = find_column(
    rider_costs,
    ["rider_cost_per_order", "cost_per_order", "rider_cost"]
)

if rider_hour_col is None or rider_amount_col is None:
    st.error(
        "Could not identify hour and rider cost columns in "
        "Data/cost_rider_by_hour.csv. Please check its column names."
    )
    st.stop()

rider_costs[rider_hour_col] = pd.to_numeric(
    rider_costs[rider_hour_col], errors="coerce"
)
rider_costs[rider_amount_col] = pd.to_numeric(
    rider_costs[rider_amount_col], errors="coerce"
)

rider_map = rider_costs.set_index(rider_hour_col)[
    rider_amount_col
].to_dict()

orders["rider_cost"] = orders["hour"].map(rider_map)

if orders["rider_cost"].isna().any():
    st.error("Some order hours have no matching rider cost.")
    st.stop()

# -------------------- Variable contribution ----------------

orders["packaging_cost"] = 7.0

orders["contribution_before_store_cost"] = (
    0.22 * (
        orders["gmv"]
        - orders["discount"]
        + orders["refund_gmv"]
    )
    + orders["delivery_fee"]
    - orders["rider_cost"]
    - orders["packaging_cost"]
)

# -------------------- Store-night cost data -----------------

store_costs = store_costs.copy()

store_city_col = find_column(store_costs, ["city"])
store_id_col = find_column(store_costs, ["store_id"])
store_date_col = find_column(
    store_costs, ["order_date", "date", "night_date"]
)
store_amount_col = find_column(
    store_costs, ["store_night_cost", "night_store_cost"]
)

if not all([store_city_col, store_id_col, store_date_col, store_amount_col]):
    st.error(
        "Could not identify city, store_id, order_date and "
        "store_night_cost in store_night_cost_audit.csv."
    )
    st.stop()

store_costs[store_date_col] = pd.to_datetime(
    store_costs[store_date_col], errors="coerce"
).dt.normalize()

store_costs[store_amount_col] = pd.to_numeric(
    store_costs[store_amount_col], errors="coerce"
).fillna(0)

store_costs = store_costs.rename(columns={
    store_city_col: "city",
    store_id_col: "store_id",
    store_date_col: "order_date",
    store_amount_col: "store_night_cost",
})

store_costs["store_id"] = store_costs["store_id"].astype(str)

# One cost per store-night. Avoid duplicating a store-night.
store_costs = store_costs.drop_duplicates(
    ["store_id", "order_date"]
)

# -------------------- Sidebar filters -----------------------

st.title("🌙 Zippto Night Owl Analytics")
st.caption(
    "Midnight–4 AM delivery performance | "
    "Post-launch analysis from 28 September 2026"
)

cities = sorted(orders["city"].dropna().unique())
hour_bands = [
    "Night 00-03", "Early 04-05",
    "Day 06-21", "Late 22-23"
]
weeks = sorted(orders["week"].dropna().unique())
groups = sorted(assignment["experiment_group"].dropna().unique())

st.sidebar.header("Dashboard filters")

selected_cities = st.sidebar.multiselect(
    "City", cities, default=cities
)
selected_hours = st.sidebar.multiselect(
    "Hour band", hour_bands, default=hour_bands
)
selected_weeks = st.sidebar.multiselect(
    "Week", weeks, default=weeks
)
selected_groups = st.sidebar.multiselect(
    "Experiment group", groups, default=groups
)

filtered = orders[
    orders["city"].isin(selected_cities)
    & orders["hour_band"].isin(selected_hours)
    & orders["week"].isin(selected_weeks)
    & orders["experiment_group"].isin(selected_groups)
].copy()

if filtered.empty:
    st.warning("No orders match the selected filters.")
    st.stop()

# -------------------- Dynamic store overhead ----------------

# Include overhead only when the selected hour bands include night.
if "Night 00-03" in selected_hours:
    selected_dates = filtered["order_date"].dropna().unique()
    selected_store_costs = store_costs[
        store_costs["city"].isin(selected_cities)
        & store_costs["order_date"].isin(selected_dates)
    ].copy()
else:
    selected_store_costs = store_costs.iloc[0:0].copy()

total_fixed_store_cost = selected_store_costs[
    "store_night_cost"
].sum()

# Selected night orders are used as denominator for fully-loaded
# contribution per night order. Fixed costs remain charged for
# zero-order store-nights in the selected city/date range.
night_orders_filtered = filtered[filtered["is_night"]].copy()

# Allocate the selected store-night overhead across selected
# night orders for a per-order view only.
night_order_count = len(night_orders_filtered)

# -------------------- Executive overview --------------------

st.subheader("Executive overview")

total_orders = len(filtered)
total_gmv = filtered["gmv"].sum()
aov = filtered["gmv"].mean()
night_count = int(filtered["is_night"].sum())
night_share = safe_rate(night_count, total_orders)

valid = (
    filtered["delivered_minutes"].notna()
    & filtered["promised_minutes"].notna()
)

on_time_rate = (
    (
        filtered.loc[valid, "delivered_minutes"]
        <= filtered.loc[valid, "promised_minutes"]
    ).mean()
    if valid.any() else np.nan
)

night_customer_orders = (
    filtered[filtered["is_night"]]
    .groupby("customer_id").size()
)
night_repeat_rate = safe_rate(
    int((night_customer_orders >= 2).sum()),
    len(night_customer_orders)
)

k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric("Delivered orders", f"{total_orders:,}")
k2.metric("Delivered GMV", money(total_gmv))
k3.metric("AOV", money(aov))
k4.metric("Night order share", format_pct(night_share))
k5.metric("On-time rate", format_pct(on_time_rate))
k6.metric("Night repeat rate", format_pct(night_repeat_rate))

st.caption(
    "All order-level KPIs respond to the selected filters. "
    "AOV uses delivered GMV before refunds."
)

# -------------------- Demand charts -------------------------

left, right = st.columns(2)

with left:
    st.subheader("Orders by hour band")
    hour_data = (
        filtered.groupby("hour_band")
        .size()
        .reindex(hour_bands, fill_value=0)
        .rename("orders")
        .reset_index()
    )
    fig = px.bar(
        hour_data,
        x="hour_band",
        y="orders",
        labels={"hour_band": "Hour band", "orders": "Orders"},
    )
    st.plotly_chart(fig, use_container_width=True)

with right:
    st.subheader("Delivered GMV by city")
    city_data = filtered.groupby("city", as_index=False).agg(
        delivered_gmv=("gmv", "sum")
    )
    fig = px.bar(
        city_data,
        x="city",
        y="delivered_gmv",
        labels={"city": "City", "delivered_gmv": "GMV (₹)"},
    )
    st.plotly_chart(fig, use_container_width=True)

# -------------------- Night versus day ----------------------

st.subheader("Night versus day performance")

day_night = filtered.groupby("is_night").agg(
    orders=("order_id", "count"),
    gmv=("gmv", "sum"),
    aov=("gmv", "mean"),
    customers=("customer_id", "nunique"),
).reset_index()

day_night["period"] = day_night["is_night"].map({
    False: "Day",
    True: "Night"
})

valid_orders = filtered[valid].copy()
valid_orders["on_time"] = (
    valid_orders["delivered_minutes"]
    <= valid_orders["promised_minutes"]
)

ontime_rates = valid_orders.groupby("is_night")[
    "on_time"
].mean().to_dict()

day_night["on_time_rate"] = day_night["is_night"].map(
    ontime_rates
)

day_night["order_share"] = (
    day_night["orders"] / day_night["orders"].sum()
)

st.dataframe(
    day_night[[
        "period", "orders", "gmv", "aov",
        "customers", "on_time_rate", "order_share"
    ]].rename(columns={
        "period": "Period",
        "orders": "Orders",
        "gmv": "Delivered GMV",
        "aov": "AOV",
        "customers": "Customers",
        "on_time_rate": "On-time rate",
        "order_share": "Order share",
    }).style.format({
        "Delivered GMV": "₹{:,.2f}",
        "AOV": "₹{:,.2f}",
        "On-time rate": "{:.1%}",
        "Order share": "{:.1%}",
    }),
    use_container_width=True,
    hide_index=True,
)

# -------------------- Dynamic contribution -----------------

st.subheader("Contribution economics")

st.caption(
    "Variable contribution = 22% × (GMV − discount + refund GMV) "
    "+ delivery fee − rider cost − ₹7 packaging."
)

# Hour-band and city contribution before fixed store overhead.
cm_city = filtered.groupby(
    ["city", "hour_band"], as_index=False
).agg(
    orders=("order_id", "count"),
    contribution_before_store_cost=(
        "contribution_before_store_cost", "sum"
    ),
)

cm_city["contribution_per_order"] = (
    cm_city["contribution_before_store_cost"]
    / cm_city["orders"]
)

cm_left, cm_right = st.columns(2)

with cm_left:
    st.markdown("**Variable contribution per order by city and hour band**")
    fig = px.bar(
        cm_city,
        x="city",
        y="contribution_per_order",
        color="hour_band",
        barmode="group",
        labels={
            "city": "City",
            "contribution_per_order": "Contribution per order (₹)",
            "hour_band": "Hour band",
        },
    )
    fig.add_hline(y=0, line_dash="dash")
    st.plotly_chart(fig, use_container_width=True)

with cm_right:
    st.markdown("**Fully loaded night contribution per order by city**")
    night_city_orders = night_orders_filtered.groupby(
        "city", as_index=False
    ).agg(
        orders=("order_id", "count"),
        variable_contribution=(
            "contribution_before_store_cost", "sum"
        ),
    )

    night_city_cost = selected_store_costs.groupby(
        "city", as_index=False
    ).agg(
        fixed_store_cost=("store_night_cost", "sum")
    )

    night_city = night_city_orders.merge(
        night_city_cost, on="city", how="left"
    )
    night_city["fixed_store_cost"] = (
        night_city["fixed_store_cost"].fillna(0)
    )
    night_city["total_contribution"] = (
        night_city["variable_contribution"]
        - night_city["fixed_store_cost"]
    )
    night_city["contribution_per_order"] = (
        night_city["total_contribution"] / night_city["orders"]
    )

    if not night_city.empty:
        fig = px.bar(
            night_city,
            x="city",
            y="contribution_per_order",
            labels={
                "city": "City",
                "contribution_per_order": "Fully loaded CM/order (₹)",
            },
        )
        fig.add_hline(y=0, line_dash="dash")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Select the Night 00-03 hour band to view night contribution.")

# Fully loaded day/night table.
cm_summary = filtered.groupby("is_night").agg(
    orders=("order_id", "count"),
    variable_contribution=(
        "contribution_before_store_cost", "sum"
    ),
).reset_index()

cm_summary["period"] = cm_summary["is_night"].map({
    False: "Day",
    True: "Night"
})
cm_summary["fixed_store_cost"] = 0.0

if "Night 00-03" in selected_hours:
    night_cost_total = selected_store_costs["store_night_cost"].sum()
    cm_summary.loc[
        cm_summary["is_night"], "fixed_store_cost"
    ] = night_cost_total

cm_summary["total_contribution"] = (
    cm_summary["variable_contribution"]
    - cm_summary["fixed_store_cost"]
)
cm_summary["contribution_per_order"] = (
    cm_summary["total_contribution"] / cm_summary["orders"]
)

st.markdown("**Fully loaded contribution: day versus night**")
st.dataframe(
    cm_summary[[
        "period", "orders", "variable_contribution",
        "fixed_store_cost", "total_contribution",
        "contribution_per_order"
    ]].rename(columns={
        "period": "Period",
        "orders": "Orders",
        "variable_contribution": "Variable contribution",
        "fixed_store_cost": "Night store cost",
        "total_contribution": "Contribution after store cost",
        "contribution_per_order": "Contribution per order",
    }).style.format({
        "Variable contribution": "₹{:,.2f}",
        "Night store cost": "₹{:,.2f}",
        "Contribution after store cost": "₹{:,.2f}",
        "Contribution per order": "₹{:,.2f}",
    }),
    use_container_width=True,
    hide_index=True,
)

st.metric("Selected-period night store overhead", money(total_fixed_store_cost))

# -------------------- Dynamic experiment -------------------

st.subheader("Free-delivery experiment")

# Keep every assigned user in the denominator, including
# customers with zero orders.
eligible_assignment = assignment[
    assignment["city"].isin(selected_cities)
    & assignment["experiment_group"].isin(selected_groups)
].copy()

selected_experiment_orders = orders[
    orders["city"].isin(selected_cities)
    & orders["hour_band"].isin(selected_hours)
    & orders["week"].isin(selected_weeks)
    & orders["experiment_group"].isin(selected_groups)
].copy()

assigned_counts = eligible_assignment.groupby(
    "experiment_group"
)["customer_id"].nunique()

# For selected filters, count each assigned customer's orders.
orders_per_customer = selected_experiment_orders.groupby(
    ["experiment_group", "customer_id"]
).size().rename("orders").reset_index()

exp_rows = []

for group in selected_groups:
    users = int(assigned_counts.get(group, 0))
    group_orders = selected_experiment_orders[
        selected_experiment_orders["experiment_group"] == group
    ]

    night_group = group_orders[group_orders["is_night"]]
    night_customer_count = night_group["customer_id"].nunique()
    converted = group_orders["customer_id"].nunique()

    exp_rows.append({
        "experiment_group": group,
        "assigned_users": users,
        "converted_users": converted,
        "total_orders": len(group_orders),
        "night_orders": len(night_group),
        "orders_per_assigned_user": safe_rate(len(group_orders), users),
        "night_orders_per_assigned_user": safe_rate(
            len(night_group), users
        ),
        "conversion_rate": safe_rate(converted, users),
        "night_customer_conversion": safe_rate(
            night_customer_count, users
        ),
        "aov": group_orders["gmv"].mean(),
        "variable_contribution_per_assigned_user": safe_rate(
            group_orders["contribution_before_store_cost"].sum(),
            users,
        ),
    })

exp_view = pd.DataFrame(exp_rows)

if not exp_view.empty:
    exp_left, exp_right = st.columns(2)

    with exp_left:
        st.markdown("**Night orders per assigned user**")
        fig = px.bar(
            exp_view,
            x="experiment_group",
            y="night_orders_per_assigned_user",
            text_auto=".3f",
        )
        st.plotly_chart(fig, use_container_width=True)

    with exp_right:
        st.markdown("**Night customer conversion**")
        fig = px.bar(
            exp_view,
            x="experiment_group",
            y="night_customer_conversion",
            text_auto=".1%",
        )
        st.plotly_chart(fig, use_container_width=True)

    st.markdown("**Experiment metrics for selected filters**")
    st.dataframe(
        exp_view.style.format({
            "orders_per_assigned_user": "{:.3f}",
            "night_orders_per_assigned_user": "{:.3f}",
            "conversion_rate": "{:.1%}",
            "night_customer_conversion": "{:.1%}",
            "aov": "₹{:,.2f}",
            "variable_contribution_per_assigned_user": "₹{:,.2f}",
        }),
        use_container_width=True,
        hide_index=True,
    )

# -------------------- Weekly experiment lift ---------------

st.markdown("**Weekly night-order frequency lift**")

weekly_rows = []

for week in selected_weeks:
    weekly_orders = orders[
        orders["week"].eq(week)
        & orders["city"].isin(selected_cities)
        & orders["hour_band"].isin(selected_hours)
        & orders["is_night"]
    ]

    for group in selected_groups:
        group_users = assignment[
            assignment["city"].isin(selected_cities)
            & assignment["experiment_group"].eq(group)
        ]["customer_id"].nunique()

        group_night_orders = len(
            weekly_orders[
                weekly_orders["experiment_group"].eq(group)
            ]
        )

        weekly_rows.append({
            "week": week,
            "experiment_group": group,
            "night_orders_per_assigned_user": safe_rate(
                group_night_orders, group_users
            ),
        })

weekly_data = pd.DataFrame(weekly_rows)

if len(selected_groups) == 2 and not weekly_data.empty:
    weekly_pivot = weekly_data.pivot(
        index="week",
        columns="experiment_group",
        values="night_orders_per_assigned_user",
    ).reset_index()

    if "control" in weekly_pivot.columns and "free_delivery" in weekly_pivot.columns:
        weekly_pivot["lift_percent"] = (
            (
                weekly_pivot["free_delivery"]
                / weekly_pivot["control"]
            ) - 1
        ) * 100

        fig = px.line(
            weekly_pivot,
            x="week",
            y="lift_percent",
            markers=True,
            labels={
                "week": "Week",
                "lift_percent": "Night order frequency lift (%)",
            },
        )
        fig.add_hline(y=0, line_dash="dash")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Both control and free_delivery groups are needed.")
else:
    st.info("Select both experiment groups to compare weekly lift.")

# -------------------- Refund performance --------------------

st.subheader("Refund performance")

refund_summary = filtered.groupby("is_night").agg(
    delivered_gmv=("gmv", "sum"),
    refund_gmv=("refund_gmv", "sum"),
).reset_index()

refund_summary["period"] = refund_summary["is_night"].map({
    False: "Day",
    True: "Night"
})
refund_summary["refund_rate"] = (
    refund_summary["refund_gmv"].abs()
    / refund_summary["delivered_gmv"]
)

st.dataframe(
    refund_summary[[
        "period", "delivered_gmv", "refund_gmv", "refund_rate"
    ]].rename(columns={
        "period": "Period",
        "delivered_gmv": "Delivered GMV",
        "refund_gmv": "Refunded GMV",
        "refund_rate": "Refund rate",
    }).style.format({
        "Delivered GMV": "₹{:,.2f}",
        "Refunded GMV": "₹{:,.2f}",
        "Refund rate": "{:.2%}",
    }),
    use_container_width=True,
    hide_index=True,
)

# -------------------- Methodology ---------------------------

with st.expander("Data quality, definitions and methodology"):
    st.markdown("""
    - Population: cleaned delivered orders since 28 September 2026.
    - Night: orders placed from 00:00 through 03:59 IST.
    - Early: 04:00–05:59 IST.
    - Day: 06:00–21:59 IST.
    - Late: 22:00–23:59 IST.
    - AOV uses delivered GMV before refunds.
    - Refunds are attributed to their original delivered orders.
    - Variable contribution:
      22% × (GMV − discount + refund GMV) + delivery fee
      − rider cost − ₹7 packaging.
    - Fixed night-store overhead is ₹2,300 per night-enabled
      store per calendar night, including zero-order store-nights.
    - Experiment metrics use assigned users as the denominator,
      including assigned users who placed no orders.
    - Experiment variable contribution is before fixed night-store overhead.
    - Filtering the week changes the order numerator, not the original
      assigned-user cohort denominator.
    """)

st.caption("Zippto Night Owl Analytics | Internal case-study analysis")
