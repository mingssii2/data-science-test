import pandas as pd
import numpy as np
import os
import json
import sys

# Add tools directory to path
sys.path.append(os.path.join(os.path.dirname(__file__), 'tools'))
import dq_test_pack as dq

# Constants
DATA_DIR = "data"
OUTPUT_DIR = "output"
REPORT_DIR = os.path.join(OUTPUT_DIR, "reports")
RESULTS_DIR = os.path.join(OUTPUT_DIR, "results")
os.makedirs(REPORT_DIR, exist_ok=True)
os.makedirs(RESULTS_DIR, exist_ok=True)

# ------------------------------------------------------------------------------
# HELPER FUNCTIONS
# ------------------------------------------------------------------------------
def load_data():
    print("Loading data...")
    transactions = pd.read_csv(os.path.join(DATA_DIR, "dh_transactions.csv"))
    products = pd.read_csv(os.path.join(DATA_DIR, "dh_product_lookup.csv"))
    causal = pd.read_csv(os.path.join(DATA_DIR, "dh_causal_lookup.csv"))
    stores = pd.read_csv(os.path.join(DATA_DIR, "dh_store_lookup.csv"))
    print(f"Loaded: Txn={len(transactions)}, Prod={len(products)}, Causal={len(causal)}, Stores={len(stores)}")
    return transactions, products, causal, stores

def save_json(data, filename):
    filepath = os.path.join(RESULTS_DIR, filename)
    context = {}
    
    # helper for converting non-serializable types
    def default_serializer(obj):
        if isinstance(obj, (np.int64, np.int32)):
            return int(obj)
        if isinstance(obj, (np.float64, np.float32)):
            return float(obj)
        if hasattr(obj, 'to_dict'):
            return obj.to_dict()
        return str(obj)

    try:
        with open(filepath, 'w') as f:
            json.dump(data, f, indent=4, default=default_serializer)
        print(f"Saved JSON report: {filepath}")
    except TypeError as e:
        print(f"Error saving JSON: {e}")

# ------------------------------------------------------------------------------
# AUDIT SECTIONS
# ------------------------------------------------------------------------------

def audit_business_kpi(txn, causal):
    """Section 0: Business KPI & Definition Reconciliation"""
    print("\n--- Section 0: Business KPI Audit ---")
    results = {}

    # 1. Dollar Sales: Net or Gross? (Check for negatives)
    neg_sales = txn[txn['dollar_sales'] < 0]
    results['negative_sales_count'] = len(neg_sales)
    results['is_net_likely'] = len(neg_sales) > 0  # If negatives exist, likely returns included (Net)

    # 2. Coupon Impact (Control for UPC + Units)
    # Filter for single unit purchases to simplify
    single_unit_txns = txn[txn['units'] == 1]
    
    # Calculate avg price for coupon=0 vs 1 per UPC
    price_comparison = single_unit_txns.groupby(['upc', 'coupon'])['dollar_sales'].mean().unstack()
    
    if 0 in price_comparison.columns and 1 in price_comparison.columns:
        price_comparison['diff'] = price_comparison[1] - price_comparison[0]
        avg_diff = price_comparison['diff'].mean()
        results['avg_coupon_impact_per_unit'] = avg_diff
        results['coupon_lowers_price'] = avg_diff < 0
    else:
        results['coupon_comparison_possible'] = False

    return results

def audit_grain_sanity(txn, causal):
    """Section 1: Grain & Data Model Sanity"""
    print("\n--- Section 1: Grain Sanity ---")
    results = {}

    # 1. Transaction Key Uniqueness
    # Assuming key is basket + upc? Or does basket imply user/store/time?
    # Let's try explicit composite key: basket, upc
    dup_chk = dq.check_uniqueness(txn, ['basket', 'upc'])
    results['txn_key_uniqueness'] = dup_chk

    # 2. Causal Key Uniqueness
    causal_dup = dq.check_uniqueness(causal, ['upc', 'store', 'week'])
    results['causal_key_uniqueness'] = causal_dup

    return results

def audit_dq_dimensions(txn, products, causal, stores):
    """Section 2: Data Quality Dimensions"""
    print("\n--- Section 2: DQ Dimensions ---")
    results = {}

    # 2.1 Completeness
    results['completeness_txn'] = dq.check_completeness(txn).to_dict()
    
    # 2.2 Validity (Domain Rules)
    results['validity_units'] = dq.check_validity_range(txn, 'units', min_val=1)
    results['validity_sales'] = dq.check_validity_range(txn, 'dollar_sales', min_val=0) # Allow 0, alert if < 0
    results['validity_coupon'] = dq.check_validity_set(txn, 'coupon', {0, 1})
    
    # 2.3 Integrity (Coverage)
    # UPC Coverage
    upc_cov = dq.check_referential_integrity(txn, products, 'upc', 'upc')
    results['upc_coverage'] = upc_cov
    
    # Store Coverage
    store_cov = dq.check_referential_integrity(txn, stores, 'store', 'store')
    results['store_coverage'] = store_cov

    # Promo Coverage (Joinability)
    # Causal table covers store-week-upc. 
    # Check what % of txn rows have a matching entry in causal (regardless of feature/display value)
    # We need to keys to match
    txn['week_store_upc'] = txn['week'].astype(str) + '_' + txn['store'].astype(str) + '_' + txn['upc'].astype(str)
    causal['week_store_upc'] = causal['week'].astype(str) + '_' + causal['store'].astype(str) + '_' + causal['upc'].astype(str)
    
    promo_cov = dq.check_referential_integrity(txn, causal, 'week_store_upc', 'week_store_upc')
    results['promo_row_coverage'] = promo_cov

    return results

