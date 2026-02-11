"""
Debug Script: Analyzing Anomalies in Step 2 Results
Focus:
1. Pancake Mixes: High Category Lift vs Low Item Lift (Cannibalization Paradox)
2. Pasta: High Post-Promo Retention (Momentum / Seasonality?)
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
CHARTS_DIR = "output/charts/debug_anomalies"
os.makedirs(CHARTS_DIR, exist_ok=True)

def save_chart(fig, filename):
    path = os.path.join(CHARTS_DIR, filename)
    fig.savefig(path, bbox_inches='tight')
    plt.close(fig)
    print(f"Saved chart: {path}")

# Load Data
print("Loading data...")
df = pd.read_csv(os.path.join(CLEAN_DATA_DIR, "analysis_ready.csv"))
df["is_promo"] = df["has_any_promo"].fillna(0).astype(int)

# ------------------------------------------------------------------------------
# 1. PANCAKE MIXES INVESTIGATION
# ------------------------------------------------------------------------------
print("\n=== INVESTIGATING PANCAKE MIXES ===")
pancake = df[df["commodity"] == "pancake mixes"].copy()

# A. Co-occurrence Analysis
# When a pancake mix is on promo, how many OTHER pancake mixes are also on promo?
store_week_stats = pancake.groupby(["store", "week"]).agg(
    n_items_on_promo=("is_promo", "sum"),
    n_items_total=("upc", "nunique")
).reset_index()

avg_concurrent = store_week_stats[store_week_stats["n_items_on_promo"] > 0]["n_items_on_promo"].mean()
print(f"Average concurrent promos per store-week (when promo exists): {avg_concurrent:.2f}")

# B. Category Seasonality
# Plot total category sales over time vs promo intensity
weekly_stats = pancake.groupby("week").agg(
    total_sales=("dollar_sales", "sum"),
    promo_intensity=("is_promo", "mean") # % of items on promo across all stores
).reset_index()

fig, ax1 = plt.subplots(figsize=(10, 6))
ax1.plot(weekly_stats["week"], weekly_stats["total_sales"], 'b-', label="Total Category Sales")
ax1.set_xlabel("Week")
ax1.set_ylabel("Dollar Sales", color='b')
ax1.tick_params(axis='y', labelcolor='b')

ax2 = ax1.twinx()
ax2.plot(weekly_stats["week"], weekly_stats["promo_intensity"], 'r--', label="Promo Intensity (%)")
ax2.set_ylabel("Promo Intensity", color='r')
ax2.tick_params(axis='y', labelcolor='r')

plt.title("Pancake Mixes: Category Sales vs Promo Intensity")
save_chart(fig, "pancake_seasonality.png")

# ------------------------------------------------------------------------------
# 2. PASTA INVESTIGATION
# ------------------------------------------------------------------------------
print("\n=== INVESTIGATING PASTA ===")
pasta = df[df["commodity"] == "pasta"].copy()

# A. Visualize 'Tail' Effect for Top Store
# Find a store-upc with many promos
top_store_upc = pasta.groupby(["store", "upc"])["is_promo"].sum().idxmax()
print(f"Top Promo Item: Store {top_store_upc[0]}, UPC {top_store_upc[1]}")

subset = pasta[(pasta["store"] == top_store_upc[0]) & (pasta["upc"] == top_store_upc[1])].sort_values("week")

fig, ax = plt.subplots(figsize=(12, 6))
ax.plot(subset["week"], subset["dollar_sales"], 'b-', marker='o', label="Sales")
# Highlight promo weeks
for _, row in subset[subset["is_promo"] == 1].iterrows():
    ax.axvline(x=row["week"], color='r', alpha=0.3, linestyle='--')

ax.set_title(f"Pasta Sales Time Series (Store {top_store_upc[0]}, UPC {top_store_upc[1]})")
ax.set_xlabel("Week")
ax.set_ylabel("Sales")
save_chart(fig, "pasta_timeseries_check.png")

# B. Check for global Trend
overall_trend = pasta.groupby("week")["dollar_sales"].sum().reset_index()
fig, ax = plt.subplots(figsize=(10, 6))
ax.plot(overall_trend["week"], overall_trend["dollar_sales"], 'g-')
ax.set_title("Overall Pasta Sales Trend")
save_chart(fig, "pasta_global_trend.png")

print("Debug investigation complete.")
