"""
Step 3b: Profitability Analysis (Display Only)
Focus: Quantify ROI of Display-driven promotions.
Hypothesis: Display is more profitable than Price Cuts because it drives volume without destroying margin.
"""

import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
import os

# Configuration
CLEAN_DATA_DIR = "output/clean_data"
# We define a separate results dir for 3b
RESULTS_DIR = "output/results/step3b_display"
OUTPUT_DIR = "output/charts/step3b_display"
os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(RESULTS_DIR, exist_ok=True)

sns.set_theme(style="whitegrid")

print("Loading data...")
df = pd.read_csv(os.path.join(CLEAN_DATA_DIR, "analysis_ready.csv"))

# Load Cost
try:
    cost_df = pd.read_csv(os.path.join(CLEAN_DATA_DIR, "products_master_with_cost.csv"))
    cost_map = cost_df.set_index("upc")["unit_cost"].to_dict()
    df["cost"] = df["upc"].map(cost_map)
    
    # Fallback Cost logic (same as Step 3)
    df["ref_price"] = df["regular_price"] if "regular_price" in df.columns else df["unit_price"]
    df["cost"] = df["cost"].fillna(df["ref_price"] * 0.70)
except:
    df["cost"] = df["unit_price"] * 0.7

# Calculate Profit
df["gross_profit"] = df["dollar_sales"] - (df["units"] * df["cost"])

# ------------------------------------------------------------------------------
# DEFINITION: Display Week
# ------------------------------------------------------------------------------
df["is_display"] = df["has_display"].fillna(0).astype(int)

# Aggregation to Weekly Level (Store-Week-Commodity)
print("Aggregating to Store-Week level...")
weekly_df = df.groupby(["commodity", "store", "week"]).agg(
    weekly_sales=("dollar_sales", "sum"),
    weekly_profit=("gross_profit", "sum"),
    is_display_week=("is_display", "max"),
    # We also track if it was a price cut week to see if Display coincides with price cuts
    is_price_cut=("has_any_promo", "max") 
).reset_index()

# Define Baseline: Only CLEAN weeks (No Promo at all)
# If we comparing Display Effect, we want (Display) vs (No Display).
# But if (No Display) has (Price Cut), it's a dirty baseline.
# Ideally:
# - Test Group: Display Weeks (Could be Display+PriceCut or Display Only)
# - Control Group: Pure Baseline (No Feature, No Display, No Coupon)

# Let's filter Control group to be PURE CLEAN
weekly_df["is_pure_baseline"] = ((weekly_df["is_display_week"] == 0) & (weekly_df["is_price_cut"] == 0)).astype(int)

# Split into two groups
display_weeks = weekly_df[weekly_df["is_display_week"] == 1]
baseline_weeks = weekly_df[weekly_df["is_pure_baseline"] == 1]

print(f"Display Weeks: {len(display_weeks):,}")
print(f"Pure Baseline Weeks: {len(baseline_weeks):,}")

# Group by Commodity
def get_stats(data, label):
    return data.groupby("commodity").agg(
        avg_sales=("weekly_sales", "mean"),
        avg_profit=("weekly_profit", "mean"),
        count=("week", "count")
    ).add_prefix(f"{label}_")

disp_stats = get_stats(display_weeks, "display")
base_stats = get_stats(baseline_weeks, "baseline")

merged = pd.concat([disp_stats, base_stats], axis=1)

# Calculate ROI
results = []
for comm, row in merged.iterrows():
    # Inputs
    base_profit = row["baseline_avg_profit"]
    disp_profit = row["display_avg_profit"]
    base_sales = row["baseline_avg_sales"]
    disp_sales = row["display_avg_sales"]
    
    # Lift
    sales_lift_pct = (disp_sales - base_sales) / base_sales * 100
    profit_lift_abs = disp_profit - base_profit
    
    # ROI: (Profit Lift) / (Investment)
    # Investment = Cost of Display? 
    # Usually Display fee is fixed or opportunity cost.
    # Here we define ROI as Profit Uplift % relative to Baseline Sales (Return on Sales)
    # OR simply Profit Lift %.
    profit_lift_pct = (disp_profit - base_profit) / abs(base_profit) * 100
    
    results.append({
        "Commodity": comm,
        "Baseline Sales ($)": base_sales,
        "Display Sales ($)": disp_sales,
        "Sales Lift (%)": sales_lift_pct,
        "Baseline Profit ($)": base_profit,
        "Display Profit ($)": disp_profit,
        "Profit Impact ($)": profit_lift_abs,
        "Profit Lift (%)": profit_lift_pct
    })

res_df = pd.DataFrame(results)
res_df.to_csv(os.path.join(RESULTS_DIR, "display_profitability.csv"), index=False)

# Waterfall Chart Equivalent (Simplified Bar Chart)
plt.figure(figsize=(10, 6))
x = np.arange(len(res_df))
width = 0.35

plt.bar(x - width/2, res_df["Sales Lift (%)"], width, label="Sales Lift %", color="blue")
plt.bar(x + width/2, res_df["Profit Lift (%)"], width, label="Profit Lift %", color="green")

plt.axhline(0, color='black', linewidth=0.8)
plt.xticks(x, res_df["Commodity"])
plt.ylabel("Lift (%)")
plt.title("Display Only: Sales Lift vs Profit Growth")
plt.legend()
plt.tight_layout()
plt.savefig(os.path.join(OUTPUT_DIR, "display_profit_vs_sales.png"))

print("Step 3b Complete.")
