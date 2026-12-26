from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st


# ============================================================
# ZIPPTO NIGHT OWL - PUBLIC AGGREGATED DASHBOARD
# Uses aggregated data only. No individual customer/order data.
# ============================================================

st.set_page_config(
    page_title="Zippto | Night Owl Analytics",
    page_icon="🌙",
    layout="wide",
)

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "public_data"

HOUR_BANDS = [
    "Night 00-03",
    "Early 04-05",
    "Day 06-21",
    "Late 22-23",
]

NIGHT_BAND = "Night 00-03"


@st.cache_data
def load_data(filename):
    path = DATA / filename
    if not path.exists():
        st.error(f"Missing deployment data file: {path}")
        st.stop()
    return pd.read_csv(path)


orders = load_data("dashboard_metrics.csv")
assignment = load_data("assignment_metrics.csv")
repeat = load_data("repeat_metrics.csv")
store_costs = load_data("store_cost_metrics.csv")


# -------------------- Prepare data --------------------------

for df in [orders, assignment, repeat, store_costs]:
    if "city" in df.columns:
        df["city"] = df["city"].astype(str)

orders["week"] = orders["week"].astype(str)
store_costs["week"] = store_costs["week"].astype(str)

numeric_columns = [
    "orders", "gmv", "discount", "delivery_fee",
    "refund_gmv", "rider_cost", "contribution",
    "valid_deliveries", "on_time_orders",
]

for col in numeric_columns:
    if col in orders.columns:
        orders[col] = pd.to_numeric(
            orders[col], errors="coerce"
        ).fillna(0)

store_costs["store_night_cost"] = pd.to_numeric(
    store_costs["store_night_cost"], errors="coerce"
).fillna(0)

assignment["assigned_users"] = pd.to_numeric(
    assignment["assigned_users"], errors="coerce"
).fillna(0)

repeat["night_customers"] = pd.to_numeric(
    repeat["night_customers"], errors="coerce"
).fillna(0)

repeat["repeat_customers"] = pd.to_numeric(
    repeat["repeat_customers"], errors="coerce"
).fillna(0)

repeat["repeat_rate"] = pd.to_numeric(
    repeat["repeat_rate"], errors="coerce"
)


# -------------------- Sidebar filters -----------------------

st.title("🌙 Zippto Night Owl Analytics")
st.caption(
    "Midnight–4 AM delivery performance | "
    "Post-launch analysis from 28 September 2026"
)

cities = sorted(orders["city"].dropna().unique())
weeks = sorted(orders["week"].dropna().unique())
groups = sorted(
    orders["experiment_group"].dropna().unique()
)

selected_cities = st.sidebar.multiselect(
    "City", cities, default=cities
)

selected_hours = st.sidebar.multiselect(
    "Hour band", HOUR_BANDS, default=HOUR_BANDS
)

selected_weeks = st.sidebar.multiselect(
    "Week", weeks, default=weeks
)

selected_groups = st.sidebar.multiselect(
    "Experiment group", groups, default=groups
)

if not selected_cities or not selected_hours or not selected_weeks or not selected_groups:
    st.info("Select at least one city, hour band, week and experiment group.")
    st.stop()


filtered = orders[
    orders["city"].isin(selected_cities)
    & orders["hour_band"].isin(selected_hours)
    & orders["week"].isin(selected_weeks)
    & orders["experiment_group"].isin(selected_groups)
].copy()

if filtered.empty:
    st.warning("No orders match the selected filters.")
    st.stop()

filtered["is_night"] = filtered["hour_band"].eq(NIGHT_BAND)


# -------------------- Executive overview --------------------

st.subheader("Executive overview")

total_orders = filtered["orders"].sum()
total_gmv = filtered["gmv"].sum()

aov = (
    total_gmv / total_orders
    if total_orders else np.nan
)

night_count = filtered.loc[
    filtered["is_night"], "orders"
].sum()

night_share = (
    night_count / total_orders
    if total_orders else np.nan
)

valid_count = filtered["valid_deliveries"].sum()
on_time_count = filtered["on_time_orders"].sum()

on_time_rate = (
    on_time_count / valid_count
    if valid_count else np.nan
)

