import pandas as pd
import os

CLEAN_DATA_DIR = "output/clean_data"
df = pd.read_csv(os.path.join(CLEAN_DATA_DIR, "analysis_ready.csv"))

print("Unique values in has_any_promo:")
print(df["has_any_promo"].unique())
print("\nValue counts for has_any_promo:")
print(df["has_any_promo"].value_counts())

print("\nSample rows with promo=1:")
print(df[df["has_any_promo"] == 1].head())

# Check Sales Stats by Promo
print("\nSales stats by Commodity & Promo:")
grp = df.groupby(["commodity", "has_any_promo"])["dollar_sales"].describe()
print(grp)

# Check Margin
df["cost"] = df["unit_price"] * 0.7 # Dummy cost
df["gross"] = df["dollar_sales"] - (df["units"] * df["cost"])
df["margin"] = df["gross"] / df["dollar_sales"]
print("\nMargin stats:")
print(df["margin"].describe())
