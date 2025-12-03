# Query Generation Script

This directory contains a self-contained query generation pipeline that works directly with a PostgreSQL database.

## Overview

The main script `query_generation.py` automates the entire workflow:

1. **Dump database schema** - Extracts the schema from PostgreSQL using pg_dump
2. **Export data to CSV** - Dumps all tables to individual CSV files
3. **Generate column statistics** - Creates column_type.json, column_statistics.json, and string_statistics.json
4. **Generate random queries** - Creates SQL workload files with random queries

## Files

- `query_generation.py` - Main orchestration script
- `get_column_type_for_databases.py` - Extracts column types from schema (adapted from src/preprocessing/)
- `generate_column_string_stats.py` - Generates column and string statistics (adapted from src/preprocessing/)
- `generate_zsce_queries.py` - Generates random query workloads (adapted from zsce/)

## Requirements

- Python 3.6+
- psycopg2 (PostgreSQL adapter for Python)
- pandas
- numpy
- pg_dump (PostgreSQL client tools)
- All ZSCE dependencies (see zsce/cross_db_benchmark/)

## Usage

```bash
cd query_generation

python query_generation.py \
    --host localhost \
    --port 15432 \
    --user neurdb \
    --database imdb_ori \
    --output_dir ./generated_data \
    --workload_dir ./generated_workloads \
    --overwrite
```

### Parameters

- `--host` - PostgreSQL host (default: localhost)
- `--port` - PostgreSQL port (default: 5432)
- `--user` - PostgreSQL user (default: neurdb)
- `--password` - PostgreSQL password (optional, will use PGPASSWORD or .pgpass)
- `--database` - Database name (default: imdb_ori)
- `--dataset_name` - Dataset name for output files (default: imdb_ori)
- `--output_dir` - Directory for dataset files (default: ./generated_data)
- `--workload_dir` - Directory for workload files (default: ./generated_workloads)
- `--overwrite` - Overwrite existing files

## Schema Dumping

The script first attempts to use `pg_dump` to extract the database schema. If `pg_dump` fails (e.g., due to version mismatch, missing binary, or permission issues), the script automatically falls back to a Python-based method that queries the database's `information_schema` directly using psycopg2.

The fallback method:
- Connects to the database and queries `information_schema.tables`
- For each table, queries `information_schema.columns` for column definitions
- Retrieves primary keys from `information_schema.table_constraints`
- Retrieves foreign keys from `information_schema` tables
- Generates standard CREATE TABLE statements with proper quoting

Both methods produce the same output format, so the rest of the pipeline works identically regardless of which method is used.

## Example Output Structure

```
generated_data/
└── imdb_ori/
    ├── schema_sql/
    │   └── postgres.sql
    ├── aka_name.csv
    ├── aka_title.csv
    ├── cast_info.csv
    ├── ... (all table CSVs)
    ├── column_type.json
    ├── column_statistics.json
    └── string_statistics.json

generated_workloads/
└── imdb_ori/
    ├── workload_100k_s1_group_order_by.sql
    ├── workload_100k_s1_group_order_by_complex.sql
    └── workload_100k_s1_group_order_by_more_complex.sql
```

## Environment Setup

Make sure the zsce module is accessible. From the repository root:

```bash
export PYTHONPATH="$PYTHONPATH:$(pwd)/zsce"
```

Or run the script from the repository root:

```bash
python query_generation/query_generation.py [options]
```

## Notes

- The script assumes the database user has SELECT privileges on all tables
- CSV files are exported using PostgreSQL's COPY command
- Schema is dumped using pg_dump
- The script creates directories as needed
- The `overwrite` flag controls whether to regenerate statistics and queries
