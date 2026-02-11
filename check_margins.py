
import pandas as pd
import numpy as np
import os

OUTPUT_DIR     = "output"
CLEAN_DATA_DIR = os.path.join(OUTPUT_DIR, "clean_data")
# Need to go up one level if running from data_science dir? No, Cwd is data_science
# So output is directly in data_science/output

df = pd.read_csv(os.path.join(CLEAN_DATA_DIR, "analysis_ready.csv"))

# Calculate basic margin stats for Front Page Feature vs Others
df["feature_desc"] = df["feature_desc"].fillna("None")
df["is_front_page"] = (df["feature_desc"] == "Front Page Feature").astype(int)

# Calculate unit_price if needed
# dollar_sales = units * price
# price = dollar_sales / units
df["price"] = np.where(df["units"] > 0, df["dollar_sales"] / df["units"], np.nan)

# Margin
df["unit_margin"] = df["price"] - df["unit_cost"]
df["margin_pct"] = np.where(df["price"] > 0, (df["price"] - df["unit_cost"]) / df["price"], 0)

print("\n--- Price & Margin Analysis ---")
stats = df.groupby("is_front_page")[["price", "unit_cost", "unit_margin", "margin_pct"]].mean()
stats.index = ["Other/None", "Front Page Feature"]
print(stats)

print("\n--- Negative Margin Frequency ---")
neg_margin_count = len(df[df["unit_margin"] < 0])
neg_margin_fp = len(df[(df["is_front_page"]==1) & (df["unit_margin"] < 0)])
total_fp = len(df[df["is_front_page"]==1])

print(f"Total Transactions with Negative Margin: {neg_margin_count:,} ({neg_margin_count/len(df)*100:.1f}%)")
if total_fp > 0:
    print(f"Front Page Transactions with Negative Margin: {neg_margin_fp:,} ({neg_margin_fp/total_fp*100:.1f}%)")
else:
    print("No Front Page transactions found.")
