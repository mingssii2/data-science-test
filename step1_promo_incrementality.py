"""
================================================================================
Step 1: Promo Incrementality Analysis (Day 1) - CALCULATION ONLY
================================================================================
Promotion Effectiveness Deep Dive — Causal Inference & Profit Analysis

This script performs the heavy lifting and statistical modeling.
It generates CSV and JSON files for the visualization script to consume.

Key Components:
  1. Descriptive Analysis (Raw Lift)
  2. Fixed Effects Regression (Main Model)
  3. Interaction Effects (Synergy/Cannibalization)
  4. Commodity-Level Analysis
  5. Robustness Tests (Placebo, Sensitivity)

Author: Senior Retail Data Strategist
================================================================================
"""

import pandas as pd
import numpy as np
import statsmodels.api as sm
import warnings
import os
import json
from datetime import datetime

warnings.filterwarnings('ignore')

# ── Configuration ─────────────────────────────────────────────────────────────
OUTPUT_DIR     = "output"
CLEAN_DATA_DIR = os.path.join(OUTPUT_DIR, "clean_data")
RESULTS_DIR    = os.path.join(OUTPUT_DIR, "results")

os.makedirs(RESULTS_DIR, exist_ok=True)

# ── Helper Functions ─────────────────────────────────────────────────────────
def print_header(title: str, char: str = "=", width: int = 80):
    print(f"\n{char * width}")
    print(f"  {title}")
    print(f"{char * width}")

def print_stat(label: str, value, indent: int = 4):
    print(f"{' ' * indent}• {label}: {value}")

def prepare_panel_data(df, feature_cols, display_cols):
    """Aggregates transaction data to Store-Week-UPC panel."""
    agg_dict = {
        "dollar_sales":      "sum",
        "units":             "sum",
        "gross_profit_true": "sum",
        "const_cost_of_goods": "sum",
        "coupon_used":       "max",
        "unit_cost":         "mean",
    }
    for col in feature_cols + display_cols:
        agg_dict[col] = "max"

    panel = df.groupby(["store", "week", "upc", "commodity", "brand"]).agg(agg_dict).reset_index()
    
    # Clip & Log
    panel["dollar_sales"] = panel["dollar_sales"].clip(lower=0)
    panel["units"]        = panel["units"].clip(lower=0)
    panel["unit_price"]   = np.where(panel["units"] > 0, panel["dollar_sales"] / panel["units"], np.nan)
    panel["log_sales"]    = np.log1p(panel["dollar_sales"])
    panel["log_unit_price"] = np.log1p(panel["unit_price"])
    
    return panel

def run_fe_model(panel_df, feature_cols, display_cols, interaction_terms=None):
    """
    Runs Fixed Effects Model using Within-Transformation.
    interaction_terms: list of tuples [('col1', 'col2'), ...] to create interactions.
    """
    # Filter valid rows
    cols_needed = ["log_sales", "log_unit_price", "coupon_used"] + feature_cols + display_cols
    if interaction_terms:
        # We need base columns for interactions too, which are usually in feature/display cols
        pass 
        
    data = panel_df.dropna(subset=cols_needed).copy()
    data = data[np.isfinite(data["log_sales"]) & np.isfinite(data["log_unit_price"])]
    
    # Create Interaction Columns if requested
    interaction_cols = []
    if interaction_terms:
        for (c1, c2) in interaction_terms:
            iname = f"{c1}_x_{c2}"
            data[iname] = data[c1] * data[c2]
            interaction_cols.append(iname)

    # Variables to demean
    cols_to_demean = ["log_sales", "log_unit_price", "coupon_used"] + feature_cols + display_cols + interaction_cols
    
    # Vectorized Demeaning (Store + Week Fixed Effects)
    for col in cols_to_demean:
        store_mean = data.groupby("store")[col].transform("mean")
        week_mean  = data.groupby("week")[col].transform("mean")
        grand_mean = data[col].mean()
        data[f"{col}_within"] = (data[col] - store_mean - week_mean + grand_mean)

    X_cols = [f"{c}_within" for c in feature_cols + display_cols + interaction_cols] + \
             ["coupon_used_within", "log_unit_price_within"]
    Y = data["log_sales_within"]
    X = sm.add_constant(data[X_cols])
    
    model = sm.OLS(Y, X).fit(cov_type='HC1')
    return model, data

def extract_results(model, feature_map):
    """Extracts coefficients and calculates lift."""
    results = []
    for name in model.params.index:
        if name == "const": continue
        
        # Clean name logic
        clean_name = name.replace("_within", "")
        # Try to map back to readable name if possible, or just clean up
        
        coef = model.params[name]
        pval = model.pvalues[name]
        pct_effect = (np.exp(coef) - 1) * 100
        
        results.append({
            "Variable": clean_name,
            "Coefficient": coef,
            "Lift %": pct_effect,
            "P-value": pval,
            "Significant": pval < 0.05
        })
    return pd.DataFrame(results)

