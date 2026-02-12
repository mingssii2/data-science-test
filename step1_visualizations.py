"""
================================================================================
Step 1: Promo Incrementality Analysis (Day 1) - VISUALIZATION ONLY
================================================================================
Promotion Effectiveness Deep Dive — Causal Inference & Profit Analysis

This script consumes the CSV/JSON outputs from `step1_promo_incrementality.py`
and generates all required plots and diagrams.

Key Visualizations:
  0. Causal DAG (Directed Acyclic Graph)
  1. Descriptive Lift (Raw)
  2. Causal Effect Leaderboard (Sales & Profit)
  3. Commodity-Level Heatmap
  4. Robustness Checks (Placebo)
  5. Sensitivity Analysis

Author: Grandmaster Data Visualization Architect
================================================================================
"""

import pandas as pd
import seaborn as sns
import matplotlib.pyplot as plt
import networkx as nx
import os
import json
import numpy as np
import warnings

try:
    from adjustText import adjust_text
except ImportError:
    adjust_text = None

warnings.filterwarnings('ignore')

# ── Configuration ─────────────────────────────────────────────────────────────
INPUT_DIR  = os.path.join("output", "results")
OUTPUT_DIR = os.path.join("output", "charts", "step1_promo_incrementality")

os.makedirs(OUTPUT_DIR, exist_ok=True)

# ── Style Configuration ──────────────────────────────────────────────────────
sns.set_theme(style="whitegrid", rc={"axes.spines.right": False, "axes.spines.top": False})
plt.rcParams['figure.dpi'] = 150
plt.rcParams['font.family'] = 'sans-serif' 

COLORS = {
    "primary":   "#2563EB", # Blue
    "secondary": "#7C3AED", # Purple
    "success":   "#059669", # Green
    "danger":    "#DC2626", # Red
    "warning":   "#D97706", # Orange
    "neutral":   "#E5E7EB", # Light Gray for better contrast with black text? No, too light.
    "dark_neutral": "#4B5563",
}

def save_plot(fig, filename):
    path = os.path.join(OUTPUT_DIR, filename)
    plt.tight_layout()
    fig.savefig(path, bbox_inches='tight', dpi=150)
    plt.close(fig)
    print(f"Saved: {path}")

# ==============================================================================
#  0. Causal DAG Visualization
# ==============================================================================
print("Generating 00_causal_dag.png...")
def plot_causal_dag():
    G = nx.DiGraph()
    
    # Nodes with lighter colors for black text contrast
    G.add_node("Promo", pos=(0, 1), color="#93C5FD") # Light Blue
    G.add_node("Sales", pos=(2, 1), color="#6EE7B7") # Light Green
    G.add_node("Price", pos=(1, 0.5), color="#D1D5DB") # Light Gray
    
    # Confounders
    G.add_node("Seasonality", pos=(1, 2), color="#FCD34D") # Light Yellow/Orange
    G.add_node("Store Characteristics", pos=(1, 1.5), color="#FCD34D")
    
    # Edges
    G.add_edges_from([
        ("Promo", "Sales"),
        ("Seasonality", "Promo"), ("Seasonality", "Sales"),
        ("Store Characteristics", "Promo"), ("Store Characteristics", "Sales"),
        ("Price", "Sales"), ("Promo", "Price")
    ])
    
    pos = nx.get_node_attributes(G, 'pos')
    colors = [nx.get_node_attributes(G, 'color')[n] for n in G.nodes()]
    
    fig, ax = plt.subplots(figsize=(10, 7))
    nx.draw(G, pos, with_labels=True, node_color=colors, node_size=4500, 
            font_color='black', font_weight='bold', font_size=11, 
            edge_color='gray', arrowsize=25, ax=ax, width=1.5)
    
    ax.set_title("Causal Diagram: Promo Effect on Sales\n(Controlling for Seasonality & Store)", fontsize=14, fontweight='bold')
    save_plot(fig, "00_causal_dag.png")

plot_causal_dag()

