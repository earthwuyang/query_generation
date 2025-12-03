#!/usr/bin/env python3
"""
Self-contained query generation script that works directly with a PostgreSQL database.
Dumps schema, exports data to CSV, generates statistics, and creates random queries.
"""

import os
import sys
import argparse
import subprocess
import psycopg2
from psycopg2 import sql
import psycopg2.extras

# Add current directory to path to import local modules
# Also add zsce to path for dependencies
_current_dir = os.path.dirname(os.path.abspath(__file__))
_project_root = os.path.dirname(_current_dir)
_zsce_path = os.path.join(_project_root, 'zsce')
if _zsce_path not in sys.path:
    sys.path.insert(0, _zsce_path)

if _current_dir not in sys.path:
    sys.path.insert(0, _current_dir)


def dump_schema_fallback(db_config, output_dir, dataset_name):
    """Fallback method to dump schema using psycopg2 directly"""
    print("  Using fallback method (pg_dump failed, using direct queries)...")

    schema_sql_dir = os.path.join(output_dir, dataset_name, 'schema_sql')
    os.makedirs(schema_sql_dir, exist_ok=True)
    schema_file = os.path.join(schema_sql_dir, 'postgres.sql')

    conn = psycopg2.connect(**db_config)
    cursor = conn.cursor()

    # Get all tables
    cursor.execute("""
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = 'public'
        AND table_type = 'BASE TABLE'
        ORDER BY table_name
    """)
    tables = cursor.fetchall()

    schema_parts = []

    for table_row in tables:
        table_name = table_row[0]

        # Get columns for this table
        cursor.execute("""
            SELECT column_name, data_type, is_nullable, column_default
            FROM information_schema.columns
            WHERE table_schema = 'public'
            AND table_name = %s
            ORDER BY ordinal_position
        """, (table_name,))

        columns = cursor.fetchall()
        column_defs = []

        for col in columns:
            col_name, data_type, is_nullable, column_default = col
            col_def = f'  "{col_name}" {data_type}'

            if column_default:
                col_def += f' DEFAULT {column_default}'

            if is_nullable == 'NO':
                col_def += ' NOT NULL'

            column_defs.append(col_def)

        # Get primary keys
        cursor.execute("""
            SELECT k.column_name
            FROM information_schema.table_constraints t
            JOIN information_schema.key_column_usage k
                USING (constraint_name, table_schema, table_name)
            WHERE t.constraint_type = 'PRIMARY KEY'
            AND t.table_schema = 'public'
            AND t.table_name = %s
            ORDER BY k.ordinal_position
        """, (table_name,))

        pk_columns = [row[0] for row in cursor.fetchall()]
        if pk_columns:
            pk_def = f', PRIMARY KEY ({" ,".join([f"\"{col}\"" for col in pk_columns])})'
        else:
            pk_def = ''

        # Get foreign keys
        cursor.execute("""
            SELECT
                kcu.column_name,
                ccu.table_name AS foreign_table_name,
                ccu.column_name AS foreign_column_name
            FROM information_schema.table_constraints AS tc
            JOIN information_schema.key_column_usage AS kcu
                ON tc.constraint_name = kcu.constraint_name
            JOIN information_schema.constraint_column_usage AS ccu
                ON tc.constraint_name = ccu.constraint_name
            WHERE tc.constraint_type = 'FOREIGN KEY'
            AND tc.table_schema = 'public'
            AND tc.table_name = %s
        """, (table_name,))

        fk_defs = []
        for fk_row in cursor.fetchall():
            col_name, foreign_table, foreign_column = fk_row
            fk_defs.append(f'  FOREIGN KEY ("{col_name}") REFERENCES "{foreign_table}"("{foreign_column}")')

        # Build CREATE TABLE statement
        create_table = f'CREATE TABLE "{table_name}" (\n'
        create_table += ',\n'.join(column_defs)
        if pk_def:
            create_table += pk_def
        if fk_defs:
            create_table += ',\n' + ',\n'.join(fk_defs)
        create_table += '\n);\n\n'

        schema_parts.append(create_table)

    # Write schema to file
    with open(schema_file, 'w') as f:
        f.write(''.join(schema_parts))

    cursor.close()
    conn.close()

    print(f"  Schema dumped to: {schema_file}")
    return schema_file


def dump_schema(db_config, output_dir, dataset_name):
    """Dump PostgreSQL schema to postgres.sql file"""
    print(f"Dumping schema for database: {db_config['database']}")

    schema_sql_dir = os.path.join(output_dir, dataset_name, 'schema_sql')
    os.makedirs(schema_sql_dir, exist_ok=True)

    schema_file = os.path.join(schema_sql_dir, 'postgres.sql')

    # Use pg_dump to dump the schema
    cmd = [
        'pg_dump',
        '-h', db_config['host'],
        '-p', str(db_config['port']),
        '-U', db_config['user'],
        '-d', db_config['database'],
        '--schema-only',
        '--no-owner',
        '--no-privileges',
        '-f', schema_file
    ]

    # Set PGPASSWORD environment variable to avoid password prompt
    env = os.environ.copy()
    if 'password' in db_config:
        env['PGPASSWORD'] = db_config['password']

    try:
        result = subprocess.run(cmd, env=env, capture_output=True, text=True, check=True)
        print(f"Schema dumped to: {schema_file}")
        return schema_file
    except subprocess.CalledProcessError as e:
        print(f"Error dumping schema: {e}")
        print(f"stderr: {e.stderr}")
        print("Attempting fallback method...")
        return dump_schema_fallback(db_config, output_dir, dataset_name)