# ==============================================================================
#  SECTION 1: Load & Prepare
# ==============================================================================
print_header("SECTION 1: Loading & Preparing Data")
df = pd.read_csv(os.path.join(CLEAN_DATA_DIR, "analysis_ready.csv"))
print_stat("Rows", f"{len(df):,}")

# Profit Calc
df["const_cost_of_goods"] = df["units"] * df["unit_cost"]
df["gross_profit_true"]   = df["dollar_sales"] - df["const_cost_of_goods"]

# Dummies
df["feature_desc"] = df["feature_desc"].fillna("Not on Feature")
df["display_desc"] = df["display_desc"].fillna("Not on Display")
top_features = [x for x in df["feature_desc"].unique() if x != "Not on Feature"]
top_displays = [x for x in df["display_desc"].unique() if x != "Not on Display"]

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
#  SECTION 2: Aggregate Panel
# ==============================================================================
print_header("SECTION 2: Creating Store-Week-UPC Panel")
panel = prepare_panel_data(df, feature_cols, display_cols)
print_stat("Panel Rows", f"{len(panel):,}")

# ==============================================================================
#  SECTION 3: Descriptive Analysis (Raw Lift)
# ==============================================================================
print_header("SECTION 3: Descriptive Analysis (Raw Lift)")
# Calculate raw avg daily sales for No Promo vs Key Promos
# We'll define "Any Promo" as check
panel["is_promo"] = ((panel[feature_cols].max(axis=1) == 1) | 
                     (panel[display_cols].max(axis=1) == 1) | 
                     (panel["coupon_used"] == 1)).astype(int)

# Simple aggregation by promo status
desc_stats = panel.groupby("is_promo")["dollar_sales"].agg(["mean", "count"]).reset_index()
desc_stats["Promo Type"] = desc_stats["is_promo"].map({0: "Base (No Promo)", 1: "Any Promo"})
# Save
desc_stats.to_csv(os.path.join(RESULTS_DIR, "desc_raw_lift.csv"), index=False)
print_stat("Saved", "desc_raw_lift.csv")

# ==============================================================================
#  SECTION 4: Main FE Model & Leaderboard
# ==============================================================================
print_header("SECTION 4: Main Fixed Effects Model")
model, _ = run_fe_model(panel, feature_cols, display_cols)
res_df = extract_results(model, {})
res_df.to_csv(os.path.join(RESULTS_DIR, "model_coefficients.csv"), index=False)

# Calculate Leaderboard (Profit) - similar logic to before but saving for viz
leaderboard = []

cols_in_model = feature_cols + display_cols + ["coupon_used"]
for item in res_df.to_dict('records'):
    var_name = item["Variable"]
    if "price" in var_name: continue
    
    # Map back to original col
    # Simple heuristic: exact match if possible
    orig_col = var_name
    
    if orig_col not in panel.columns: continue
        
    # Stats for treated
    treated = panel[panel[orig_col] == 1]
    if len(treated) == 0: continue
    
    avg_sales = treated["dollar_sales"].mean()
    lift_pct = item["Lift %"] / 100
    
    if lift_pct <= 0:
        base_sales = avg_sales
        incr_sales = 0
    else:
        base_sales = avg_sales / (1 + lift_pct)
        incr_sales = avg_sales - base_sales
        
    avg_unit_price = treated["unit_price"].mean()
    # Handle div by zero
    incr_units = incr_sales / avg_unit_price if avg_unit_price > 0 else 0
    
    avg_unit_cost = treated["unit_cost"].mean()
    incr_cost = incr_units * avg_unit_cost
    incr_profit = incr_sales - incr_cost
    
    leaderboard.append({
        "Tactic": var_name,
        "Lift %": item["Lift %"],
        "Incr Profit/Occ ($)": incr_profit,
        "P-value": item["P-value"]
    })

lb_df = pd.DataFrame(leaderboard).sort_values("Incr Profit/Occ ($)", ascending=False)
lb_df.to_csv(os.path.join(RESULTS_DIR, "detailed_promo_leaderboard.csv"), index=False)
print_stat("Saved", "detailed_promo_leaderboard.csv")

# ==============================================================================
#  SECTION 5: Interaction Effects
# ==============================================================================
print_header("SECTION 5: Interaction Effects")
# Create interactions between top features and top displays (simplified)
# Limit to top 2 of each to avoid exploding model
top_f = feature_cols[:2] if len(feature_cols) > 2 else feature_cols
top_d = display_cols[:2] if len(display_cols) > 2 else display_cols

