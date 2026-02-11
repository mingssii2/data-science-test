import pandas as pd
import numpy as np

def check_completeness(df: pd.DataFrame) -> pd.DataFrame:
    """
    Check for missing values in a DataFrame.
    Returns a DataFrame with column name, missing count, and missing percentage.
    """
    missing = df.isnull().sum()
    total = len(df)
    result = pd.DataFrame({
        'column': missing.index,
        'missing_count': missing.values,
        'missing_pct': (missing.values / total) * 100
    })
    return result[result['missing_count'] > 0].sort_values('missing_count', ascending=False)

def check_uniqueness(df: pd.DataFrame, key_cols: list) -> dict:
    """
    Check for duplicate rows based on key columns.
    Returns a dictionary with duplicate count and rate.
    """
    duplicates = df.duplicated(subset=key_cols, keep=False)
    dup_count = duplicates.sum()
    total = len(df)
    return {
        'total_rows': total,
        'duplicate_count': dup_count,
        'duplicate_rate_pct': (dup_count / total) * 100 if total > 0 else 0,
        'is_unique': dup_count == 0
    }

def check_validity_range(df: pd.DataFrame, col: str, min_val=None, max_val=None) -> dict:
    """
    Check if numeric column values are within a specified valid range.
    """
    if col not in df.columns:
        return {'error': f"Column '{col}' not found"}
    
    violations = 0
    if min_val is not None:
        violations += (df[col] < min_val).sum()
    if max_val is not None:
        violations += (df[col] > max_val).sum()
        
    total = len(df)
    return {
        'column': col,
        'violations_count': violations,
        'violations_pct': (violations / total) * 100 if total > 0 else 0,
        'is_valid': violations == 0
    }

def check_validity_set(df: pd.DataFrame, col: str, valid_set: set) -> dict:
    """
    Check if column values belong to a valid set of values.
    """
    if col not in df.columns:
        return {'error': f"Column '{col}' not found"}
    
    # Handle NaN separately if needed, here we treat them as invalid unless in valid_set
    invalid_mask = ~df[col].isin(valid_set)
    violations = invalid_mask.sum()
    total = len(df)
    
    return {
        'column': col,
        'violations_count': violations,
        'violations_pct': (violations / total) * 100 if total > 0 else 0,
        'is_valid': violations == 0,
        'invalid_examples': df[col][invalid_mask].unique()[:5].tolist()
    }

def check_referential_integrity(df_left: pd.DataFrame, df_right: pd.DataFrame, left_on: str, right_on: str) -> dict:
    """
    Check what percentage of keys in df_left exist in df_right.
    """
    left_keys = df_left[left_on].unique()
    right_keys = set(df_right[right_on].unique())
    
    missing_keys = [k for k in left_keys if k not in right_keys]
    match_count = len(left_keys) - len(missing_keys)
    
    return {
        'total_keys_left': len(left_keys),
        'matched_keys': match_count,
        'missing_keys_count': len(missing_keys),
        'coverage_pct': (match_count / len(left_keys)) * 100 if len(left_keys) > 0 else 0,
        'missing_examples': missing_keys[:5]
    }

def run_row_coverage(df_tx: pd.DataFrame, df_master: pd.DataFrame, left_on: str, right_on: str) -> dict:
    """
    Check coverage at ROW level (e.g., % of transactions that have a matching product).
    """
    merged = df_tx[[left_on]].merge(df_master[[right_on]], left_on=left_on, right_on=right_on, how='left', indicator=True)
    unmatched_count = (merged['_merge'] == 'left_only').sum()
    total = len(df_tx)
    
    return {
        'total_rows': total,
        'unmatched_rows': unmatched_count,
        'coverage_pct': ((total - unmatched_count) / total) * 100 if total > 0 else 0
    }
