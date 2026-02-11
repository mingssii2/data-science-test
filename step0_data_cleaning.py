"""
================================================================================
Step 0: Data Cleaning & Preparation
================================================================================
Retail Promotion Effectiveness Deep Dive
- Clean product_size anomalies in dh_product_lookup.csv
- Validate data integrity across all 4 tables
- Create analysis-ready merged dataset
- Export clean data + cleaning report

Author: Senior Retail Data Strategist
================================================================================
"""

import pandas as pd
import numpy as np
import re
import os
from datetime import datetime

# ── Configuration ─────────────────────────────────────────────────────────────
DATA_DIR = "data"
OUTPUT_DIR = "output"
CLEAN_DATA_DIR = os.path.join(OUTPUT_DIR, "clean_data")
REPORT_DIR = os.path.join(OUTPUT_DIR, "reports")

os.makedirs(CLEAN_DATA_DIR, exist_ok=True)
os.makedirs(REPORT_DIR, exist_ok=True)

# ── Pretty Print Helpers ──────────────────────────────────────────────────────
def print_header(title: str, char: str = "=", width: int = 80):
    """Print a formatted section header."""
    print(f"\n{char * width}")
    print(f"  {title}")
    print(f"{char * width}")

def print_subheader(title: str):
    """Print a formatted sub-section header."""
    print(f"\n  ── {title} {'─' * max(1, 60 - len(title))}")

def print_stat(label: str, value, indent: int = 4):
    """Print a formatted statistic."""
    print(f"{' ' * indent}• {label}: {value}")

def print_table(df: pd.DataFrame, max_rows: int = 15):
    """Print a DataFrame with nice formatting."""
    pd.set_option('display.max_colwidth', 60)
    pd.set_option('display.width', 120)
    print(df.head(max_rows).to_string(index=False))
    if len(df) > max_rows:
        print(f"    ... and {len(df) - max_rows} more rows")


# ==============================================================================
#  SECTION 1: Load Raw Data
# ==============================================================================
print_header("SECTION 1: Loading Raw Data")

transactions = pd.read_csv(os.path.join(DATA_DIR, "dh_transactions.csv"))
products     = pd.read_csv(os.path.join(DATA_DIR, "dh_product_lookup.csv"))
causal       = pd.read_csv(os.path.join(DATA_DIR, "dh_causal_lookup.csv"))
stores       = pd.read_csv(os.path.join(DATA_DIR, "dh_store_lookup.csv"))

datasets = {
    "Transactions": transactions,
    "Products":     products,
    "Causal/Promo": causal,
    "Stores":       stores,
}

for name, df in datasets.items():
    print_stat(f"{name}", f"{df.shape[0]:,} rows × {df.shape[1]} cols")


# ==============================================================================
#  SECTION 2: Data Quality Overview
# ==============================================================================
print_header("SECTION 2: Data Quality Overview")

for name, df in datasets.items():
    print_subheader(name)

    # Missing values
    missing = df.isnull().sum()
    total_missing = missing.sum()
    print_stat("Missing values total", total_missing)
    if total_missing > 0:
        for col in missing[missing > 0].index:
            print_stat(f"  {col}", f"{missing[col]:,} ({missing[col]/len(df)*100:.1f}%)", indent=6)

    # Duplicates
    n_dup = df.duplicated().sum()
    print_stat("Duplicate rows", f"{n_dup:,}")

    # Data types
    print_stat("Columns", ", ".join([f"{c}({df[c].dtype})" for c in df.columns]))


# ==============================================================================
#  SECTION 3: UPC Integrity Check (Cross-Table Validation)
# ==============================================================================
print_header("SECTION 3: UPC Integrity Check")

upc_products    = set(products["upc"].unique())
upc_transactions = set(transactions["upc"].unique())
upc_causal      = set(causal["upc"].unique())

print_subheader("UPC Coverage")
print_stat("UPCs in Products",     f"{len(upc_products):,}")
print_stat("UPCs in Transactions", f"{len(upc_transactions):,}")
print_stat("UPCs in Causal/Promo", f"{len(upc_causal):,}")

# Transactions UPC → Product lookup
txn_not_in_prod = upc_transactions - upc_products
print_subheader("Transactions UPCs NOT in Product Lookup")
print_stat("Count", f"{len(txn_not_in_prod):,} ({len(txn_not_in_prod)/len(upc_transactions)*100:.1f}%)")
if len(txn_not_in_prod) > 0:
    # Show how many transaction rows are affected
    affected_rows = transactions[transactions["upc"].isin(txn_not_in_prod)].shape[0]
    print_stat("Affected transaction rows", f"{affected_rows:,} ({affected_rows/len(transactions)*100:.1f}%)")

