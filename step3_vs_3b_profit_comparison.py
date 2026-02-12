
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
import os

# ── Configuration ─────────────────────────────────────────────────────────────
OUTPUT_DIR = "output"
RESULTS_DIR = os.path.join(OUTPUT_DIR, "results")
STEP3B_DIR = os.path.join(RESULTS_DIR, "step3b_display")
CHARTS_DIR = os.path.join(OUTPUT_DIR, "charts", "comparison_step3_vs_3b")

os.makedirs(CHARTS_DIR, exist_ok=True)

# ── Style Configuration ───────────────────────────────────────────────────────
plt.style.use('seaborn-v0_8-whitegrid')
sns.set_theme(style="whitegrid")

COLORS = {
    "All Promo": "#6B7280",      # Gray
    "Display Only": "#7C3AED",   # Purple
    "Gain": "#059669",           # Green
    "Loss": "#DC2626"            # Red
}

def save_chart(fig, filename):
    path = os.path.join(CHARTS_DIR, filename)
    fig.savefig(path, dpi=150, bbox_inches='tight', facecolor='white')
    print(f"Saved: {path}")
    plt.close(fig)

# ── Data Loading ──────────────────────────────────────────────────────────────

print("Loading data...")

# 1. Step 3 (All Promo) - Waterfall Data (Net Profit Impact)
try:
    df_step3 = pd.read_csv(os.path.join(RESULTS_DIR, "product_profit_waterfall.csv"))
    # We need Sales Lift % as well. Check if it's there, if not load recommendations
    if "Sales Lift (%)" not in df_step3.columns:
         try:
             recos = pd.read_csv(os.path.join(RESULTS_DIR, "strategic_recommendations.csv"))
             # Clean up Lift column string "25.5%" -> 25.5
             recos["Sales Lift (%)"] = recos["Lift"].str.replace("%", "").astype(float)
             df_step3 = pd.merge(df_step3, recos[["Commodity", "Sales Lift (%)"]], on="Commodity", how="left")
         except:
             # Fallback: Calculate from raw numbers if available in waterfall?
             # Try to find "Lift %" or "Sales Lift (%)"
             if "Lift %" in df_step3.columns:
                 df_step3["Sales Lift (%)"] = df_step3["Lift %"]
             elif "Volume Effect" in df_step3.columns and "Baseline Profit" in df_step3.columns:
                 # ESTIMATE from Volume Effect if column missing
                 df_step3["Sales Lift (%)"] = (df_step3["Volume Effect"] / df_step3["Baseline Profit"] * 100).fillna(0)
             else:
                 df_step3["Sales Lift (%)"] = 0 # Safety
             
    df_step3["Scenario"] = "All Promo"
    df_step3["Profit Impact ($)"] = df_step3["Net Profit Impact"]
    
except FileNotFoundError:
    print("Error: Step 3 results not found.")
    df_step3 = pd.DataFrame()

# 2. Step 3b (Display Only)
try:
    df_step3b = pd.read_csv(os.path.join(STEP3B_DIR, "display_profitability.csv"))
    df_step3b["Scenario"] = "Display Only"
    # Ensure column names match
    # It has "Sales Lift (%)" and "Profit Impact ($)" already
except FileNotFoundError:
    print("Error: Step 3b results not found.")
    df_step3b = pd.DataFrame()

# Combine
cols = ["Commodity", "Scenario", "Sales Lift (%)", "Profit Impact ($)"]
df_combined = pd.concat([
    df_step3[cols] if not df_step3.empty else pd.DataFrame(),
    df_step3b[cols] if not df_step3b.empty else pd.DataFrame()
], ignore_index=True)

if df_combined.empty:
    print("No data found. Exiting.")
    exit()

# ── Chart 1: Net Profit Impact Comparison ($) ─────────────────────────────────
plt.figure(figsize=(12, 6))

# Sort by Profit Impact of Display Only for better readability
order = df_combined[df_combined["Scenario"]=="Display Only"].sort_values("Profit Impact ($)", ascending=False)["Commodity"]
sns.barplot(data=df_combined, x="Commodity", y="Profit Impact ($)", hue="Scenario", 
            palette=COLORS, order=order)