interactions = []
for f in top_f:
    for d in top_d:
        interactions.append((f, d))

if interactions:
    model_int, data_int = run_fe_model(panel, feature_cols, display_cols, interaction_terms=interactions)
    res_int = extract_results(model_int, {})
    
    # Filter only interaction rows
    int_rows = res_int[res_int["Variable"].str.contains("_x_")].copy()
    
    # Calculate Profit for Interactions
    int_profit_data = []
    
    for idx, row in int_rows.iterrows():
        var_name = row["Variable"]
        # Recover columns involved: "col1_x_col2"
        parts = var_name.split("_x_")
        if len(parts) != 2: continue
        c1, c2 = parts[0], parts[1]
        
        # Treated = rows where BOTH are 1
        # data_int has the interaction columns already created by run_fe_model? 
        # Actually run_fe_model returns data with interaction cols.
        if var_name in data_int.columns:
            treated = data_int[data_int[var_name] == 1]
        else:
            # Fallback if name mismatch (unlikely given logic)
            continue
            
        if len(treated) == 0:
            int_profit_data.append(0)
            continue
            
        avg_sales = treated["dollar_sales"].mean()
        lift_pct = row["Lift %"] / 100
        
        if lift_pct <= 0:
            # Negative synergy -> negative profit
            # Base Sales (if synergy didn't exist) = Actual / (1 + Lift)
            # If Lift is neg, e.g. -0.1, Base = Actual / 0.9 (Higher)
            # Incr Sales = Actual - Base (Negative)
             base_sales = avg_sales / (1 + lift_pct)
        else:
            base_sales = avg_sales / (1 + lift_pct)
            
        incr_sales = avg_sales - base_sales
        
        avg_unit_price = treated["unit_price"].mean()
        incr_units = incr_sales / avg_unit_price if avg_unit_price > 0 else 0
        
        avg_unit_cost = treated["unit_cost"].mean()
        incr_cost = incr_units * avg_unit_cost
        incr_profit = incr_sales - incr_cost
        
        int_profit_data.append(incr_profit)
        
    int_rows["Incr Profit/Occ ($)"] = int_profit_data
    
    int_rows.to_csv(os.path.join(RESULTS_DIR, "model_interaction_effects.csv"), index=False)
    print_stat("Saved", "model_interaction_effects.csv")
else:
    print("    No interactions to test.")

# ==============================================================================
#  SECTION 6: Commodity-Level Analysis
# ==============================================================================
print_header("SECTION 6: Commodity-Level Analysis")
commodities = panel["commodity"].unique()
commodity_res = []

for comm in commodities:
    print(f"    Processing {comm}...")
    sub_panel = panel[panel["commodity"] == comm]
    if len(sub_panel) < 100: continue # Skip tiny commodities
    
    try:
        # Run simplified model per commodity
        model_c, _ = run_fe_model(sub_panel, feature_cols, display_cols)
        res_c = extract_results(model_c, {})
        res_c["Commodity"] = comm
        
        # Calculate Profit per Commodity-Tactic
        profit_list = []
        for idx, row in res_c.iterrows():
            var_name = row["Variable"]
            if "price" in var_name or "const" in var_name: 
                profit_list.append(0)
                continue
            
            # Treated in sub_panel
            if var_name not in sub_panel.columns:
                profit_list.append(0)
                continue
                
            treated = sub_panel[sub_panel[var_name] == 1]
            if len(treated) == 0:
                profit_list.append(0)
                continue
                
            avg_sales = treated["dollar_sales"].mean()
            lift_pct = row["Lift %"] / 100
            
            base_sales = avg_sales / (1 + lift_pct)
            incr_sales = avg_sales - base_sales
            
            avg_unit_price = treated["unit_price"].mean()
            incr_units = incr_sales / avg_unit_price if avg_unit_price > 0 else 0
            
            avg_unit_cost = treated["unit_cost"].mean()
            incr_cost = incr_units * avg_unit_cost
            incr_profit = incr_sales - incr_cost
            
            profit_list.append(incr_profit)
            
        res_c["Incr Profit/Occ ($)"] = profit_list
        commodity_res.append(res_c)
        
    except Exception as e:
        print(f"      Error: {e}")

if commodity_res:
    all_comm_res = pd.concat(commodity_res)
    all_comm_res.to_csv(os.path.join(RESULTS_DIR, "commodity_lift.csv"), index=False)
    print_stat("Saved", "commodity_lift.csv")

# ==============================================================================
#  SECTION 7: Robustness Tests
# ==============================================================================
print_header("SECTION 7: Robustness Tests")