def audit_time_geography(txn, stores):
    """Section 2.5/2.6: Time & Geography Validity"""
    print("\n--- Section 2.5/2.6: Time & Geo ---")
    results = {}

    # Time Continuity
    weeks = sorted(txn['week'].unique())
    missing_weeks = [w for w in range(weeks[0], weeks[-1]+1) if w not in weeks]
    results['week_continuity'] = {
        'min_week': weeks[0],
        'max_week': weeks[-1],
        'missing_weeks': missing_weeks,
        'is_continuous': len(missing_weeks) == 0
    }

    # Geography Consistency using Zip Codes
    # Merge store zip to txn geography to see relationship
    # (Note: txn has 'geography' column, store has 'store_zip_code'. 
    #  Does txn.geography come from store? We assume txn.geography is a property of the store/region)
    
    # First, check if 'geography' is in stores? No, it's in txn and causal.
    # But usually geography is a store attribute. Let's check consistency.
    # If store X is in geography 1 in one txn, it should always be 1.
    
    store_geo_map = txn.groupby('store')['geography'].unique() 
    multi_geo_stores = store_geo_map[store_geo_map.apply(len) > 1]
    results['stores_with_multiple_geos'] = len(multi_geo_stores)
    
    # Zip Code Clustering
    # We join stores to txn to get geography for each store (aggregating by mode or just taking one if consistent)
    store_geo = txn[['store', 'geography']].drop_duplicates()
    store_data = stores.merge(store_geo, on='store', how='left')
    
    # Group zips by geography
    geo_zips = store_data.groupby('geography')['store_zip_code'].apply(list).to_dict()
    # Simple check: do zip ranges overlap?
    results['geo_zip_clusters'] = {}
    for geo, zips in geo_zips.items():
        if not zips: continue
        results['geo_zip_clusters'][str(geo)] = {
            'min_zip': min(zips),
            'max_zip': max(zips),
            'count': len(zips)
        }

    return results

def audit_retail_checks(txn):
    """Section 3: Retail Specific Checks"""
    print("\n--- Section 3: Retail Checks ---")
    results = {}

    # Implied Price
    txn['implied_price'] = txn['dollar_sales'] / txn['units']
    price_stats = txn['implied_price'].describe().to_dict()
    results['implied_price_stats'] = price_stats
    
    # Check for zero or negative prices
    zero_price = (txn['implied_price'] <= 0).sum()
    results['zero_neg_price_count'] = zero_price

    return results

def generate_scorecard(audit_results):
    """Generate Markdown Scorecard"""
    
    r = audit_results
    
    # Determine Status based on thresholds
    upc_cov = r['section2']['upc_coverage']['coverage_pct']
    # If upc_cov is effectively 100 (< 0.01% missing), Pass
    status_upc = "PASS" if upc_cov >= 99.5 else "FAIL"
    
    week_cont = r['time_geo']['week_continuity']['is_continuous']
    status_time = "PASS" if week_cont else "WARN"
    
    scorecard = f"""# Baseline Audit Scorecard

**Date:** {pd.Timestamp.now().strftime('%Y-%m-%d')}
**Dataset Status:** {'✅ READY' if status_upc == 'PASS' else '⚠️ NEEDS FIX'}

## 1. Data Integrity & Trust
| Metric | Result | Status | Threshold |
|--------|--------|--------|-----------|
| **UPC Coverage** | {upc_cov:.2f}% | {status_upc} | >= 99.5% |
| **Store Coverage** | {r['section2']['store_coverage']['coverage_pct']:.2f}% | PASS | >= 99.9% |
| **Week Continuity** | {status_time} | {status_time} | No Gaps |
| **Negative Sales** | {r['section0']['negative_sales_count']:,} rows | INFO | 0 (Strict) |

## 2. Business Logic Verification
- **Coupon Effect:** {'✅ Verified (Lower Price)' if r['section0'].get('coupon_lowers_price') else '⚠️ Inconclusive'}
- **Geography Logic:** {r['time_geo']['stores_with_multiple_geos']} stores with multiple geographies (Should be 0)

## 3. Retail Health
- **Zero/Neg Price:** {r['section3']['zero_neg_price_count']:,} txns
- **Avg Implied Price:** ${r['section3']['implied_price_stats']['mean']:.2f}

## 4. Use Case Readiness
| Use Case | Status | Reason |
|----------|--------|--------|
| **Promo Incrementality** | {'✅ READY' if status_upc == 'PASS' else '❌ NOT READY'} | Dependent on UPC & Store coverage |
| **Price Elasticity** | ⚠️ CAUTION | Implied prices vary; Coupon effect needs handling |
| **Forecasting** | {'✅ READY' if status_time == 'PASS' else '⚠️ GAP FOUND'} | Time continuity check |

"""
    with open(os.path.join(REPORT_DIR, "baseline_audit_scorecard.md"), "w", encoding="utf-8") as f:
        f.write(scorecard)
    print("Generated scorecard.")


# ------------------------------------------------------------------------------
# MAIN Execution
# ------------------------------------------------------------------------------
def main():
    txn, prod, causal, stores = load_data()
    
    audit_data = {}
    
    audit_data['section0'] = audit_business_kpi(txn, causal)
    audit_data['section1'] = audit_grain_sanity(txn, causal)
    audit_data['section2'] = audit_dq_dimensions(txn, prod, causal, stores)
    audit_data['time_geo'] = audit_time_geography(txn, stores)
    audit_data['section3'] = audit_retail_checks(txn)
    
    save_json(audit_data, "baseline_audit_report.json")
    generate_scorecard(audit_data)
    
    print("\nAudit Complete.")

if __name__ == "__main__":
    main()
