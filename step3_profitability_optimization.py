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
from scipy import stats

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
# Logging: stdout only (no debug file per audit recommendation)
def log(msg):
    print(msg, flush=True)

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
         if "commodity" in lift_df.columns:
             lift_df = lift_df.rename(columns={"commodity": "Commodity"})
         else:
             lift_df.rename(columns={lift_df.columns[5]: "Commodity"}, inplace=True)

    # FIX #2: Filter out log_unit_price — it's NOT a promo tactic
    lift_df_promo = lift_df[~lift_df["Variable"].str.contains("log_unit_price", case=False, na=False)]
    log(f"  Filtered out log_unit_price. Rows: {len(lift_df)} → {len(lift_df_promo)}")

    # Filter for significant lifts only (conservative approach)
    sig_lift = lift_df_promo[lift_df_promo["Significant"] == True]
    
    # FIX #5: Use MEDIAN instead of MEAN for robust aggregation
    # Mean is inflated by outlier tactics (e.g., Wrap Front Feature 120% lift)
    model_lift_map = sig_lift.groupby("Commodity")["Lift %"].median().to_dict()
    log(f"  Loaded Step 1 Lift (median) for commodities: {len(model_lift_map)}")
    for c, l in model_lift_map.items():
        log(f"    {c}: {l:.2f}%")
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
        lift_source = "Step 1 Model (median)"

    # FIX #3: Statistical Significance Test (Mann-Whitney U)
    promo_weekly_sales = weekly_df[(weekly_df["commodity"] == commodity) & (weekly_df["is_promo_week"] == 1)]["weekly_sales"]
    base_weekly_sales = weekly_df[(weekly_df["commodity"] == commodity) & (weekly_df["is_promo_week"] == 0)]["weekly_sales"]
    
    if len(promo_weekly_sales) >= 5 and len(base_weekly_sales) >= 5:
        stat, p_value = stats.mannwhitneyu(
            promo_weekly_sales, base_weekly_sales, alternative='two-sided'
        )
        is_significant = p_value < 0.05
    else:
        p_value = float('nan')
        is_significant = False
        
    # Volume Effect = Profit from Incremental Sales (assuming Baseline Margin)
    increment_sales = base_sales * sales_lift_pct
    volume_effect = increment_sales * row["baseline_margin"]
    
    # Price Effect (Markdown Cost)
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
        promo_price_implied = base_price_implied
        
    price_diff = base_price_implied - promo_price_implied
    markdown_per_unit = max(0, price_diff)
    
    markdown_cost = promo_units_theo * markdown_per_unit
    price_effect = -markdown_cost
    
    # 3. Cannibalization (FIX #6: Track halo effect separately)
    raw_cannibal_rate = cannibal_map.get(commodity, 0)
    cannibal_rate = max(0, raw_cannibal_rate)
    cannibalization_cost = -1 * (increment_sales * cannibal_rate * row["baseline_margin"])
    
    # Halo Benefit: If cannibalization rate is negative, it means promo helps category
    halo_benefit = 0
    if raw_cannibal_rate < 0:
        halo_benefit = abs(raw_cannibal_rate) * increment_sales * row["baseline_margin"]
    
    # 4. Net Profit Impact (including halo benefit)
    net_profit_impact = volume_effect + price_effect + cannibalization_cost + halo_benefit
    
    # 5. ROI Calculation
    investment = markdown_cost
    
    # FIX: Replace arbitrary ±999% cap with meaningful metric
    # For zero-investment cases (e.g., Display promos), use "Profit per Promo Week"
    promo_week_count = len(promo_weekly_sales) if len(promo_weekly_sales) > 0 else 1
    profit_per_promo_week = net_profit_impact / promo_week_count
    
    if investment < 1: 
        ROI = float('nan')  # ROI undefined when no investment
        roi_note = f"No Cost → use Profit/Promo Week: ${profit_per_promo_week:+,.2f}"
    else:
        ROI = net_profit_impact / investment
        roi_note = "Standard"

    results.append({
        "Commodity": commodity,
        "Baseline Profit": row["baseline_profit"],
        "Lift Source": lift_source,
        "Lift %": sales_lift_pct * 100,
        "Sales Lift (%)": sales_lift_pct * 100,
        "Volume Effect": volume_effect,
        "Price Effect": price_effect,
        "Cannibalization Cost": cannibalization_cost,
        "Halo Benefit": halo_benefit,
        "Net Profit Impact": net_profit_impact,
        "Profit Impact ($)": net_profit_impact,
        "Investment ($)": investment,
        "ROI (%)": ROI * 100 if not pd.isna(ROI) else float('nan'),
        "Profit/Promo Week ($)": profit_per_promo_week,
        "ROI Note": roi_note,
        "Cannibal Rate Used": cannibal_rate,
        "Halo Rate": min(0, raw_cannibal_rate),
        "P-value (Lift)": p_value,
        "Significant": is_significant
    })


waterfall_df = pd.DataFrame(results)
waterfall_df.to_csv(os.path.join(RESULTS_DIR, "product_profit_waterfall.csv"), index=False)

