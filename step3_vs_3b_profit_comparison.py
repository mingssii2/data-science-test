"""
Step 3 vs 3b: Profit Comparison
Compare All-Promo profitability (Step 3) with Display-Only profitability (Step 3b).

Charts:
1. Net Profit Impact Comparison ($) — grouped bar chart
2. ROI Comparison (%) — grouped bar chart  
3. Efficiency Shift — arrow chart (Sales Lift vs Profit Impact)
4. Executive Summary Table — exported as CSV
"""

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
    print(f"  Saved: {path}")
    plt.close(fig)

# ── Data Loading ──────────────────────────────────────────────────────────────
print("=" * 60)
print("Step 3 vs 3b: Profit Comparison")
print("=" * 60)

print("\nLoading data...")

# 1. Step 3 (All Promo) — now has consistent columns
try:
    df_step3 = pd.read_csv(os.path.join(RESULTS_DIR, "product_profit_waterfall.csv"))
    df_step3["Scenario"] = "All Promo"
    print(f"  ✅ Step 3 loaded: {len(df_step3)} commodities")
    print(f"     Columns: {df_step3.columns.tolist()}")
except FileNotFoundError:
    print("  ❌ Step 3 results not found.")
    df_step3 = pd.DataFrame()

# 2. Step 3b (Display Only) — now has consistent columns  
try:
    df_step3b = pd.read_csv(os.path.join(STEP3B_DIR, "display_profitability.csv"))
    df_step3b["Scenario"] = "Display Only"
    print(f"  ✅ Step 3b loaded: {len(df_step3b)} commodities")
    print(f"     Columns: {df_step3b.columns.tolist()}")
except FileNotFoundError:
    print("  ❌ Step 3b results not found.")
    df_step3b = pd.DataFrame()

if df_step3.empty or df_step3b.empty:
    print("\n❌ Missing data from one or both steps. Exiting.")
    exit()

# ── Prepare unified comparison data ──────────────────────────────────────────
# Both step3 and step3b now export consistent columns:
# "Commodity", "Sales Lift (%)", "Profit Impact ($)", "ROI (%)"
COMMON_COLS = ["Commodity", "Scenario", "Sales Lift (%)", "Profit Impact ($)", "ROI (%)"]

# Verify columns exist
for col in ["Sales Lift (%)", "Profit Impact ($)", "ROI (%)"]:
    if col not in df_step3.columns:
        print(f"  ⚠️ Missing '{col}' in Step 3 output.")
    if col not in df_step3b.columns:
        print(f"  ⚠️ Missing '{col}' in Step 3b output.")

df_combined = pd.concat([
    df_step3[COMMON_COLS],
    df_step3b[COMMON_COLS]
], ignore_index=True)

print(f"\n  Combined data: {len(df_combined)} rows")

# ── Chart 1: Net Profit Impact Comparison ($) ─────────────────────────────────
print("\nGenerating Chart 1: Profit Impact Comparison...")

fig, ax = plt.subplots(figsize=(12, 6))

# Sort by Profit Impact of Display Only for readability
order = df_combined[df_combined["Scenario"] == "Display Only"].sort_values(
    "Profit Impact ($)", ascending=False
)["Commodity"]

sns.barplot(data=df_combined, x="Commodity", y="Profit Impact ($)", hue="Scenario",
            palette=COLORS, order=order, ax=ax)

ax.axhline(0, color='black', linewidth=0.8)
ax.set_title("Net Profit Impact: All Promo vs Display Only ($)", 
             fontsize=14, fontweight='bold', pad=20)
ax.set_ylabel("Net Weekly Profit Impact ($)")
ax.set_xlabel("")
ax.legend(title=None, loc='upper right')

# Add value labels
for container in ax.containers:
    ax.bar_label(container, fmt='$%.0f', padding=3, fontsize=9)

ax.spines['top'].set_visible(False)
ax.spines['right'].set_visible(False)

save_chart(fig, "01_profit_impact_comparison.png")

# ── Chart 2: ROI Comparison (%) ─────────────────────────────────────────────
print("Generating Chart 2: ROI Comparison...")

fig, ax = plt.subplots(figsize=(12, 6))

# Cap extreme ROI values for better visualization
df_combined_viz = df_combined.copy()
df_combined_viz["ROI (%) Capped"] = df_combined_viz["ROI (%)"].clip(-500, 1000)

sns.barplot(data=df_combined_viz, x="Commodity", y="ROI (%) Capped", hue="Scenario",
            palette=COLORS, order=order, ax=ax)

ax.axhline(0, color='black', linewidth=0.8)
ax.set_title("ROI Comparison: All Promo vs Display Only (%)\n(Consistent Formula: Net Impact / Investment)", 
             fontsize=14, fontweight='bold', pad=20)
ax.set_ylabel("ROI (%)")
ax.set_xlabel("")
ax.legend(title=None, loc='upper right')

for container in ax.containers:
    ax.bar_label(container, fmt='%.0f%%', padding=3, fontsize=9)

ax.spines['top'].set_visible(False)
ax.spines['right'].set_visible(False)

save_chart(fig, "02_roi_comparison.png")

# ── Chart 3: Efficiency Shift (Sales Lift vs Profit Impact) ───────────────────
print("Generating Chart 3: Efficiency Shift...")

