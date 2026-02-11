"""
Step 3: Profitability Analysis & Optimization
Focus:
- Transform "Sales Lift" to "Net Profit Impact"
- Integrate Product Cost & Margin Data
- Calculate True ROI (including Cannibalization Cost)
- Generate Strategic Recommendations (BCG Matrix)
"""

import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
import os
import json

# Configuration
CLEAN_DATA_DIR = "output/clean_data"
RESULTS_DIR_STEP2 = "output/results"
OUTPUT_DIR = "output/charts/step3_profitability"
RESULTS_DIR = "output/results"
os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(RESULTS_DIR, exist_ok=True)

sns.set_theme(style="whitegrid")

# ------------------------------------------------------------------------------
# 1. LOAD & PREPARE DATA
# ------------------------------------------------------------------------------
print("Loading data...")
# Main Sales Panel
df = pd.read_csv(os.path.join(CLEAN_DATA_DIR, "analysis_ready.csv"))

# Cost Data
try:
    cost_df = pd.read_csv(os.path.join(CLEAN_DATA_DIR, "products_master_with_cost.csv"))
    # Merge Cost
    cost_map = cost_df.set_index("upc")["unit_cost"].to_dict()
    df["cost"] = df["upc"].map(cost_map)
    # Fallback: If cost missing, assume 70% of regular price (30% margin)
    # Use 'regular_price' if exists, else 'unit_price'
    df["ref_price"] = df["regular_price"] if "regular_price" in df.columns else df["unit_price"]
    df["cost"] = df["cost"].fillna(df["ref_price"] * 0.70)
except FileNotFoundError:
    print("⚠️ 'products_master_with_cost.csv' not found. Using assumed 30% margin.")
    df["cost"] = df["price"] * 0.70 # Simple assumption

# Step 2 Results (Cannibalization Rates)
cannibal_df = pd.read_csv(os.path.join(RESULTS_DIR_STEP2, "cannibalization_summary.csv"))
cannibal_map = cannibal_df.set_index("Commodity")["Cannibalization Rate"].to_dict()

# ------------------------------------------------------------------------------
# 2. CALCULATE PROFIT METRICS
# ------------------------------------------------------------------------------
print("Calculating profit metrics...")

# Basic Profit per Transaction
df["gross_profit"] = df["dollar_sales"] - (df["units"] * df["cost"])
df["margin_pct"] = df["gross_profit"] / df["dollar_sales"]
df["is_promo"] = df["has_any_promo"].fillna(0).astype(int)

# Aggregation to Weekly Level (Store-Week-Commodity)
print("Aggregating to Store-Week level...")
weekly_df = df.groupby(["commodity", "store", "week"]).agg(
    weekly_sales=("dollar_sales", "sum"),
    weekly_profit=("gross_profit", "sum"),
    weekly_units=("units", "sum"),
    is_promo_week=("is_promo", "max") # If any transaction was promo, consider week as promo
).reset_index()

# Calculate Margins at Weekly Level to avoid inf
weekly_df["weekly_margin"] = weekly_df["weekly_profit"] / weekly_df["weekly_sales"]

# Group by Commodity & Promo Status
commodity_profit = weekly_df.groupby(["commodity", "is_promo_week"]).agg(
    avg_weekly_sales=("weekly_sales", "mean"),
    avg_weekly_profit=("weekly_profit", "mean"),
    avg_margin=("weekly_margin", "mean") 
).reset_index()

# Pivot to compare Promo vs Baseline
profit_pivot = commodity_profit.pivot(index="commodity", columns="is_promo_week", values=["avg_weekly_sales", "avg_weekly_profit", "avg_margin"])
profit_pivot.columns = ['_'.join(map(str, col)).strip() for col in profit_pivot.columns.values]
profit_pivot = profit_pivot.rename(columns={
    "avg_weekly_sales_0": "baseline_sales",
    "avg_weekly_sales_1": "promo_sales",
    "avg_weekly_profit_0": "baseline_profit",
    "avg_weekly_profit_1": "promo_profit",
    "avg_margin_0": "baseline_margin",
    "avg_margin_1": "promo_margin"
}).reset_index()

# ------------------------------------------------------------------------------
# 3. PROFIT WATERFALL ANALYSIS
# ------------------------------------------------------------------------------
print("Analyzing profit waterfall...")

results = []

