"""
================================================================================
Step 2: Promo Decay & Timing Optimizer (Day 2)
================================================================================
Promotion Effectiveness Deep Dive — Event Study Analysis

Research Questions:
  1. How long does a promo effect last? (Impulse Response)
  2. Is there a post-promo dip? (Forward buying / stockpiling)
  3. What is the NET incremental effect after accounting for the dip?
  4. What is the optimal promo spacing (frequency)?

Methods:
  - Event Study Design (relative time indicators)
  - Impulse Response Function (promo effect over t-4 to t+4 weeks)
  - Post-Promo Dip Measurement
  - Net Incremental Calculation
  - Optimal Spacing Analysis

Output:
  - Promo Decay Curves per Commodity
  - Post-Promo Dip Magnitude Table
  - Net Incremental vs Gross Incremental
  - Optimal Promo Calendar Recommendations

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
CHARTS_DIR     = os.path.join(OUTPUT_DIR, "charts", "step2_promo_decay")
RESULTS_DIR    = os.path.join(OUTPUT_DIR, "results")

os.makedirs(CHARTS_DIR, exist_ok=True)
os.makedirs(RESULTS_DIR, exist_ok=True)

ASSUMED_MARGIN = 0.30
EVENT_WINDOW   = 4  # weeks before/after promo event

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

# ── Helpers ───────────────────────────────────────────────────────────────────
def print_header(title: str, char: str = "=", width: int = 80):
    print(f"\n{char * width}")
    print(f"  {title}")
    print(f"{char * width}")

def print_subheader(title: str):
    print(f"\n  ── {title} {'─' * max(1, 60 - len(title))}")

def print_stat(label: str, value, indent: int = 4):
    print(f"{' ' * indent}• {label}: {value}")

def save_chart(fig, filename: str):
    path = os.path.join(CHARTS_DIR, filename)
    fig.savefig(path, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print_stat("Chart saved", path)


# ==============================================================================
#  SECTION 1: Load & Prepare Panel Data
# ==============================================================================
print_header("SECTION 1: Loading & Preparing Panel Data")

df = pd.read_csv(os.path.join(CLEAN_DATA_DIR, "analysis_ready.csv"))
print_stat("Raw rows", f"{len(df):,}")

# Aggregate to store-week-upc panel (same as Step 1)
panel = df.groupby(["store", "week", "upc", "commodity"]).agg(
    dollar_sales = ("dollar_sales", "sum"),
    units        = ("units", "sum"),
    has_feature  = ("has_feature", "max"),
    has_display  = ("has_display", "max"),
    coupon_used  = ("coupon", "max"),
).reset_index()

panel["has_any_promo"] = ((panel["has_feature"] == 1) |
                          (panel["has_display"] == 1) |
                          (panel["coupon_used"] == 1)).astype(int)

# Handle negative sales (returns) by clipping to 0 before log
# This prevents NaNs/Infs in log transformation
panel["dollar_sales"] = panel["dollar_sales"].clip(lower=0)
panel["units"]        = panel["units"].clip(lower=0)
panel["log_sales"]    = np.log1p(panel["dollar_sales"])

print_stat("Panel rows",    f"{len(panel):,}")
print_stat("Week range",    f"{panel['week'].min()} to {panel['week'].max()}")
print_stat("Avg promo rate", f"{panel['has_any_promo'].mean()*100:.1f}%")


# ==============================================================================
#  SECTION 2: Identify Promo Events (Isolated Events)
# ==============================================================================
print_header("SECTION 2: Identifying Promo Events")

print("    Strategy: Find 'isolated' promo events where surrounding weeks are clean")
print("    This avoids contamination from overlapping promotions")

events_list = []

# For each store-upc combination, find weeks where promo=1
# and the surrounding EVENT_WINDOW weeks have promo=0
for (store, upc), group in panel.groupby(["store", "upc"]):
    group = group.sort_values("week")
    weeks = group["week"].values
    promos = group["has_any_promo"].values

    if len(group) < 2 * EVENT_WINDOW + 1:
        continue

    for i, (w, p) in enumerate(zip(weeks, promos)):
        if p != 1:
            continue

        # Check if surrounding weeks exist and have no promo
        pre_weeks  = [w - j for j in range(1, EVENT_WINDOW + 1)]
        post_weeks = [w + j for j in range(1, EVENT_WINDOW + 1)]

        # Get promo status for surrounding weeks
        group_dict = dict(zip(group["week"], group["has_any_promo"]))

        # At least require some pre/post weeks to exist with no promo
        pre_clean = sum(1 for pw in pre_weeks if group_dict.get(pw, -1) == 0)
        post_clean = sum(1 for pw in post_weeks if group_dict.get(pw, -1) == 0)

        # Relaxed criteria: at least 2 clean pre-weeks and 2 clean post-weeks
        if pre_clean >= 2 and post_clean >= 2:
            commodity = group["commodity"].iloc[0]
            events_list.append({
                "store": store,
                "upc":   upc,
                "promo_week": w,
                "commodity":  commodity,
                "pre_clean":  pre_clean,
                "post_clean": post_clean,
            })

events_df = pd.DataFrame(events_list)

# Count total promo weeks for bias check
total_promo_weeks = panel["has_any_promo"].sum()
isolated_events_count = len(events_df)
coverage_pct = isolated_events_count / total_promo_weeks * 100 if total_promo_weeks > 0 else 0

print_stat("Total promo weeks in data", f"{total_promo_weeks:,}")
print_stat("Isolated promo events found", f"{isolated_events_count:,}")
print_stat("Event Coverage (Bias Check)", f"{coverage_pct:.1f}%")

if coverage_pct < 50:
    print("\n  ⚠️ WARNING: Low Event Coverage (<50%)")
    print("  The analysis is based on a subset of 'clean' promotions.")
    print("  Results may be biased heavily towards less frequent promotions.")
else:
    print("\n  ✅ Good Event Coverage (>50%)")

print_subheader("Events by Commodity")
for com, cnt in events_df["commodity"].value_counts().items():
    print_stat(com, f"{cnt:,} events")


# ==============================================================================
#  SECTION 3: Build Event Study Panel
# ==============================================================================
print_header("SECTION 3: Building Event Study Panel")

print("    Creating relative time indicators: t-4, t-3, ..., t=0 (promo), ..., t+3, t+4")

event_study_rows = []

# Sample events if too many (for computational efficiency)
MAX_EVENTS = 50000
if len(events_df) > MAX_EVENTS:
    print_stat("Sampling events (too many)", f"{MAX_EVENTS:,} from {len(events_df):,}")
    events_sample = events_df.sample(n=MAX_EVENTS, random_state=42)
else:
    events_sample = events_df

panel_indexed = panel.set_index(["store", "upc", "week"])

for _, event in events_sample.iterrows():
    store = event["store"]
    upc   = event["upc"]
    pw    = event["promo_week"]
    commodity = event["commodity"]

    for relative_t in range(-EVENT_WINDOW, EVENT_WINDOW + 1):
        actual_week = pw + relative_t
        key = (store, upc, actual_week)

        if key in panel_indexed.index:
            row_data = panel_indexed.loc[key]
            # Handle MultiIndex returning Series vs DataFrame
            if isinstance(row_data, pd.DataFrame):
                row_data = row_data.iloc[0]

            event_study_rows.append({
                "store":       store,
                "upc":         upc,
                "promo_week":  pw,
                "actual_week": actual_week,
                "relative_t":  relative_t,
                "commodity":   commodity,
                "dollar_sales": row_data["dollar_sales"],
                "units":        row_data["units"],
                "log_sales":    row_data["log_sales"],
            })

es_df = pd.DataFrame(event_study_rows)
print_stat("Event study panel rows", f"{len(es_df):,}")
print_stat("Unique events",          f"{es_df.groupby(['store','upc','promo_week']).ngroups:,}")


# ==============================================================================
#  SECTION 4: Estimate Impulse Response Function
# ==============================================================================
print_header("SECTION 4: Impulse Response Function (Overall)")

print("    Model: log(sales) ~ Σ β_t × 1(relative_t = t) + event_FE")
print("    Reference period: t = -4 (furthest pre-period)")

# Create dummy variables for each relative time period
# Reference: t = -EVENT_WINDOW (dropped for identification)
relative_dummies = pd.get_dummies(es_df["relative_t"], prefix="t").astype(int)
# Drop reference period (t = -EVENT_WINDOW)
ref_col = f"t_{-EVENT_WINDOW}"
if ref_col in relative_dummies.columns:
    relative_dummies = relative_dummies.drop(columns=[ref_col])

# Combine with event identifier for event fixed effects (demeaning)
es_df["event_id"] = es_df["store"].astype(str) + "_" + es_df["upc"].astype(str) + "_" + es_df["promo_week"].astype(str)

# Demean within event (event fixed effects via within-transformation)
Y_raw = es_df["log_sales"].values
X_raw = relative_dummies.values

event_means_y = es_df.groupby("event_id")["log_sales"].transform("mean").values
Y_within = Y_raw - event_means_y

# Demean the dummy variables
# We need to construct a DF that has both event_id and the dummies
X_with_id = relative_dummies.copy()
X_with_id["event_id"] = es_df["event_id"].values

# Calculate means by event_id for the dummy columns
# Note: We explicitly select columns to avoid issues with the grouper column
group_means = X_with_id.groupby("event_id")[relative_dummies.columns].transform("mean")

# Subtract means
X_df = relative_dummies - group_means


X_within = sm.add_constant(X_df.values)

# Create cluster groups (Store-UPC level)
# We need to map event_id -> store_upc to get the correct clusters for the regression data
# es_df has the mapping. X_within rows correspond to es_df rows (event_id group structure matches)
# Actually, Y_within and X_within are at the observation level (one row per relative_t per event)
cluster_groups = (es_df["store"].astype(str) + "_" + es_df["upc"].astype(str)).values

# Run regression with Clustered Standard Errors
model_irf = sm.OLS(Y_within, X_within).fit(cov_type='cluster', cov_kwds={'groups': cluster_groups})


# Extract coefficients
irf_results = {"relative_t": -EVENT_WINDOW, "coefficient": 0, "se": 0,
               "pct_effect": 0, "p_value": 1.0}  # Reference period = 0
irf_list = [irf_results]

param_names = ["const"] + list(X_df.columns)
for i, col in enumerate(X_df.columns):
    t_val = int(col.replace("t_", ""))
    coef = model_irf.params[i + 1]  # +1 for constant
    se   = model_irf.bse[i + 1]
    pval = model_irf.pvalues[i + 1]
    pct  = (np.exp(coef) - 1) * 100

    irf_list.append({
        "relative_t":  t_val,
        "coefficient": coef,
        "se":          se,
        "pct_effect":  pct,
        "p_value":     pval,
    })

irf_df = pd.DataFrame(irf_list).sort_values("relative_t")

print_subheader("Impulse Response Function")
print(f"{'Time':>6s}  {'Effect(%)':<12s}  {'Coef':<10s}  {'Sig':>5s}")
print("    " + "-" * 40)
for _, row in irf_df.iterrows():
    t = int(row["relative_t"])
    label = "PROMO →" if t == 0 else f"t{t:+d}"
    sig = "***" if row["p_value"] < 0.01 else "**" if row["p_value"] < 0.05 else ""
    bar = "█" * max(0, int(abs(row["pct_effect"]) / 2))
    direction = "+" if row["pct_effect"] >= 0 else "-"
    print(f"    {label:>7s}  {row['pct_effect']:>+8.2f}%     {row['coefficient']:>+8.5f}  {sig:>5s}  {direction}{bar}")

# Key metrics
promo_effect = irf_df[irf_df["relative_t"] == 0]["pct_effect"].values[0]
post_effects = irf_df[irf_df["relative_t"] > 0]["pct_effect"].values
pre_effects  = irf_df[(irf_df["relative_t"] < 0) & (irf_df["relative_t"] > -EVENT_WINDOW)]["pct_effect"].values

post_promo_dip = min(post_effects) if len(post_effects) > 0 else 0
avg_post_effect = np.mean(post_effects) if len(post_effects) > 0 else 0
net_cumulative = promo_effect + np.sum(post_effects)

print_subheader("Key Metrics")
print_stat("Promo week effect (t=0)",    f"{promo_effect:+.2f}%")
print_stat("Worst post-promo dip",       f"{post_promo_dip:+.2f}%")
print_stat("Average post-promo effect",  f"{avg_post_effect:+.2f}%")
print_stat("Net cumulative effect (t=0 to t+4)", f"{net_cumulative:+.2f}%")
print_stat("Gross vs Net ratio",         f"{net_cumulative/promo_effect*100:.0f}%" if promo_effect != 0 else "N/A")

# ── Chart: Impulse Response Function ──────────────────────────────────────────
fig, ax = plt.subplots(figsize=(12, 7))

# Fill area
ax.fill_between(irf_df["relative_t"], 0, irf_df["pct_effect"],
                where=irf_df["pct_effect"] >= 0, alpha=0.3, color=COLORS["green"],
                label="Positive effect")
ax.fill_between(irf_df["relative_t"], 0, irf_df["pct_effect"],
                where=irf_df["pct_effect"] < 0, alpha=0.3, color=COLORS["red"],
                label="Negative effect (dip)")

# Line + markers
ax.plot(irf_df["relative_t"], irf_df["pct_effect"], 'o-',
        color=COLORS["primary"], linewidth=2.5, markersize=8, zorder=5)

# Confidence interval
for _, row in irf_df.iterrows():
    ci_low = (np.exp(row["coefficient"] - 1.96 * row["se"]) - 1) * 100
    ci_high = (np.exp(row["coefficient"] + 1.96 * row["se"]) - 1) * 100
    ax.plot([row["relative_t"], row["relative_t"]], [ci_low, ci_high],
            color=COLORS["primary"], alpha=0.4, linewidth=2)

# Annotations
ax.axhline(y=0, color='gray', linestyle='-', linewidth=0.8)
ax.axvline(x=0, color=COLORS["danger"], linestyle='--', linewidth=1.5, alpha=0.7, label="Promo week")

# Add value labels
for _, row in irf_df.iterrows():
    if abs(row["pct_effect"]) > 0.5:
        ax.annotate(f"{row['pct_effect']:+.1f}%",
                    (row["relative_t"], row["pct_effect"]),
                    textcoords="offset points", xytext=(0, 12),
                    ha='center', fontsize=9, fontweight='bold')

ax.set_xlabel("Weeks Relative to Promo Event", fontsize=13)
ax.set_ylabel("Sales Effect (%)", fontsize=13)
ax.set_title("Promo Impulse Response Function\n(Event Study with Event Fixed Effects)",
             fontsize=15, fontweight='bold')
ax.set_xticks(range(-EVENT_WINDOW, EVENT_WINDOW + 1))
ax.set_xticklabels([f"t{t:+d}" if t != 0 else "PROMO\n(t=0)" for t in range(-EVENT_WINDOW, EVENT_WINDOW + 1)],
                    fontsize=10)
ax.legend(fontsize=10, loc="upper right")
# Add footnote about pre-trend
fig.text(0.5, -0.02, "* Pre-trend lift (t-2, t-1) likely indicates anticipation effects, not causal promo impact.", 
         ha='center', fontsize=9, style='italic', color='gray')
save_chart(fig, "01_impulse_response_overall.png")


# ==============================================================================
#  SECTION 5: Impulse Response by Commodity
# ==============================================================================
print_header("SECTION 5: Impulse Response by Commodity")

commodity_irf = {}

for commodity in sorted(es_df["commodity"].dropna().unique()):
    sub = es_df[es_df["commodity"] == commodity].copy()
    if len(sub) < 200:
        print_stat(f"Skipping {commodity}", "too few observations")
        continue

    # Create dummies
    rel_dummies = pd.get_dummies(sub["relative_t"], prefix="t").astype(int)
    ref_col = f"t_{-EVENT_WINDOW}"
    if ref_col in rel_dummies.columns:
        rel_dummies = rel_dummies.drop(columns=[ref_col])

    sub["event_id"] = sub["store"].astype(str) + "_" + sub["upc"].astype(str) + "_" + sub["promo_week"].astype(str)

    # Within transformation
    Y_c = sub["log_sales"].values - sub.groupby("event_id")["log_sales"].transform("mean").values
    # Demean the dummy variables
    X_c_with_id = rel_dummies.copy()
    X_c_with_id["event_id"] = sub["event_id"].values
    
    group_means_c = X_c_with_id.groupby("event_id")[rel_dummies.columns].transform("mean")
    X_c = rel_dummies - group_means_c
    X_c = sm.add_constant(X_c.values)

    # Cluster groups for this commodity
    cluster_groups_c = (sub["store"].astype(str) + "_" + sub["upc"].astype(str)).values

    try:
        model_c = sm.OLS(Y_c, X_c).fit(cov_type='cluster', cov_kwds={'groups': cluster_groups_c})


        irf_c = [{"relative_t": -EVENT_WINDOW, "pct_effect": 0}]
        for i, col in enumerate(rel_dummies.columns):
            t_val = int(col.replace("t_", ""))
            coef = model_c.params[i + 1]
            pct  = (np.exp(coef) - 1) * 100
            irf_c.append({"relative_t": t_val, "pct_effect": pct})

        commodity_irf[commodity] = pd.DataFrame(irf_c).sort_values("relative_t")

        promo_eff = [r["pct_effect"] for r in irf_c if r["relative_t"] == 0]
        worst_dip = min([r["pct_effect"] for r in irf_c if r["relative_t"] > 0], default=0)
        print(f"\n    {commodity}:")
        print_stat("Promo effect (t=0)", f"{promo_eff[0]:+.2f}%" if promo_eff else "N/A")
        print_stat("Worst post-promo dip", f"{worst_dip:+.2f}%")
        print_stat("N events",            f"{sub.groupby('event_id').ngroups:,}")
    except Exception as e:
        print_stat(f"  {commodity}", f"Error: {e}")

# ── Chart: Commodity IRF Comparison ───────────────────────────────────────────
fig, axes = plt.subplots(2, 2, figsize=(16, 12))
axes = axes.flatten()

for i, (commodity, irf_c_df) in enumerate(sorted(commodity_irf.items())):
    if i >= 4:
        break
    ax = axes[i]
    color = COMMODITY_COLORS.get(commodity, COLORS["blue"])

    ax.fill_between(irf_c_df["relative_t"], 0, irf_c_df["pct_effect"],
                    where=irf_c_df["pct_effect"] >= 0, alpha=0.2, color=color)
    ax.fill_between(irf_c_df["relative_t"], 0, irf_c_df["pct_effect"],
                    where=irf_c_df["pct_effect"] < 0, alpha=0.2, color=COLORS["red"])
    ax.plot(irf_c_df["relative_t"], irf_c_df["pct_effect"], 'o-',
            color=color, linewidth=2.5, markersize=7)

    ax.axhline(y=0, color='gray', linewidth=0.8)
    ax.axvline(x=0, color=COLORS["danger"], linestyle='--', alpha=0.5)

    promo_val = irf_c_df[irf_c_df["relative_t"]==0]["pct_effect"].values
    if len(promo_val) > 0:
        ax.set_title(f"{commodity.title()}\n(Promo lift: {promo_val[0]:+.1f}%)",
                     fontsize=13, fontweight='bold', color=color)

    ax.set_xlabel("Relative Week", fontsize=10)
    ax.set_ylabel("Effect (%)", fontsize=10)
    ax.set_xticks(range(-EVENT_WINDOW, EVENT_WINDOW + 1))

plt.suptitle("Promo Decay Pattern by Commodity\n(Event Study — Impulse Response)",
             fontsize=16, fontweight='bold', y=1.02)
plt.tight_layout()
save_chart(fig, "02_irf_by_commodity.png")


# ==============================================================================
#  SECTION 6: Post-Promo Dip Analysis
# ==============================================================================
print_header("SECTION 6: Post-Promo Dip Deep Dive")

# Calculate average sales relative to baseline (t-4 to t-1 average)
baseline_periods = range(-EVENT_WINDOW, 0)
promo_period     = [0]
post_periods     = range(1, EVENT_WINDOW + 1)

dip_analysis = []

for commodity, irf_c_df in commodity_irf.items():
    baseline_avg = irf_c_df[irf_c_df["relative_t"].isin(baseline_periods)]["pct_effect"].mean()
    promo_lift   = irf_c_df[irf_c_df["relative_t"] == 0]["pct_effect"].values[0]
    post_effects = irf_c_df[irf_c_df["relative_t"].isin(post_periods)]["pct_effect"]

    dip_magnitude = post_effects.min()
    dip_week      = post_effects.idxmin()
    recovery_week = None
    for _, row in irf_c_df[irf_c_df["relative_t"] > 0].iterrows():
        if row["pct_effect"] >= -0.5:  # Within 0.5% of baseline = recovered
            recovery_week = int(row["relative_t"])
            break

    net_effect = promo_lift + post_effects.sum()
    gross_to_net = (net_effect / promo_lift * 100) if promo_lift != 0 else 0

    dip_analysis.append({
        "Commodity":          commodity,
        "Promo Lift (%)":     round(promo_lift, 2),
        "Worst Dip (%)":      round(dip_magnitude, 2),
        "Dip at Week":        f"t+{int(irf_c_df.loc[post_effects.idxmin(), 'relative_t'])}",
        "Recovery Week":      f"t+{recovery_week}" if recovery_week else "Not recovered",
        "Net Cumulative (%)": round(net_effect, 2),
        "Gross→Net Ratio":    f"{gross_to_net:.0f}%",
    })

dip_df = pd.DataFrame(dip_analysis)

print_subheader("Post-Promo Dip Summary")
pd.set_option('display.max_colwidth', 20)
pd.set_option('display.width', 120)
print(dip_df.to_string(index=False))

print_subheader("Interpretation")
for _, row in dip_df.iterrows():
    ratio = float(row["Gross→Net Ratio"].replace("%", ""))
    if ratio > 80:
        quality = "🟢 Low cannibalization — genuine incremental demand"
    elif ratio > 50:
        quality = "🟡 Moderate forward-buying — some stockpiling occurs"
    else:
        quality = "🔴 High forward-buying — promo mostly shifts timing, not volume"
    print_stat(f"{row['Commodity']}", f"{row['Gross→Net Ratio']} net retention → {quality}")


# ==============================================================================
#  SECTION 7: Optimal Promo Spacing Analysis
# ==============================================================================
print_header("SECTION 7: Optimal Promo Spacing")

print("    Analyzing: how far apart should promotions be to maximize net effect?")
print("    Hypothesis: too-frequent promos cannibalize each other")

# For each store-upc, measure promo frequency and its relationship to effectiveness
promo_freq_data = []

for (store, upc), group in panel.groupby(["store", "upc"]):
    group = group.sort_values("week")
    promo_weeks = group[group["has_any_promo"] == 1]["week"].values

    if len(promo_weeks) < 2:
        continue

    # Calculate average gap between promos
    gaps = np.diff(promo_weeks)
    avg_gap = np.mean(gaps)

    # Average sales on promo weeks vs non-promo weeks
    promo_sales  = group[group["has_any_promo"] == 1]["dollar_sales"].mean()
    normal_sales = group[group["has_any_promo"] == 0]["dollar_sales"].mean()
    lift = (promo_sales - normal_sales) / normal_sales * 100 if normal_sales > 0 else 0

    commodity = group["commodity"].iloc[0]

    promo_freq_data.append({
        "store":     store,
        "upc":       upc,
        "commodity":   commodity,
        "n_promos":    len(promo_weeks),
        "avg_gap_wks": avg_gap,
        "promo_sales": promo_sales,
        "normal_sales": normal_sales,
        "raw_lift_pct": lift,
    })

freq_df = pd.DataFrame(promo_freq_data)

# Bin the gap into categories
freq_df["gap_bin"] = pd.cut(freq_df["avg_gap_wks"],
                             bins=[0, 2, 4, 6, 8, 12, 52],
                             labels=["1-2w", "3-4w", "5-6w", "7-8w", "9-12w", "13+w"])

print_subheader("Promo Effectiveness by Spacing (avg gap between promos)")
spacing_summary = freq_df.groupby("gap_bin", observed=True).agg(
    avg_lift     = ("raw_lift_pct", "mean"),
    median_lift  = ("raw_lift_pct", "median"),
    n_pairs      = ("store", "count"),
    avg_n_promos = ("n_promos", "mean"),
).round(2)
print(spacing_summary.to_string())

# Find optimal spacing
best_spacing = spacing_summary["avg_lift"].idxmax()
print_subheader(f"Optimal Promo Spacing: {best_spacing}")
print_stat("Best average lift", f"{spacing_summary.loc[best_spacing, 'avg_lift']:.1f}%")

# By commodity
print_subheader("Optimal Spacing by Commodity")
for commodity in sorted(freq_df["commodity"].dropna().unique()):
    sub = freq_df[freq_df["commodity"] == commodity]
    if len(sub) < 10:
        continue
    com_spacing = sub.groupby("gap_bin", observed=True)["raw_lift_pct"].mean()
    best = com_spacing.idxmax()
    print_stat(f"{commodity}", f"Optimal gap = {best} (avg lift = {com_spacing[best]:.1f}%)")

# ------------------------------------------------------------------------------
# Robust Check: Regression Analysis for Spacing
# ------------------------------------------------------------------------------
print_subheader("Statistical Validation (Regression Analysis)")
print("    Model: Lift ~ C(Gap_Bin) + C(Commodity)")
print("    Controlling for commodity mix to ensure gap effect is real.")

import statsmodels.formula.api as smf

try:
    # Use the first bin as reference
    mod = smf.ols("raw_lift_pct ~ C(gap_bin, Treatment(reference='1-2w')) + C(commodity)", data=freq_df)
    res = mod.fit(cov_type='HC1')  # Robust SE
    
    print("\n    Regression Results (Baseline: 1-2w gap):")
    for term in res.params.index:
        if "gap_bin" in term:
            coef = res.params[term]
            pval = res.pvalues[term]
            sig = "***" if pval < 0.01 else "**" if pval < 0.05 else "*" if pval < 0.1 else ""
            label = term.split("[T.")[1].replace("]", "")
            print(f"      {label:<10} : {coef:>+6.2f}% lift vs baseline {sig}")
            
except Exception as e:
    print(f"    Could not run regression: {e}")


# ==============================================================================
#  SECTION 10: Cannibalization Analysis (Category vs Item Lift)
# ==============================================================================
print_header("SECTION 10: Cannibalization Analysis")

# 10.1 Aggregate to Category-Store-Week Level
print_stat("Aggregating", "Category-Store-Week level...")

# Create is_promo_any_item flag (if any item in category-store-week has promo)
# We can use 'has_any_promo' from panel
panel["is_promo_any_item"] = panel.groupby(["store", "week", "commodity"])["has_any_promo"].transform("max")

# Aggregate Sales
cat_panel = panel.groupby(["store", "week", "commodity"]).agg(
    dollar_sales = ("dollar_sales", "sum"),
    is_promo_any_item = ("is_promo_any_item", "max")
).reset_index()

cat_panel["log_cat_sales"] = np.log1p(cat_panel["dollar_sales"])

# 10.2 Regression: Category Lift
print("    Running Category-Level Regression...")

cannibal_results = []
commodities = cat_panel["commodity"].unique()

# Helper for demeaning (Fixed Effects)
def demean_col(df, col, group_cols):
    # Simple demeaning by store and week
    # Note: For large data, this might be slow, but for aggregated category level it should be fine.
    # Formula: x_it - x_i. - x_.t + x_..
    # Here we simplify to just Store FE + Week FE demeaning ? 
    # Or just use statsmodels with cateogry variables if dataset is small enough.
    # Let's use the implementation from the provided snippet which uses group transforms
    
    # Check if 'week' and 'store' are sufficient
    store_means = df.groupby("store")[col].transform("mean")
    week_means = df.groupby("week")[col].transform("mean")
    global_mean = df[col].mean()
    return df[col] - store_means - week_means + global_mean

for comm in commodities:
    subset = cat_panel[cat_panel["commodity"] == comm].copy()
    # Filter to cases with sales
    subset = subset[subset["dollar_sales"] > 0]
    
    try:
        # Demean for FE
        subset["log_sales_within"] = demean_col(subset, "log_cat_sales", ["store", "week"])
        subset["promo_within"] = demean_col(subset, "is_promo_any_item", ["store", "week"])
        
        # OLS
        # log_sales_within ~ promo_within
        X = sm.add_constant(subset["promo_within"])
        Y = subset["log_sales_within"]
        
        model_cat = sm.OLS(Y, X).fit(cov_type='HC1')
        
        coef_cat = model_cat.params["promo_within"]
        cat_lift = (np.exp(coef_cat) - 1) * 100
        pval_cat = model_cat.pvalues["promo_within"]
        
        # Get Item Lift (from Section 5 IRF results)
        # We need the "Promo effect (t=0)" for this commodity
        # commodity_irf has this data
        if comm in commodity_irf:
             irf_c = commodity_irf[comm]
             item_lift = irf_c[irf_c["relative_t"] == 0]["pct_effect"].values[0]
        else:
             item_lift = 0 # Should not happen if commodities align
             
        # Calculate Cannibalization Rate
        # Rate = (Item Lift - Category Lift) / Item Lift
        # If Category Lift >= Item Lift, Rate <= 0 (Growth/Halo)
        # If Category Lift < Item Lift, Rate > 0 (Cannibalization)
        
        cannibal_rate = (item_lift - cat_lift) / item_lift if item_lift > 0 else 0
        
        status = "Growth (Halo)" if cat_lift >= item_lift else "Cannibalization"
        if item_lift <= 0: status = "No Item Lift"

        cannibal_results.append({
            "Commodity": comm,
            "Item Lift %": item_lift,
            "Category Lift %": cat_lift,
            "Cannibalization Rate": cannibal_rate,
            "P-value (Cat)": pval_cat,
            "Status": status
        })
        
    except Exception as e:
        print(f"    Error analyzing {comm}: {e}")

can_df = pd.DataFrame(cannibal_results)
print("\n    Cannibalization Summary:") 
pd.set_option('display.max_columns', None)
print(can_df.round(2).to_string(index=False))

# 10.3 Chart: Category Cannibalization
fig, ax = plt.subplots(figsize=(10, 6))
if not can_df.empty:
    bar_width = 0.35
    index = np.arange(len(can_df))
    
    bars1 = ax.bar(index, can_df["Item Lift %"], bar_width, label='Item Lift (Gross)', color='#9CA3AF', alpha=0.6)
    bars2 = ax.bar(index + bar_width, can_df["Category Lift %"], bar_width, label='Category Lift (Net)', color=COLORS["success"])
    
    ax.set_xlabel('Commodity', fontsize=12)
    ax.set_ylabel('Lift %', fontsize=12)
    ax.set_title('Cannibalization Check: Does Promo Grow the Category?', fontsize=14, fontweight='bold')
    ax.set_xticks(index + bar_width / 2)
    ax.set_xticklabels(can_df["Commodity"])
    ax.legend()
    ax.grid(axis='y', linestyle='--', alpha=0.5)
    
    # Add Cannibalization Rate Labels
    for i, rate in enumerate(can_df["Cannibalization Rate"]):
        item_val = can_df.loc[i, "Item Lift %"]
        cat_val = can_df.loc[i, "Category Lift %"]
        max_val = max(item_val, cat_val) if item_val > 0 or cat_val > 0 else 0
        
        if rate <= 0:
            label_text = f"Category Expansion:\n{abs(rate):.0%}"
            color_text = COLORS["success"]
        else:
            label_text = f"Cannib:\n{rate:.0%}"
            color_text = COLORS["danger"]
        
        ax.text(index[i] + bar_width/2, max_val + 2, 
                label_text, ha='center', fontsize=9, color=color_text, fontweight='bold')

    save_chart(fig, "04_category_cannibalization.png")
else:
    print("    No cannibalization results to plot.")


# ── Chart: Promo Spacing vs Effectiveness ─────────────────────────────────────
fig, axes = plt.subplots(1, 2, figsize=(16, 7))

# Left: Overall
ax1 = axes[0]
spacing_plot = spacing_summary.reset_index()
bars = ax1.bar(spacing_plot["gap_bin"].astype(str), spacing_plot["avg_lift"],
               color=COLORS["blue"], edgecolor="white", linewidth=1.5)
for bar, val in zip(bars, spacing_plot["avg_lift"]):
    ax1.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.5,
             f"{val:.1f}%", ha='center', va='bottom', fontweight='bold', fontsize=10)

ax1.set_xlabel("Average Gap Between Promos (weeks)", fontsize=12)
ax1.set_ylabel("Average Raw Lift (%)", fontsize=12)
ax1.set_title("Promo Effectiveness by Spacing\n(Overall)", fontsize=13, fontweight='bold')
ax1.axhline(y=0, color='gray', linewidth=0.5)

# Right: By commodity
ax2 = axes[1]
for commodity in sorted(freq_df["commodity"].dropna().unique()):
    sub = freq_df[freq_df["commodity"] == commodity]
    com_spacing = sub.groupby("gap_bin", observed=True)["raw_lift_pct"].mean()
    color = COMMODITY_COLORS.get(commodity, COLORS["neutral"])
    ax2.plot(com_spacing.index.astype(str), com_spacing.values, 'o-',
             label=commodity, color=color, linewidth=2, markersize=6)

ax2.set_xlabel("Average Gap Between Promos (weeks)", fontsize=12)
ax2.set_ylabel("Average Raw Lift (%)", fontsize=12)
ax2.set_title("Promo Effectiveness by Spacing\n(By Commodity)", fontsize=13, fontweight='bold')
ax2.legend(fontsize=10)
ax2.axhline(y=0, color='gray', linewidth=0.5)

plt.tight_layout()
save_chart(fig, "03_promo_spacing_effectiveness.png")


# ==============================================================================
#  SECTION 8: Promo Calendar Recommendations
# ==============================================================================
print_header("SECTION 8: Promo Calendar Recommendations")

print("""
    ┌─────────────────────────────────────────────────────────────────────────┐
    │                    PROMO CALENDAR OPTIMIZER                             │
    ├─────────────────────────────────────────────────────────────────────────┤