# ==============================================================================
#  1. Descriptive Analysis (Raw Lift)
# ==============================================================================
print("Generating 01_raw_lift_by_promo_type.png...")
try:
    df_raw = pd.read_csv(os.path.join(INPUT_DIR, "desc_raw_lift.csv"))
    
    fig, ax = plt.subplots(figsize=(8, 6))
    
    # Fix hue warning
    sns.barplot(data=df_raw, x="Promo Type", y="mean", hue="Promo Type", palette=["#9CA3AF", "#2563EB"], ax=ax, legend=False)
    
    # Annotate
    for container in ax.containers:
        ax.bar_label(container, fmt='$%.2f', padding=3, fontweight='bold')
        
    ax.set_title("Raw Average Sales: Algo vs Promo (Descriptive Only)", fontsize=14, fontweight='bold')
    ax.set_ylabel("Avg Daily Sales ($)")
    ax.set_xlabel("")
    save_plot(fig, "01_raw_lift_by_promo_type.png")
except Exception as e:
    print(f"Skipping 01: {e}")

# ==============================================================================
#  2. Causal Effect Leaderboard (Sales Lift & Profit)
# ==============================================================================
print("Generating Leaderboards...")
try:
    df_lb = pd.read_csv(os.path.join(INPUT_DIR, "detailed_promo_leaderboard.csv"))
    
    # Filter non-significant
    df_sig = df_lb[df_lb["P-value"] < 0.05].copy()
    df_sig = df_sig.sort_values("Lift %", ascending=True)

    # 2a. Sales Lift
    fig, ax = plt.subplots(figsize=(12, 10)) # Increased height for more tactics
    sns.barplot(data=df_sig, y="Tactic", x="Lift %", color=COLORS["primary"], ax=ax)
    ax.set_title("Causal Sales Lift by Promo Tactic (Adjusted for Seasonality)", fontsize=14, fontweight='bold')
    ax.set_xlabel("Sales Lift (%)")
    ax.bar_label(ax.containers[0], fmt='%.1f%%', padding=5, fontweight='bold')
    save_plot(fig, "02_causal_sales_lift.png")
    
    # 2b. Profit Leaderboard
    df_sig = df_sig.sort_values("Incr Profit/Occ ($)", ascending=True)
    fig, ax = plt.subplots(figsize=(12, 10))
    
    colors = [COLORS["success"] if x > 0 else COLORS["danger"] for x in df_sig["Incr Profit/Occ ($)"]]
    
    sns.barplot(data=df_sig, y="Tactic", x="Incr Profit/Occ ($)", hue="Tactic", palette=colors, ax=ax, legend=False)
    ax.set_title("Incremental Profit per Occasion (Fixed Unit Cost Model)", fontsize=14, fontweight='bold')
    ax.set_xlabel("Incremental Profit ($)")
    
    # Add labels ensuring no overlap with bars if possible
    # For negative bars, label left; positive, right. default checks this somewhat.
    ax.bar_label(ax.containers[0], fmt='$%.2f', padding=5, fontweight='bold')
    
    ax.axvline(0, color='black', linewidth=1, linestyle='--')
    save_plot(fig, "03_incremental_profit_leaderboard.png")

    # 2c. ROI Leaderboard
    if "ROI %" in df_sig.columns:
        df_roi = df_sig.sort_values("ROI %", ascending=False)
        fig, ax = plt.subplots(figsize=(12, 10))
        
        # Color based on ROI > 0
        colors = [COLORS["success"] if x > 0 else COLORS["danger"] for x in df_roi["ROI %"]]
        
        sns.barplot(data=df_roi, y="Tactic", x="ROI %", palette=colors, ax=ax)
        ax.set_title("Return on Investment (ROI) by Promo Tactic", fontsize=14, fontweight='bold')
        ax.set_xlabel("ROI (%)")
        
        # Add labels
        for container in ax.containers:
            ax.bar_label(container, fmt='%.0f%%', padding=5, fontweight='bold')

        ax.axvline(0, color='black', linewidth=1, linestyle='--')
        save_plot(fig, "03b_roi_leaderboard.png")
    
except Exception as e:
    print(f"Skipping 02/03/03b: {e}")