# Causal UPC → Product lookup
causal_not_in_prod = upc_causal - upc_products
print_subheader("Causal UPCs NOT in Product Lookup")
print_stat("Count", f"{len(causal_not_in_prod):,}")

# Store integrity
store_txn = set(transactions["store"].unique())
store_lookup = set(stores["store"].unique())
print_subheader("Store Coverage")
print_stat("Stores in Transactions", f"{len(store_txn):,}")
print_stat("Stores in Lookup",       f"{len(store_lookup):,}")
print_stat("Txn stores NOT in Lookup", f"{len(store_txn - store_lookup):,}")


# ==============================================================================
#  SECTION 4: Product Size Cleaning
# ==============================================================================
print_header("SECTION 4: Product Size Cleaning")

products_clean = products.copy()

# ── 4.1 Backup original values ───────────────────────────────────────────────
products_clean["product_size_original"] = products_clean["product_size"]
products_clean["product_size_cleaned"]  = products_clean["product_size"].str.strip()

# ── 4.2 Classify and fix each issue type ─────────────────────────────────────
cleaning_log = []

def log_fix(upc, original, cleaned, rule):
    """Record a cleaning action."""
    cleaning_log.append({
        "upc": upc,
        "original_size": original,
        "cleaned_size":  cleaned,
        "rule_applied":  rule,
    })

def extract_size_from_description(desc: str) -> str | None:
    """Try to extract size from product_description (e.g., 'DECECCO CAPELLINI 16OZ')."""
    # Patterns: "26 OZ", "16OZ", "24Z", "12 OZ", "8Z", "3Z"
    match = re.search(r'(\d+[\.\d]*)\s*(OZ|Z)\b', desc, re.IGNORECASE)
    if match:
        return f"{match.group(1)} OZ"
    return None

def clean_product_size(row) -> str:
    """Apply cleaning rules to a single row's product_size."""
    size = str(row["product_size_cleaned"]).strip()
    desc = str(row["product_description"]).strip()
    upc  = row["upc"]
    original = size

    # Rule 1: Already standard "XX OZ" → keep as is
    if re.match(r'^\d+[\.\d]*\s*OZ$', size):
        return size

    # Rule 2: KH# codes → extract size from product_description
    if re.match(r'^[%]?KH#', size):
        extracted = extract_size_from_description(desc)
        if extracted:
            log_fix(upc, original, extracted, "KH# → extracted from description")
            return extracted
        else:
            log_fix(upc, original, "UNKNOWN", "KH# → no size in description")
            return "UNKNOWN"

    # Rule 3: Prefix codes (P/N/CR/SO + size) → extract the numeric+unit part
    # Examples: "P    16 OZ", "N     1 LB", "CR   16 OZ", "SO   16 OZ"
    prefix_match = re.match(r'^[A-Z]{1,2}\s+(.+)$', size)
    if prefix_match:
        inner = prefix_match.group(1).strip()
        # If inner is like "16 OZ" or "1 LB" etc
        log_fix(upc, original, inner, f"Removed prefix code")
        return inner  # Will be further normalized below

    # Rule 4: ########## → unknown
    if re.match(r'^#+$', size):
        extracted = extract_size_from_description(desc)
        if extracted:
            log_fix(upc, original, extracted, "########## → extracted from description")
            return extracted
        log_fix(upc, original, "UNKNOWN", "########## → no size in description")
        return "UNKNOWN"

    # Rule 5: Empty / whitespace / NO TAG / CUST REQST → try description
    if size in ("", "NO TAG", "CUST REQST") or not size.strip():
        extracted = extract_size_from_description(desc)
        if extracted:
            log_fix(upc, original, extracted, f"'{original}' → extracted from description")
            return extracted
        log_fix(upc, original, "UNKNOWN", f"'{original}' → no size in description")
        return "UNKNOWN"

    # Return as-is for further normalization
    return size

# Apply cleaning function
products_clean["product_size_cleaned"] = products_clean.apply(clean_product_size, axis=1)

# ── 4.3 Normalize units to OZ ────────────────────────────────────────────────
print_subheader("Unit Normalization (LB→OZ, OUNCE→OZ, FL OZ→OZ, etc.)")

