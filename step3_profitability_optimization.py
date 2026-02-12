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
import sys
import traceback

# Configuration
CLEAN_DATA_DIR = "output/clean_data"
RESULTS_DIR_STEP2 = "output/results"
OUTPUT_DIR = "output/charts/step3_profitability"
RESULTS_DIR = "output/results"
os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(RESULTS_DIR, exist_ok=True)

# ------------------------------------------------------------------------------
# 1. LOAD & PREPARE DATA
# ------------------------------------------------------------------------------
log_file = open("debug_step3.log", "w", encoding="utf-8")
def log(msg):
    print(msg, flush=True)
    log_file.write(msg + "\n")
    log_file.flush()

log("Loading data Panel...")
# Main Sales Panel
df = pd.read_csv(os.path.join(CLEAN_DATA_DIR, "analysis_ready.csv"))

log("Loading Cost Data...")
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
    log("⚠️ 'products_master_with_cost.csv' not found. Using assumed 30% margin.")
    df["cost"] = df["price"] * 0.70 # Simple assumption

# Step 2 Results (Cannibalization Rates)
log("Loading Cannibalization Data...")
try:
    cannibal_path = os.path.join(RESULTS_DIR_STEP2, "cannibalization_summary.csv")
    cannibal_df = pd.read_csv(cannibal_path, encoding='utf-8-sig')
    log(f"Cannibal Columns Raw: {list(cannibal_df.columns)}")
    
    # Strip whitespace from columns
    cannibal_df.columns = [c.strip() for c in cannibal_df.columns]
    log(f"Cannibal Columns Stripped: {list(cannibal_df.columns)}")
    
    if "Commodity" not in cannibal_df.columns:
        log(f"❌ CRITICAL ERROR: 'Commodity' column not found in cannibalization_summary.csv. Found: {cannibal_df.columns.tolist()}")
        if "commodity" in cannibal_df.columns:
             log("⚠️ Found 'commodity' lowercase. Renaming to 'Commodity'.")
             cannibal_df = cannibal_df.rename(columns={"commodity": "Commodity"})
        else:
             # Try to find valid column
             log("❌ No matching column found. Using index 0 as Commodity.")
             cannibal_df.rename(columns={cannibal_df.columns[0]: "Commodity"}, inplace=True)

    cannibal_map = cannibal_df.set_index("Commodity")["Cannibalization Rate"].to_dict()
    log(f"✅ Loaded Cannibalization Map with {len(cannibal_map)} items.")

except Exception as e:
    log(f"❌ Error loading Cannibalization Data: {e}")
    traceback.print_exc(file=log_file)
    sys.exit(1)

# ------------------------------------------------------------------------------
# 2. CALCULATE PROFIT METRICS
# ------------------------------------------------------------------------------
# ------------------------------------------------------------------------------
# 2. CALCULATE PROFIT METRICS
# ------------------------------------------------------------------------------
log("Calculating profit metrics...")

# Basic Profit per Transaction
df["gross_profit"] = df["dollar_sales"] - (df["units"] * df["cost"])
df["margin_pct"] = df["gross_profit"] / df["dollar_sales"]
df["is_promo"] = df["has_any_promo"].fillna(0).astype(int)
df["units"] = df["units"].fillna(0) # Ensure no NaN units

# Aggregation to Weekly Level (Store-Week-Commodity)
log("Aggregating to Store-Week level...")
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
    avg_margin=("weekly_margin", "mean"),
    weekly_units=("weekly_units", "mean") # Added units
).reset_index()

# Pivot to compare Promo vs Baseline
# Must include UNITS now for Price calculation
profit_pivot = commodity_profit.pivot(index="commodity", columns="is_promo_week", values=["avg_weekly_sales", "avg_weekly_profit", "avg_margin", "weekly_units"])
profit_pivot.columns = ['_'.join(map(str, col)).strip() for col in profit_pivot.columns.values]
profit_pivot = profit_pivot.rename(columns={
    "avg_weekly_sales_0": "baseline_sales",
    "avg_weekly_sales_1": "promo_sales",
    "avg_weekly_profit_0": "baseline_profit",
    "avg_weekly_profit_1": "promo_profit",
    "avg_margin_0": "baseline_margin",
    "avg_margin_1": "promo_margin",
    "weekly_units_0": "baseline_units",  # Added
    "weekly_units_1": "promo_units_observed" # Added
}).reset_index()

# ------------------------------------------------------------------------------
# 2.1 MERGE STEP 1 LIFT (The "Science" Part)
# ------------------------------------------------------------------------------
log("Merging Step 1 Regression Results...")
try:
    lift_df = pd.read_csv(os.path.join(RESULTS_DIR, "commodity_lift.csv"), encoding='utf-8-sig')
    log(f"Lift Columns: {list(lift_df.columns)}")
    lift_df.columns = [c.strip() for c in lift_df.columns] # Strip whitespace
    
    if "Commodity" not in lift_df.columns:
         log(f"❌ CRITICAL: 'Commodity' not in lift_df. Columns: {lift_df.columns}")
         # Fallback logic
         if "commodity" in lift_df.columns:
             lift_df = lift_df.rename(columns={"commodity": "Commodity"})
         else:
             lift_df.rename(columns={lift_df.columns[5]: "Commodity"}, inplace=True) # Likely pos 5?

    # Filter for significant & positive lifts only (conservative approach)
    # Or just average all significant ones to get a "General Promo Lift Capability"
    sig_lift = lift_df[lift_df["Significant"] == True]
    # Group by Commodity to get average expected lift from effective promos
    model_lift_map = sig_lift.groupby("Commodity")["Lift %"].mean().to_dict()
    log(f"  Loaded Step 1 Lift for commodities: {len(model_lift_map)}")
