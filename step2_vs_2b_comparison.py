
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
import os
import glob

# ── Configuration ─────────────────────────────────────────────────────────────
OUTPUT_DIR = "output"
RESULTS_DIR = os.path.join(OUTPUT_DIR, "results")
STEP2B_DIR = os.path.join(RESULTS_DIR, "step2b_display")
CHARTS_DIR = os.path.join(OUTPUT_DIR, "charts", "comparison_step2_vs_2b")

os.makedirs(CHARTS_DIR, exist_ok=True)

# ── Style Configuration (Grandmaster Data Visualization Architect) ───────────
plt.style.use('seaborn-v0_8-whitegrid')
sns.set_theme(style="whitegrid")

COLORS = {
    "All Promo": "#6B7280",  # Neutral Gray for baseline
    "Display Only": "#7C3AED", # Purple for Focus
    "Positive": "#059669",
    "Negative": "#DC2626"
}

def save_chart(fig, filename):
    path = os.path.join(CHARTS_DIR, filename)
    fig.savefig(path, dpi=150, bbox_inches='tight', facecolor='white')
    print(f"Saved: {path}")
    plt.close(fig)

# ── Data Loading ──────────────────────────────────────────────────────────────

# 1. Overall IRF
# Step 2 (All Promo)
try:
    df_irf_all = pd.read_csv(os.path.join(RESULTS_DIR, "impulse_response_overall.csv"))
    df_irf_all["Promo Type"] = "All Promo"
except FileNotFoundError:
    print("Warning: Step 2 Overall IRF not found.")
    df_irf_all = pd.DataFrame()

# Step 2b (Display Only)
try:
    df_irf_disp = pd.read_csv(os.path.join(STEP2B_DIR, "display_irf.csv"))
    df_irf_disp["Promo Type"] = "Display Only"
except FileNotFoundError:
    print("Warning: Step 2b Display IRF not found.")
    df_irf_disp = pd.DataFrame()

df_overall = pd.concat([df_irf_all, df_irf_disp], ignore_index=True)

# 2. Commodity IRF
# Step 2 (All Promo) - Need to aggregate separate files or find a summary?
# The original script saved individual files like irf_pasta.csv. 
# Let's look for them.
step2_comm_files = glob.glob(os.path.join(RESULTS_DIR, "irf_*.csv"))
step2_comm_list = []
for f in step2_comm_files:
    fname = os.path.basename(f)
    if fname == "impulse_response_overall.csv": continue
    
    # Extract commodity name from filename (irf_pasta.csv -> pasta)
    comm_name = fname.replace("irf_", "").replace(".csv", "").replace("_", " ")
    
    tmp = pd.read_csv(f)
    tmp["Commodity"] = comm_name.title() # Normalize name
    tmp["Promo Type"] = "All Promo"
    step2_comm_list.append(tmp)

if step2_comm_list:
    df_comm_all = pd.concat(step2_comm_list, ignore_index=True)
else:
    df_comm_all = pd.DataFrame()

# Step 2b (Display Only) - Saved as one file
try:
    df_comm_disp = pd.read_csv(os.path.join(STEP2B_DIR, "display_irf_by_commodity.csv"))
    df_comm_disp["Promo Type"] = "Display Only"
    # Ensure column naming consistency
    if "Commodity" in df_comm_disp.columns:
         df_comm_disp["Commodity"] = df_comm_disp["Commodity"].str.title()
except FileNotFoundError:
    print("Warning: Step 2b Commodity IRF not found.")
    df_comm_disp = pd.DataFrame()

# Combine Commodity Data
# Common columns: relative_t, pct_effect, Commodity, Promo Type
cols = ["relative_t", "pct_effect", "Commodity", "Promo Type"]
df_comm_combined = pd.concat([
    df_comm_all[cols] if not df_comm_all.empty else pd.DataFrame(), 
    df_comm_disp[cols] if not df_comm_disp.empty else pd.DataFrame()
], ignore_index=True)