CONVERSION_TO_OZ = {
    "LB":  16.0,    # 1 LB = 16 OZ
    "GAL": 128.0,   # 1 GAL = 128 OZ
}

def normalize_to_oz(size_str: str, upc: int) -> str:
    """Normalize all size values to OZ where possible."""
    original = size_str

    # Clean trailing periods: "26 OZ." → "26 OZ"
    size_str = re.sub(r'\.\s*$', '', size_str.strip())

    # "OUNCE" → "OZ"
    size_str = re.sub(r'OUNCE', 'OZ', size_str, flags=re.IGNORECASE)

    # "FL OZ" → "OZ" (treat fluid oz same as oz for this analysis)
    size_str = re.sub(r'FL\s+OZ', 'OZ', size_str, flags=re.IGNORECASE)

    # "45 OZ PET" → "45 OZ" (remove package type suffix)
    size_str = re.sub(r'(\d+[\.\d]*\s*OZ)\s+\w+', r'\1', size_str)

    # "13OZ FMLY" → "13 OZ"
    size_str = re.sub(r'(\d+)\s*OZ\s+\w+', r'\1 OZ', size_str, flags=re.IGNORECASE)

    # "3LB" → "3 LB" (ensure space)
    size_str = re.sub(r'(\d+)\s*(LB|OZ)', r'\1 \2', size_str, flags=re.IGNORECASE)

    # Handle fractions: "31 1/2 OZ" → "31.5 OZ", "6 1/2 OZ" → "6.5 OZ"
    frac_match = re.match(r'^(\d+)\s+(\d+)/(\d+)\s*OZ$', size_str, re.IGNORECASE)
    if frac_match:
        whole = int(frac_match.group(1))
        numer = int(frac_match.group(2))
        denom = int(frac_match.group(3))
        size_str = f"{whole + numer/denom:.1f} OZ"

    # Handle compound: "6 LB 11 OZ" → "107 OZ"
    compound_match = re.match(r'^(\d+)\s*LB\s+(\d+)\s*OZ$', size_str, re.IGNORECASE)
    if compound_match:
        lb_val = int(compound_match.group(1))
        oz_val = int(compound_match.group(2))
        total_oz = lb_val * 16 + oz_val
        size_str = f"{total_oz} OZ"
        log_fix(upc, original, size_str, f"Compound {original} → {total_oz} OZ")
        return size_str

    # Convert LB to OZ
    lb_match = re.match(r'^([\d\.]+)\s*LB$', size_str, re.IGNORECASE)
    if lb_match:
        lb_val = float(lb_match.group(1))
        oz_val = lb_val * CONVERSION_TO_OZ["LB"]
        size_str = f"{oz_val:.0f} OZ" if oz_val == int(oz_val) else f"{oz_val:.1f} OZ"
        log_fix(upc, original, size_str, f"LB→OZ: {lb_val} LB = {oz_val} OZ")
        return size_str

    # Convert GAL to OZ
    if size_str.strip().upper() == "GAL":
        size_str = f"{CONVERSION_TO_OZ['GAL']:.0f} OZ"
        log_fix(upc, original, size_str, f"GAL→OZ")
        return size_str

    # Handle ".50 OZ" → "0.5 OZ"
    dot_match = re.match(r'^\.(\d+)\s*OZ$', size_str)
    if dot_match:
        size_str = f"0.{dot_match.group(1)} OZ"

    # Handle bare number "11.6" → "11.6 OZ" (assume OZ)
    bare_match = re.match(r'^(\d+[\.\d]*)\s*$', size_str)
    if bare_match:
        size_str = f"{bare_match.group(1)} OZ"
        log_fix(upc, original, size_str, f"Bare number → assumed OZ")

    # Handle "12.00Z" → "12 OZ" (typo)
    typo_match = re.match(r'^(\d+[\.\d]*)0Z$', size_str)
    if typo_match:
        size_str = f"{typo_match.group(1)} OZ"
        log_fix(upc, original, size_str, f"Typo fix: 0Z → OZ")

    if original != size_str and not any(l["upc"] == upc for l in cleaning_log[-5:]):
        log_fix(upc, original, size_str, "Unit normalization")

    return size_str

products_clean["product_size_cleaned"] = products_clean.apply(
    lambda r: normalize_to_oz(r["product_size_cleaned"], r["upc"]), axis=1
)