except FileNotFoundError:
    log("⚠️ Step 1 'commodity_lift.csv' not found. Falling back to Simple Average (Not Recommended).")
    model_lift_map = {}
except Exception as e:
    log(f"❌ Error loading Lift Data: {e}")
    traceback.print_exc(file=log_file)
    model_lift_map = {}

# ------------------------------------------------------------------------------
# 3. PROFIT WATERFALL ANALYSIS
# ------------------------------------------------------------------------------
log("Analyzing profit waterfall...")

results = []

for _, row in profit_pivot.iterrows():
    commodity = row["commodity"]
    
    # Loop Logic (Modified)
    
    # 2.2 DERIVE KEY METRICS
    base_sales = row["baseline_sales"]
    base_units = row["baseline_units"]
    
    # Fallback if Step 1 Lift is missing or 0 => Use Simple Average Lift (capped at 0)
    simple_lift_pct = (row["promo_sales"] - row["baseline_sales"]) / row["baseline_sales"] if row["baseline_sales"] > 0 else 0
    model_lift = model_lift_map.get(commodity, float('nan'))
    
    if pd.isna(model_lift):
        sales_lift_pct = max(0, simple_lift_pct) # Use simple if model missing
        lift_source = "Simple Avg"
    else:
        sales_lift_pct = model_lift / 100.0
        lift_source = "Step 1 Model"
        
    # Volume Effect = Profit form Incremental Sales (assuming Baseline Margin)
    # Incr Sales = Base Sales * Lift
    increment_sales = base_sales * sales_lift_pct
    volume_effect = increment_sales * row["baseline_margin"]
    
    # Price Effect (Markdown Cost)
    # We define Price Effect as the loss due to price reduction on the TOTAL promo volume.
    # Total Promo Unit (Theoretical) = Base Units * (1 + Lift)
    promo_units_theo = base_units * (1 + sales_lift_pct)
    
    # Calculate implied prices
    if base_units > 0:
        base_price_implied = row["baseline_sales"] / base_units
    else:
        base_price_implied = 0
        
    # Observed Promo Price
    if row["promo_units_observed"] > 0:
        promo_price_implied = row["promo_sales"] / row["promo_units_observed"]
    else:
        promo_price_implied = base_price_implied # No promo data?
        
    price_diff = base_price_implied - promo_price_implied
    # If price diff < 0 (Price increased?), set to 0. 
    markdown_per_unit = max(0, price_diff)
    
    # Markdown Cost = Total Promo Units * Markdown per Unit
    # This is the "Investment"
    markdown_cost = promo_units_theo * markdown_per_unit
    
    # Price Effect is negative of Markdown Cost
    price_effect = -markdown_cost
    
    # 3. Cannibalization
    cannibal_rate = cannibal_map.get(commodity, 0)
    cannibal_rate = max(0, cannibal_rate)
    cannibalization_cost = -1 * (increment_sales * cannibal_rate * row["baseline_margin"])
    
    # 4. Net Profit Impact
    net_profit_impact = volume_effect + price_effect + cannibalization_cost
    
    # 5. ROI Calculation
    # ROI = Net Impact / Investment
    # Investment = Markdown Cost + Ad Spend (unknown, assume 0)
    investment = markdown_cost
    
    # Handling Edge Cases for ROI
    if investment < 1: 
        # Display Only or Price Increase scenario
        # ROI is mathematically infinite.
        if net_profit_impact > 0:
             ROI = 9.99 # Cap at 999%
             roi_note = "Max (No Cost)"
        else:
             ROI = -9.99
             roi_note = "Min (No Cost)"
    else:
        ROI = net_profit_impact / investment
        roi_note = "Standard"

    try:
        results.append({
            "Commodity": commodity,
            "Baseline Profit": row["baseline_profit"],
            "Lift Source": lift_source,
            "Lift %": sales_lift_pct * 100,
            "Volume Effect": volume_effect,
            "Price Effect": price_effect, # Now explicit Markdown Cost
            "Cannibalization Cost": cannibalization_cost,
            "Net Profit Impact": net_profit_impact,
            "Investment ($)": investment,
            "ROI (%)": ROI * 100,
            "Cannibal Rate Used": cannibal_rate
        })
    except NameError as e:
        log(f"Error in {commodity}: {e}")
        # Assuming baseline_profit meant row["baseline_profit"]
        # Fixing undefined variable if any
        continue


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
log("Generating Optimization Matrix...")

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
log("Generating recommendations...")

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
log("Step 3 Analysis Complete!")