# Repeat rate is an overall post-launch metric.
# It is not recalculated for selected weeks/hour bands because
# customer-level records are intentionally not published.
repeat_filtered = repeat[
    repeat["city"].isin(selected_cities)
    & repeat["experiment_group"].isin(selected_groups)
]

repeat_customers = repeat_filtered["repeat_customers"].sum()
night_customers = repeat_filtered["night_customers"].sum()

repeat_rate = (
    repeat_customers / night_customers
    if night_customers else np.nan
)

k1, k2, k3, k4, k5, k6 = st.columns(6)

k1.metric("Delivered orders", f"{total_orders:,.0f}")
k2.metric("Delivered GMV", f"₹{total_gmv:,.2f}")
k3.metric("AOV", f"₹{aov:,.2f}" if pd.notna(aov) else "—")
k4.metric(
    "Night order share",
    f"{night_share:.1%}" if pd.notna(night_share) else "—",
)
k5.metric(
    "On-time rate",
    f"{on_time_rate:.1%}" if pd.notna(on_time_rate) else "—",
)
k6.metric(
    "Night repeat rate",
    f"{repeat_rate:.1%}" if pd.notna(repeat_rate) else "—",
)

st.caption(
    "Repeat rate represents the full post-launch period for the "
    "selected cities and experiment groups. It does not change "
    "with week or hour-band filters. Other KPIs respond to filters."
)


# -------------------- Demand charts -------------------------

left, right = st.columns(2)

with left:
    st.subheader("Orders by hour band")

    hour_data = (
        filtered.groupby("hour_band")["orders"]
        .sum()
        .reindex(HOUR_BANDS, fill_value=0)
        .rename("orders")
        .reset_index()
    )

    fig = px.bar(
        hour_data,
        x="hour_band",
        y="orders",
        labels={
            "hour_band": "Hour band",
            "orders": "Orders",
        },
    )
    st.plotly_chart(fig, use_container_width=True)

with right:
    st.subheader("Delivered GMV by city")

    city_data = filtered.groupby(
        "city", as_index=False
    )["gmv"].sum()

    fig = px.bar(
        city_data,
        x="city",
        y="gmv",
        labels={
            "city": "City",
            "gmv": "Delivered GMV (₹)",
        },
    )
    st.plotly_chart(fig, use_container_width=True)


# -------------------- Night versus day ----------------------

st.subheader("Night versus day performance")

day_night = filtered.groupby("is_night").agg(
    orders=("orders", "sum"),
    gmv=("gmv", "sum"),
    valid_deliveries=("valid_deliveries", "sum"),
    on_time_orders=("on_time_orders", "sum"),
).reset_index()

day_night["period"] = day_night["is_night"].map({
    False: "Day",
    True: "Night",
})

day_night["aov"] = (
    day_night["gmv"] / day_night["orders"]
)

day_night["on_time_rate"] = (
    day_night["on_time_orders"]
    / day_night["valid_deliveries"].replace(0, np.nan)
)

day_night["order_share"] = (
    day_night["orders"] / day_night["orders"].sum()
)

st.dataframe(
    day_night[[
        "period", "orders", "gmv", "aov",
        "on_time_rate", "order_share",
    ]].rename(columns={
        "period": "Period",
        "orders": "Orders",
        "gmv": "Delivered GMV",
        "aov": "AOV",
        "on_time_rate": "On-time rate",
        "order_share": "Order share",
    }).style.format({
        "Orders": "{:,.0f}",
        "Delivered GMV": "₹{:,.2f}",
        "AOV": "₹{:,.2f}",
        "On-time rate": "{:.1%}",
        "Order share": "{:.1%}",
    }),
    use_container_width=True,
    hide_index=True,
)


# -------------------- Contribution economics ---------------

st.subheader("Contribution economics")

st.caption(
    "Variable contribution = 22% × (GMV − discount + refund GMV) "
    "+ delivery fee − rider cost − ₹7 packaging."
)

cm_city = filtered.groupby(
    ["city", "hour_band"], as_index=False
).agg(
    orders=("orders", "sum"),
    contribution=("contribution", "sum"),
)