# ==============================================================================
#  3. Interaction Effects
# ==============================================================================
print("Generating Interaction Effects...")
try:
    df_int = pd.read_csv(os.path.join(INPUT_DIR, "model_interaction_effects.csv"))
    
    if not df_int.empty:
        # 3a. Original Lift (Now Heatmap)
        lift_data = []
        for idx, row in df_int.iterrows():
            var_name = row["Variable"]
            parts = var_name.split("_x_")
            if len(parts) == 2:
                feat = parts[0].replace("feat_", "").replace("_", " ")
                disp = parts[1].replace("disp_", "").replace("_", " ")
                lift = row["Lift %"]
                lift_data.append({"Feature": feat, "Display": disp, "Lift %": lift})
        
        if lift_data:
            df_lift_hm = pd.DataFrame(lift_data)
            pivot_lift = df_lift_hm.pivot(index="Feature", columns="Display", values="Lift %")
            
            fig, ax = plt.subplots(figsize=(8, 6))
            sns.heatmap(pivot_lift, annot=True, fmt=".1f", cmap="YlGnBu", center=None, ax=ax,
                        cbar_kws={'label': 'Sales Lift (%)'}, annot_kws={"size": 10, "weight": "bold"})
            
            ax.set_title("Synergy Effects: Sales Lift (Volume) Heatmap", fontsize=14, fontweight='bold')
            ax.set_xlabel("")
            ax.set_ylabel("")
            plt.xticks(rotation=45)
            save_plot(fig, "04_interaction_lift_heatmap.png")
        
        # 3b. Profit Top 2 / Bottom 2 Bar Chart (New 4b)
        def clean_int_name_profit(s):
             s = s.replace("feat_", "").replace("disp_", "")
             parts = s.split("_x_")
             if len(parts) == 2:
                 p1 = parts[0].replace("_", " ")
                 p2 = parts[1].replace("_", " ")
                 return f"{p1}\n+ {p2}" 
             return s
        
        df_int["Variable View"] = df_int["Variable"].apply(clean_int_name_profit)

        # Sort by Profit
        if "Incr Profit/Occ ($)" in df_int.columns:
            df_profit_sorted = df_int.sort_values("Incr Profit/Occ ($)", ascending=True) # Ascending: Neg -> Pos
            
            # Get Bottom 2 (Most Negative) and Top 2 (Most Positive)
            bottom_2 = df_profit_sorted.head(2)
            top_2 = df_profit_sorted.tail(2)
            
            # Combine
            df_extremes = pd.concat([bottom_2, top_2])
            
            # Plot
            fig, ax = plt.subplots(figsize=(10, 6))
            
            colors = [COLORS["success"] if x > 0 else COLORS["danger"] for x in df_extremes["Incr Profit/Occ ($)"]]
            
            sns.barplot(data=df_extremes, y="Variable View", x="Incr Profit/Occ ($)", hue="Variable View", palette=colors, ax=ax, legend=False)
            
            ax.set_title("Interaction Effects: Profit Impact (All Negative)", fontsize=14, fontweight='bold')
            ax.set_xlabel("Incremental Profit per Occasion ($)")
            ax.set_ylabel("") 
            
            # Label bars
            ax.bar_label(ax.containers[0], fmt='$%.2f', padding=5, fontweight='bold')
            ax.axvline(0, color='black', linestyle='--')
            
            save_plot(fig, "04b_interaction_profit_bars.png")

except Exception as e:
    print(f"Skipping 04: {e}")

