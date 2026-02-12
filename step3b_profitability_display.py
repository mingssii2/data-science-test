"""
Step 3b: Profitability Analysis (Display Only)
Focus: Quantify ROI of Display-driven promotions.
Hypothesis: Display is more profitable than Price Cuts because it drives volume
            without destroying margin.

Methodology (Aligned with Step 3):
- Isolate PURE Display weeks (no concurrent price cut = no confounding)
- Use Baseline = Pure Clean weeks (no promo at all)
- Apply Cannibalization adjustment from Step 2
- Calculate Waterfall: Volume Effect → Price Effect → Cannibalization → Net Impact
- ROI = Net Impact / Investment (consistent with Step 3 formula)
"""

import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
import os
from scipy import stats

# Configuration
CLEAN_DATA_DIR = "output/clean_data"
RESULTS_DIR_STEP2 = "output/results"
RESULTS_DIR = "output/results/step3b_display"
OUTPUT_DIR = "output/charts/step3b_display"
os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(RESULTS_DIR, exist_ok=True)

plt.style.use('seaborn-v0_8-whitegrid')
sns.set_theme(style="whitegrid")

# ==============================================================================
# 1. LOAD & PREPARE DATA
# ==============================================================================
print("=" * 60)
print("Step 3b: Display-Only Profitability Analysis")
print("=" * 60)

print("\nLoading data...")
df = pd.read_csv(os.path.join(CLEAN_DATA_DIR, "analysis_ready.csv"))

# Load Cost Data
try:
    cost_df = pd.read_csv(os.path.join(CLEAN_DATA_DIR, "products_master_with_cost.csv"))
    cost_map = cost_df.set_index("upc")["unit_cost"].to_dict()
    df["cost"] = df["upc"].map(cost_map)
    
    # Fallback Cost logic (same as Step 3)
    df["ref_price"] = df["regular_price"] if "regular_price" in df.columns else df["unit_price"]
    df["cost"] = df["cost"].fillna(df["ref_price"] * 0.70)
except FileNotFoundError:
    print("⚠️ Cost data not found, using assumed 30% margin.")
    df["cost"] = df["unit_price"] * 0.7

# Load Cannibalization Data from Step 2
print("Loading Cannibalization Data...")
try:
    cannibal_df = pd.read_csv(os.path.join(RESULTS_DIR_STEP2, "cannibalization_summary.csv"), encoding='utf-8-sig')
    cannibal_df.columns = [c.strip() for c in cannibal_df.columns]
    
    if "Commodity" not in cannibal_df.columns:
        if "commodity" in cannibal_df.columns:
            cannibal_df = cannibal_df.rename(columns={"commodity": "Commodity"})
        else:
            cannibal_df.rename(columns={cannibal_df.columns[0]: "Commodity"}, inplace=True)
    
    cannibal_map = cannibal_df.set_index("Commodity")["Cannibalization Rate"].to_dict()
    print(f"  ✅ Loaded Cannibalization Map with {len(cannibal_map)} items.")
except Exception as e:
    print(f"  ⚠️ Cannibalization data not loaded: {e}. Using 0% rate.")
    cannibal_map = {}

# ==============================================================================
# 2. CALCULATE PROFIT & AGGREGATE
# ==============================================================================
print("Calculating profit metrics...")

df["gross_profit"] = df["dollar_sales"] - (df["units"] * df["cost"])
df["is_display"] = df["has_display"].fillna(0).astype(int)
df["is_promo"] = df["has_any_promo"].fillna(0).astype(int)
df["units"] = df["units"].fillna(0)

# FIX #1: Create price-promo flag that EXCLUDES display
# has_any_promo includes has_display, so we need a separate flag
df["is_price_promo"] = (
    (df["has_feature"].fillna(0).astype(int) == 1) |
    (df["coupon"].fillna(0).astype(int) == 1)
).astype(int)