cm_city["contribution_per_order"] = (
    cm_city["contribution"]
    / cm_city["orders"].replace(0, np.nan)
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
            "contribution_per_order": "Variable CM/order (₹)",
            "hour_band": "Hour band",
        },
    )

    fig.add_hline(y=0, line_dash="dash")
    st.plotly_chart(fig, use_container_width=True)


# Store costs are grouped by city and week and include
# store-nights with zero orders.
if NIGHT_BAND in selected_hours:
    selected_store_costs = store_costs[
        store_costs["city"].isin(selected_cities)
        & store_costs["week"].isin(selected_weeks)
    ].copy()
else:
    selected_store_costs = store_costs.iloc[0:0].copy()

total_fixed_store_cost = selected_store_costs[
    "store_night_cost"
].sum()

night_filtered = filtered[
    filtered["is_night"]
].copy()

night_city_orders = night_filtered.groupby(
    "city", as_index=False
).agg(
    orders=("orders", "sum"),
    variable_contribution=("contribution", "sum"),
)

night_city_costs = selected_store_costs.groupby(
    "city", as_index=False
)["store_night_cost"].sum()

night_city = night_city_orders.merge(
    night_city_costs,
    on="city",
    how="left",
)

night_city["store_night_cost"] = (
    night_city["store_night_cost"].fillna(0)
)

night_city["total_contribution"] = (
    night_city["variable_contribution"]
    - night_city["store_night_cost"]
)

night_city["contribution_per_order"] = (
    night_city["total_contribution"]
    / night_city["orders"].replace(0, np.nan)
)

with cm_right:
    st.markdown("**Fully loaded night contribution per order by city**")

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


# Fully loaded day/night summary
cm_summary = filtered.groupby("is_night").agg(
    orders=("orders", "sum"),
    variable_contribution=("contribution", "sum"),
).reset_index()

cm_summary["period"] = cm_summary["is_night"].map({
    False: "Day",
    True: "Night",
})

cm_summary["fixed_store_cost"] = 0.0

if NIGHT_BAND in selected_hours:
    night_cost_total = selected_store_costs["store_night_cost"].sum()
    cm_summary.loc[
        cm_summary["is_night"],
        "fixed_store_cost",
    ] = night_cost_total

cm_summary["total_contribution"] = (
    cm_summary["variable_contribution"]
    - cm_summary["fixed_store_cost"]
)

cm_summary["contribution_per_order"] = (
    cm_summary["total_contribution"]
    / cm_summary["orders"].replace(0, np.nan)
)

st.markdown("**Fully loaded contribution: day versus night**")

st.dataframe(
    cm_summary[[
        "period", "orders", "variable_contribution",
        "fixed_store_cost", "total_contribution",
        "contribution_per_order",
    ]].rename(columns={
        "period": "Period",
        "orders": "Orders",
        "variable_contribution": "Variable contribution",
        "fixed_store_cost": "Night store cost",
        "total_contribution": "Contribution after store cost",
        "contribution_per_order": "Contribution per order",
    }).style.format({
        "Orders": "{:,.0f}",
        "Variable contribution": "₹{:,.2f}",
        "Night store cost": "₹{:,.2f}",
        "Contribution after store cost": "₹{:,.2f}",
        "Contribution per order": "₹{:,.2f}",
    }),
    use_container_width=True,
    hide_index=True,
)

st.metric(
    "Selected-period night store overhead",
    f"₹{total_fixed_store_cost:,.2f}",
)


# -------------------- Experiment ----------------------------

st.subheader("Free-delivery experiment")

eligible_assignment = assignment[
    assignment["city"].isin(selected_cities)
    & assignment["experiment_group"].isin(selected_groups)
]

assigned_counts = eligible_assignment.groupby(
    "experiment_group"
)["assigned_users"].sum()

exp_rows = []

