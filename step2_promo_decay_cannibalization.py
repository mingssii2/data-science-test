"""
================================================================================
Step 2: Promo Decay, Timing & Cannibalization Analysis (Day 2)
================================================================================
Advanced Promo Analytics:
  1. Impulse Response Function (IRF): How long does promo lift last?
  2. Post-Promo Dip: Quantify forward-buying behavior (sales dip after promo).
  3. Optimal Spacing: Relationship between promo frequency and effectiveness.
  4. Cannibalization Check: Does promo drive Net Category Growth or just steal sales?

Methodology:
  - Event Study with Fixed Effects (Store + Week + Event FE)
  - Distributed Lag Models for IRF
  - Category-level Aggregation for Cannibalization

Author: Senior Retail Data Strategist
================================================================================
"""

import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
import statsmodels.api as sm
from statsmodels.formula.api import ols
import os
import warnings

warnings.filterwarnings('ignore')

# ── Configuration ─────────────────────────────────────────────────────────────
OUTPUT_DIR     = "output"
CLEAN_DATA_DIR = os.path.join(OUTPUT_DIR, "clean_data")
CHARTS_DIR     = os.path.join(OUTPUT_DIR, "charts", "step2_promo_decay")
RESULTS_DIR    = os.path.join(OUTPUT_DIR, "results")

os.makedirs(CHARTS_DIR, exist_ok=True)
os.makedirs(RESULTS_DIR, exist_ok=True)

# ── Style ─────────────────────────────────────────────────────────────────────
plt.style.use('seaborn-v0_8-whitegrid')

# ── Helpers ───────────────────────────────────────────────────────────────────
def print_header(title):
    print(f"\n{'='*80}\n  {title}\n{'='*80}")

def print_stat(label, value):
    print(f"    • {label}: {value}")