pivot = df_combined.pivot(index="Commodity", columns="Scenario", 
                          values=["Sales Lift (%)", "Profit Impact ($)"])
pivot = pivot.fillna(0)

fig, ax = plt.subplots(figsize=(12, 10))

texts = []
for commodity in pivot.index:
    # All Promo Point
    x1 = pivot.loc[commodity, ("Sales Lift (%)", "All Promo")]
    y1 = pivot.loc[commodity, ("Profit Impact ($)", "All Promo")]
    
    # Display Only Point
    x2 = pivot.loc[commodity, ("Sales Lift (%)", "Display Only")]
    y2 = pivot.loc[commodity, ("Profit Impact ($)", "Display Only")]
    
    # Arrow from All Promo → Display Only
    color = COLORS["Gain"] if y2 > y1 else COLORS["Loss"]
    
    # Draw arrow
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle='->', color=color, lw=1.5, alpha=0.7))
    
    # Plot Points
    ax.scatter(x1, y1, color=COLORS["All Promo"], s=120, zorder=3, 
              edgecolors='white', linewidth=1.5, alpha=0.9)
    ax.scatter(x2, y2, color=COLORS["Display Only"], s=120, zorder=3, 
              edgecolors='white', linewidth=1.5, alpha=1.0)
    
    # Label at midpoint
    texts.append(ax.text((x1+x2)/2, (y1+y2)/2, commodity, 
                         ha='center', fontsize=9, fontweight='bold', color=color))

ax.axhline(0, color='gray', linestyle='-', linewidth=0.8, alpha=0.5)
ax.axvline(0, color='gray', linestyle='-', linewidth=0.8, alpha=0.5)
ax.set_xlabel("Sales Lift (%)", fontsize=12)
ax.set_ylabel("Net Profit Impact ($)", fontsize=12)
ax.set_title("Strategy Shift: Trading Volume for Profit?\n(Arrow: All Promo → Display Only)", 
             fontsize=14, fontweight='bold', pad=15)

# Legend
from matplotlib.lines import Line2D
legend_elements = [
    Line2D([0], [0], marker='o', color='w', markerfacecolor=COLORS["All Promo"], 
           markersize=10, label='All Promo'),
    Line2D([0], [0], marker='o', color='w', markerfacecolor=COLORS["Display Only"], 
           markersize=10, label='Display Only'),
    Line2D([0], [0], color=COLORS["Gain"], lw=2, label='Improved Profit'),
    Line2D([0], [0], color=COLORS["Loss"], lw=2, label='Reduced Profit')
]
ax.legend(handles=legend_elements, loc='upper left', frameon=True, fancybox=True, framealpha=0.9)

ax.spines['top'].set_visible(False)
ax.spines['right'].set_visible(False)

# Try adjustText for label clarity
try:
    from adjustText import adjust_text
    adjust_text(texts, arrowprops=dict(arrowstyle='-', color='gray', lw=0.5))
except ImportError:
    print("  ⚠️ adjustText not found, skipping label adjustment.")

save_chart(fig, "03_efficiency_shift.png")

# ── Executive Summary Table ──────────────────────────────────────────────────
print("\nGenerating Executive Summary...")

summary = []
for commodity in df_step3["Commodity"].unique():
    s3 = df_step3[df_step3["Commodity"] == commodity].iloc[0]
    s3b_match = df_step3b[df_step3b["Commodity"] == commodity]
    
    if s3b_match.empty:
        continue
    s3b = s3b_match.iloc[0]
    
    profit_change = s3b["Profit Impact ($)"] - s3["Profit Impact ($)"]
    
    summary.append({
        "Commodity": commodity,
        "All Promo Sales Lift (%)": round(s3["Sales Lift (%)"], 1),
        "Display Sales Lift (%)": round(s3b["Sales Lift (%)"], 1),
        "All Promo Profit ($)": round(s3["Profit Impact ($)"], 2),
        "Display Profit ($)": round(s3b["Profit Impact ($)"], 2),
        "Profit Change ($)": round(profit_change, 2),
        "All Promo ROI (%)": round(s3["ROI (%)"], 1),
        "Display ROI (%)": round(s3b["ROI (%)"], 1),
        "Recommendation": "Switch to Display" if s3b["Profit Impact ($)"] > s3["Profit Impact ($)"] else "Keep Mix"
    })

summary_df = pd.DataFrame(summary)
summary_path = os.path.join(CHARTS_DIR, "executive_summary.csv")
summary_df.to_csv(summary_path, index=False)
print(f"  ✅ Saved: {summary_path}")

# Print summary to console
print("\n" + "=" * 60)
print("Executive Summary: All Promo vs Display Only")
print("=" * 60)
for _, row in summary_df.iterrows():
    arrow = "↑" if row["Profit Change ($)"] > 0 else "↓"
    print(f"\n  {row['Commodity']}:")
    print(f"    Profit: ${row['All Promo Profit ($)']:+.2f} → ${row['Display Profit ($)']:+.2f} ({arrow} ${row['Profit Change ($)']:+.2f})")
    print(f"    ROI:    {row['All Promo ROI (%)']:+.1f}% → {row['Display ROI (%)']:+.1f}%")
    print(f"    → {row['Recommendation']}")

print("\n" + "=" * 60)
print("Step 3 vs 3b Profit Comparison Complete.")
print("=" * 60)
