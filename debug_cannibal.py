
import pandas as pd
import os
import sys

RESULTS_DIR_STEP2 = "output/results"
file_path = os.path.join(RESULTS_DIR_STEP2, "cannibalization_summary.csv")

print(f"DEBUG: Attempting to load {file_path}")
if not os.path.exists(file_path):
    print("DEBUG: File does not exist!")
    sys.exit(1)

try:
    df = pd.read_csv(file_path, encoding='utf-8-sig')
    print(f"DEBUG: Columns found: {list(df.columns)}")
    print(f"DEBUG: Checking for 'Commodity'...")
    if "Commodity" in df.columns:
        print("DEBUG: 'Commodity' found.")
        print("DEBUG: Setting index...")
        df.set_index("Commodity", inplace=True)
        print("DEBUG: Success.")
    else:
        print("DEBUG: 'Commodity' NOT found.")
        print(f"DEBUG: Columns Repr: {repr(df.columns)}")
except Exception as e:
    print(f"DEBUG: Exception: {e}")
    import traceback
    traceback.print_exc()