plt.axhline(0, color='black', linewidth=0.8)
plt.title("Net Profit Impact: All Promo vs Display Only ($)", fontsize=14, fontweight='bold', pad=20)
plt.ylabel("Net Weekly Profit Impact ($)")
plt.xlabel("")
plt.legend(title=None)

# Add value labels
ax = plt.gca()
for container in ax.containers:
    ax.bar_label(container, fmt='$%.0f', padding=3, fontsize=9)

save_chart(plt.gcf(), "01_profit_impact_comparison.png")

# ── Chart 2: Efficiency Shift (Sales Lift vs Profit Impact) ───────────────────
# We want to show the specific SHIFT for each commodity
pivot = df_combined.pivot(index="Commodity", columns="Scenario", values=["Sales Lift (%)", "Profit Impact ($)"])

# Fill NaN with 0 to ensure all categories are plotted even if data is missing in one scenario
pivot = pivot.fillna(0)

plt.figure(figsize=(12, 10))

texts = []
for commodity in pivot.index:
    # All Promo Point
    x1 = pivot.loc[commodity, ("Sales Lift (%)", "All Promo")]
    y1 = pivot.loc[commodity, ("Profit Impact ($)", "All Promo")]
    
    # Display Point
    x2 = pivot.loc[commodity, ("Sales Lift (%)", "Display Only")]
    y2 = pivot.loc[commodity, ("Profit Impact ($)", "Display Only")]
    
    # Draw Line
    color = COLORS["Gain"] if y2 > y1 else COLORS["Loss"]
    plt.plot([x1, x2], [y1, y2], color="gray", alpha=0.3, zorder=1, linestyle='--')
    
    # Plot Points
    plt.scatter(x1, y1, color=COLORS["All Promo"], s=100, zorder=2, edgecolors='white', alpha=0.8)
    plt.scatter(x2, y2, color=COLORS["Display Only"], s=100, zorder=2, edgecolors='white', alpha=1.0)
    
    # Prepare label for adjustText (label at the Display Only point for clarity, or midpoint)
    # Using Display Only point as the anchor for the label often works better for "where we ended up"
    # Or midpoint. Let's try midpoint but let adjustText handle the move.
    texts.append(plt.text((x1+x2)/2, (y1+y2)/2, commodity, ha='center', fontsize=9, fontweight='bold', color=color))

plt.axhline(0, color='gray', linestyle='-', linewidth=0.8, alpha=0.5)
plt.axvline(0, color='gray', linestyle='-', linewidth=0.8, alpha=0.5)
plt.xlabel("Sales Lift (%)", fontsize=12)
plt.ylabel("Net Profit Impact ($)", fontsize=12)
plt.title("Strategy Shift: Trading Volume for Profit?\n(Arrow indicates shift from 'All Promo' to 'Display Only')", fontsize=14, fontweight='bold', pad=15)

# Legend
from matplotlib.lines import Line2D
legend_elements = [
    Line2D([0], [0], marker='o', color='w', markerfacecolor=COLORS["All Promo"], markersize=10, label='All Promo'),
    Line2D([0], [0], marker='o', color='w', markerfacecolor=COLORS["Display Only"], markersize=10, label='Display Only'),
    Line2D([0], [0], color=COLORS["Gain"], label='Improved Profit'),
    Line2D([0], [0], color=COLORS["Loss"], label='Reduced Profit')
]
plt.legend(handles=legend_elements, loc='upper left', frameon=True, fancybox=True, framealpha=0.9)

# Adjust texts to avoid overlap
try:
    from adjustText import adjust_text
    adjust_text(texts, arrowprops=dict(arrowstyle='-', color='gray', lw=0.5))
except ImportError:
    print("adjustText not found, skipping label adjustment.")

save_chart(plt.gcf(), "02_efficiency_shift.png")

print("Step 3 vs 3b Profit Comparison Complete.")
