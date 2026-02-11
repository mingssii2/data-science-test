
import pandas as pd
import numpy as np

OUTPUT_DIR = "output/clean_data"
FILENAME = "analysis_ready.csv"

# Load data
try:
    df = pd.read_csv(f"{OUTPUT_DIR}/{FILENAME}")
except Exception as e:
    print(f"Error loading file: {e}")
    exit()

print("Available columns:", df.columns.tolist())

# Calculate Unit Price per transaction
# Handle division by zero
df['calculated_price'] = np.where(df['units'] > 0, df['dollar_sales'] / df['units'], 0)

def analyze_impact(promo_col, label):
    if promo_col not in df.columns:
        print(f"\nColumn '{promo_col}' not found. Skipping {label} analysis.")
        return

    print(f"\n--- Sales Impact Analysis: {label} ({promo_col}) ---")
    
    # Handle NaN in promo col
    df[promo_col] = df[promo_col].fillna(0) # Assume NaN is 0/False
    
    # Group by Promo Status
    stats = df.groupby(promo_col).agg({
        'dollar_sales': 'mean',
        'units': 'mean',
        'calculated_price': 'mean',
        'unit_cost': 'mean'
    }).reset_index()
    
    print(stats)

    if len(stats) > 1:
        # Assuming 0 is Base, 1 is Promo (or string values)
        # Try to sort so False/0 is first
        stats = stats.sort_values(by=promo_col)
        
        base_row = stats.iloc[0]
        promo_row = stats.iloc[1] # Take the second value as "Promo"

        base_sales = base_row['dollar_sales']
        promo_sales = promo_row['dollar_sales']
        sales_delta_pct = (promo_sales - base_sales) / base_sales * 100 if base_sales != 0 else 0

        base_units = base_row['units']
        promo_units = promo_row['units']
        units_lift_pct = (promo_units - base_units) / base_units * 100 if base_units != 0 else 0

        base_price = base_row['calculated_price']
        promo_price = promo_row['calculated_price']
        price_drop_pct = (promo_price - base_price) / base_price * 100 if base_price != 0 else 0

        print(f"Base Sales: ${base_sales:.2f}, Promo Sales: ${promo_sales:.2f} (Delta: {sales_delta_pct:.1f}%)")
        print(f"Base Units: {base_units:.2f}, Promo Units: {promo_units:.2f} (Lift: {units_lift_pct:.1f}%)")
        print(f"Base Price: ${base_price:.2f}, Promo Price: ${promo_price:.2f} (Drop: {price_drop_pct:.1f}%)")
        
        elasticity = units_lift_pct / (price_drop_pct + 1e-9)
        print(f"Price Elasticity (approx): {elasticity:.2f}")

        if sales_delta_pct < 0:
            print(">>> OBSERVATION: Sales Revenue DECREASED.")
            if elasticity > -1 and elasticity < 0:
                print(">>> REASON: Demand is INELASTIC (Price drop % > Volume lift %).")
            elif elasticity > 0:
                print(">>> REASON: Price INCREASED or Volume DECREASED (Anomaly).")
            else:
                print(">>> REASON: Volume lift not sufficient to cover price drop.")
    else:
        print("Not enough variation in promo column.")

# Run Analysis
analyze_impact('has_display', 'Display')  
analyze_impact('coupon', 'Coupon') # Likely integer or binary column