# ── 4.4 Extract numeric OZ value ─────────────────────────────────────────────
def extract_oz_numeric(size_str: str) -> float | None:
    """Extract numeric OZ value from cleaned size string."""
    match = re.match(r'^([\d\.]+)\s*OZ$', str(size_str), re.IGNORECASE)
    if match:
        return float(match.group(1))
    return None

products_clean["size_oz"] = products_clean["product_size_cleaned"].apply(extract_oz_numeric)

# ── 4.5 Print Cleaning Results ────────────────────────────────────────────────
print_subheader("Cleaning Summary")

total_changed = len(cleaning_log)
still_unknown = (products_clean["product_size_cleaned"] == "UNKNOWN").sum()
has_oz = products_clean["size_oz"].notna().sum()

print_stat("Total rows fixed",     f"{total_changed}")
print_stat("Rows with valid OZ",   f"{has_oz:,} / {len(products_clean):,} ({has_oz/len(products_clean)*100:.1f}%)")
print_stat("Rows still UNKNOWN",   f"{still_unknown}")

print_subheader("Cleaning Log (samples)")
if cleaning_log:
    log_df = pd.DataFrame(cleaning_log)
    print_table(log_df, max_rows=25)

# Show remaining non-standard
remaining = products_clean[products_clean["size_oz"].isna()]
if len(remaining) > 0:
    print_subheader(f"Remaining Non-Standard Sizes ({len(remaining)} rows)")
    print_table(remaining[["upc", "product_description", "product_size_original",
                           "product_size_cleaned", "commodity"]])


# ==============================================================================
#  SECTION 5: Additional Data Quality Checks
# ==============================================================================
print_header("SECTION 5: Additional Data Quality Checks")

# ── 5.1 Transaction Outliers ─────────────────────────────────────────────────
print_subheader("Transaction Value Distribution")
for col in ["dollar_sales", "units"]:
    desc = transactions[col].describe()
    print(f"\n    {col}:")
    print_stat("Mean",   f"{desc['mean']:.2f}")
    print_stat("Median", f"{desc['50%']:.2f}")
    print_stat("Min",    f"{desc['min']:.2f}")
    print_stat("Max",    f"{desc['max']:.2f}")
    print_stat("Q1",     f"{desc['25%']:.2f}")
    print_stat("Q3",     f"{desc['75%']:.2f}")

# Negative sales/units check
neg_sales = (transactions["dollar_sales"] < 0).sum()
neg_units = (transactions["units"] < 0).sum()
zero_sales = (transactions["dollar_sales"] == 0).sum()
print_subheader("Anomalies")
print_stat("Negative dollar_sales", f"{neg_sales:,} ({neg_sales/len(transactions)*100:.2f}%)")
print_stat("Negative units",        f"{neg_units:,} ({neg_units/len(transactions)*100:.2f}%)")
print_stat("Zero dollar_sales",     f"{zero_sales:,} ({zero_sales/len(transactions)*100:.2f}%)")

# ── 5.2 Coupon Usage ─────────────────────────────────────────────────────────
print_subheader("Coupon Usage")
coupon_dist = transactions["coupon"].value_counts()
print_stat("No coupon (0)", f"{coupon_dist.get(0, 0):,} ({coupon_dist.get(0, 0)/len(transactions)*100:.1f}%)")
print_stat("With coupon (1)", f"{coupon_dist.get(1, 0):,} ({coupon_dist.get(1, 0)/len(transactions)*100:.1f}%)")

# ── 5.3 Time coverage ────────────────────────────────────────────────────────
print_subheader("Time Coverage")
print_stat("Week range", f"{transactions['week'].min()} to {transactions['week'].max()}")
print_stat("Day range",  f"{transactions['day'].min()} to {transactions['day'].max()}")
print_stat("Unique weeks", f"{transactions['week'].nunique()}")

# ── 5.4 Causal/Promo Distribution ────────────────────────────────────────────
print_subheader("Promotion Types (feature_desc)")
feat_dist = causal["feature_desc"].value_counts()
for val, cnt in feat_dist.items():
    print_stat(val, f"{cnt:,} ({cnt/len(causal)*100:.1f}%)")

print_subheader("Display Types (display_desc)")
disp_dist = causal["display_desc"].value_counts()
for val, cnt in disp_dist.items():
    print_stat(val, f"{cnt:,} ({cnt/len(causal)*100:.1f}%)")