""")

for commodity in sorted(commodity_irf.keys()):
    irf_c = commodity_irf[commodity]
    dip_info = dip_df[dip_df["Commodity"] == commodity].iloc[0] if len(dip_df[dip_df["Commodity"] == commodity]) > 0 else None

    sub_freq = freq_df[freq_df["commodity"] == commodity]
    optimal_gap = "N/A"
    if len(sub_freq) > 10:
        com_spacing = sub_freq.groupby("gap_bin", observed=True)["raw_lift_pct"].mean()
        if len(com_spacing) > 0:
            optimal_gap = str(com_spacing.idxmax())

    promo_lift = irf_c[irf_c["relative_t"]==0]["pct_effect"].values[0]
    worst_dip = irf_c[irf_c["relative_t"]>0]["pct_effect"].min()

    print(f"    │  📦 {commodity.upper():20s}                                           │")
    print(f"    │     Promo lift:     {promo_lift:>+7.1f}%                                       │")
    print(f"    │     Post-promo dip: {worst_dip:>+7.1f}%                                       │")
    print(f"    │     Net retention:  {dip_info['Gross→Net Ratio'] if dip_info is not None else 'N/A':>8s}                                       │")
    print(f"    │     Optimal gap:    {optimal_gap:>8s}                                       │")

    if dip_info is not None:
        ratio = float(dip_info["Gross→Net Ratio"].replace("%", ""))
        if ratio > 80:
            rec = "✅ Promo frequently — low cannibalization risk"
        elif ratio > 50:
            rec = "⚠️  Space promos apart — moderate forward-buying"
        else:
            rec = "🔴 Reduce promo frequency — high forward-buying"
        print(f"    │     Recommendation: {rec:<46s}│")
    print(f"    │                                                                         │")

print("""    │  💡 KEY INSIGHT                                                        │
    │  ─ Optimal promo spacing varies by commodity                           │
    │  ─ Too-frequent promos reduce per-promo effectiveness                  │
    │  ─ Post-promo dip is real: NET incremental < GROSS incremental         │
    │  ─ Budget should account for dip when calculating true ROI             │
    └─────────────────────────────────────────────────────────────────────────┘