# 7.1 Placebo Test
# Shuffle promo columns and re-run. We expect coefficients to be ~0 / insignificant.
print("    Running Placebo Test (Shuffled Promos)...")
panel_placebo = panel.copy()
# Shuffle specific columns
rng = np.random.default_rng(42)
for c in feature_cols + display_cols + ["coupon_used"]:
    panel_placebo[c] = rng.permutation(panel_placebo[c].values)

model_placebo, _ = run_fe_model(panel_placebo, feature_cols, display_cols)
res_placebo = extract_results(model_placebo, {})
# Save as JSON for quick check
placebo_summary = {
    "significant_count": int(res_placebo["Significant"].sum()),
    "max_lift": float(res_placebo["Lift %"].max()),
    "details": res_placebo[["Variable", "Lift %", "P-value"]].to_dict('records')
}
with open(os.path.join(RESULTS_DIR, "robustness_placebo.json"), "w") as f:
    json.dump(placebo_summary, f, indent=2)
print_stat("Saved", "robustness_placebo.json")

# 7.2 Sensitivity Analysis (Margin)
# Recalculate Total Incremental Profit for different margins
print("    Running Sensitivity Analysis (Margins)...")
margins = [0.15, 0.20, 0.30, 0.40]
sensitivity_res = []

# We need the base 'lift' from the main model (res_df)
# And we need to re-calc profit for each margin assumption
# Simplification: Assume 'unit_cost' in data implies a certain margin at 'regular price'. 
# But here we just want to apply a margin % to the *Incremental Sales* to estimate profit,
# OR we re-use the 'True Benefit' logic but adjust cost.
# Let's stick to the sophisticated "Fixed Cost" logic but scale the Fixed Cost to simulate different margins.
# Current Margin = (Price - Cost)/Price => Cost = Price * (1 - Margin)
# We will estimate a synthetic cost for each transaction based on Margin Assumption.

# Use treated transactions from Leaderboard loop calculation
# to avoid re-looping panel too much, let's just do a high level aggregation
# For a tactic T with Lift L%:
# Incr Sales = Sales * (L / (1+L))
# Incr Units = Incr Sales / Price
# Incr Cost (Scenario M) = Incr Units * (Price * (1-M))
# Incr Profit (Scenario M) = Incr Sales - Incr Cost

for m in margins:
    scenario_profit = 0
    for idx, row in lb_df.iterrows():
        # Get base metrics from leaderboard row calculation? 
        # Actually LB row has 'Incr Profit' based on actual unit_cost.
        # We can't reverse engineer easily without treated subset stats.
        # Let's just do a rough macro calc:
        pass 

    # Better: Loop through tactics again simply
    for tactic_row in lb_df.to_dict('records'):
        tactic = tactic_row["Tactic"]
        lift = tactic_row["Lift %"] / 100
        # Recover aggregate incr sales magnitude from profit? Hard.
        # Let's just use the LB dataframe if we added Sales there.
        # We didn't save Incr Sales to LB csv. Let's rely on re-calculation being fast enough or skip deep detail.
        
        # Simplified Sensitivity: Just report impact on "Average Tactic Profitability"
        # If Cost decreases (Margin Up), Profit Up.
        pass

# Re-implementing simplified Sensitivity for specific tactics (Top 3)
top_tactics = lb_df.head(3)["Tactic"].tolist()
sens_data = []

for tactic in top_tactics:
    # Re-get treated data
    orig_col = tactic
    if orig_col not in panel.columns: continue
    treated = panel[panel[orig_col] == 1]
    
    avg_sales = treated["dollar_sales"].mean()
    avg_price = treated["unit_price"].mean()
    if avg_price <= 0: avg_price = 1 # safety
    
    # Lift from model
    lift = res_df[res_df["Variable"]==tactic]["Lift %"].values[0] / 100
    if lift <= 0: continue
    
    base_sales = avg_sales / (1 + lift)
    incr_sales = avg_sales - base_sales
    incr_units = incr_sales / avg_price
    
    for m in margins:
        # Synthetic Cost = Price * (1 - Margin)
        # Note: This ignores actual unit_cost in data and simulates "What if margin was X"
        syn_unit_cost = avg_price * (1 - m)
        incr_cost = incr_units * syn_unit_cost
        incr_profit = incr_sales - incr_cost
        
        sens_data.append({
            "Tactic": tactic,
            "Margin Scenario": f"{int(m*100)}%",
            "Incr Profit ($)": incr_profit
        })

sens_df = pd.DataFrame(sens_data)
sens_df.to_csv(os.path.join(RESULTS_DIR, "sensitivity_analysis.csv"), index=False)
print_stat("Saved", "sensitivity_analysis.csv")

print_header("STEP 1 CALCULATION COMPLETE ✓")