def save_chart(fig, filename):
    path = os.path.join(CHARTS_DIR, filename)
    fig.savefig(path, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print_stat("Chart saved", path)

# ==============================================================================
#  SECTION 1: Load Data & Prepare Panel
# ==============================================================================
print_header("SECTION 1: Loading Data")

df = pd.read_csv(os.path.join(CLEAN_DATA_DIR, "analysis_ready.csv"))
print_stat("Rows", f"{len(df):,}")

# ── 1.1 Create Strong Promo Flag ──────────────────────────────────────────────
# Definition of "Strong Promo": Feature OR Display OR High Discount
# For simplicity, let's use "Has Any Promo" form Step 1
df["is_promo"] = df["has_any_promo"].fillna(0).astype(int)

# ── 1.2 Aggregate to Store-Week-UPC ─────────────────────────────────────────
print_stat("Aggregating", "Store-Week-UPC level...")
panel = df.groupby(["store", "week", "upc", "commodity", "brand"]).agg({
    "dollar_sales": "sum",
    "units": "sum",
    "is_promo": "max",
    "unit_price": "mean"
}).reset_index()

panel["log_sales"] = np.log1p(panel["dollar_sales"])

# ==============================================================================
#  SECTION 2: Impulse Response Function (IRF) - Event Study
# ==============================================================================
print_header("SECTION 2: Impulse Response Function (Promo Decay)")

# ── 2.1 Identify Isolated Events ─────────────────────────────────────────────
# We need to find promo weeks that are relatively isolated to measure decay cleanly.
# Criteria: No promo in t-2, t-1 ... but promo in t ... no promo in t+1, t+2 (wait, we want to see decay impact)
# Actually, Event Study is best.
# Let's simplify: Regression with Lags and Leads.
# Log(Sales) ~ Promo_t + Promo_t-1 + Promo_t-2 ... + Promo_t+1 (Lead for trend check) + Fixed Effects

# Prepare lags
lags = [0, 1, 2, 3, 4] # Current week up to 4 weeks after
lag_cols = []

print_stat("Creating Lags", f"0 to {max(lags)} weeks")
panel_sorted = panel.sort_values(["store", "upc", "week"])

for lag in lags:
    col_name = f"promo_t_minus_{lag}"  # Renamed for clarity: t_minus_1 = "promo 1 week ago"
    panel_sorted[col_name] = panel_sorted.groupby(["store", "upc"])["is_promo"].shift(lag).fillna(0)
    lag_cols.append(col_name)

# Demeaning for Fixed Effects (Store-UPC, Week)
# This is computationally expensive, so let's do "Within Transformation" on relevant columns only
# or use a smaller sample for demo if data is huge. (3.5M rows is large for pure Python FE)
# Strategy: Use `linearmodels` or manual demeaning. Manual demeaning is safest here.

print("    Performing Within-Transformation (Demeaning)...")
# Filter to valid data
panel_reg = panel_sorted.dropna(subset=["log_sales"] + lag_cols).copy()
panel_reg = panel_reg[np.isfinite(panel_reg["log_sales"])]

# Demean function
def demean_col(df, col):
    return df[col] - df.groupby("store")[col].transform("mean") - df.groupby("week")[col].transform("mean") + df[col].mean()

# Demean Target
panel_reg["log_sales_within"] = demean_col(panel_reg, "log_sales")

# Demean Features
X_cols_within = []
for col in lag_cols:
    new_col = f"{col}_within"
    panel_reg[new_col] = demean_col(panel_reg, col)
    X_cols_within.append(new_col)

# Regression
print("    Running OLS...")
X = sm.add_constant(panel_reg[X_cols_within])
Y = panel_reg["log_sales_within"]
model_irf = sm.OLS(Y, X).fit(cov_type='HC1')

# Extract IRF
irf_data = []
for lag in lags:
    var = f"promo_t_minus_{lag}_within"
    coef = model_irf.params[var]
    ci_lower = model_irf.conf_int().loc[var][0]
    ci_upper = model_irf.conf_int().loc[var][1]
    
    # Approx % Lift = (exp(coef) - 1) * 100
    lift = (np.exp(coef) - 1) * 100
    lift_low = (np.exp(ci_lower) - 1) * 100
    lift_high = (np.exp(ci_upper) - 1) * 100
    
    irf_data.append({
        "Week": lag,
        "Lift %": lift,
        "Lower CI": lift_low,
        "Upper CI": lift_high
    })

irf_df = pd.DataFrame(irf_data)
print("\n    Impulse Response (Promo Decay):")
print(irf_df.to_string(index=False))

# Plot IRF
fig, ax = plt.subplots(figsize=(10, 6))
ax.plot(irf_df["Week"], irf_df["Lift %"], marker='o', linewidth=2, color='#2563EB', label="Sales Lift (%)")
ax.fill_between(irf_df["Week"], irf_df["Lower CI"], irf_df["Upper CI"], color='#2563EB', alpha=0.2)
ax.axhline(0, color='black', linestyle='--', linewidth=1)
ax.set_xlabel("Weeks After Promo Start", fontsize=12)
ax.set_ylabel("Sales Lift (%)", fontsize=12)
ax.set_title("Promo Impulse Response Function (Decay Curve)", fontsize=14, fontweight='bold')
ax.set_xticks(lags)
ax.set_xticklabels(["Promo Week (0)", "Week +1", "Week +2", "Week +3", "Week +4"])
ax.grid(True, linestyle='--', alpha=0.6)

# Annotate Dip
dip_weeks = irf_df[irf_df["Lift %"] < 0]
if not dip_weeks.empty:
    worst_dip = dip_weeks["Lift %"].min()
    ax.annotate(f"Post-Promo Dip\n({worst_dip:.1f}%)", 
                xy=(dip_weeks["Week"].iloc[0], worst_dip), 
                xytext=(dip_weeks["Week"].iloc[0], worst_dip - 5),
                arrowprops=dict(arrowstyle='->', color='red'), color='red', fontweight='bold')

save_chart(fig, "01_impulse_response_curve.png")

# Calculate Cumulative Net Effect
gross_lift = irf_df.loc[0, "Lift %"] # Week 0
post_promo_sum = irf_df.loc[1:, "Lift %"].sum()
net_lift = gross_lift + post_promo_sum
metrics = {
    "Gross Lift (%)": gross_lift,
    "Post-Promo Dip Sum (%)": post_promo_sum,
    "Net Lift (%)": net_lift,
    "Efficiency Ratio": net_lift / gross_lift if gross_lift > 0 else 0
}
print("\n    Net Effect Summary:")
for k, v in metrics.items():
    print_stat(k, f"{v:.2f}")


# ==============================================================================
#  SECTION 3: Cannibalization Analysis (Category vs Item Lift)
# ==============================================================================
print_header("SECTION 3: Cannibalization Analysis")

# ── 3.1 Aggregate to Category Level ──────────────────────────────────────────
# We want to see if Category Sales rise when *any* item is on promo
print_stat("Aggregating", "Category-Store-Week level...")

# Flag: Does the category have ANY strong promo this week?
panel["is_promo_any_item"] = panel.groupby(["store", "week", "commodity"])["is_promo"].transform("max")

# Aggregate Sales
cat_panel = panel.groupby(["store", "week", "commodity"]).agg({
    "dollar_sales": "sum",
    "is_promo_any_item": "max" # Should be same as transform
}).reset_index()

cat_panel["log_cat_sales"] = np.log1p(cat_panel["dollar_sales"])

# ── 3.2 Regression: Category Lift ────────────────────────────────────────────
print("    Running Category-Level Regression...")

# Demean Category Panel
cat_reg = cat_panel.dropna().copy()
# Simplify: Run one regression per commodity to see specific cannibalization
cannibal_results = []

commodities = cat_panel["commodity"].unique()

for comm in commodities:
    subset = cat_reg[cat_reg["commodity"] == comm].copy()
    
    # Demean
    subset["log_sales_within"] = demean_col(subset, "log_cat_sales")
    subset["promo_within"] = demean_col(subset, "is_promo_any_item")
    
    # OLS
    try:
        model_cat = sm.OLS(subset["log_sales_within"], sm.add_constant(subset["promo_within"])).fit(cov_type='HC1')
        cat_lift = (np.exp(model_cat.params["promo_within"]) - 1) * 100
        pval = model_cat.pvalues["promo_within"]
        
        # Get Average Item-Level Lift for this commodity (from prev section logic, approx)
        # For simplicity, we assume generic Item Lift is ~30-50% (or fetch from Step 1 results if loaded)
        # Let's use the 'is_promo' coef from an item-level regression on JUST this commodity for fair comparison
        
        # Item Regression for this commodity
        item_subset = panel_reg[panel_reg["commodity"] == comm].copy()
        model_item = sm.OLS(item_subset["log_sales_within"], sm.add_constant(item_subset["promo_t_minus_0_within"])).fit(cov_type='HC1')
        item_lift = (np.exp(model_item.params["promo_t_minus_0_within"]) - 1) * 100
        
        cannibal_rate = (item_lift - cat_lift) / item_lift if item_lift > 0 else 0
        
        cannibal_results.append({
            "Commodity": comm,
            "Item Lift % (Gross)": item_lift,
            "Category Lift % (Net)": cat_lift,
            "Cannibalization Rate": cannibal_rate,
            "P-value (Cat)": pval,
            "Status": "Growth" if cat_lift > 0.7 * item_lift else "Cannibalization"
        })
    except Exception as e:
        print(f"    Error analyzing {comm}: {e}")

can_df = pd.DataFrame(cannibal_results)
print("\n    Cannibalization Summary:")
pd.set_option('display.max_columns', None)
print(can_df.round(2).to_string(index=False))

# Plot Cannibalization
fig, ax = plt.subplots(figsize=(10, 6))
bar_width = 0.35
index = np.arange(len(can_df))

bars1 = ax.bar(index, can_df["Item Lift % (Gross)"], bar_width, label='Item Lift (Gross)', color='#9CA3AF', alpha=0.6)
bars2 = ax.bar(index + bar_width, can_df["Category Lift % (Net)"], bar_width, label='Category Lift (Net)', color='#10B981')

ax.set_xlabel('Commodity', fontsize=12)
ax.set_ylabel('Lift %', fontsize=12)
ax.set_title('Cannibalization Check: Does Promo Grow the Category?', fontsize=14, fontweight='bold')
ax.set_xticks(index + bar_width / 2)
ax.set_xticklabels(can_df["Commodity"])
ax.legend()
ax.grid(axis='y', linestyle='--', alpha=0.5)

# Add Cannibalization Rate Labels
for i, rate in enumerate(can_df["Cannibalization Rate"]):
    ax.text(i + bar_width/2, max(can_df.loc[i, "Item Lift % (Gross)"], can_df.loc[i, "Category Lift % (Net)"]) + 2, 
            f"Cannib:\n{rate:.0%}", ha='center', fontsize=9, color='red' if rate > 0.5 else 'green')

save_chart(fig, "04_category_cannibalization.png")


# ==============================================================================
#  SECTION 4: Optimal Spacing (Frequency Analysis)
# ==============================================================================
print_header("SECTION 4: Optimal Promo Spacing")

# Analyze Gap between promos
# For each Store-UPC, calculate weeks since last promo
panel_sorted = panel.sort_values(["store", "upc", "week"])
panel_sorted["prev_promo_week"] = panel_sorted.groupby(["store", "upc"])["week"].apply(lambda x: x.where(panel_sorted["is_promo"]==1).ffill().shift()).reset_index(level=[0,1], drop=True)
panel_sorted["weeks_since_last_promo"] = panel_sorted["week"] - panel_sorted["prev_promo_week"]

# Binning
labels = ["1-3 wks", "4-6 wks", "7-9 wks", "10+ wks"]
bins = [0, 3, 6, 9, 999]
panel_sorted["gap_bin"] = pd.cut(panel_sorted["weeks_since_last_promo"], bins=bins, labels=labels)

# Calculate Lift for each bin
# Filter to only Promo Weeks to see how their effectiveness varies by Gap
promo_occasions = panel_sorted[panel_sorted["is_promo"]==1].dropna(subset=["gap_bin"])

# Calculate Lift implies we need a baseline. 
# Simplified: Compare Average Sales of Promo Occasions across bins.
# Identify if "Longer Gap" -> "Higher Sales on Promo"
print("    Aggregating Promo Performance by Gap...")
gap_perf = promo_occasions.groupby("gap_bin")["dollar_sales"].mean().reset_index()
gap_perf["Rel_Performance"] = gap_perf["dollar_sales"] / gap_perf["dollar_sales"].min() 

print("\n    Promo Effectiveness by Spacing:")
print(gap_perf.to_string(index=False))

# Plot Spacing
fig, ax = plt.subplots(figsize=(8, 5))
sns.barplot(data=gap_perf, x="gap_bin", y="dollar_sales", palette="Blues_d", ax=ax)
ax.set_xlabel("Gap Since Last Promo", fontsize=12)
ax.set_ylabel("Avg Sales per Promo Event ($)", fontsize=12)
ax.set_title("Optimal Spacing: " + ("Wait Longer = Sell More?" if gap_perf["dollar_sales"].iloc[-1] > gap_perf["dollar_sales"].iloc[0] else "Frequency Doesn't Matter"), fontsize=14, fontweight='bold')
save_chart(fig, "05_promo_spacing_effectiveness.png")


# ==============================================================================
#  CONCLUSION
# ==============================================================================
print_header("STEP 2 COMPLETE ✓")
print(f"""
  Artifacts Generated:
  - {os.path.join(CHARTS_DIR, "01_impulse_response_curve.png")}
  - {os.path.join(CHARTS_DIR, "04_category_cannibalization.png")}
  - {os.path.join(CHARTS_DIR, "05_promo_spacing_effectiveness.png")}
  
  Key Findings:
  1. Net Lift Efficiency: {metrics['Efficiency Ratio']:.2f} (Gross Lift Retained)
  2. Cannibalization: {can_df['Cannibalization Rate'].mean():.1%} avg rate across commodities.
""")