# Aggregation to Weekly Level (Store-Week-Commodity)
print("Aggregating to Store-Week level...")
weekly_df = df.groupby(["commodity", "store", "week"]).agg(
    weekly_sales=("dollar_sales", "sum"),
    weekly_profit=("gross_profit", "sum"),
    weekly_units=("units", "sum"),
    is_display_week=("is_display", "max"),
    is_promo_week=("is_promo", "max"),
    is_price_promo_week=("is_price_promo", "max")  # Feature/Coupon only
).reset_index()

# Weekly margin
weekly_df["weekly_margin"] = weekly_df["weekly_profit"] / weekly_df["weekly_sales"]

# ==============================================================================
# 3. DEFINE CLEAN GROUPS (Causal Inference Best Practice)
# ==============================================================================
# FIX #1: Pure Display = Display ON, but NO Feature/Coupon (price-based promo)
# Previously this used is_promo_week which INCLUDES display → always empty!
# Now we use is_price_promo_week which only checks Feature/Coupon
weekly_df["is_pure_display"] = (
    (weekly_df["is_display_week"] == 1) & (weekly_df["is_price_promo_week"] == 0)
).astype(int)

# Pure Baseline: No display, no promo at all
weekly_df["is_pure_baseline"] = (
    (weekly_df["is_display_week"] == 0) & (weekly_df["is_promo_week"] == 0)
).astype(int)

# Display + Price Cut (mixed treatment — for reference)
weekly_df["is_display_mixed"] = (
    (weekly_df["is_display_week"] == 1) & (weekly_df["is_price_promo_week"] == 1)
).astype(int)

display_pure = weekly_df[weekly_df["is_pure_display"] == 1]
display_mixed = weekly_df[weekly_df["is_display_mixed"] == 1]
baseline_weeks = weekly_df[weekly_df["is_pure_baseline"] == 1]

print(f"\n  Pure Display Only weeks: {len(display_pure):,}")
print(f"  Display+PriceCut weeks: {len(display_mixed):,}")
print(f"  Pure Baseline weeks:    {len(baseline_weeks):,}")

# If pure display has very few observations, fall back to all display weeks
if len(display_pure) < 10:
    print("  ⚠️ Very few pure display weeks found. Using all display weeks instead.")
    display_pure = weekly_df[weekly_df["is_display_week"] == 1]
    isolation_note = "All Display (mixed)"
else:
    isolation_note = "Pure Display Only (no price cut)"

# ==============================================================================
# 4. PROFIT WATERFALL ANALYSIS (Consistent with Step 3)
# ==============================================================================
print("\nAnalyzing profit waterfall per commodity...")

def get_commodity_stats(data):
    """Get mean weekly stats per commodity."""
    return data.groupby("commodity").agg(
        avg_sales=("weekly_sales", "mean"),
        avg_profit=("weekly_profit", "mean"),
        avg_units=("weekly_units", "mean"),
        avg_margin=("weekly_margin", "mean"),
        n_weeks=("week", "count")
    )

disp_stats = get_commodity_stats(display_pure)
base_stats = get_commodity_stats(baseline_weeks)

