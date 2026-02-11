"""
================================================================================
Step 1: Promo Incrementality Analysis (Day 1) - FIXED COST MODEL
================================================================================
Promotion Effectiveness Deep Dive — Causal Inference & Profit Analysis

Research Questions:
  1. Which SPECIFIC promotion types (e.g., Display Ends, Feature Large) CAUSALLY increase sales?
  2. What is the TRUE incremental profit (using Fixed Unit Cost model)?
     - Profit = Sales - (Units * Fixed Cost)
     - This penalizes deep discounts where Sales drop but Cost remains constant.
  3. How do Private Label products perform compared to National Brands?

Methods:
  - Fixed Cost Model (Unit Cost derived from Regular Price & Category Margin in Step 0)
  - Granular Fixed Effects Panel Regression (Store + Week FE)
  - Drill-down into specific Feature and Display descriptions

Output:
  - Granular Promo Leaderboard (ranked by incremental profit)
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

# ==============================================================================
#  SECTION 1: Load & Prepare Data
# ==============================================================================
print_header("SECTION 1: Loading & Preparing Data")

df = pd.read_csv(os.path.join(CLEAN_DATA_DIR, "analysis_ready.csv"))
print_stat("Rows", f"{len(df):,}")

# ── 1.1 Calculate True Profit (Fixed Cost Logic) ─────────────────────────────
print_subheader("Calculating Profit (Fixed Cost Model)")

# Ensure unit_cost exists (from Step 0)
if "unit_cost" not in df.columns:
    raise ValueError("Column 'unit_cost' not found! Please re-run Step 0 cleaning.")

# Profit = Sales - (Units * Fixed Unit Cost)
df["const_cost_of_goods"] = df["units"] * df["unit_cost"]
df["gross_profit_true"]   = df["dollar_sales"] - df["const_cost_of_goods"]

# Calculate effective margin % just for reference (can be negative!)
df["effective_margin_pct"] = np.where(df["dollar_sales"] != 0, 
                                      df["gross_profit_true"] / df["dollar_sales"], 
                                      0)

print("    Profit Calculation Samples (Low Margin Check):")
low_margin = df[df["effective_margin_pct"] < 0.05].head(5)
if not low_margin.empty:
    print(low_margin[["commodity", "brand", "dollar_sales", "units", "unit_cost", "gross_profit_true", "effective_margin_pct"]].to_string(index=False))
else:
    print("    No extremely low margin transactions found in sample header.")

# ── 1.2 Feature Engineering: Drill Down Dummies ──────────────────────────────
print_subheader("Feature Engineering: Drill-Down Dummies")

df["feature_desc"] = df["feature_desc"].fillna("Not on Feature")
df["display_desc"] = df["display_desc"].fillna("Not on Display")

top_features = [x for x in df["feature_desc"].unique() if x != "Not on Feature"]
top_displays = [x for x in df["display_desc"].unique() if x != "Not on Display"]

print_stat("Feature Types", top_features)
print_stat("Display Types", top_displays)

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

df["coupon_used"] = df["coupon"].astype(int)

# ==============================================================================
#  SECTION 2: Aggregate to Store-Week-UPC Panel
# ==============================================================================
print_header("SECTION 2: Creating Store-Week-UPC Panel")

agg_dict = {
    "dollar_sales":      "sum",
    "units":             "sum",
    "gross_profit_true": "sum",
    "const_cost_of_goods": "sum",
    "coupon_used":       "max",
    "unit_cost":         "mean", # Should be constant per UPC ideally
}
for col in feature_cols + display_cols:
    agg_dict[col] = "max"

panel = df.groupby(["store", "week", "upc", "commodity", "brand"]).agg(agg_dict).reset_index()

# Log transformations
panel["dollar_sales"] = panel["dollar_sales"].clip(lower=0)
panel["units"]        = panel["units"].clip(lower=0)
panel["unit_price"]   = np.where(panel["units"] > 0, panel["dollar_sales"] / panel["units"], np.nan)
panel["log_sales"]    = np.log1p(panel["dollar_sales"])
panel["log_unit_price"] = np.log1p(panel["unit_price"])

# Helper flags
panel["has_feature_any"] = panel[feature_cols].max(axis=1)
panel["has_display_any"] = panel[display_cols].max(axis=1)

print_stat("Panel Rows", f"{len(panel):,}")


# ==============================================================================
#  SECTION 3: Fixed Effects Regression (Drill-Down)
# ==============================================================================
print_header("SECTION 3: Fixed Effects Regression (Drill-Down)")

panel_fe = panel.dropna(subset=["log_sales", "log_unit_price"] + feature_cols + display_cols).copy()
panel_fe = panel_fe[np.isfinite(panel_fe["log_sales"]) & np.isfinite(panel_fe["log_unit_price"])]

print("    Computing within-transformation (demeaning)...")

cols_to_demean = ["log_sales", "log_unit_price", "coupon_used"] + feature_cols + display_cols

# Vectorized Demeaning
for col in cols_to_demean:
    store_mean = panel_fe.groupby("store")[col].transform("mean")
    week_mean  = panel_fe.groupby("week")[col].transform("mean")
    grand_mean = panel_fe[col].mean()
    panel_fe[f"{col}_within"] = (panel_fe[col] - store_mean - week_mean + grand_mean)

X_cols = [f"{c}_within" for c in feature_cols + display_cols] + \
         ["coupon_used_within", "log_unit_price_within"]
Y = panel_fe["log_sales_within"]
X = sm.add_constant(panel_fe[X_cols])

model = sm.OLS(Y, X).fit(cov_type='HC1')

print_subheader("Model Results: Granular Promo Effects")
results_summary = []

for name in model.params.index:
    if name == "const": continue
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

res_df = pd.DataFrame(results_summary).sort_values("Lift %", ascending=False)
print(res_df[["Variable", "Lift %", "P-value", "Significant"]].round(4).to_string(index=False))


# ==============================================================================
#  SECTION 4: Incremental Profit Leaderboard (Drill-Down)
# ==============================================================================
print_header("SECTION 4: Incremental Profit Leaderboard (Fixed Cost Model)")

leaderboard = []

for item in results_summary:
    var_name_within = [c for c in X_cols if item["Variable"].replace("Feature: ", "feat_").replace("Display: ", "disp_").replace("Coupon", "coupon_used") in c][0]
    original_col = var_name_within.replace("_within", "")
    
    if "price" in original_col: continue
    
    # 1. Identify treated occasions
    treated_mask = panel[original_col] == 1
    treated_data = panel[treated_mask]
    
    if len(treated_data) == 0: continue
    
    # 2. Average metrics for treated group
    avg_sales = treated_data["dollar_sales"].mean()
    avg_cost  = treated_data["const_cost_of_goods"].mean()
    avg_profit = treated_data["gross_profit_true"].mean()
    n_occasions = len(treated_data)
    
    # 3. Incremental Calculation
    # Lift % comes from model (Effect on Sales)
    lift_pct = item["Lift %"] / 100
    
    if lift_pct <= 0:
        base_sales = avg_sales
        incr_sales = 0
    else:
        # Base Sales = Actual / (1 + Lift)
        base_sales = avg_sales / (1 + lift_pct)
        incr_sales = avg_sales - base_sales
    
    # Base Units (approximate via sales ratio)
    # Assumes price elasticity is handled in model, so Lift applies to Volume roughly same as Sales if price constant? 
    # Actually, if price dropped, Lift in Vol > Lift in Sales.
    # But for profit, we need cost impact.
    # Let's approximate: Incr Units = Incr Sales / Avg Unit Price during promo
    avg_unit_price = treated_data["unit_price"].mean()
    incr_units = incr_sales / avg_unit_price if avg_unit_price > 0 else 0
    
    # Cost of Incremental Units
    # We use average unit_cost for this group
    avg_unit_cost = treated_data["unit_cost"].mean()
    incr_cost = incr_units * avg_unit_cost
    
    # Incremental Profit = Incr Sales - Incr Cost
    incr_profit = incr_sales - incr_cost
    
    total_incr_profit = incr_profit * n_occasions
    
    leaderboard.append({
        "Tactic": item["Variable"],
        "Lift %": round(item["Lift %"], 1),
        "Avg Sales ($)": round(avg_sales, 2),
        "Avg Profit ($)": round(avg_profit, 2),
        "Incr Profit/Occ ($)": round(incr_profit, 2),
        "Total Incr Profit ($)": round(total_incr_profit, 0),
        "Significance": "⭐⭐⭐" if item["P-value"] < 0.01 else "⭐⭐" if item["P-value"] < 0.05 else "❌"
    })

lb_df = pd.DataFrame(leaderboard).sort_values("Total Incr Profit ($)", ascending=False)
print(lb_df.to_string(index=False))

# Export
lb_path = os.path.join(RESULTS_DIR, "detailed_promo_leaderboard.csv")
lb_df.to_csv(lb_path, index=False)


# ==============================================================================
#  SECTION 5: Visualizations
# ==============================================================================
print_header("SECTION 5: Visualizations")

# 5.0 Clear Old Charts
# Ensure we don't present outdated charts
for f in os.listdir(CHARTS_DIR):
    os.remove(os.path.join(CHARTS_DIR, f))
print_stat("Old charts cleared", CHARTS_DIR)

# 5.1 Incremental Profit Leaderboard (Bar Chart) - EASIEST TO UNDERSTAND
fig, ax = plt.subplots(figsize=(10, 8))
plot_data = lb_df[lb_df["Significance"] != "❌"].sort_values("Incr Profit/Occ ($)", ascending=True)

# Colors: Green for Profit, Red for Loss
colors = ['#EF4444' if x < 0 else '#10B981' for x in plot_data["Incr Profit/Occ ($)"]]

ax.barh(plot_data["Tactic"], plot_data["Incr Profit/Occ ($)"], color=colors, alpha=0.8)
ax.axvline(0, color='black', linewidth=0.8)

# Add value labels
for i, v in enumerate(plot_data["Incr Profit/Occ ($)"]):
    ax.text(v, i, f" ${v:.2f}", va='center', fontweight='bold', 
            color='black' if v > 0 else 'red')

ax.set_xlabel("Incremental Profit per Occasion ($)", fontsize=12)
ax.set_title("True Profitability by Promotion Type\n( Fixed Cost Model )", fontsize=14, fontweight='bold')
ax.grid(axis='x', linestyle='--', alpha=0.5)

save_chart(fig, "01_profit_leaderboard.png")

# 5.2 Sales Lift Leaderboard (Bar Chart)
fig, ax = plt.subplots(figsize=(10, 8))
plot_data = lb_df[lb_df["Significance"] != "❌"].sort_values("Lift %", ascending=True)

ax.barh(plot_data["Tactic"], plot_data["Lift %"], color="#3B82F6", alpha=0.8)
ax.axvline(0, color='black', linewidth=0.8)

for i, v in enumerate(plot_data["Lift %"]):
    ax.text(v, i, f" +{v:.1f}%", va='center', fontsize=9)

ax.set_xlabel("Sales Lift (%)", fontsize=12)
ax.set_title("Sales Uplift by Promotion Type\n(Pure Volume Effect)", fontsize=14, fontweight='bold')
ax.grid(axis='x', linestyle='--', alpha=0.5)

save_chart(fig, "02_sales_lift_leaderboard.png")


# 5.3 Promo Effectiveness Matrix (Scatter) - ADVANCED VIEW
fig, ax = plt.subplots(figsize=(12, 8))
plot_data = lb_df[lb_df["Significance"] != "❌"].copy()

# Add Quadrant Backgrounds
xlim = plot_data["Lift %"].max() * 1.1
ylim_top = plot_data["Incr Profit/Occ ($)"].max() * 1.1
ylim_bottom = plot_data["Incr Profit/Occ ($)"].min() * 1.1

ax.axhspan(0, ylim_top, xmin=0, xmax=1, color='#DCFCE7', alpha=0.2) # Top (Profit)
ax.axhspan(ylim_bottom, 0, xmin=0, xmax=1, color='#FEE2E2', alpha=0.2) # Bottom (Loss)

# Plot Points
sc = ax.scatter(plot_data["Lift %"], plot_data["Incr Profit/Occ ($)"], 
                s=150, c=plot_data["Incr Profit/Occ ($)"], cmap="RdYlGn", vmin=-0.5, vmax=0.5, edgecolors="black")

# Labels with better avoidance or placement
for idx, row in plot_data.iterrows():
    ax.text(row["Lift %"] + 1, row["Incr Profit/Occ ($)"], row["Tactic"], fontsize=9, fontweight='bold')

ax.set_xlabel("Sales Lift (%)", fontsize=12)
ax.set_ylabel("Incremental Profit per Occasion ($)", fontsize=12)
ax.set_title("Promo Strategy Matrix: Sales vs. Profit\n(Top = Profitable Growth, Bottom = Unprofitable Volume)", fontsize=14, fontweight='bold')
ax.grid(True, linestyle='--', alpha=0.6)
ax.axhline(0, color='black', linestyle='-', linewidth=1.5) # Zero Profit Line

# Quadrant Labels
ax.text(xlim*0.9, ylim_top*0.9, "HERO TACTICS 🏆\n(High Lift, High Profit)", ha='right', va='top', color='green', fontweight='bold')
ax.text(xlim*0.9, ylim_bottom*0.9, "TOXIC VOLUME ⚠️\n(High Lift, LOSS)", ha='right', va='bottom', color='red', fontweight='bold')

save_chart(fig, "03_promo_effectiveness_matrix_final.png")


# ==============================================================================
#  SECTION 6: Private Label Analysis (Corrected)
# ==============================================================================
print_subheader("Private Label vs National Brand Analysis")

# Define Private Label flag
PRIVATE_LABEL_BRANDS = ["Private Label", "Private Label Premium"]
panel["is_private_label"] = panel["brand"].isin(PRIVATE_LABEL_BRANDS).astype(int)
panel["has_any_promo_binary"] = ((panel["has_feature_any"]==1) | (panel["has_display_any"]==1) | (panel["coupon_used"]==1)).astype(int)

# Create a clean subset for PL analysis
clean_mask = (
    panel["log_sales"].notna() & np.isfinite(panel["log_sales"]) &
    panel["log_unit_price"].notna() & np.isfinite(panel["log_unit_price"])
)
panel_pl = panel[clean_mask].copy()

# Variables to demean for this specific model
cols_pl_model = ["log_sales", "log_unit_price", "has_any_promo_binary", "is_private_label"]

# Calculate Store and Week Means for demeaning
for col in cols_pl_model:
    store_mean = panel_pl.groupby("store")[col].transform("mean")
    week_mean  = panel_pl.groupby("week")[col].transform("mean")
    grand_mean = panel_pl[col].mean()
    panel_pl[f"{col}_within"] = (panel_pl[col] - store_mean - week_mean + grand_mean)

# Interaction term
panel_pl["promo_x_pl"] = panel_pl["has_any_promo_binary"] * panel_pl["is_private_label"]
store_mean_int = panel_pl.groupby("store")["promo_x_pl"].transform("mean")
week_mean_int  = panel_pl.groupby("week")["promo_x_pl"].transform("mean")
grand_mean_int = panel_pl["promo_x_pl"].mean()
panel_pl["promo_x_pl_within"] = (panel_pl["promo_x_pl"] - store_mean_int - week_mean_int + grand_mean_int)

Y_pl = panel_pl["log_sales_within"]
X_pl = panel_pl[["has_any_promo_binary_within", "promo_x_pl_within", "log_unit_price_within"]]
X_pl = sm.add_constant(X_pl)

try:
    model_pl = sm.OLS(Y_pl, X_pl).fit(cov_type='HC1')
    base_lift = (np.exp(model_pl.params["has_any_promo_binary_within"]) - 1) * 100
    pl_interaction = (np.exp(model_pl.params["promo_x_pl_within"]) - 1) * 100
    pl_total_lift = base_lift + pl_interaction

    print(f"    National Brand Promo Lift: {base_lift:.2f}%")
    print(f"    Private Label Promo Lift:  {pl_total_lift:.2f}% (Interaction: {pl_interaction:+.2f}%)")
except Exception as e:
    print(f"    Error in Private Label Analysis: {e}")

print_header("STEP 1 REFACTOR COMPLETE ✓ (Fixed Cost Logic)")
