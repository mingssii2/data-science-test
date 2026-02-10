import pandas as pd
import os
import sys

# Force utf-8 for stdout if needed, though we will write to file
if sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except:
        pass

data_dir = 'd:/CPF_Test/data_science/data'
output_file = 'd:/CPF_Test/data_science/tools/data_summary.txt'

files = [
    'dh_causal_lookup.csv',
    'dh_product_lookup.csv',
    'dh_store_lookup.csv',
    'dh_transactions.csv'
]

def analyzeable_output(text, f_out):
    print(text)
    f_out.write(text + '\n')

def analyze_file(filename, f_out):
    filepath = os.path.join(data_dir, filename)
    header = f"--- Analyzing {filename} ---"
    analyzeable_output(header, f_out)
    
    try:
        # Read a sample for quick analysis, but for info we need structure
        # Let's read first 1000 rows to infer schema if file is huge, but 'info' needs real dtypes. 
        # pd.read_csv reads whole file by default. 
        # transactions is 268MB, which is fine.
        
        # Use iterator for transactions to avoid memory spike if it was larger, but 268MB is small.
        df = pd.read_csv(filepath)
        
        analyzeable_output(f"Shape: {df.shape}", f_out)
        analyzeable_output("\nColumns and Types:", f_out)
        analyzeable_output(str(df.dtypes), f_out)
        
        analyzeable_output("\nMissing Values:", f_out)
        analyzeable_output(str(df.isnull().sum()), f_out)
        
        analyzeable_output("\nSample Data (First 3 rows):", f_out)
        analyzeable_output(str(df.head(3)), f_out)
        
        analyzeable_output("\nUnique Values (for object/low cardinality cols):", f_out)
        for col in df.columns:
            if df[col].dtype == 'object' or df[col].nunique() < 20:
                analyzeable_output(f"{col}: {df[col].nunique()} unique values", f_out)
                if df[col].nunique() < 10:
                    analyzeable_output(f"  Values: {df[col].unique()}", f_out)
        
        analyzeable_output("\n" + "="*50 + "\n", f_out)
        
    except Exception as e:
        analyzeable_output(f"Error reading {filename}: {e}", f_out)

if __name__ == "__main__":
    with open(output_file, 'w', encoding='utf-8') as f_out:
        for file in files:
            analyze_file(file, f_out)
    print(f"Analysis written to {output_file}")