def get_table_list(db_config):
    """Get list of all tables in the database"""
    conn = psycopg2.connect(**db_config)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = 'public'
        AND table_type = 'BASE TABLE'
        ORDER BY table_name
    """)

    tables = [row[0] for row in cursor.fetchall()]
    cursor.close()
    conn.close()

    return tables


def dump_table_to_csv(db_config, table_name, output_dir, dataset_name):
    """Dump a single table to CSV file"""
    csv_file = os.path.join(output_dir, dataset_name, f'{table_name}.csv')

    conn = psycopg2.connect(**db_config)
    cursor = conn.cursor()

    # Copy table data to CSV
    with open(csv_file, 'w') as f:
        cursor.copy_expert(
            sql.SQL("COPY {} TO STDOUT WITH CSV HEADER").format(sql.Identifier(table_name)),
            f
        )

    cursor.close()
    conn.close()

    print(f"  Dumped {table_name} to {csv_file}")
    return csv_file


def dump_all_tables_to_csv(db_config, output_dir, dataset_name):
    """Dump all tables to CSV files"""
    print(f"Dumping all tables to CSV files...")

    dataset_dir = os.path.join(output_dir, dataset_name)
    os.makedirs(dataset_dir, exist_ok=True)

    tables = get_table_list(db_config)
    print(f"Found {len(tables)} tables: {', '.join(tables)}")

    for table_name in tables:
        dump_table_to_csv(db_config, table_name, output_dir, dataset_name)


def generate_column_types(schema_file, output_dir, dataset_name):
    """Generate column types from schema file"""
    print("Generating column types...")

    # Import the local get_column_type module
    from get_column_type_for_databases import get_column_type

    with open(schema_file, 'r') as f:
        table_defs = f.read()

    columns_type = get_column_type(table_defs)

    # Save to dataset directory
    dataset_dir = os.path.join(output_dir, dataset_name)
    column_type_file = os.path.join(dataset_dir, 'column_type.json')

    import json
    with open(column_type_file, 'w') as f:
        json.dump(columns_type, f, indent=2)

    print(f"Column types saved to: {column_type_file}")


def generate_column_stats(output_dir, dataset_name, overwrite=False):
    """Generate column statistics and string statistics"""
    print("Generating column statistics...")

    data_dir = os.path.join(output_dir, dataset_name)

    # Import and run the stats generation
    from generate_column_string_stats import generate_stats, generate_string_stats

    generate_stats(data_dir, dataset_name, force=overwrite)
    generate_string_stats(data_dir, dataset_name, force=overwrite)


def generate_queries(output_dir, dataset_name, workload_dir, overwrite=False):
    """Generate random queries/workloads"""
    print("Generating queries...")

    # Import and run workload generation
    from generate_zsce_queries import workload_defs, workload_gen

    # Create workload directory
    os.makedirs(workload_dir, exist_ok=True)

    for workload_name, workload_args in workload_defs.items():
        print(f"  Generating workload: {workload_name}")
        workload_path = os.path.join(workload_dir, dataset_name, f'{workload_name}.sql')
        os.makedirs(os.path.dirname(workload_path), exist_ok=True)

        workload_gen((dataset_name, workload_path, workload_args, overwrite))
        print(f"    Saved to: {workload_path}")


def main():
    parser = argparse.ArgumentParser(description='Generate queries from PostgreSQL database')
    parser.add_argument('--host', type=str, default='localhost', help='PostgreSQL host')
    parser.add_argument('--port', type=int, default=5432, help='PostgreSQL port')
    parser.add_argument('--user', type=str, default='neurdb', help='PostgreSQL user')
    parser.add_argument('--password', type=str, default=None, help='PostgreSQL password')
    parser.add_argument('--database', type=str, default='imdb_ori', help='Database name')
    parser.add_argument('--dataset_name', type=str, default='imdb_ori', help='Dataset name for output files')
    parser.add_argument('--output_dir', type=str, default='./generated_data', help='Output directory for dataset files')
    parser.add_argument('--workload_dir', type=str, default='./generated_workloads', help='Output directory for workload files')
    parser.add_argument('--overwrite', action='store_true', help='Overwrite existing files')

    args = parser.parse_args()

    # Database configuration
    db_config = {
        'host': args.host,
        'port': args.port,
        'user': args.user,
        'database': args.database
    }
    if args.password:
        db_config['password'] = args.password

    print("=" * 80)
    print("Query Generation Pipeline")
    print("=" * 80)
    print(f"Database: {args.database}")
    print(f"Host: {args.host}:{args.port}")
    print(f"User: {args.user}")
    print(f"Output Directory: {args.output_dir}")
    print(f"Workload Directory: {args.workload_dir}")
    print("=" * 80)

    # Step 1: Dump schema
    print("\n[Step 1/4] Dumping schema...")
    schema_file = dump_schema(db_config, args.output_dir, args.dataset_name)

    # Step 2: Dump data to CSV
    print("\n[Step 2/4] Dumping tables to CSV...")
    dump_all_tables_to_csv(db_config, args.output_dir, args.dataset_name)

    # Step 3: Generate column types
    print("\n[Step 3/4] Generating column types and statistics...")
    generate_column_types(schema_file, args.output_dir, args.dataset_name)
    generate_column_stats(args.output_dir, args.dataset_name, args.overwrite)

    # Step 4: Generate queries
    print("\n[Step 4/4] Generating queries...")
    generate_queries(args.output_dir, args.dataset_name, args.workload_dir, args.overwrite)

    print("\n" + "=" * 80)
    print("Query generation completed successfully!")
    print("=" * 80)


if __name__ == '__main__':
    main()