results = []
for commodity in base_stats.index:
    if commodity not in disp_stats.index:
        print(f"  ⚠️ No display data for {commodity}, skipping.")
        continue
    
    # Baseline metrics
    base_sales = base_stats.loc[commodity, "avg_sales"]
    base_profit = base_stats.loc[commodity, "avg_profit"]
    base_units = base_stats.loc[commodity, "avg_units"]
    base_margin = base_stats.loc[commodity, "avg_margin"]
    
    # Display metrics
    disp_sales = disp_stats.loc[commodity, "avg_sales"]
    disp_profit = disp_stats.loc[commodity, "avg_profit"]
    disp_units = disp_stats.loc[commodity, "avg_units"]
    
    # Sales Lift
    sales_lift_pct = (disp_sales - base_sales) / base_sales if base_sales > 0 else 0
    
    # FIX #3: Statistical Significance Test (Mann-Whitney U)
    disp_weekly_sales = display_pure[display_pure["commodity"] == commodity]["weekly_sales"]
    base_weekly_sales = baseline_weeks[baseline_weeks["commodity"] == commodity]["weekly_sales"]
    
    if len(disp_weekly_sales) >= 5 and len(base_weekly_sales) >= 5:
        stat, p_value = stats.mannwhitneyu(
            disp_weekly_sales, base_weekly_sales, alternative='two-sided'
        )
        is_significant = p_value < 0.05
    else:
        p_value = float('nan')
        is_significant = False
        print(f"  ⚠️ {commodity}: Too few samples for statistical test (display={len(disp_weekly_sales)}, baseline={len(base_weekly_sales)})")
    
    # Waterfall Decomposition (Same framework as Step 3)
    # Volume Effect = Incremental Sales * Baseline Margin
    increment_sales = base_sales * sales_lift_pct
    volume_effect = increment_sales * base_margin
    
    # Price Effect (Markdown Cost)
    # Display typically doesn't involve price cuts, so this should be ~0 for pure display
    if base_units > 0:
        base_price_implied = base_sales / base_units
    else:
        base_price_implied = 0
    
    if disp_units > 0:
        disp_price_implied = disp_sales / disp_units
    else:
        disp_price_implied = base_price_implied
    
    price_diff = base_price_implied - disp_price_implied
    markdown_per_unit = max(0, price_diff)  # Only count actual discounts
    
    promo_units_theo = base_units * (1 + sales_lift_pct)
    markdown_cost = promo_units_theo * markdown_per_unit
    price_effect = -markdown_cost
    
    # Cannibalization (Fix #6: Track halo effect separately)
    raw_cannibal_rate = cannibal_map.get(commodity, 0)
    cannibal_rate = max(0, raw_cannibal_rate)
    cannibalization_cost = -1 * (increment_sales * cannibal_rate * base_margin)
    
    # Halo Benefit: If cannibalization rate is negative, it means promo helps category
    halo_benefit = 0
    if raw_cannibal_rate < 0:
        halo_benefit = abs(raw_cannibal_rate) * increment_sales * base_margin
    
    # Net Profit Impact (including halo benefit)
    net_profit_impact = volume_effect + price_effect + cannibalization_cost + halo_benefit
    
    # ROI (Consistent with Step 3)
    investment = markdown_cost  # For display, this is often ~0 (no markdown)
    if investment < 1:
        if net_profit_impact > 0:
            ROI = 9.99  # Cap at 999%
        else:
            ROI = -9.99
    else:
        ROI = net_profit_impact / investment
    
    results.append({
        "Commodity": commodity,
        "Baseline Sales ($)": base_sales,
        "Display Sales ($)": disp_sales,
        "Sales Lift (%)": sales_lift_pct * 100,
        "Baseline Profit ($)": base_profit,
        "Display Profit ($)": disp_profit,
        "Volume Effect": volume_effect,
        "Price Effect": price_effect,
        "Cannibalization Cost": cannibalization_cost,
        "Halo Benefit": halo_benefit,
        "Profit Impact ($)": net_profit_impact,  # Consistent name with Step 3
        "Net Profit Impact": net_profit_impact,
        "Investment ($)": investment,
        "ROI (%)": ROI * 100,
        "Cannibal Rate Used": cannibal_rate,
        "Halo Rate": min(0, raw_cannibal_rate),
        "P-value (Lift)": p_value,
        "Significant": is_significant,
        "Isolation": isolation_note,
        "N Display Weeks": int(disp_stats.loc[commodity, "n_weeks"]),
        "N Baseline Weeks": int(base_stats.loc[commodity, "n_weeks"])
    })

res_df = pd.DataFrame(results)
res_df.to_csv(os.path.join(RESULTS_DIR, "display_profitability.csv"), index=False)
print(f"\n  ✅ Saved profitability analysis: {len(res_df)} commodities")

# ==============================================================================
# 5. WATERFALL CHART (Same style as Step 3)
# ==============================================================================
print("\nGenerating waterfall charts...")

