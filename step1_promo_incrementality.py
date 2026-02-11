"""
================================================================================
Step 1: Promo Incrementality Analysis (Day 1) - REFACTORED
================================================================================
Promotion Effectiveness Deep Dive — Causal Inference & Profit Analysis

Research Questions:
  1. Which SPECIFIC promotion types (e.g., Display Ends, Feature Large) CAUSALLY increase sales?
  2. What is the TRUE incremental profit (using category-specific margins)?
  3. How do Private Label products perform compared to National Brands?

Methods:
  - Commodity-Specific Margin Logic (with Private Label Bonus)
  - Granular Fixed Effects Panel Regression (Store + Week FE)
  - Drill-down into specific Feature and Display descriptions
  - Interaction Effects (Maintained at binary level for robustness)

Output:
  - Granular Promo Leaderboard (ranked by incremental profit)
  - Budget Reallocation Recommendations
  - Visualizations (Detailed treatment effects)

Author: Senior Retail Data Strategist
================================================================================
"""

import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')  # Non-interactive backend
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import seaborn as sns
import statsmodels.api as sm
import warnings
import os
import json
from datetime import datetime

warnings.filterwarnings('ignore')

# ── Configuration ─────────────────────────────────────────────────────────────
OUTPUT_DIR     = "output"
CLEAN_DATA_DIR = os.path.join(OUTPUT_DIR, "clean_data")
CHARTS_DIR     = os.path.join(OUTPUT_DIR, "charts", "step1_promo_incrementality")
RESULTS_DIR    = os.path.join(OUTPUT_DIR, "results")

os.makedirs(CHARTS_DIR, exist_ok=True)
os.makedirs(RESULTS_DIR, exist_ok=True)

# ── Margin Configuration (Industry Benchmarks) ───────────────────────────────
# Base margins by commodity
COMMODITY_MARGINS = {
    "syrups":        0.40,
    "pasta sauce":   0.35,
    "pancake mixes": 0.35,
    "pasta":         0.30,
}

# Bonus margin for Private Label (Vertical Integration benefit)
PRIVATE_LABEL_BONUS = 0.10
PRIVATE_LABEL_BRANDS = ["Private Label", "Private Label Premium"]

# ── Style Configuration ──────────────────────────────────────────────────────
plt.style.use('seaborn-v0_8-whitegrid')
COLORS = {
    "primary":   "#2563EB",
    "secondary": "#7C3AED",
    "success":   "#059669",
    "danger":    "#DC2626",
    "warning":   "#D97706",
    "neutral":   "#6B7280",
    "blue":      "#3B82F6",
    "purple":    "#8B5CF6",
    "green":     "#10B981",
    "orange":    "#F59E0B",
    "red":       "#EF4444",
}

# ── Helper Functions ─────────────────────────────────────────────────────────
def print_header(title: str, char: str = "=", width: int = 80):
    print(f"\n{char * width}")
    print(f"  {title}")
    print(f"{char * width}")

def print_subheader(title: str):
    print(f"\n  ── {title} {'─' * max(1, 60 - len(title))}")

def print_stat(label: str, value, indent: int = 4):
    print(f"{' ' * indent}• {label}: {value}")