for group in selected_groups:
    users = float(assigned_counts.get(group, 0))

    group_orders = filtered[
        filtered["experiment_group"] == group
    ]

    group_night = group_orders[
        group_orders["hour_band"] == NIGHT_BAND
    ]

    order_count = group_orders["orders"].sum()
    night_count_group = group_night["orders"].sum()
    gmv_group = group_orders["gmv"].sum()
    contribution_group = group_orders["contribution"].sum()

    exp_rows.append({
        "experiment_group": group,
        "assigned_users": users,
        "total_orders": order_count,
        "night_orders": night_count_group,
        "orders_per_assigned_user": (
            order_count / users if users else np.nan
        ),
        "night_orders_per_assigned_user": (
            night_count_group / users if users else np.nan
        ),
        "aov": (
            gmv_group / order_count if order_count else np.nan
        ),
        "variable_contribution_per_assigned_user": (
            contribution_group / users if users else np.nan
        ),
    })

exp_view = pd.DataFrame(exp_rows)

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
    st.markdown("**Orders per assigned user**")

    fig = px.bar(
        exp_view,
        x="experiment_group",
        y="orders_per_assigned_user",
        text_auto=".3f",
    )
    st.plotly_chart(fig, use_container_width=True)

st.markdown("**Experiment metrics for selected filters**")

st.dataframe(
    exp_view.style.format({
        "assigned_users": "{:,.0f}",
        "total_orders": "{:,.0f}",
        "night_orders": "{:,.0f}",
        "orders_per_assigned_user": "{:.3f}",
        "night_orders_per_assigned_user": "{:.3f}",
        "aov": "₹{:,.2f}",
        "variable_contribution_per_assigned_user": "₹{:,.2f}",
    }),
    use_container_width=True,
    hide_index=True,
)


# -------------------- Weekly experiment lift ----------------

st.markdown("**Weekly night-order frequency lift**")

weekly_orders = orders[
    orders["city"].isin(selected_cities)
    & orders["week"].isin(selected_weeks)
    & orders["hour_band"].isin(selected_hours)
    & orders["hour_band"].eq(NIGHT_BAND)
    & orders["experiment_group"].isin(selected_groups)
]

weekly_rows = []

for week in selected_weeks:
    for group in selected_groups:
        users = float(assigned_counts.get(group, 0))

        count = weekly_orders.loc[
            (weekly_orders["week"] == week)
            & (weekly_orders["experiment_group"] == group),
            "orders",
        ].sum()

        weekly_rows.append({
            "week": week,
            "experiment_group": group,
            "night_orders_per_assigned_user": (
                count / users if users else np.nan
            ),
        })

weekly_data = pd.DataFrame(weekly_rows)

if len(selected_groups) == 2 and NIGHT_BAND in selected_hours:
    weekly_pivot = weekly_data.pivot(
        index="week",
        columns="experiment_group",
        values="night_orders_per_assigned_user",
    ).reset_index()

    if {"control", "free_delivery"}.issubset(weekly_pivot.columns):
        weekly_pivot["lift_percent"] = (
            weekly_pivot["free_delivery"]
            / weekly_pivot["control"].replace(0, np.nan)
            - 1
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
    st.info("Select both experiment groups and the Night 00-03 band.")


# -------------------- Refund performance --------------------

st.subheader("Refund performance")

refund_summary = filtered.groupby("is_night").agg(
    delivered_gmv=("gmv", "sum"),
    refund_gmv=("refund_gmv", "sum"),
).reset_index()

refund_summary["period"] = refund_summary["is_night"].map({
    False: "Day",
    True: "Night",
})

refund_summary["refund_rate"] = (
    refund_summary["refund_gmv"].abs()
    / refund_summary["delivered_gmv"].replace(0, np.nan)
)

st.dataframe(
    refund_summary[[
        "period", "delivered_gmv", "refund_gmv", "refund_rate",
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
    - Refunds are attributed to original delivered orders.
    - Variable contribution:
      22% × (GMV − discount + refund GMV) + delivery fee
      − rider cost − ₹7 packaging.
    - Fixed night-store overhead includes zero-order store-nights.
    - Experiment denominators include all assigned users.
    - Experiment contribution is before fixed night-store overhead.
    - Repeat rate is calculated over the full post-launch period.
    - This public dashboard uses aggregated data and does not expose
      individual customer or order records.
    """)

st.caption(
    "Zippto Night Owl Analytics | Aggregated competition dashboard"
)