for _, row in profit_pivot.iterrows():
    commodity = row["commodity"]
    
    # Inputs
    baseline_profit = row["baseline_profit"]
    promo_profit_nominal = row["promo_profit"]
    
    # 1. Volume Effect (Gain from selling more units at baseline margin)
    sales_lift_pct = (row["promo_sales"] - row["baseline_sales"]) / row["baseline_sales"]
    volume_effect = baseline_profit * sales_lift_pct
    
    # 2. Price Effect (Loss from selling at lower margin)
    # Actual Promo Profit = (Baseline Vol + Lift Vol) * (Baseline Margin - Discount)
    # Difference between "Expected Profit if maintained margin" vs "Actual Promo Profit"
    expected_promo_profit_at_base_margin = row["promo_sales"] * row["baseline_margin"]
    price_effect = row["promo_profit"] - expected_promo_profit_at_base_margin
    
    # 3. Cannibalization Cost (Profit lost from other items)
    cannibal_rate = cannibal_map.get(commodity, 0)
    # If Halo (negative rate), set to 0 cost. Halo is bonus not cost.
    cannibal_rate = max(0, cannibal_rate) 
    # Assuming the cannibalized sales would have had 'Baseline Margin'
    # Lost Sales = Lift * CannibalRate
    lift_dollar = row["promo_sales"] - row["baseline_sales"]
    cannibalization_cost = -1 * (lift_dollar * cannibal_rate * row["baseline_margin"])
    
    # 4. Net Profit Impact
    # Net = Volume Effect + Price Effect + Cannibalization Cost
    # Note: 'promo_profit' already includes Price Effect implicitly, so:
    # Net Impact relative to Baseline = (Promo Profit - Baseline Profit) - Cannibalization Cost
    raw_profit_diff = row["promo_profit"] - row["baseline_profit"]
    net_profit_impact = raw_profit_diff + cannibalization_cost # cannibal_cost is already negative
    
    ROI = net_profit_impact / (row["baseline_profit"] * 0.5) # ROI relative to investment (proxy)
    
    results.append({
        "Commodity": commodity,
        "Baseline Profit": baseline_profit,
        "Volume Effect": volume_effect,
        "Price Effect": price_effect,
        "Cannibalization Cost": cannibalization_cost,
        "Net Profit Impact": net_profit_impact,
        "ROI (%)": ROI * 100,
        "Cannibal Rate Used": cannibal_rate
    })

waterfall_df = pd.DataFrame(results)
waterfall_df.to_csv(os.path.join(RESULTS_DIR, "product_profit_waterfall.csv"), index=False)

# Waterfall Chart Visualization
for _, row in waterfall_df.iterrows():
    plt.figure(figsize=(10, 6))
    components = ['Volume Effect', 'Price Effect', 'Cannibalization', 'Net Impact']
    values = [row['Volume Effect'], row['Price Effect'], row['Cannibalization Cost'], row['Net Profit Impact']]
    colors = ['green', 'red', 'orange', 'blue' if row['Net Profit Impact'] > 0 else 'red']
    
    # Calculation for connector lines
    base = 0
    running_sum = [base]
    for v in values[:-1]:
        base += v
        running_sum.append(base)
        
    plt.bar(components[:-1], values[:-1], bottom=[0 if v >= 0 else v for v in values[:-1]], color=colors[:-1]) # Simplified
    plt.bar(components[-1], values[-1], color=colors[-1])
    
    plt.title(f"Profit Waterfall: {row['Commodity']}\nNet Impact: ${row['Net Profit Impact']:.2f}")
    plt.axhline(0, color='black', linewidth=0.8)
    plt.ylabel("Weekly Profit Impact ($)")
    
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, f"waterfall_{row['Commodity']}.png"))
    plt.close()

# ------------------------------------------------------------------------------
# 4. OPTIMIZATION MATRIX (BCG Style)
# ------------------------------------------------------------------------------
print("Generating Optimization Matrix...")

# X-axis: ROI%, Y-axis: Sales Lift %
matrix_data = pd.merge(waterfall_df, profit_pivot, left_on="Commodity", right_on="commodity")
matrix_data["Sales Lift (%)"] = (matrix_data["promo_sales"] - matrix_data["baseline_sales"]) / matrix_data["baseline_sales"] * 100

plt.figure(figsize=(10, 8))
sns.scatterplot(data=matrix_data, x="ROI (%)", y="Sales Lift (%)", hue="Commodity", s=300, palette="viridis")

# Quadrant Lines
plt.axvline(x=0, color='gray', linestyle='--') # Positive/Negative ROI
plt.axhline(y=matrix_data["Sales Lift (%)"].median(), color='gray', linestyle='--')

# Annotations
for i, row in matrix_data.iterrows():
    plt.text(row["ROI (%)"]+2, row["Sales Lift (%)"]+1, row["Commodity"], fontsize=11)

plt.title("Promo Optimization Matrix: Sales Lift vs Profit ROI")
plt.xlabel("Profit ROI (%) - (Net Impact / Investment)")
plt.ylabel("Sales Lift (%) - (Volume Growth)")
plt.savefig(os.path.join(OUTPUT_DIR, "02_promo_optimization_matrix.png"))
plt.close()

# ------------------------------------------------------------------------------
# 5. STRATEGIC RECOMMENDATIONS
# ------------------------------------------------------------------------------
print("Generating recommendations...")

recos = []
for _, row in matrix_data.iterrows():
    roi = row["ROI (%)"]
    lift = row["Sales Lift (%)"]
    status = ""
    action = ""
    
    if roi > 0 and lift > 20:
        status = "⭐ Star (Hero Item)"
        action = "Maintain Frequency & Maximize Visibility"
    elif roi > 0 and lift <= 20: 
        status = "🐄 Cash Cow (Profit Driver)"
        action = "Reduce Discount Depth (Maximize Margin)"
    elif roi <= 0 and lift > 20:
        status = "❓ Question Mark (Loss Leader)"
        action = "Investigate Cannibalization or Use as Traffic Builder Only"
    else:
        status = "🐕 Dog (Dead Weight)"
        action = "Stop Promotion / Reposition"

    recos.append({
        "Commodity": row["Commodity"],
        "Role": status,
        "Strategy": action,
        "ROI": f"{roi:.1f}%",
        "Lift": f"{lift:.1f}%"
    })

pd.DataFrame(recos).to_csv(os.path.join(RESULTS_DIR, "strategic_recommendations.csv"), index=False)
print("Step 3 Analysis Complete!")