# ==============================================================================
#  4. Commodity Heatmap
# ==============================================================================
print("Generating Commodity Heatmaps...")
try:
    df_comm = pd.read_csv(os.path.join(INPUT_DIR, "commodity_lift.csv"))
    
    # Shorten index names function
    def shorten_names(names):
        return [x.replace("Feature: ", "Feat: ").replace("Display: ", "Disp: ") for x in names]

    # 4a. Volume Lift Heatmap (Original)
    pivot_lift = df_comm.pivot(index="Variable", columns="Commodity", values="Lift %")
    pivot_lift.index = shorten_names(pivot_lift.index)
    
    fig, ax = plt.subplots(figsize=(12, 10))
    sns.heatmap(pivot_lift, annot=True, fmt=".1f", cmap="YlGnBu", center=None, ax=ax, 
                cbar_kws={'label': 'Sales Lift (%)'}, annot_kws={"size": 10})
    
    ax.set_title("Promo Responsiveness (Volume/Sales) by Commodity", fontsize=14, fontweight='bold')
    ax.set_ylabel("")
    ax.set_xlabel("")
    plt.xticks(rotation=45)
    save_plot(fig, "05_commodity_promo_heatmap.png")
    
    # 4b. Profit Heatmap (New)
    if "Incr Profit/Occ ($)" in df_comm.columns:
        pivot_profit = df_comm.pivot(index="Variable", columns="Commodity", values="Incr Profit/Occ ($)")
        pivot_profit.index = shorten_names(pivot_profit.index)
        
        fig, ax = plt.subplots(figsize=(12, 10))
        sns.heatmap(pivot_profit, annot=True, fmt=".2f", cmap="RdYlGn", center=0, ax=ax, 
                    cbar_kws={'label': 'Incr Profit ($)'}, annot_kws={"size": 10, "weight": "bold"})
        
        ax.set_title("True Profitability by Commodity & Tactic", fontsize=14, fontweight='bold')
        ax.set_ylabel("")
        ax.set_xlabel("")
        plt.xticks(rotation=45)
        save_plot(fig, "05b_commodity_profit_heatmap.png")
    
except Exception as e:
    print(f"Skipping 05: {e}")


# ==============================================================================
#  5. Robustness & Sensitivity
# ==============================================================================
print("Generating Sensitivity Analysis...")
try:
    df_sens = pd.read_csv(os.path.join(INPUT_DIR, "sensitivity_analysis.csv"))
    
    fig, ax = plt.subplots(figsize=(10, 7))
    
    sns.pointplot(data=df_sens, x="Margin Scenario", y="Incr Profit ($)", hue="Tactic", dodge=True, markers="o", linestyles="-", ax=ax)
    
    ax.set_title("Sensitivity Analysis: Profit Stability across Margins", fontsize=14, fontweight='bold')
    ax.set_ylabel("Incremental Profit ($)")
    ax.axhline(0, color='black', linestyle='--')
    ax.legend(bbox_to_anchor=(1.05, 1), loc='upper left') # Move legend out
    
    save_plot(fig, "06_sensitivity_analysis.png")
    
except Exception as e:
    print(f"Skipping 06: {e}")

# ==============================================================================
#  6. Efficiency Matrix (Strategic Quadrants)
# ==============================================================================
print("Generating Efficiency Matrix...")
try:
    if "ROI %" in df_lb.columns and "Incr Profit/Occ ($)" in df_lb.columns:
        df_matrix = df_lb.copy()
        texts = []
        
        fig, ax = plt.subplots(figsize=(10, 8))
        
        # Scatter Plot
        sns.scatterplot(data=df_matrix, x="Lift %", y="Incr Profit/Occ ($)", 
                        size="ROI %", sizes=(50, 500), hue="ROI %", palette="viridis", 
                        ax=ax, legend=False)
        
        # Add Quadrant Lines (Median or 0)
        # Using 0 for Profit, and Median for Lift as a baseline? Or just 0 lift.
        ax.axhline(0, color='gray', linestyle='--')
        ax.axvline(0, color='gray', linestyle='--')
        
        # Labels
        for i, row in df_matrix.iterrows():
            # Only label top X or significant points to avoid clutter
            if abs(row["Incr Profit/Occ ($)"]) > df_matrix["Incr Profit/Occ ($)"].quantile(0.7) or \
               abs(row["Lift %"]) > df_matrix["Lift %"].quantile(0.7):
                t = ax.text(row["Lift %"], row["Incr Profit/Occ ($)"], row["Tactic"], 
                        fontsize=9, alpha=0.9)
                texts.append(t)
        
        if adjust_text:
            adjust_text(texts, arrowprops=dict(arrowstyle='-', color='gray', lw=0.5))
                
        # Annotate Quadrants
        xlim = ax.get_xlim()
        ylim = ax.get_ylim()
        
        # Top Right: Stars (High Lift, High Profit)
        ax.text(xlim[1]*0.9, ylim[1]*0.9, "STARS\n(High Growth, High Profit)", 
                ha='right', va='top', fontsize=12, color='green', fontweight='bold')
        
        # Top Left: Cash Cows (Low Lift, High Profit) - Wait, usually Low Growth.
        # Here: Low Lift but High Profit = "Margin Builders" / "Efficiency Plays"
        ax.text(xlim[0]*0.9, ylim[1]*0.9, "MARGIN BUILDERS\n(Efficiency)", 
                ha='left', va='top', fontsize=10, color='blue', fontweight='bold')
        
        # Bottom Right: Traffic Drivers (High Lift, Low Profit)
        ax.text(xlim[1]*0.9, ylim[0]*0.9, "TRAFFIC DRIVERS\n(Volume, Low Margin)", 
                ha='right', va='bottom', fontsize=10, color='orange', fontweight='bold')
                
        # Bottom Left: Losers (Low Lift, Low Profit)
        ax.text(xlim[0]*0.9, ylim[0]*0.9, "UNDERPERFORMERS\n(Kill/Retool)", 
                ha='left', va='bottom', fontsize=10, color='red', fontweight='bold')

        ax.set_title("Promo Strategy Matrix: Efficiency vs Effectiveness", fontsize=14, fontweight='bold')
        save_plot(fig, "07_efficiency_matrix.png")

