import json
import os
import sys

import numpy as np
import pandas as pd

# Import from zsce - these are required dependencies
_current_dir = os.path.dirname(os.path.abspath(__file__))
_project_root = os.path.dirname(os.path.dirname(_current_dir))
_zsce_path = os.path.join(_project_root, 'zsce')
if _zsce_path not in sys.path:
    sys.path.insert(0, _zsce_path)

from cross_db_benchmark.benchmark_tools.column_types import Datatype


class CustomEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, np.integer):
            return int(obj)
        elif isinstance(obj, np.floating):
            return float(obj)
        elif isinstance(obj, np.ndarray):
            return obj.tolist()
        elif isinstance(obj, Datatype):
            return str(obj)
        elif isinstance(obj, pd._libs.missing.NAType):
            return None
        else:
            return super(CustomEncoder, self).default(obj)


def column_stats(column, columntype, categorical_threshold=10000):
    """
    Default method for encoding the datasets

    Args:
    column is pandas.core.series.Seires
    """
    nan_ratio = sum(column.isna()) / len(column)
    stats = dict(nan_ratio=nan_ratio)
    if column.dtype == object:

        if len(column.unique()) > categorical_threshold:
            stats.update(dict(datatype=Datatype.MISC))

        else:
            vals_sorted_by_occurence = list(column.value_counts().index)
            stats.update(dict(
                datatype=Datatype.CATEGORICAL,
                unique_vals=vals_sorted_by_occurence,
                num_unique=len(column.unique())
            ))

    else:

        percentiles = list(column.quantile(q=[0.1 * i for i in range(11)]))

        stats.update(dict(
            max=column.max(),
            min=column.min(),
            mean=column.mean(),
            num_unique=len(column.unique()),
            percentiles=percentiles,
        ))

        if columntype == 'char':
            stats.update(dict(datatype=Datatype.STRING_FLOAT))
        else:
            if column.dtype == int:
                stats.update(dict(datatype=Datatype.INT))

            else:
                stats.update(dict(datatype=Datatype.FLOAT))

    return stats


def generate_stats(data_dir, dataset, force=True):
    column_stats_path = os.path.join(data_dir, 'column_statistics.json')
    if os.path.exists(column_stats_path) and not force:
        print("  Column stats already created")
        return

    # Load column_type.json
    column_type_file = os.path.join(data_dir, 'column_type.json')
    if not os.path.exists(column_type_file):
        print(f"  column types not extracted, {column_type_file} does not exist.")
        exit()

    with open(column_type_file) as f:
        column_type = json.load(f)

    # Load schema.json if it exists, otherwise create a dummy schema object
    schema_file = os.path.join(data_dir, 'schema.json')
    if os.path.exists(schema_file):
        with open(schema_file) as f:
            schema = json.load(f)
        # Convert to namespace-like object for compatibility
        class Schema:
            def __init__(self, schema_dict):
                self.tables = list(column_type.keys())
                # Default CSV kwargs
                self.csv_kwargs = {'sep': '|', 'na_values': '\\N', 'skipinitialspace': True}
        schema = Schema(schema)
    else:
        class Schema:
            def __init__(self):
                self.tables = list(column_type.keys())
                self.csv_kwargs = {'sep': '|', 'na_values': '\\N', 'skipinitialspace': True}
        schema = Schema()

    tables = {}
    for table, columns in column_type.items():
        tables[table] = columns.keys()

    type_mapping = {
        'char': 'str',
        'int': 'Int64',
        'float': 'float',
        'date': 'str'
    }

    def get_dtypes_for_table(table, column_type):
        return {col: type_mapping.get(col_type, 'str') for col, col_type in column_type[table].items()}

    joint_column_stats = dict()
    all_files = os.listdir(data_dir)
    all_files = [f for f in all_files if f.endswith('.csv')]

    for t in schema.tables:
        print(f"  Generating statistics for {t}")
        column_stats_table = dict()
        dtype_mapping = get_dtypes_for_table(t, column_type)
        df_table_list = []

        for f in all_files:
            if f.startswith(t + '.') or f == f'{t}.csv':
                print(f"    Processing file {f}")
                try:
                    table_dir = os.path.join(data_dir, f)
                    # Get column names from the first row if no header
                    with open(table_dir, 'r') as file:
                        first_line = file.readline().strip()
                        # Check if it looks like a header (contains letters and doesn't look like data)
                        if any(c.isalpha() for c in first_line.split(',')[0]):
                            has_header = True
                        else:
                            has_header = False

                    if has_header:
                        df_table = pd.read_csv(table_dir, dtype=dtype_mapping)
                    else:
                        df_table = pd.read_csv(table_dir, names=list(tables[t]), dtype=dtype_mapping,
                                             **vars(schema.csv_kwargs))
                    df_table_list.append(df_table)
                except Exception as e:
                    print(f"    Error processing file {f}: {e}")
                    continue

        if df_table_list:
            df_table = pd.concat(df_table_list, ignore_index=True)

            for column in df_table.columns:
                if column in column_type[t]:
                    column_stats_table[column] = column_stats(df_table[column],
                                                            columntype=column_type[t][column])

            joint_column_stats[t] = column_stats_table

    with open(column_stats_path, 'w') as outfile:
        json.dump(joint_column_stats, outfile, cls=CustomEncoder, indent=2)

    print(f"  Column statistics saved to: {column_stats_path}")


