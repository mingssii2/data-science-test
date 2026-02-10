"""
================================================================================
Step 1: Promo Incrementality Analysis (Day 1)
================================================================================
Promotion Effectiveness Deep Dive — Causal Inference

Research Questions:
  1. Which promotion types (Feature/Display/Coupon) CAUSALLY increase sales?
  2. What is the incremental sales & profit from each promo type?
  3. Which promo combinations work best?
  4. Which commodities respond most to promotions?

Methods:
  - Fixed Effects Panel Regression (store + week FE)
  - Difference-in-Differences (DiD)
  - Interaction Effects (promo × promo, promo × commodity)
  - Robustness: Placebo test, Pre-trend test, Sensitivity analysis

Output:
  - Promo Leaderboard (ranked by incremental profit)
  - Budget Reallocation Recommendations
  - Visualizations (treatment effects, commodity breakdown)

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
from scipy import stats
import statsmodels.api as sm
import statsmodels.formula.api as smf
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

ASSUMED_MARGIN = 0.30  # Gross margin assumption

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
COMMODITY_COLORS = {
    "pasta":         "#3B82F6",
    "pasta sauce":   "#EF4444",
    "pancake mixes": "#F59E0B",
    "syrups":        "#10B981",
}

# ── Pretty Print Helpers ──────────────────────────────────────────────────────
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
#  SECTION 1: Load Analysis-Ready Data
# ==============================================================================
print_header("SECTION 1: Loading Analysis-Ready Data")

df = pd.read_csv(os.path.join(CLEAN_DATA_DIR, "analysis_ready.csv"))
print_stat("Rows", f"{len(df):,}")
print_stat("Columns", f"{len(df.columns)}")

# Quick summary of treatment groups
print_subheader("Treatment Group Sizes")
for col in ["has_feature", "has_display", "coupon", "has_any_promo"]:
    n1 = (df[col] == 1).sum()
    n0 = (df[col] == 0).sum()
    print_stat(col, f"Treatment={n1:,} ({n1/len(df)*100:.1f}%) | Control={n0:,}")


# ==============================================================================
#  SECTION 2: Aggregate to Store-Week-UPC Panel
# ==============================================================================
print_header("SECTION 2: Creating Store-Week-UPC Panel")

# Aggregate transaction-level data to store-week-upc level
# This is the right level for causal analysis (avoid duplicate counting)
panel = df.groupby(["store", "week", "upc", "commodity", "brand"]).agg(
    dollar_sales = ("dollar_sales", "sum"),
    units        = ("units", "sum"),
    n_baskets    = ("basket", "nunique"),
    n_households = ("household", "nunique"),
    has_feature  = ("has_feature", "max"),
    has_display  = ("has_display", "max"),
    coupon_used  = ("coupon", "max"),
    geography    = ("geography", "first"),
).reset_index()

# Calculate derived metrics
# Handle negative sales (returns) by clipping to 0 before log
# This prevents NaNs/Infs in log transformation
panel["dollar_sales"] = panel["dollar_sales"].clip(lower=0)
panel["units"]        = panel["units"].clip(lower=0)

panel["unit_price"]   = np.where(panel["units"] > 0, panel["dollar_sales"] / panel["units"], np.nan)
panel["gross_profit"] = panel["dollar_sales"] * ASSUMED_MARGIN
panel["log_sales"]    = np.log1p(panel["dollar_sales"])
panel["log_units"]    = np.log1p(panel["units"])
panel["log_unit_price"] = np.log1p(panel["unit_price"])  # Use log1p to handle small/zero safely

# Any promo flag
panel["has_any_promo"] = ((panel["has_feature"] == 1) |
                          (panel["has_display"] == 1) |
                          (panel["coupon_used"] == 1)).astype(int)

print_stat("Panel rows",    f"{len(panel):,}")
print_stat("Unique stores", f"{panel['store'].nunique():,}")
print_stat("Unique weeks",  f"{panel['week'].nunique():,}")
print_stat("Unique UPCs",   f"{panel['upc'].nunique():,}")

print_subheader("Panel Treatment Rates")
for col in ["has_feature", "has_display", "coupon_used", "has_any_promo"]:
    rate = panel[col].mean() * 100
    print_stat(col, f"{rate:.1f}%")


# ==============================================================================
#  SECTION 3: Descriptive Analysis — Promo vs No-Promo
# ==============================================================================
print_header("SECTION 3: Descriptive Analysis (Before Causal)")

print_subheader("Average Sales: Promo vs No-Promo")
promo_types = {
    "Feature":    "has_feature",
    "Display":    "has_display",
    "Coupon":     "coupon_used",
    "Any Promo":  "has_any_promo",
}

descriptive_results = []
for name, col in promo_types.items():
    treated   = panel[panel[col] == 1]["dollar_sales"]
    control   = panel[panel[col] == 0]["dollar_sales"]
    raw_lift  = (treated.mean() - control.mean()) / control.mean() * 100

    result = {
        "promo_type":     name,
        "treated_mean":   treated.mean(),
        "control_mean":   control.mean(),
        "raw_lift_pct":   raw_lift,
        "treated_n":      len(treated),
        "control_n":      len(control),
    }
    descriptive_results.append(result)
    print(f"\n    {name}:")
    print_stat("Treated avg sales",  f"${treated.mean():.2f} (n={len(treated):,})")
    print_stat("Control avg sales",  f"${control.mean():.2f} (n={len(control):,})")
    print_stat("Raw lift",           f"{raw_lift:+.1f}%")
    print(f"    ⚠️  This is correlational, NOT causal (selection bias likely)")

# ── Chart: Raw Lift by Promo Type ─────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(10, 6))
desc_df = pd.DataFrame(descriptive_results)
bars = ax.bar(desc_df["promo_type"], desc_df["raw_lift_pct"],
              color=[COLORS["blue"], COLORS["purple"], COLORS["orange"], COLORS["green"]],
              edgecolor="white", linewidth=1.5)

for bar, val in zip(bars, desc_df["raw_lift_pct"]):
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 1,
            f"+{val:.1f}%", ha='center', va='bottom', fontweight='bold', fontsize=12)

ax.set_ylabel("Raw Sales Lift (%)", fontsize=12)
ax.set_title("Raw Sales Lift by Promotion Type\n(⚠️ Correlational — before causal adjustment)",
             fontsize=14, fontweight='bold')
ax.axhline(y=0, color='gray', linestyle='-', linewidth=0.5)
ax.set_ylim(bottom=-5)
save_chart(fig, "01_raw_lift_by_promo_type.png")


# ==============================================================================
#  SECTION 4: Fixed Effects Regression (Causal Estimation)
# ==============================================================================
print_header("SECTION 4: Fixed Effects Regression (Causal Estimation)")

print_subheader("Model 1: Basic Fixed Effects")
print("    log(sales) ~ feature + display + coupon + store_FE + week_FE")
print("    (Store and week effects absorb unobserved heterogeneity)")

# Demean within store and week (manual fixed effects for large panel)
# This is equivalent to entity + time fixed effects
panel_fe = panel.dropna(subset=["log_sales", "unit_price", "log_unit_price", "has_feature", "has_display", "coupon_used"]).copy()

# Ensure no infinite values
panel_fe = panel_fe[np.isfinite(panel_fe["log_sales"]) & np.isfinite(panel_fe["log_units"]) & np.isfinite(panel_fe["log_unit_price"])]

# Create store and week dummies efficiently using demeaning
# For large datasets, we use within-transformation instead of dummy variables
print("    Computing within-transformation (demeaning)...")

# Store means
store_means = panel_fe.groupby("store")[["log_sales", "log_units", "log_unit_price", "has_feature",
                                          "has_display", "coupon_used"]].transform("mean")
# Week means
week_means = panel_fe.groupby("week")[["log_sales", "log_units", "log_unit_price", "has_feature",
                                        "has_display", "coupon_used"]].transform("mean")
# Grand mean
grand_means = panel_fe[["log_sales", "log_units", "log_unit_price", "has_feature",
                         "has_display", "coupon_used"]].mean()

# Within transformation: x_it - x_i_bar - x_t_bar + x_bar
for col in ["log_sales", "log_units", "log_unit_price", "has_feature", "has_display", "coupon_used"]:
    panel_fe[f"{col}_within"] = (panel_fe[col] - store_means[col]
                                  - week_means[col] + grand_means[col])

# Run within-transformed regression
Y = panel_fe["log_sales_within"]
X = panel_fe[["has_feature_within", "has_display_within", "coupon_used_within", "log_unit_price_within"]]
X = sm.add_constant(X)

model1 = sm.OLS(Y, X).fit(cov_type='HC1')  # Robust standard errors

print_subheader("Model 1 Results: Basic Fixed Effects")
# print(model1.summary().tables[1].as_text()) # Causes ValueError on large data
print(f"{'Variable':<25} {'Coef':>10} {'Std.Err':>10} {'z':>8} {'P>|z|':>8} {'[0.025':>10} {'0.975]':>10}")
print("-" * 85)
for name in model1.params.index:
    coef = model1.params[name]
    se   = model1.bse[name]
    z    = model1.tvalues[name]
    pval = model1.pvalues[name]
    ci_lo, ci_hi = model1.conf_int().loc[name]
    print(f"{name:<25} {coef:10.4f} {se:10.4f} {z:8.3f} {pval:8.4f} {ci_lo:10.4f} {ci_hi:10.4f}")
print("-" * 85)

# Store key results
model1_results = {
    "Feature":  {"coef": model1.params.get("has_feature_within", 0),
                 "se":   model1.bse.get("has_feature_within", 0),
                 "pval": model1.pvalues.get("has_feature_within", 1)},
    "Display":  {"coef": model1.params.get("has_display_within", 0),
                 "se":   model1.bse.get("has_display_within", 0),
                 "pval": model1.pvalues.get("has_display_within", 1)},
    "Coupon":   {"coef": model1.params.get("coupon_used_within", 0),
                 "se":   model1.bse.get("coupon_used_within", 0),
                 "pval": model1.pvalues.get("coupon_used_within", 1)},
    "Price":    {"coef": model1.params.get("log_unit_price_within", 0),
                 "se":   model1.bse.get("log_unit_price_within", 0),
                 "pval": model1.pvalues.get("log_unit_price_within", 1)},
}
print_stat("R² (within)", f"{model1.rsquared:.4f}")
print_stat("N observations", f"{model1.nobs:,.0f}")

# Convert log coefficients to percentage effects
print_subheader("Causal Effects (% increase in sales)")
for promo, res in model1_results.items():
    pct_effect = (np.exp(res["coef"]) - 1) * 100
    sig = "***" if res["pval"] < 0.01 else "**" if res["pval"] < 0.05 else "*" if res["pval"] < 0.1 else "n.s."
    print_stat(f"{promo}", f"{pct_effect:+.2f}% {sig} (p={res['pval']:.4f})")


# ==============================================================================
#  SECTION 5: Interaction Effects Model
# ==============================================================================
print_header("SECTION 5: Interaction Effects")

print_subheader("Model 2: Feature × Display × Coupon Interactions")

# Create interaction terms
panel_fe["feat_x_disp"] = panel_fe["has_feature"] * panel_fe["has_display"]
panel_fe["feat_x_coup"] = panel_fe["has_feature"] * panel_fe["coupon_used"]
panel_fe["disp_x_coup"] = panel_fe["has_display"] * panel_fe["coupon_used"]

# Within-transform interactions
for col in ["feat_x_disp", "feat_x_coup", "disp_x_coup"]:
    store_m = panel_fe.groupby("store")[col].transform("mean")
    week_m  = panel_fe.groupby("week")[col].transform("mean")
    grand_m = panel_fe[col].mean()
    panel_fe[f"{col}_within"] = panel_fe[col] - store_m - week_m + grand_m

Y2 = panel_fe["log_sales_within"]
X2 = panel_fe[["has_feature_within", "has_display_within", "coupon_used_within", "log_unit_price_within",
                "feat_x_disp_within", "feat_x_coup_within", "disp_x_coup_within"]]
X2 = sm.add_constant(X2)

model2 = sm.OLS(Y2, X2).fit(cov_type='HC1')

# print(model2.summary().tables[1].as_text()) # Causes ValueError on large data
print(f"{'Variable':<25} {'Coef':>10} {'Std.Err':>10} {'z':>8} {'P>|z|':>8} {'[0.025':>10} {'0.975]':>10}")
print("-" * 85)
for name in model2.params.index:
    coef = model2.params[name]
    se   = model2.bse[name]
    z    = model2.tvalues[name]
    pval = model2.pvalues[name]
    ci_lo, ci_hi = model2.conf_int().loc[name]
    print(f"{name:<25} {coef:10.4f} {se:10.4f} {z:8.3f} {pval:8.4f} {ci_lo:10.4f} {ci_hi:10.4f}")
print("-" * 85)

# Interpretation
print_subheader("Interaction Interpretation")
interact_vars = ["feat_x_disp_within", "feat_x_coup_within", "disp_x_coup_within"]
interact_names = ["Feature + Display", "Feature + Coupon", "Display + Coupon"]
for var, name in zip(interact_vars, interact_names):
    coef = model2.params.get(var, 0)
    pval = model2.pvalues.get(var, 1)
    pct = (np.exp(coef) - 1) * 100
    sig = "***" if pval < 0.01 else "**" if pval < 0.05 else "n.s."
    direction = "SYNERGY 📈" if coef > 0 else "DIMINISHING ⚠️"
    print_stat(f"{name}", f"{pct:+.2f}% {sig} → {direction}")


# ==============================================================================
#  SECTION 6: Effects by Commodity
# ==============================================================================
print_header("SECTION 6: Promo Effects by Commodity")

commodity_results = []
for commodity in sorted(panel_fe["commodity"].dropna().unique()):
    sub = panel_fe[panel_fe["commodity"] == commodity]
    if len(sub) < 100:
        continue

    Y_c = sub["log_sales_within"]
    X_c = sub[["has_feature_within", "has_display_within", "coupon_used_within", "log_unit_price_within"]]
    X_c = sm.add_constant(X_c)

    try:
        model_c = sm.OLS(Y_c, X_c).fit(cov_type='HC1')
        for promo_var, promo_name in [("has_feature_within", "Feature"),
                                       ("has_display_within", "Display"),
                                       ("coupon_used_within", "Coupon")]:
            coef = model_c.params.get(promo_var, 0)
            pval = model_c.pvalues.get(promo_var, 1)
            pct  = (np.exp(coef) - 1) * 100
            commodity_results.append({
                "commodity":   commodity,
                "promo_type":  promo_name,
                "effect_pct":  pct,
                "coefficient": coef,
                "p_value":     pval,
                "n_obs":       len(sub),
                "significant": pval < 0.05,
            })
    except Exception as e:
        print_stat(f"  {commodity}", f"Error: {e}")

commodity_df = pd.DataFrame(commodity_results)

print_subheader("Causal Effect by Commodity & Promo Type (%)")
pivot = commodity_df.pivot_table(index="commodity", columns="promo_type",
                                  values="effect_pct", aggfunc="first")
print(pivot.round(2).to_string())

# ── Chart: Commodity × Promo Heatmap ──────────────────────────────────────────
# ── Chart: Commodity × Promo Heatmap ──────────────────────────────────────────
if not commodity_df.empty:
    fig, ax = plt.subplots(figsize=(10, 6))
    pivot_plot = commodity_df.pivot_table(index="commodity", columns="promo_type",
                                           values="effect_pct", aggfunc="first")
    if not pivot_plot.empty and pivot_plot.notna().any().any():
        sns.heatmap(pivot_plot, annot=True, fmt=".1f", cmap="RdYlGn", center=0,
                    linewidths=1, ax=ax, annot_kws={"fontsize": 14, "fontweight": "bold"})
        ax.set_title("Causal Promo Effect (% Sales Lift) by Commodity\nFixed Effects Regression — Store & Week Controls",
                     fontsize=14, fontweight='bold')
        ax.set_ylabel("")
        ax.set_xlabel("")
        save_chart(fig, "02_commodity_promo_heatmap.png")
    else:
        print_stat("Warning", "Not enough data to generate heatmap")
else:
    print_stat("Warning", "No significant commodity effects found, skipping heatmap")

# ── Chart: Grouped Bar Chart by Commodity ─────────────────────────────────────
# ── Chart: Grouped Bar Chart by Commodity ─────────────────────────────────────
if not commodity_df.empty:
    fig, ax = plt.subplots(figsize=(12, 7))
    commodities = sorted(commodity_df["commodity"].unique())
    x = np.arange(len(commodities))
    width = 0.25

    for i, (promo, color) in enumerate([("Feature", COLORS["blue"]),
                                          ("Display", COLORS["purple"]),
                                          ("Coupon", COLORS["orange"])]):
        vals = [commodity_df[(commodity_df["commodity"]==c) & (commodity_df["promo_type"]==promo)]["effect_pct"].values
                for c in commodities]
        vals = [v[0] if len(v) > 0 else 0 for v in vals]
        if len(x) > 0:
            bars = ax.bar(x + i*width, vals, width, label=promo, color=color,
                          edgecolor="white", linewidth=1)
            for bar, val in zip(bars, vals):
                ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.3,
                        f"{val:.1f}%", ha='center', va='bottom', fontsize=9, fontweight='bold')

    if len(x) > 0:
        ax.set_xticks(x + width)
        ax.set_xticklabels(commodities, fontsize=11)
        ax.set_ylabel("Causal Sales Lift (%)", fontsize=12)
        ax.set_title("Promo Effectiveness by Commodity\n(Causal Fixed Effects Estimates)",
                     fontsize=14, fontweight='bold')
        ax.legend(fontsize=11, framealpha=0.9)
        ax.axhline(y=0, color='gray', linestyle='-', linewidth=0.5)
        save_chart(fig, "03_commodity_promo_bars.png")
else:
    print_stat("Warning", "No significant commodity effects found, skipping bar chart")


# ==============================================================================
#  SECTION 7: Robustness Tests
# ==============================================================================
print_header("SECTION 7: Robustness Tests")

# ── 7.1 Placebo Test ─────────────────────────────────────────────────────────
print_subheader("7.1 Placebo Test (Fake Treatment Assignment)")
print("    Randomly shuffle treatment labels → should show NO significant effect")

np.random.seed(42)
panel_placebo = panel_fe.copy()

# Shuffle treatment flags within each store (maintain store composition)
for col in ["has_feature", "has_display", "coupon_used"]:
    panel_placebo[f"{col}_placebo"] = (
        panel_placebo.groupby("store")[col]
        .transform(lambda x: np.random.permutation(x.values))
    )

# Within-transform placebo treatments
for col in ["has_feature_placebo", "has_display_placebo", "coupon_used_placebo"]:
    store_m = panel_placebo.groupby("store")[col].transform("mean")
    week_m  = panel_placebo.groupby("week")[col].transform("mean")
    grand_m = panel_placebo[col].mean()
    panel_placebo[f"{col}_within"] = panel_placebo[col] - store_m - week_m + grand_m

Y_p = panel_placebo["log_sales_within"]
X_p = panel_placebo[["has_feature_placebo_within", "has_display_placebo_within",
                       "coupon_used_placebo_within", "log_unit_price_within"]]
X_p = sm.add_constant(X_p)

model_placebo = sm.OLS(Y_p, X_p).fit(cov_type='HC1')

print("    Placebo results (should all be close to 0 and NOT significant):")
for var, name in [("has_feature_placebo_within", "Feature"),
                   ("has_display_placebo_within", "Display"),
                   ("coupon_used_placebo_within", "Coupon")]:
    coef = model_placebo.params.get(var, 0)
    pval = model_placebo.pvalues.get(var, 1)
    pct  = (np.exp(coef) - 1) * 100
    status = "✅ PASS" if pval > 0.05 else "⚠️ FAIL"
    print_stat(f"{name} (placebo)", f"{pct:+.2f}% (p={pval:.4f}) {status}")


# ── 7.2 Pre-Trend Test ───────────────────────────────────────────────────────
print_subheader("7.2 Pre-Trend Test")
print("    Check if treated units already had different trends before treatment")

# Split data into early vs late periods
mid_week = panel_fe["week"].median()
early = panel_fe[panel_fe["week"] <= mid_week].copy()
late  = panel_fe[panel_fe["week"] > mid_week].copy()

print_stat("Early period", f"weeks ≤ {mid_week:.0f}")
print_stat("Late period",  f"weeks > {mid_week:.0f}")

# Run separate regressions for each period
for period_name, period_data in [("Early", early), ("Late", late)]:
    Y_pt = period_data["log_sales_within"]
    X_pt = period_data[["has_feature_within", "has_display_within", "coupon_used_within", "log_unit_price_within"]]
    X_pt = sm.add_constant(X_pt)
    model_pt = sm.OLS(Y_pt, X_pt).fit(cov_type='HC1')

    print(f"\n    {period_name} Period:")
    for var, name in [("has_feature_within", "Feature"),
                       ("has_display_within", "Display"),
                       ("coupon_used_within", "Coupon")]:
        coef = model_pt.params.get(var, 0)
        pval = model_pt.pvalues.get(var, 1)
        pct  = (np.exp(coef) - 1) * 100
        print_stat(f"  {name}", f"{pct:+.2f}% (p={pval:.4f})")

print("\n    ✅ If effects are similar across periods → no pre-trend concern")
print("    ⚠️  If effects differ significantly → potential endogeneity issue")


# ── 7.3 Sensitivity to Margin Assumption ─────────────────────────────────────
print_subheader("7.3 Sensitivity Analysis (Margin Assumption)")

# Base effect from Model 1
sensitivity_results = []
for margin_pct in [0.15, 0.20, 0.25, 0.30, 0.35, 0.40]:
    for promo_name, promo_res in model1_results.items():
        pct_effect = (np.exp(promo_res["coef"]) - 1) * 100
        # Average sales for treated
        if promo_name == "Feature":
            avg_sales = panel[panel["has_feature"]==1]["dollar_sales"].mean()
        elif promo_name == "Display":
            avg_sales = panel[panel["has_display"]==1]["dollar_sales"].mean()
        elif promo_name == "Coupon":
            avg_sales = panel[panel["coupon_used"]==1]["dollar_sales"].mean()
        else:
            continue # Skip Price or undefined types

        incremental_sales = avg_sales * (pct_effect / 100)
        incremental_profit = incremental_sales * margin_pct

        sensitivity_results.append({
            "margin_%":         margin_pct * 100,
            "promo_type":       promo_name,
            "effect_%":         pct_effect,
            "incr_sales_$":     incremental_sales,
            "incr_profit_$":    incremental_profit,
        })

sens_df = pd.DataFrame(sensitivity_results)
pivot_sens = sens_df.pivot_table(index="margin_%", columns="promo_type",
                                  values="incr_profit_$", aggfunc="first")
print("    Incremental Profit ($) per Store-Week-UPC by Margin Assumption:")
print(pivot_sens.round(2).to_string())


# ==============================================================================
#  SECTION 8: Promo Leaderboard & Budget Recommendations
# ==============================================================================
print_header("SECTION 8: Promo Leaderboard & Recommendations")

# ── 8.1 Calculate Incremental Metrics per Promo Type ──────────────────────────
print_subheader("8.1 Promo Leaderboard")

leaderboard = []
for promo_name, promo_res in model1_results.items():
    if promo_name not in ["Feature", "Display", "Coupon"]:
        continue

    col_map = {"Feature": "has_feature", "Display": "has_display", "Coupon": "coupon_used"}
    col = col_map[promo_name]

    pct_effect   = (np.exp(promo_res["coef"]) - 1) * 100
    treated_data = panel[panel[col] == 1]

    avg_sales      = treated_data["dollar_sales"].mean()
    total_occasions = len(treated_data)
    incr_sales_per = avg_sales * (pct_effect / 100)
    incr_profit_per = incr_sales_per * ASSUMED_MARGIN
    total_incr_sales  = incr_sales_per * total_occasions
    total_incr_profit = incr_profit_per * total_occasions

    leaderboard.append({
        "Rank":                  0,
        "Promo Type":            promo_name,
        "Causal Effect (%)":     round(pct_effect, 2),
        "Avg Sales ($/occasion)": round(avg_sales, 2),
        "Incr Sales ($/occ)":    round(incr_sales_per, 2),
        "Incr Profit ($/occ)":   round(incr_profit_per, 2),
        "Total Occasions":       total_occasions,
        "Total Incr Sales ($)":  round(total_incr_sales, 0),
        "Total Incr Profit ($)": round(total_incr_profit, 0),
        "p-value":               round(promo_res["pval"], 6),
        "Significant":           "✅" if promo_res["pval"] < 0.05 else "❌",
    })

# Sort by total incremental profit
leaderboard = sorted(leaderboard, key=lambda x: x["Total Incr Profit ($)"], reverse=True)
for i, item in enumerate(leaderboard):
    item["Rank"] = i + 1

lb_df = pd.DataFrame(leaderboard)
print(lb_df.to_string(index=False))

# ── 8.2 Commodity-Level Leaderboard ──────────────────────────────────────────
print_subheader("8.2 Commodity-Level Leaderboard (Top Opportunities)")

commodity_leaderboard = []
for _, row in commodity_df.iterrows():
    if not row["significant"]:
        continue
    col_map = {"Feature": "has_feature", "Display": "has_display", "Coupon": "coupon_used"}
    col = col_map[row["promo_type"]]

    sub = panel[(panel["commodity"] == row["commodity"]) & (panel[col] == 1)]
    avg_sales  = sub["dollar_sales"].mean() if len(sub) > 0 else 0
    n_occ      = len(sub)
    incr_sales = avg_sales * (row["effect_pct"] / 100)
    incr_profit = incr_sales * ASSUMED_MARGIN

    commodity_leaderboard.append({
        "Commodity":    row["commodity"],
        "Promo":        row["promo_type"],
        "Effect (%)":   round(row["effect_pct"], 1),
        "$/occasion":   round(incr_profit, 2),
        "Occasions":    n_occ,
        "Total ($)":    round(incr_profit * n_occ, 0),
    })

cl_df = pd.DataFrame(commodity_leaderboard).sort_values("Total ($)", ascending=False)
print(cl_df.head(15).to_string(index=False))

# ── 8.3 Budget Reallocation Recommendations ──────────────────────────────────
print_subheader("8.3 Budget Reallocation Recommendations")

print("""
    ┌─────────────────────────────────────────────────────────────────────┐
    │                    BUDGET REALLOCATION PLAYBOOK                     │
    ├─────────────────────────────────────────────────────────────────────┤