except Exception as e:
    print(f"Skipping 07: {e}")

# ==============================================================================
#  7. Incremental Profit Waterfall (Top Tactic)
# ==============================================================================
print("Generating Profit Waterfall...")
try:
    if "Incr Sales" in df_lb.columns and "Incr Cost" in df_lb.columns:
        # Get Top Profit Tactic
        top_tactic = df_lb.sort_values("Incr Profit/Occ ($)", ascending=False).iloc[0]
        
        tactic_name = top_tactic["Tactic"]
        incr_sales = top_tactic["Incr Sales"] # Positive
        incr_cost = top_tactic["Incr Cost"]   # Positive number representing cost
        incr_profit = top_tactic["Incr Profit/Occ ($)"]
        
        # Waterfall Data
        # Step 1: Sales (+X)
        # Step 2: Cost (-Y)
        # Step 3: Profit (=Z)
        
        steps = ["Inc. Sales", "Inc. Cost", "Inc. Profit"]
        values = [incr_sales, -incr_cost, incr_profit]
        
        # Cumulative for waterfall logic? 
        # Standard Waterfall: Start=0, +Sales=S, -Cost=Profit.
        # But we want to show bars.
        
        fig, ax = plt.subplots(figsize=(8, 6))
        
        # We can use a simple bar chart with bottom parameter?
        # Bar 1: Sales. Bottom=0. Height=Sales.
        # Bar 2: Cost. Bottom=Sales. Height=-Cost.
        # Bar 3: Profit. Bottom=0. Height=Profit. (Summary)
        
        # Bar positions
        x_pos = [0, 1, 2]
        
        # Bar 1: Sales
        ax.bar(0, incr_sales, color=COLORS['success'], label='Revenue')
        
        # Bar 2: Cost (Starts at Sales level, goes down)
        ax.bar(1, -incr_cost, bottom=incr_sales, color=COLORS['danger'], label='Cost')
        
        # Bar 3: Profit (Starts at 0, goes up to profit)
        ax.bar(2, incr_profit, color=COLORS['primary'], label='Net Profit')
        
        # Connectors (optional)
        # Plot lines to connect steps
        ax.plot([0, 1], [incr_sales, incr_sales], color='gray', linestyle='--')
        ax.plot([1, 2], [incr_sales - incr_cost, incr_profit], color='gray', linestyle='--') 
        # Wait, Sales - Cost = Profit. So the top of Cost bar should align with top of Profit bar.
        
        ax.set_xticks(x_pos)
        ax.set_xticklabels(steps)
        ax.set_ylabel("Value ($)")
        ax.set_title(f"Profit Waterfall: {tactic_name}\n(Per Occasion)", fontsize=14, fontweight='bold')
        
        # Annotate values
        for i, v in enumerate([incr_sales, -incr_cost, incr_profit]):
            ax.text(i, v if i!=1 else (incr_sales + v/2), f"${v:,.2f}", 
                    ha='center', va='bottom' if v>0 else 'top', fontweight='bold') # naive positioning
                    
        save_plot(fig, "08_incremental_profit_waterfall.png")

except Exception as e:
    print(f"Skipping 08: {e}")

print("Visualizations Complete.")