def generate_string_stats(data_dir, dataset, force=True, max_sample_vals=100000, min_str_occ=0.01,
                          verbose=False):
    column_type_file = os.path.join(data_dir, 'column_type.json')
    if not os.path.exists(column_type_file):
        print(f"  column types not extracted, {column_type_file} does not exist.")
        exit()

    with open(column_type_file) as f:
        column_type = json.load(f)

    # Load column statistics
    column_stats_file = os.path.join(data_dir, 'column_statistics.json')
    if not os.path.exists(column_stats_file):
        print(f"  column statistics not generated yet, {column_stats_file} does not exist.")
        exit()

    with open(column_stats_file) as f:
        column_stats_data = json.load(f)

    string_stats_path = os.path.join(data_dir, 'string_statistics.json')
    if os.path.exists(string_stats_path) and not force:
        print("  String stats already created")
        return

    type_mapping = {
        'char': 'str',
        'int': 'Int64',
        'float': 'float',
        'date': 'str'
    }

    def get_dtypes_for_table(table, column_type):
        return {col: type_mapping.get(col_type, 'str') for col, col_type in column_type[table].items()}

    cols_with_freq_words = 0
    string_stats = dict()

    all_files = os.listdir(data_dir)
    all_files = [f for f in all_files if f.endswith('.csv')]

    for table, cols in column_stats_data.items():
        string_stats[table] = dict()
        dtype_mapping = get_dtypes_for_table(table, column_type)

        df_table_list = []
        for f in all_files:
            if f.startswith(table + '.') or f == f'{table}.csv':
                try:
                    table_dir = os.path.join(data_dir, f)
                    df_table = pd.read_csv(table_dir, dtype=dtype_mapping)
                    df_table_list.append(df_table)
                except Exception as e:
                    if verbose:
                        print(f"    Error processing file {f}: {e}")
                    continue

        if not df_table_list:
            continue

        df_table = pd.concat(df_table_list, ignore_index=True)

        for col in cols:
            col_type = column_type[table][col]
            if col_type == 'char':
                if 'unique_vals' in column_stats_data[table][col] and len(
                        column_stats_data[table][col]['unique_vals']) < max_sample_vals:
                    string_stats[table][col] = column_stats_data[table][col]['unique_vals']
                else:
                    val_counts = df_table[col].value_counts(normalize=True)
                    min_rel_occ = max(min_str_occ, 100 / len(df_table[col]))
                    filtered_vals = [val for val, occ in val_counts.items() if occ >= min_rel_occ]
                    max_sample_vals = min(max_sample_vals, len(filtered_vals))

                    if max_sample_vals > 0 and max_sample_vals <= len(val_counts):
                        string_stats[table][col] = list(val_counts[:max_sample_vals].index)
                    else:
                        string_stats[table][col] = []

                if string_stats[table][col]:
                    cols_with_freq_words += 1
                    if verbose:
                        print(f"      Found column {col} with {len(string_stats[table][col])} frequent vals in table {table}")

    with open(string_stats_path, 'w') as outfile:
        json.dump(string_stats, outfile, indent=2)

    print(f"  Generated statistics for {cols_with_freq_words} columns with frequent string values")
    print(f"  String statistics saved to: {string_stats_path}")
