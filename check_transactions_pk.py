import pandas as pd
try:
    file_path = r'd:\CPF_Test\data_science\data\dh_transactions.csv'
    df = pd.read_csv(file_path, usecols=['store', 'basket', 'upc', 'household', 'week'])
    total_rows = len(df)
    unique_basket = df['basket'].nunique()
    unique_basket_upc = df.groupby(['basket', 'upc']).ngroups
    unique_store_basket_upc = df.groupby(['store', 'basket', 'upc']).ngroups

    with open(r'd:\CPF_Test\data_science\transaction_keys.txt', 'w') as f:
        f.write(f"Total Rows: {total_rows}\n")
        f.write(f"Unique Basket: {unique_basket}\n")
        f.write(f"Unique Basket+UPC: {unique_basket_upc}\n")
        f.write(f"Unique Store+Basket+UPC: {unique_store_basket_upc}\n")
        f.write(f"Is Basket+UPC Unique? {total_rows == unique_basket_upc}\n")
        f.write(f"Is Store+Basket+UPC Unique? {total_rows == unique_store_basket_upc}\n")
    print("Execution complete.")
except Exception as e:
    print(f"Error: {e}")