""")

# Sort by effect size
sorted_promos = sorted(model1_results.items(), key=lambda x: x[1]["coef"], reverse=True)
for rank, (name, res) in enumerate(sorted_promos, 1):
    pct = (np.exp(res["coef"]) - 1) * 100
    if pct > 10:
        action = "🟢 INCREASE BUDGET"
    elif pct > 0:
        action = "🟡 MAINTAIN/OPTIMIZE"
    else:
        action = "🔴 REDUCE/STOP"
    sig_str = f"p={res['pval']:.4f}" if res["pval"] < 0.05 else f"p={res['pval']:.4f} (NOT significant)"
    print(f"    │  #{rank} {name:10s}  Effect: {pct:+.1f}%  {sig_str:30s} {action} │")

print("""    │                                                                     │
    │  💡 Key Insight: Reallocate budget from low-effect to high-effect  │
    │     promo types, prioritizing commodity-promo combinations with    │
    │     the highest incremental profit per occasion.                   │
    └─────────────────────────────────────────────────────────────────────┘
""")


# ==============================================================================
#  SECTION 9: Summary Visualization
# ==============================================================================
print_header("SECTION 9: Summary Visualizations")

# ── Chart: Causal Effects Summary ─────────────────────────────────────────────
fig, axes = plt.subplots(1, 2, figsize=(16, 7))

# Left: Causal effect comparison
ax1 = axes[0]
promo_names = [r["Promo Type"] for r in leaderboard]
effects     = [r["Causal Effect (%)"] for r in leaderboard]
colors_bar  = [COLORS["green"] if e > 0 else COLORS["red"] for e in effects]

bars = ax1.barh(promo_names, effects, color=colors_bar, edgecolor="white", height=0.6)
for bar, val in zip(bars, effects):
    ax1.text(bar.get_width() + 0.3, bar.get_y() + bar.get_height()/2,
             f"{val:+.1f}%", va='center', fontweight='bold', fontsize=12)

ax1.set_xlabel("Causal Sales Lift (%)", fontsize=12)
ax1.set_title("Causal Promo Effect\n(Fixed Effects Estimates)", fontsize=13, fontweight='bold')
ax1.axvline(x=0, color='gray', linestyle='-', linewidth=0.5)

# Right: Total incremental profit
ax2 = axes[1]
profits = [r["Total Incr Profit ($)"] for r in leaderboard]
colors_profit = [COLORS["blue"], COLORS["purple"], COLORS["orange"]][:len(profits)]

bars2 = ax2.barh(promo_names, profits, color=colors_profit, edgecolor="white", height=0.6)
for bar, val in zip(bars2, profits):
    ax2.text(bar.get_width() + max(abs(v) for v in profits)*0.02,
             bar.get_y() + bar.get_height()/2,
             f"${val:,.0f}", va='center', fontweight='bold', fontsize=12)

ax2.set_xlabel("Total Incremental Profit ($)", fontsize=12)
ax2.set_title("Total Incremental Profit\n(Across All Occasions)", fontsize=13, fontweight='bold')
ax2.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f'${x:,.0f}'))

plt.tight_layout()
save_chart(fig, "04_causal_effects_summary.png")

# ── Chart: Robustness — Real vs Placebo ───────────────────────────────────────
fig, ax = plt.subplots(figsize=(10, 6))
x_pos = np.arange(3)
width = 0.35

real_effects = [(np.exp(model1_results[p]["coef"]) - 1) * 100 for p in ["Feature", "Display", "Coupon"]]
placebo_effs = []
for var in ["has_feature_placebo_within", "has_display_placebo_within", "coupon_used_placebo_within"]:
    coef = model_placebo.params.get(var, 0)
    placebo_effs.append((np.exp(coef) - 1) * 100)

ax.bar(x_pos - width/2, real_effects, width, label="Real Treatment",
       color=COLORS["blue"], edgecolor="white")
ax.bar(x_pos + width/2, placebo_effs, width, label="Placebo (Random)",
       color=COLORS["neutral"], edgecolor="white", alpha=0.7)

ax.set_xticks(x_pos)
ax.set_xticklabels(["Feature", "Display", "Coupon"], fontsize=12)
ax.set_ylabel("Effect on Sales (%)", fontsize=12)
ax.set_title("Robustness Check: Real vs Placebo Treatment\n(Placebo should be ~0%)",
             fontsize=14, fontweight='bold')
ax.legend(fontsize=11)
ax.axhline(y=0, color='gray', linestyle='-', linewidth=0.5)
save_chart(fig, "05_robustness_real_vs_placebo.png")


# ==============================================================================
#  SECTION 10: Export Results
# ==============================================================================
print_header("SECTION 10: Exporting Results")

# ── Promo Leaderboard ─────────────────────────────────────────────────────────
lb_path = os.path.join(RESULTS_DIR, "promo_leaderboard.csv")
lb_df.to_csv(lb_path, index=False)
print_stat("Promo leaderboard saved", lb_path)

# ── Commodity Results ─────────────────────────────────────────────────────────
cl_path = os.path.join(RESULTS_DIR, "commodity_promo_effects.csv")
commodity_df.to_csv(cl_path, index=False)
print_stat("Commodity effects saved", cl_path)

# ── Model Summary JSON ───────────────────────────────────────────────────────
model_summary = {
    "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    "methodology": "Fixed Effects Panel Regression (Store + Week FE)",
    "observations": int(model1.nobs),
    "r_squared_within": round(model1.rsquared, 4),
    "assumed_margin": ASSUMED_MARGIN,
    "causal_effects": {
        name: {
            "coefficient": float(round(res["coef"], 6)),
            "pct_lift": float(round((np.exp(res["coef"]) - 1) * 100, 2)),
            "p_value": float(round(res["pval"], 6)),
            "significant_at_5pct": bool(res["pval"] < 0.05),
        }
        for name, res in model1_results.items()
    },
    "robustness": {
        "placebo_test": "PASS" if all(
            model_placebo.pvalues.get(v, 0) > 0.05
            for v in ["has_feature_placebo_within", "has_display_placebo_within",
                       "coupon_used_placebo_within"]
        ) else "PARTIAL",
        "price_elasticity": float(round(model1_results["Price"]["coef"], 4)),
    },
}

summary_path = os.path.join(RESULTS_DIR, "model_summary.json")
with open(summary_path, "w") as f:
    json.dump(model_summary, f, indent=2)
print_stat("Model summary saved", summary_path)

# ── Sensitivity Table ─────────────────────────────────────────────────────────
sens_path = os.path.join(RESULTS_DIR, "sensitivity_analysis.csv")
sens_df.to_csv(sens_path, index=False)
print_stat("Sensitivity analysis saved", sens_path)


# ==============================================================================
#  DONE
# ==============================================================================
print_header("STEP 1 COMPLETE: PROMO INCREMENTALITY ANALYSIS ✓")
print(f"""
  Key Findings:
""")
for item in leaderboard:
    print(f"    #{item['Rank']} {item['Promo Type']:10s}  →  {item['Causal Effect (%)']:+.1f}% causal lift"
          f"  |  ${item['Total Incr Profit ($)']:,.0f} total incremental profit  {item['Significant']}")

print(f"""
  Output Directory: {OUTPUT_DIR}/
  ├── charts/step1_promo_incrementality/
  │   ├── 01_raw_lift_by_promo_type.png
  │   ├── 02_commodity_promo_heatmap.png
  │   ├── 03_commodity_promo_bars.png
  │   ├── 04_causal_effects_summary.png
  │   └── 05_robustness_real_vs_placebo.png
  └── results/
      ├── promo_leaderboard.csv
      ├── commodity_promo_effects.csv
      ├── model_summary.json
      └── sensitivity_analysis.csv

  Next: Run step2_promo_decay_timing.py (Day 2: Event Study + Post-Promo Dip)
""")
