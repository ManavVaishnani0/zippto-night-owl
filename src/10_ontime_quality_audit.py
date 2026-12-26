import pandas as pd

FILE = "data/cleaned/delivered_orders.csv"

df = pd.read_csv(FILE)

df["created_at_ist"] = pd.to_datetime(
    df["created_at_ist"], errors="coerce"
)

launch_date = pd.Timestamp("2026-09-28", tz="Asia/Kolkata")

post = df[df["created_at_ist"] >= launch_date].copy()

post["hour"] = post["created_at_ist"].dt.hour
post["time_band"] = post["hour"].between(0, 3).map(
    {True: "Night", False: "Day"}
)

post["duration_available"] = post["delivered_minutes"].notna()

post["on_time"] = (
    post["delivered_minutes"].notna()
    & (post["delivered_minutes"] <= post["promised_minutes"])
)

summary = post.groupby("time_band").agg(
    total_orders=("order_id", "count"),
    orders_with_duration=("duration_available", "sum"),
    missing_duration=("duration_available", lambda x: (~x).sum()),
    on_time_orders=("on_time", "sum")
)

summary["duration_coverage_pct"] = (
    summary["orders_with_duration"] / summary["total_orders"] * 100
)

summary["on_time_pct_valid_duration"] = (
    summary["on_time_orders"] / summary["orders_with_duration"] * 100
)

print("\nON-TIME QUALITY AUDIT")
print(summary.round(2))

print("\nTOTAL POST-LAUNCH ORDERS:", len(post))
print("TOTAL MISSING DURATIONS:", post["delivered_minutes"].isna().sum())