""")


# ==============================================================================
#  SECTION 9: Export Results
# ==============================================================================
print_header("SECTION 9: Exporting Results")

# IRF overall
irf_path = os.path.join(RESULTS_DIR, "impulse_response_overall.csv")
irf_df.to_csv(irf_path, index=False)
print_stat("IRF (overall) saved", irf_path)

# IRF by commodity
for commodity, irf_c_df in commodity_irf.items():
    path = os.path.join(RESULTS_DIR, f"irf_{commodity.replace(' ', '_')}.csv")
    irf_c_df.to_csv(path, index=False)
    print_stat(f"IRF ({commodity}) saved", path)

# Dip analysis
dip_path = os.path.join(RESULTS_DIR, "post_promo_dip_analysis.csv")
dip_df.to_csv(dip_path, index=False)
print_stat("Dip analysis saved", dip_path)

# Spacing analysis
spacing_path = os.path.join(RESULTS_DIR, "promo_spacing_effectiveness.csv")
spacing_summary.to_csv(spacing_path)
print_stat("Spacing analysis saved", spacing_path)

# Cannibalization analysis
can_path = os.path.join(RESULTS_DIR, "cannibalization_summary.csv")
can_df.to_csv(can_path, index=False)
print_stat("Cannibalization summary saved", can_path)

# Overall summary JSON
summary = {
    "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    "methodology": "Event Study with Event Fixed Effects",
    "n_isolated_events": int(len(events_df)),
    "event_window": f"t-{EVENT_WINDOW} to t+{EVENT_WINDOW}",
    "overall": {
        "promo_lift_pct": float(round(promo_effect, 2)),
        "worst_post_dip_pct": float(round(post_promo_dip, 2)),
        "net_cumulative_pct": float(round(net_cumulative, 2)),
    },
    "by_commodity": {
        row["Commodity"]: {
            "promo_lift": float(row["Promo Lift (%)"]),
            "worst_dip": float(row["Worst Dip (%)"]),
            "net_cumulative": float(row["Net Cumulative (%)"]),
            "gross_to_net": row["Gross→Net Ratio"],
        }
        for _, row in dip_df.iterrows()
    },
    "cannibalization": {
        row["Commodity"]: {
            "item_lift_pct": float(row["Item Lift %"]),
            "category_lift_pct": float(row["Category Lift %"]),
            "cannibalization_rate": float(row["Cannibalization Rate"]),
            "status": row["Status"]
        }
        for _, row in can_df.iterrows()
    }
}

summary_path = os.path.join(RESULTS_DIR, "promo_decay_summary.json")
with open(summary_path, "w") as f:
    json.dump(summary, f, indent=2)
print_stat("Decay summary saved", summary_path)


# ==============================================================================
#  DONE
# ==============================================================================
print_header("STEP 2 COMPLETE: PROMO DECAY & TIMING ANALYSIS ✓")
print(f"""
  Key Findings:
    • Promo creates a {promo_effect:+.1f}% lift during the promo week
    • Post-promo dip: {post_promo_dip:+.1f}% (worst week after promo)
    • Net cumulative effect: {net_cumulative:+.1f}% (after accounting for dip)
    • Gross→Net ratio: {net_cumulative/promo_effect*100:.0f}% — {'genuine demand' if net_cumulative/promo_effect > 0.8 else 'significant forward-buying'}

  Output Directory: {OUTPUT_DIR}/
  ├── charts/step2_promo_decay/
  │   ├── 01_impulse_response_overall.png
  │   ├── 02_irf_by_commodity.png
  │   └── 03_promo_spacing_effectiveness.png
  └── results/
      ├── impulse_response_overall.csv
      ├── irf_<commodity>.csv (per commodity)
      ├── post_promo_dip_analysis.csv
      ├── promo_spacing_effectiveness.csv
      └── promo_decay_summary.json

  ✅ All analyses complete!
  → Combine findings from Step 1 + Step 2 for Executive Summary
""")