# Waterfall Chart Visualization (Proper stacked waterfall)
for _, row in waterfall_df.iterrows():
    fig, ax = plt.subplots(figsize=(10, 6))
    components = ['Volume Effect', 'Price Effect', 'Cannibalization', 'Net Impact']
    values = [row['Volume Effect'], row['Price Effect'], row['Cannibalization Cost'], row['Net Profit Impact']]
    
    # Colors based on positive/negative values
    bar_colors = []
    for i, v in enumerate(values):
        if i == len(values) - 1:  # Net Impact
            bar_colors.append('#2563EB' if v > 0 else '#DC2626')
        elif v >= 0:
            bar_colors.append('#059669')  # Green for positive
        else:
            bar_colors.append('#DC2626')  # Red for negative
    
    # Calculate proper bottom positions for waterfall
    # Component bars stack from running sum; Net Impact bar starts from 0
    bottoms = [0.0]  # Volume Effect starts at 0
    for v in values[:-2]:  # Running sum for Price Effect, Cannibalization
        bottoms.append(bottoms[-1] + v)
    # Net Impact bar starts from 0 (it's the final result, not stacked)
    bottoms.append(0.0)
    
    # For negative values, bottom needs adjustment (bar goes downward from bottom)
    adjusted_bottoms = []
    for b, v in zip(bottoms, values):
        if v >= 0:
            adjusted_bottoms.append(b)
        else:
            adjusted_bottoms.append(b + v)  # Shift bottom down by value
    
    bars = ax.bar(components, [abs(v) for v in values], bottom=adjusted_bottoms, 
                  color=bar_colors, edgecolor='white', linewidth=1.5, width=0.6)
    
    # Add connector lines between waterfall bars
    for i in range(len(values) - 2):  # Connect component bars
        conn_y = bottoms[i] + values[i]
        ax.plot([i - 0.3, i + 1.3], [conn_y, conn_y], color='gray', linewidth=0.8, linestyle='--', alpha=0.6)
    
    # Add value labels on bars
    for bar_obj, v in zip(bars, values):
        if abs(v) < 10:
            label = f'${v:+,.2f}'
        else:
            label = f'${v:+,.0f}'
        y_pos = bar_obj.get_y() + bar_obj.get_height() / 2
        ax.text(bar_obj.get_x() + bar_obj.get_width() / 2, y_pos, label,
                ha='center', va='center', fontsize=10, fontweight='bold', color='white')
    
    ax.axhline(0, color='black', linewidth=0.8)
    ax.set_title(f"Profit Waterfall: {row['Commodity']}\nNet Impact: ${row['Net Profit Impact']:+,.2f}", 
                 fontsize=13, fontweight='bold')
    ax.set_ylabel("Weekly Profit Impact ($)")
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    
    fig.tight_layout()
    fig.savefig(os.path.join(OUTPUT_DIR, f"waterfall_{row['Commodity']}.png"), dpi=150, facecolor='white')
    plt.close(fig)

# ------------------------------------------------------------------------------
# 4. OPTIMIZATION MATRIX (BCG Style)
# ------------------------------------------------------------------------------
log("Generating Optimization Matrix...")

# X-axis: ROI%, Y-axis: Sales Lift %
matrix_data = pd.merge(waterfall_df, profit_pivot, left_on="Commodity", right_on="commodity")
matrix_data["Sales Lift (%)"] = (matrix_data["promo_sales"] - matrix_data["baseline_sales"]) / matrix_data["baseline_sales"] * 100

plt.figure(figsize=(10, 8))
sns.scatterplot(data=matrix_data, x="ROI (%)", y="Sales Lift (%)", hue="Commodity", s=300, palette="viridis")

# FIX #4: Data-driven thresholds using median
median_lift = matrix_data["Sales Lift (%)"].median()
log(f"  BCG Threshold: Median Lift = {median_lift:.1f}%")

# Quadrant Lines
plt.axvline(x=0, color='gray', linestyle='--') # Positive/Negative ROI
plt.axhline(y=median_lift, color='gray', linestyle='--', label=f'Median Lift ({median_lift:.1f}%)')

# Annotations
for i, row in matrix_data.iterrows():
    plt.text(row["ROI (%)"]+2, row["Sales Lift (%)"]+1, row["Commodity"], fontsize=11)

plt.title("Promo Optimization Matrix: Sales Lift vs Profit ROI")
plt.xlabel("Profit ROI (%) - (Net Impact / Investment)")
plt.ylabel("Sales Lift (%) - (Volume Growth)")
plt.legend()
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
    
    # FIX #4: Use data-driven threshold (median) instead of hardcoded 20%
    if roi > 0 and lift > median_lift:
        status = "⭐ Star (Hero Item)"
        action = "Maintain Frequency & Maximize Visibility"
    elif roi > 0 and lift <= median_lift: 
        status = "🐄 Cash Cow (Profit Driver)"
        action = "Reduce Discount Depth (Maximize Margin)"
    elif roi <= 0 and lift > median_lift:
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
        "Lift": f"{lift:.1f}%",
        "BCG Threshold (Median Lift)": f"{median_lift:.1f}%"
    })

pd.DataFrame(recos).to_csv(os.path.join(RESULTS_DIR, "strategic_recommendations.csv"), index=False)
log("Step 3 Analysis Complete!")
