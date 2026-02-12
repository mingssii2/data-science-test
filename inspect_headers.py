
import pandas as pd
import os

data_dir = r"d:\CPF_Test\data_science\data"
files = [
    "dh_causal_lookup.csv",
    "dh_product_lookup.csv",
    "dh_store_lookup.csv",
    "dh_transactions.csv"
]

output_file = r"d:\CPF_Test\data_science\headers_output.txt"

with open(output_file, "w") as f:
    for file in files:
        file_path = os.path.join(data_dir, file)
        try:
            df = pd.read_csv(file_path, nrows=1)
            f.write(f"File: {file}\n")
            f.write(f"Columns: {list(df.columns)}\n")
            f.write("-" * 20 + "\n")
        except Exception as e:
            f.write(f"Error reading {file}: {e}\n")