# ── 5.5 Geography ────────────────────────────────────────────────────────────
print_subheader("Geography Distribution")
geo_dist = transactions["geography"].value_counts()
for val, cnt in geo_dist.items():
    print_stat(f"Geography {val}", f"{cnt:,} ({cnt/len(transactions)*100:.1f}%)")

# ── 5.6 Commodity Distribution ────────────────────────────────────────────────
print_subheader("Commodity Distribution (Products)")
com_dist = products_clean["commodity"].value_counts()
for val, cnt in com_dist.items():
    print_stat(val, f"{cnt:,} SKUs")

# Check commodity in transactions
txn_with_prod = transactions.merge(products_clean[["upc", "commodity"]], on="upc", how="left")
print_subheader("Commodity Distribution (Transactions)")
com_txn = txn_with_prod["commodity"].value_counts(dropna=False)
for val, cnt in com_txn.items():
    label = val if pd.notna(val) else "NO MATCH (upc not in products)"
    print_stat(label, f"{cnt:,} rows ({cnt/len(transactions)*100:.1f}%)")


# ==============================================================================
#  SECTION 6: Create Analysis-Ready Dataset
# ==============================================================================
# ── 6.0 Handle Anomalies (Updated) ───────────────────────────────────────────
print_subheader("Anomalies Handling")
# User Feedback: Keep negative sales (returns) to calculate true Net Sales
neg_rows = len(transactions[(transactions["dollar_sales"] < 0) | (transactions["units"] < 0)])
print_stat("Negative Sales/Units (Returns)", f"{neg_rows:,} rows (Kept for Net Sales calculation)")

# ── 6.1 Update products with cleaned size ────────────────────────────────────
products_final = products_clean[["upc", "product_description", "commodity",
                                  "brand", "product_size_original",
                                  "product_size_cleaned", "size_oz"]].copy()

# ── 6.2 Merge Transactions + Products ────────────────────────────────────────
print_subheader("Merging Transactions + Products")
txn_prod = transactions.merge(products_final, on="upc", how="left")
print_stat("Merged rows", f"{len(txn_prod):,}")
print_stat("Matched (has commodity)", f"{txn_prod['commodity'].notna().sum():,}")
print_stat("Unmatched", f"{txn_prod['commodity'].isna().sum():,}")

# ── 6.3 Merge with Causal/Promo ──────────────────────────────────────────────
print_subheader("Merging with Causal/Promo Data")
# Causal is keyed on (upc, store, week)
txn_prod_promo = txn_prod.merge(
    causal[["upc", "store", "week", "feature_desc", "display_desc"]],
    on=["upc", "store", "week"],
    how="left"
)

# Impute missing promo values as "Not on ..."
txn_prod_promo["feature_desc"] = txn_prod_promo["feature_desc"].fillna("Not on Feature")
txn_prod_promo["display_desc"] = txn_prod_promo["display_desc"].fillna("Not on Display")

print_stat("After promo merge", f"{len(txn_prod_promo):,}")
has_promo = txn_prod_promo["feature_desc"].notna().sum()
print_stat("With promo info", f"{has_promo:,} ({has_promo/len(txn_prod_promo)*100:.1f}%)")

# ── 6.4 Merge with Stores ────────────────────────────────────────────────────
print_subheader("Merging with Store Info")
analysis_df = txn_prod_promo.merge(stores, on="store", how="left")
print_stat("Final dataset rows", f"{len(analysis_df):,}")
print_stat("Final dataset cols", f"{len(analysis_df.columns)}")

# ── 6.5 Create derived columns ───────────────────────────────────────────────
print_subheader("Creating Derived Columns")

# Unit price
analysis_df["unit_price"] = np.where(
    analysis_df["units"] > 0,
    analysis_df["dollar_sales"] / analysis_df["units"],
    np.nan
)

# Gross profit (assumed 30% margin)
ASSUMED_MARGIN = 0.30
analysis_df["gross_profit"] = analysis_df["dollar_sales"] * ASSUMED_MARGIN

# Treatment flags for promo analysis
analysis_df["has_feature"] = (
    analysis_df["feature_desc"].notna() &
    (analysis_df["feature_desc"] != "Not on Feature")
).astype(int)

analysis_df["has_display"] = (
    analysis_df["display_desc"].notna() &
    (analysis_df["display_desc"] != "Not on Display")
).astype(int)