def save_chart(fig, filename: str):
    """Save chart and close figure."""
    path = os.path.join(CHARTS_DIR, filename)
    fig.savefig(path, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print_stat("Chart saved", path)

def get_margin(row):
    """Calculate specific margin for a product."""
    # 1. Base margin from commodity
    base = COMMODITY_MARGINS.get(row["commodity"], 0.30) # Default 30% if unknown
    
    # 2. Private Label Bonus
    bonus = 0.0
    if row["brand"] in PRIVATE_LABEL_BRANDS:
        bonus = PRIVATE_LABEL_BONUS
        
    return base + bonus

# ==============================================================================
#  SECTION 1: Load & Prepare Data
# ==============================================================================
print_header("SECTION 1: Loading & Preparing Data")

df = pd.read_csv(os.path.join(CLEAN_DATA_DIR, "analysis_ready.csv"))
print_stat("Rows", f"{len(df):,}")

# ── 1.1 Calculate True Profit (Scorecard Logic) ──────────────────────────────
print_subheader("Calculating True Profit (Margin Logic)")

# Apply margin logic
df["margin_pct"] = df.apply(get_margin, axis=1)
df["gross_profit_true"] = df["dollar_sales"] * df["margin_pct"]

print("    Margin Samples:")
print(df[["commodity", "brand", "margin_pct"]].drop_duplicates().head(10).to_string(index=False))

# ── 1.2 Feature Engineering: Drill Down Dummies ──────────────────────────────
print_subheader("Feature Engineering: Drill-Down Dummies")

# Normalize descriptions
df["feature_desc"] = df["feature_desc"].fillna("Not on Feature")
df["display_desc"] = df["display_desc"].fillna("Not on Display")

# Identify top Feature/Display types (exclude "Not on ...")
top_features = [x for x in df["feature_desc"].unique() if x != "Not on Feature"]
top_displays = [x for x in df["display_desc"].unique() if x != "Not on Display"]

print_stat("Feature Types", top_features)
print_stat("Display Types", top_displays)

# Create dummy columns manually to ensure we know the names
feature_cols = []
for desc in top_features:
    col_name = f"feat_{desc.replace(' ', '_').replace('/', '_')}"
    df[col_name] = (df["feature_desc"] == desc).astype(int)
    feature_cols.append(col_name)

display_cols = []
for desc in top_displays:
    col_name = f"disp_{desc.replace(' ', '_').replace('/', '_')}"
    df[col_name] = (df["display_desc"] == desc).astype(int)
    display_cols.append(col_name)

# Coupon is already binary in 'coupon' column, ensure it's int
df["coupon_used"] = df["coupon"].astype(int)

# ==============================================================================
#  SECTION 2: Aggregate to Store-Week-UPC Panel
# ==============================================================================
print_header("SECTION 2: Creating Store-Week-UPC Panel")

# Aggregation dictionary
agg_dict = {
    "dollar_sales":      "sum",
    "units":             "sum",
    "gross_profit_true": "sum",
    "coupon_used":       "max",
    "margin_pct":        "mean", # Weighted average conceptually, but usually static per UPC
}
# Add dynamic feature/display columns to aggregation
for col in feature_cols + display_cols:
    agg_dict[col] = "max"

panel = df.groupby(["store", "week", "upc", "commodity", "brand"]).agg(agg_dict).reset_index()

# Log transformations
panel["dollar_sales"] = panel["dollar_sales"].clip(lower=0)
panel["units"]        = panel["units"].clip(lower=0)
panel["unit_price"]   = np.where(panel["units"] > 0, panel["dollar_sales"] / panel["units"], np.nan)
panel["log_sales"]    = np.log1p(panel["dollar_sales"])
panel["log_unit_price"] = np.log1p(panel["unit_price"])

# Basic binary flags for summary
panel["has_feature_any"] = panel[feature_cols].max(axis=1)
panel["has_display_any"] = panel[display_cols].max(axis=1)

print_stat("Panel Rows", f"{len(panel):,}")

# ==============================================================================
#  SECTION 3: Fixed Effects Regression (Drill-Down)
# ==============================================================================
print_header("SECTION 3: Fixed Effects Regression (Drill-Down)")

# Setup Panel for FE
panel_fe = panel.dropna(subset=["log_sales", "log_unit_price"] + feature_cols + display_cols).copy()
panel_fe = panel_fe[np.isfinite(panel_fe["log_sales"]) & np.isfinite(panel_fe["log_unit_price"])]

# Demeaning (Within Transformation)
print("    Computing within-transformation (demeaning)...")

cols_to_demean = ["log_sales", "log_unit_price", "coupon_used"] + feature_cols + display_cols

# 1. Store Means
store_means = panel_fe.groupby("store")[cols_to_demean].transform("mean")
# 2. Week Means
week_means = panel_fe.groupby("week")[cols_to_demean].transform("mean")
# 3. Grand Means
grand_means = panel_fe[cols_to_demean].mean()

# Transform
for col in cols_to_demean:
    panel_fe[f"{col}_within"] = (panel_fe[col] - store_means[col] 
                                 - week_means[col] + grand_means[col])

# Regression: Log Sales ~ Price + Specific Features + Specific Displays + Coupon
X_cols = [f"{c}_within" for c in feature_cols + display_cols] + \
         ["coupon_used_within", "log_unit_price_within"]
Y = panel_fe["log_sales_within"]
X = sm.add_constant(panel_fe[X_cols])

model = sm.OLS(Y, X).fit(cov_type='HC1')

print_subheader("Model Results: Granular Promo Effects")
results_summary = []

for name in model.params.index:
    if name == "const": continue
    
    # Map back to original name for display
    clean_name = name.replace("_within", "").replace("feat_", "Feature: ").replace("disp_", "Display: ").replace("coupon_used", "Coupon")
    
    coef = model.params[name]
    pval = model.pvalues[name]
    pct_effect = (np.exp(coef) - 1) * 100
    
    results_summary.append({
        "Variable": clean_name,
        "Coefficient": coef,
        "Lift %": pct_effect,
        "P-value": pval,
        "Significant": pval < 0.05
    })

# Print Table
res_df = pd.DataFrame(results_summary).sort_values("Lift %", ascending=False)
print(res_df[["Variable", "Lift %", "P-value", "Significant"]].round(4).to_string(index=False))


# ==============================================================================
#  SECTION 4: Calculate Incremental Profit (Leaderboard)
# ==============================================================================
print_header("SECTION 4: Incremental Profit Leaderboard (Drill-Down)")

leaderboard = []

for item in results_summary:
    var_name_within = [c for c in X_cols if item["Variable"].replace("Feature: ", "feat_").replace("Display: ", "disp_").replace("Coupon", "coupon_used") in c][0]
    original_col = var_name_within.replace("_within", "")
    
    if "price" in original_col: continue
    
    # Calculate Impact
    # 1. Identify treated occasions
    treated_mask = panel[original_col] == 1
    treated_data = panel[treated_mask]
    
    if len(treated_data) == 0: continue
    
    # 2. Average Sales & Margin
    avg_sales_treated = treated_data["dollar_sales"].mean()
    avg_margin_treated = treated_data["margin_pct"].mean() # Weighted margin
    n_occasions = len(treated_data)
    
    # 3. Incremental Calculation
    # Lift % is from Causal Model (Coefficient)
    lift_pct = item["Lift %"] / 100
    
    # Base Sales = Actual / (1 + Lift)
    base_sales = avg_sales_treated / (1 + lift_pct)
    
    # Incremental Sales
    incr_sales_per_occ = base_sales * lift_pct
    
    # Incremental Profit (using true margin)
    incr_profit_per_occ = incr_sales_per_occ * avg_margin_treated
    
    total_incr_profit = incr_profit_per_occ * n_occasions
    
    leaderboard.append({
        "Tactic": item["Variable"],
        "Lift %": round(item["Lift %"], 1),
        "Avg Margin %": round(avg_margin_treated * 100, 1),
        "Incr Sales/Occ ($)": round(incr_sales_per_occ, 2),
        "Incr Profit/Occ ($)": round(incr_profit_per_occ, 2),
        "Occasions": n_occasions,
        "Total Incr Profit ($)": round(total_incr_profit, 0),
        "Significance": "⭐⭐⭐" if item["P-value"] < 0.01 else "⭐⭐" if item["P-value"] < 0.05 else "❌"
    })

lb_df = pd.DataFrame(leaderboard).sort_values("Total Incr Profit ($)", ascending=False)
print(lb_df.to_string(index=False))

# Export
lb_path = os.path.join(RESULTS_DIR, "detailed_promo_leaderboard.csv")
lb_df.to_csv(lb_path, index=False)
print_stat("Leaderboard saved", lb_path)


# ==============================================================================
#  SECTION 5: Visualizations
# ==============================================================================
print_header("SECTION 5: Visualizations")

# 5.1 Effectiveness Chart (Lift vs Profit)
fig, ax = plt.subplots(figsize=(12, 8))

# Filter significant only for cleanliness
plot_data = lb_df[lb_df["Significance"] != "❌"].copy()

# Scatter plot
sc = ax.scatter(plot_data["Lift %"], plot_data["Incr Profit/Occ ($)"], 
                s=plot_data["Occasions"] / 20, # Size by frequency
                c=plot_data.index, cmap="viridis", alpha=0.7, edgecolors="black")

# Labels
for idx, row in plot_data.iterrows():
    ax.text(row["Lift %"] + 1, row["Incr Profit/Occ ($)"], row["Tactic"], fontsize=9, fontweight='bold')

ax.set_xlabel("Causal Sales Lift (%)", fontsize=12)
ax.set_ylabel("Incremental Profit per Occasion ($)", fontsize=12)
ax.set_title("Promo Effectiveness Matrix: Drill-Down Analysis\n(Size = Frequency of Tactic)", fontsize=14, fontweight='bold')
ax.grid(True, linestyle='--', alpha=0.6)

# Add quadrants
avg_lift = plot_data["Lift %"].mean()
avg_prof = plot_data["Incr Profit/Occ ($)"].mean()
ax.axhline(avg_prof, color='red', linestyle=':', alpha=0.5)
ax.axvline(avg_lift, color='red', linestyle=':', alpha=0.5)

ax.text(plot_data["Lift %"].max(), plot_data["Incr Profit/Occ ($)"].max(), "HERO TACTICS 🏆", 
        ha='right', va='top', color='green', fontweight='bold', fontsize=12)

save_chart(fig, "06_promo_effectiveness_matrix.png")

# 5.2 Private Label vs National Brand Analysis
print_subheader("Private Label vs National Brand Analysis")

# Define Private Label flag
panel["is_private_label"] = panel["brand"].isin(PRIVATE_LABEL_BRANDS).astype(int)

# Simple comparison of lift (using interaction in a quick separate regression)
# Log Sales ~ ... + Has_Promo + Has_Promo*Is_PL
panel["has_any_promo_binary"] = ((panel["has_feature_any"]==1) | (panel["has_display_any"]==1) | (panel["coupon_used"]==1)).astype(int)

panel_pl = panel.copy()
# Simplify for PL analysis: just look at "Any Promo" effect
# Demean
for col in ["has_any_promo_binary", "is_private_label"]:
    panel_pl[f"{col}_within"] = (panel_pl[col] - panel_pl.groupby("store")[col].transform("mean") 
                                 - panel_pl.groupby("week")[col].transform("mean") + panel_pl[col].mean())

# Interaction manually
panel_pl["promo_x_pl"] = panel_pl["has_any_promo_binary"] * panel_pl["is_private_label"]
panel_pl["promo_x_pl_within"] = (panel_pl["promo_x_pl"] - panel_pl.groupby("store")["promo_x_pl"].transform("mean")
                                 - panel_pl.groupby("week")["promo_x_pl"].transform("mean") + panel_pl["promo_x_pl"].mean())

Y_pl = panel_pl["log_sales_within"]
X_pl = panel_pl[["has_any_promo_binary_within", "promo_x_pl_within", "log_unit_price_within"]]
X_pl = sm.add_constant(X_pl)

model_pl = sm.OLS(Y_pl, X_pl).fit(cov_type='HC1')

base_lift = (np.exp(model_pl.params["has_any_promo_binary_within"]) - 1) * 100
pl_interaction = (np.exp(model_pl.params["promo_x_pl_within"]) - 1) * 100
pl_total_lift = base_lift + pl_interaction

print(f"    National Brand Promo Lift: {base_lift:.2f}%")
print(f"    Private Label Promo Lift:  {pl_total_lift:.2f}% (Interaction: {pl_interaction:+.2f}%)")

# ==============================================================================
#  DONE
# ==============================================================================
print_header("STEP 1 REFACTOR COMPLETE ✓")
print(f"""
  Output:
  - {lb_path}
  - {os.path.join(CHARTS_DIR, "06_promo_effectiveness_matrix.png")}
""")