# ── Chart 1: Overall Impulse Response Comparison ──────────────────────────────
if not df_overall.empty:
    plt.figure(figsize=(10, 6))
    
    # Plot Lines
    sns.lineplot(data=df_overall, x="relative_t", y="pct_effect", hue="Promo Type", 
                 style="Promo Type", markers=True, dashes=False, palette=COLORS, linewidth=2.5)
    
    # Add Zero Line
    plt.axhline(0, color='gray', linestyle='--', linewidth=1)
    plt.axvline(0, color='#EF4444', linestyle=':', alpha=0.5, label="Promo Week")
    
    # Formatting
    plt.title("Impact Longevity: All Promos vs Display-Driven", fontsize=14, fontweight='bold', pad=20)
    plt.xlabel("Weeks Relative to Promo (t=0)", fontsize=11)
    plt.ylabel("Sales Lift (%)", fontsize=11)
    plt.legend(title=None, frameon=True)
    
    # Annotate Peaks
    for promo_type in df_overall["Promo Type"].unique():
        subset = df_overall[df_overall["Promo Type"] == promo_type]
        peak = subset.loc[subset["pct_effect"].idxmax()]
        plt.annotate(f"{peak['pct_effect']:.1f}%", 
                     (peak['relative_t'], peak['pct_effect']),
                     xytext=(0, 5), textcoords="offset points", 
                     ha='center', color=COLORS.get(promo_type, 'black'), fontweight='bold')

    save_chart(plt.gcf(), "01_overall_comparison.png")

# ── Chart 2: Net Impact Comparison (Bar Chart) ────────────────────────────────
# Calculate Net Effect (Sum of t=0 to t=4) for each commodity & type
if not df_comm_combined.empty:
    # Filter for t >= 0
    df_post = df_comm_combined[df_comm_combined["relative_t"].between(0, 4)]
    
    # Group by Commodity + Promo Type
    summary = df_post.groupby(["Commodity", "Promo Type"])["pct_effect"].sum().reset_index()
    summary.rename(columns={"pct_effect": "Net Cumulative Lift (%)"}, inplace=True)
    
    # Calculate Initial Lift (t=0) for comparison
    lift_t0 = df_comm_combined[df_comm_combined["relative_t"] == 0].groupby(["Commodity", "Promo Type"])["pct_effect"].sum().reset_index()
    lift_t0.rename(columns={"pct_effect": "Initial Lift (%)"}, inplace=True)
    
    summary = pd.merge(summary, lift_t0, on=["Commodity", "Promo Type"])
    
    # Calculate Retention Rate
    summary["Retention %"] = (summary["Net Cumulative Lift (%)"] / summary["Initial Lift (%)"] * 100).fillna(0)

    # Plotting
    fig, ax = plt.subplots(figsize=(12, 6))
    
    # We want to show Net Lift comparison
    sns.barplot(data=summary, x="Commodity", y="Net Cumulative Lift (%)", hue="Promo Type", 
                palette=COLORS, ax=ax)
    
    # Add value labels
    for container in ax.containers:
        ax.bar_label(container, fmt='%.1f%%', padding=3, fontweight='bold')
    
    ax.set_title("Net Cumulative Effect (4 Weeks): Does Display Retain More Volume?", fontsize=14, fontweight='bold', pad=20)
    ax.set_ylabel("Net Cumulative Sales Lift (%)")
    ax.set_xlabel("")
    ax.legend(title=None, loc='upper right')
    
    save_chart(fig, "02_net_impact_comparison.png")

# ── Chart 3: Commodity Decay Curves (Facet Grid) ──────────────────────────────
if not df_comm_combined.empty:
    g = sns.FacetGrid(df_comm_combined, col="Commodity", col_wrap=2, height=4, aspect=1.5, sharey=False)
    
    g.map_dataframe(sns.lineplot, x="relative_t", y="pct_effect", hue="Promo Type", 
                    style="Promo Type", markers=True, dashes=False, palette=COLORS, linewidth=2)
    
    # Add reference lines to each subplot
    def add_refs(*args, **kwargs):
        plt.axhline(0, color='gray', linestyle='--', linewidth=0.8)
        plt.axvline(0, color='#EF4444', linestyle=':', alpha=0.5)
    
    g.map(add_refs)
    g.add_legend()
    g.set_titles("{col_name}")
    g.set_axis_labels("Relative Week", "Lift (%)")
    
    plt.subplots_adjust(top=0.9)
    g.fig.suptitle("Decay Comparison by Commodity", fontsize=16, fontweight='bold')
    
    save_chart(g.fig, "03_commodity_decay_comparison.png")

print("Comparison Visualization Complete.")