analysis_df["has_any_promo"] = (
    (analysis_df["has_feature"] == 1) |
    (analysis_df["has_display"] == 1) |
    (analysis_df["coupon"] == 1)
).astype(int)

print_stat("has_feature = 1", f"{analysis_df['has_feature'].sum():,} ({analysis_df['has_feature'].mean()*100:.1f}%)")
print_stat("has_display = 1", f"{analysis_df['has_display'].sum():,} ({analysis_df['has_display'].mean()*100:.1f}%)")
print_stat("coupon = 1",      f"{(analysis_df['coupon']==1).sum():,} ({analysis_df['coupon'].mean()*100:.1f}%)")
print_stat("has_any_promo = 1", f"{analysis_df['has_any_promo'].sum():,} ({analysis_df['has_any_promo'].mean()*100:.1f}%)")

print_subheader("Final Column List")
for col in analysis_df.columns:
    print_stat(col, analysis_df[col].dtype)


# ==============================================================================
#  SECTION 7: Export Clean Data & Report
# ==============================================================================
print_header("SECTION 7: Exporting Clean Data & Reports")

# ── 7.1 Clean Products ───────────────────────────────────────────────────────
products_path = os.path.join(CLEAN_DATA_DIR, "products_clean.csv")
products_final.to_csv(products_path, index=False)
print_stat("Clean products saved", products_path)

# ── 7.2 Analysis-ready dataset ───────────────────────────────────────────────
analysis_path = os.path.join(CLEAN_DATA_DIR, "analysis_ready.csv")
analysis_df.to_csv(analysis_path, index=False)
print_stat("Analysis dataset saved", analysis_path)
print_stat("File size", f"{os.path.getsize(analysis_path)/1024/1024:.1f} MB")

# ── 7.3 Cleaning Log ─────────────────────────────────────────────────────────
if cleaning_log:
    log_path = os.path.join(REPORT_DIR, "product_size_cleaning_log.csv")
    pd.DataFrame(cleaning_log).to_csv(log_path, index=False)
    print_stat("Cleaning log saved", log_path)

# ── 7.4 Summary Report ───────────────────────────────────────────────────────
report_path = os.path.join(REPORT_DIR, "data_cleaning_report.txt")
with open(report_path, "w", encoding="utf-8") as f:
    f.write("=" * 80 + "\n")
    f.write("  DATA CLEANING REPORT\n")
    f.write(f"  Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    f.write("=" * 80 + "\n\n")

    f.write("1. RAW DATA SUMMARY\n")
    for name, df in datasets.items():
        f.write(f"   {name}: {df.shape[0]:,} rows × {df.shape[1]} cols\n")

    f.write(f"\n2. PRODUCT SIZE CLEANING\n")
    f.write(f"   Total rows fixed: {total_changed}\n")
    f.write(f"   Valid OZ values:  {has_oz:,} / {len(products_clean):,}\n")
    f.write(f"   Still unknown:    {still_unknown}\n")

    f.write(f"\n3. UPC INTEGRITY\n")
    f.write(f"   Transaction UPCs not in Products: {len(txn_not_in_prod):,}\n")
    f.write(f"   Causal UPCs not in Products:      {len(causal_not_in_prod):,}\n")

    f.write(f"\n4. ANALYSIS DATASET\n")
    f.write(f"   Rows:    {len(analysis_df):,}\n")
    f.write(f"   Columns: {len(analysis_df.columns)}\n")
    f.write(f"   Promo coverage: {has_promo:,} rows ({has_promo/len(analysis_df)*100:.1f}%)\n")

    f.write(f"\n5. ASSUMPTIONS\n")
    f.write(f"   Gross margin: {ASSUMED_MARGIN*100:.0f}%\n")
    f.write(f"   FL OZ treated as OZ\n")
    f.write(f"   LB → OZ (1 LB = 16 OZ)\n")

print_stat("Report saved", report_path)


# ==============================================================================
#  DONE
# ==============================================================================
print_header("DATA CLEANING COMPLETE ✓")
print(f"""
  Next Steps:
  → Run step1_promo_incrementality.py  (Day 1: Causal Analysis)
  → Run step2_promo_decay_timing.py    (Day 2: Event Study)

  Output Directory: {OUTPUT_DIR}/
  ├── clean_data/
  │   ├── products_clean.csv
  │   └── analysis_ready.csv
  └── reports/
      ├── data_cleaning_report.txt
      └── product_size_cleaning_log.csv
""")
