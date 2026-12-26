
import pandas as pd
from pathlib import Path

DATA_DIR = Path("data")

assignment = pd.read_csv(
    DATA_DIR / "experiment_assignment.csv"
)
customers = pd.read_csv(DATA_DIR / "customers.csv")
orders = pd.read_csv(
    DATA_DIR / "cleaned" / "delivered_orders.csv"
)

print("\nASSIGNMENT SAMPLE")
print(assignment.head(10).to_string(index=False))

print("\nASSIGNMENT COLUMNS")
print(assignment.columns.tolist())

print("\nEXPERIMENT GROUP COUNTS")
print(assignment["experiment_group"].value_counts(dropna=False))

print("\nASSIGNMENT CUSTOMER COUNTS")
print("Rows:", len(assignment))
print("Unique customers:", assignment["customer_id"].nunique())
print("Duplicate customer rows:", assignment["customer_id"].duplicated().sum())

print("\nASSIGNMENT DATE RANGE")
assignment["assigned_at"] = pd.to_datetime(
    assignment["assigned_at"], errors="coerce"
)
print("Earliest:", assignment["assigned_at"].min())
print("Latest:", assignment["assigned_at"].max())
print("Missing assignment dates:", assignment["assigned_at"].isna().sum())

print("\nCUSTOMER CITY COUNTS")
print(customers["city"].value_counts(dropna=False))

print("\nASSIGNMENT CUSTOMER COVERAGE")
print(
    "Customers present in customer table:",
    assignment["customer_id"].isin(customers["customer_id"]).sum()
)

print("\nDELIVERED ORDER CUSTOMER COVERAGE")
print(
    "Order customers with experiment assignment:",
    orders["customer_id"].isin(assignment["customer_id"]).sum()
)
print("Unique delivered-order customers:", orders["customer_id"].nunique())

print("\nEXPERIMENT AUDIT COMPLETED")