for _, row in res_df.iterrows():
    fig, ax = plt.subplots(figsize=(10, 6))
    components = ['Volume Effect', 'Price Effect', 'Cannibalization', 'Net Impact']
    values = [row['Volume Effect'], row['Price Effect'], row['Cannibalization Cost'], row['Net Profit Impact']]
    
    # Colors
    bar_colors = []
    for i, v in enumerate(values):
        if i == len(values) - 1:
            bar_colors.append('#7C3AED' if v > 0 else '#DC2626')  # Purple for display
        elif v >= 0:
            bar_colors.append('#059669')
        else:
            bar_colors.append('#DC2626')
    
    # Bottoms for waterfall
    bottoms = [0.0]
    for v in values[:-2]:
        bottoms.append(bottoms[-1] + v)
    bottoms.append(0.0)  # Net Impact starts from 0
    
    adjusted_bottoms = []
    for b, v in zip(bottoms, values):
        adjusted_bottoms.append(b if v >= 0 else b + v)
    
    bars = ax.bar(components, [abs(v) for v in values], bottom=adjusted_bottoms,
                  color=bar_colors, edgecolor='white', linewidth=1.5, width=0.6)
    
    # Connector lines
    for i in range(len(values) - 2):
        conn_y = bottoms[i] + values[i]
        ax.plot([i - 0.3, i + 1.3], [conn_y, conn_y], color='gray', linewidth=0.8, linestyle='--', alpha=0.6)
    
    # Value labels
    for bar_obj, v in zip(bars, values):
        if abs(v) < 10:
            label = f'${v:+,.2f}'
        else:
            label = f'${v:+,.0f}'
        y_pos = bar_obj.get_y() + bar_obj.get_height() / 2
        ax.text(bar_obj.get_x() + bar_obj.get_width() / 2, y_pos, label,
                ha='center', va='center', fontsize=10, fontweight='bold', color='white')
    
    ax.axhline(0, color='black', linewidth=0.8)
    ax.set_title(f"Display-Only Waterfall: {row['Commodity']}\nNet Impact: ${row['Net Profit Impact']:+,.2f}",
                 fontsize=13, fontweight='bold')
    ax.set_ylabel("Weekly Profit Impact ($)")
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    
    fig.tight_layout()
    fig.savefig(os.path.join(OUTPUT_DIR, f"waterfall_{row['Commodity']}.png"), dpi=150, facecolor='white')
    plt.close(fig)

# ==============================================================================
# 6. SUMMARY CHART: Sales Lift vs Profit Lift
# ==============================================================================
print("Generating summary chart...")

fig, ax = plt.subplots(figsize=(10, 6))
x = np.arange(len(res_df))
width = 0.35

bars1 = ax.bar(x - width/2, res_df["Sales Lift (%)"], width, label="Sales Lift %", 
               color="#7C3AED", alpha=0.8)
# Profit Lift % = (Display Profit - Baseline Profit) / |Baseline Profit| * 100
profit_lift_pct = (res_df["Display Profit ($)"] - res_df["Baseline Profit ($)"]) / res_df["Baseline Profit ($)"].abs() * 100
bars2 = ax.bar(x + width/2, profit_lift_pct, width, label="Profit Lift %", 
               color="#059669", alpha=0.8)

ax.axhline(0, color='black', linewidth=0.8)
ax.set_xticks(x)
ax.set_xticklabels(res_df["Commodity"])
ax.set_ylabel("Lift (%)")
ax.set_title("Display Only: Sales Lift vs Profit Growth\n(Pure Display — No Price Cut Confounding)", 
             fontsize=13, fontweight='bold')
ax.legend()

# Add value labels
for bars in [bars1, bars2]:
    for bar_obj in bars:
        h = bar_obj.get_height()
        ax.text(bar_obj.get_x() + bar_obj.get_width() / 2, h + (1 if h >= 0 else -2),
                f'{h:.1f}%', ha='center', va='bottom' if h >= 0 else 'top', fontsize=9)

ax.spines['top'].set_visible(False)
ax.spines['right'].set_visible(False)

fig.tight_layout()
fig.savefig(os.path.join(OUTPUT_DIR, "display_profit_vs_sales.png"), dpi=150, facecolor='white')
plt.close(fig)

print("\n" + "=" * 60)
print("Step 3b Complete.")
print(f"  Results:  {RESULTS_DIR}")
print(f"  Charts:   {OUTPUT_DIR}")
print(f"  Isolation: {isolation_note}")
print("=" * 60)
