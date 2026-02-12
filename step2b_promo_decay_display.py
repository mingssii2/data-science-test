"""
================================================================================
Step 2b: Promo Decay & Timing Optimizer (Display Only)
================================================================================
Focus: Display-Driven Promotion Effectiveness
Strategy: "Display Hero" - Validate if display promos have better retention/lower dip.

Research Questions:
  1. Do Display promos last longer than generic promos? (IRF)
  2. Is the post-promo dip smaller for Display? (Impulse vs Stockpiling)
  3. What is the Net Incremental Effect of Display?

Changes from Step 2:
  - Event Definition: `has_display == 1` (regardless of Price Cut)
  - Comparison: Display Event vs Clean Baseline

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
import warnings
import os

warnings.filterwarnings('ignore')

# ── Configuration ─────────────────────────────────────────────────────────────
OUTPUT_DIR     = "output"
CLEAN_DATA_DIR = os.path.join(OUTPUT_DIR, "clean_data")
CHARTS_DIR     = os.path.join(OUTPUT_DIR, "charts", "step2b_display_decay")
RESULTS_DIR    = os.path.join(OUTPUT_DIR, "results", "step2b_display")

os.makedirs(CHARTS_DIR, exist_ok=True)
os.makedirs(RESULTS_DIR, exist_ok=True)

EVENT_WINDOW   = 4  # weeks before/after promo event

# ── Style Configuration ──────────────────────────────────────────────────────
plt.style.use('seaborn-v0_8-whitegrid')
COLORS = {"primary": "#7C3AED", "success": "#059669", "danger": "#DC2626", "blue": "#3B82F6"}

def save_chart(fig, filename: str):
    path = os.path.join(CHARTS_DIR, filename)
    fig.savefig(path, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print(f"  Chart saved: {path}")

# ==============================================================================
#  SECTION 1: Load & Prepare
# ==============================================================================
print("Loading data...")
df = pd.read_csv(os.path.join(CLEAN_DATA_DIR, "analysis_ready.csv"))

# Aggregate to store-week-upc panel
panel = df.groupby(["store", "week", "upc", "commodity"]).agg(
    dollar_sales = ("dollar_sales", "sum"),
    units        = ("units", "sum"),
    has_feature  = ("has_feature", "max"),
    has_display  = ("has_display", "max"),
    coupon_used  = ("coupon", "max"),
).reset_index()

# ------------------------------------------------------------------------------
# CRITICAL CHANGE: Event = Display Only
# ------------------------------------------------------------------------------
panel["is_event"] = (panel["has_display"] == 1).astype(int)
# Note: We do NOT exclude price cuts. If it has Display, it's a Display Event.
# But we track "Any Promo" to ensure Baseline is truly clean.
panel["has_any_promo"] = ((panel["has_feature"] == 1) | 
                          (panel["has_display"] == 1) | 
                          (panel["coupon_used"] == 1)).astype(int)

# Handle negative sales
panel["log_sales"] = np.log1p(panel["dollar_sales"].clip(lower=0))

print(f"Total Display Weeks: {panel['is_event'].sum():,}")

# ==============================================================================
#  SECTION 2: Identify Isolated Display Events
# ==============================================================================
print("Identifying isolated Display events...")
events_list = []

for (store, upc), group in panel.groupby(["store", "upc"]):
    group = group.sort_values("week")
    weeks = group["week"].values
    is_evt = group["is_event"].values
    
    if len(group) < 2 * EVENT_WINDOW + 1: continue

    for i, (w, evt) in enumerate(zip(weeks, is_evt)):
        if evt != 1: continue # Must be Display

        # Check surrounding weeks
        # Ideally, we want NO PROMO at all in surrounding weeks to measure Display pure effect decay
        # But realistically, let's strictly enforce PRE-period is clean of ANY promo
        
        pre_weeks  = [w - j for j in range(1, EVENT_WINDOW + 1)]
        group_dict_promo = dict(zip(group["week"], group["has_any_promo"])) # Check ANY promo for baseline
        
        pre_clean = sum(1 for pw in pre_weeks if group_dict_promo.get(pw, -1) == 0)
        
        # Post period: We check decay. If another promo happens at t+1, it contaminates decay.
        # So we want post-period to be clean of NEW events. 
        post_weeks = [w + j for j in range(1, EVENT_WINDOW + 1)]
        post_clean = sum(1 for pw in post_weeks if group_dict_promo.get(pw, -1) == 0)

        if pre_clean >= 2 and post_clean >= 2:
            commodity = group["commodity"].iloc[0]
            events_list.append({
                "store": store, "upc": upc, "promo_week": w, "commodity": commodity
            })

events_df = pd.DataFrame(events_list)
print(f"Isolated Display Events found: {len(events_df):,}")

# ==============================================================================
#  SECTION 3: Build Event Panel
# ==============================================================================
print("Building Event Study Panel...")
event_rows = []
# Sample if needed
if len(events_df) > 50000:
    events_df = events_df.sample(50000, random_state=42)

panel_idx = panel.set_index(["store", "upc", "week"])

for _, row in events_df.iterrows():
    s, u, pw, c = row["store"], row["upc"], row["promo_week"], row["commodity"]
    for t in range(-EVENT_WINDOW, EVENT_WINDOW + 1):
        key = (s, u, pw + t)
        if key in panel_idx.index:
            r = panel_idx.loc[key]
            if isinstance(r, pd.DataFrame): r = r.iloc[0]
            event_rows.append({
                "event_id": f"{s}_{u}_{pw}",
                "relative_t": t,
                "log_sales": r["log_sales"],
                "commodity": c,
                "store_upc": f"{s}_{u}"
            })

es_df = pd.DataFrame(event_rows)

# ==============================================================================
#  SECTION 4: IRF Analysis (Overall)
# ==============================================================================
print("Running IRF Regression...")

# Dummies
dummies = pd.get_dummies(es_df["relative_t"], prefix="t").astype(int)
if f"t_{-EVENT_WINDOW}" in dummies.columns:
    dummies = dummies.drop(columns=[f"t_{-EVENT_WINDOW}"]) # Base period

# Fixed Effects (Demean by Event)
es_df = pd.concat([es_df, dummies], axis=1)
cols = list(dummies.columns)

# Demean Y and X within Event ID
grp = es_df.groupby("event_id")
Y_demean = es_df["log_sales"] - grp["log_sales"].transform("mean")
X_demean = es_df[cols] - grp[cols].transform("mean")

# OLS
X_final = sm.add_constant(X_demean)
mod = sm.OLS(Y_demean, X_final).fit(cov_type='cluster', cov_kwds={'groups': es_df["store_upc"]})

# Extract Results
irf_data = []
for col in cols:
    t = int(col.replace("t_", ""))
    c = mod.params[col]
    pct = (np.exp(c) - 1) * 100
    irf_data.append({"relative_t": t, "pct_effect": pct})

irf_df = pd.DataFrame(irf_data).sort_values("relative_t")
irf_df.to_csv(os.path.join(RESULTS_DIR, "display_irf.csv"), index=False)

# Chart
plt.figure(figsize=(10, 6))
plt.plot(irf_df["relative_t"], irf_df["pct_effect"], 'o-', color=COLORS["primary"], lw=2, label="Display Effect")
plt.axhline(0, color='gray', lw=1)
plt.axvline(0, color=COLORS["danger"], ls='--', label="Display Week")
plt.title("Impulse Response: Display Only")
plt.ylabel("Lift (%)")
plt.legend()
save_chart(plt.gcf(), "irf_display_only.png")

# Commodity Breakdown
print("Running Commodity IRF...")
comm_irf = {}
for comm in es_df["commodity"].unique():
    sub = es_df[es_df["commodity"] == comm].copy()
    if len(sub) < 500: continue
    
    # Simple aggregation for speed (Mean lift per t)
    # Note: Proper FE regression is better but let's do simple Lift calculation relative to baseline for speed/comparison
    # Or strict regression
    try:
        grp_c = sub.groupby("event_id")
        Y_c = sub["log_sales"] - grp_c["log_sales"].transform("mean")
        X_c = sub[cols] - grp_c[cols].transform("mean")
        X_c = sm.add_constant(X_c)
        mod_c = sm.OLS(Y_c, X_c).fit(cov_type='HC1') # Robust SE
        
        lifts = []
        for col in cols:
            pct = (np.exp(mod_c.params[col]) - 1) * 100
            lifts.append({"relative_t": int(col.replace("t_", "")), "pct_effect": pct})
        
        comm_irf[comm] = pd.DataFrame(lifts).sort_values("relative_t")
    except:
        pass

# Save Commodity IRF
if comm_irf:
    combo_pdf = pd.concat([df.assign(Commodity=c) for c, df in comm_irf.items()])
    combo_pdf.to_csv(os.path.join(RESULTS_DIR, "display_irf_by_commodity.csv"), index=False)

print("Step 2b Complete.")
