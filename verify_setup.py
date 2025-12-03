#!/usr/bin/env python3
"""
Verification script to ensure the query generation setup is working correctly.
Tests imports and basic functionality without connecting to a database.
"""

import sys
import os

def test_imports():
    """Test that all required modules can be imported"""
    print("Testing imports...")

    # Add zsce to path first
    current_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.dirname(current_dir)
    zsce_path = os.path.join(project_root, 'zsce')
    if zsce_path not in sys.path:
        sys.path.insert(0, zsce_path)

    try:
        import get_column_type_for_databases
        print("✓ get_column_type_for_databases")
    except Exception as e:
        print(f"✗ get_column_type_for_databases: {e}")
        return False

    try:
        import generate_column_string_stats
        print("✓ generate_column_string_stats")
    except Exception as e:
        print(f"✗ generate_column_string_stats: {e}")
        return False

    try:
        import generate_zsce_queries
        print("✓ generate_zsce_queries")
    except Exception as e:
        print(f"✗ generate_zsce_queries: {e}")
        return False

    try:
        # Test zsce dependencies
        from cross_db_benchmark.benchmark_tools.column_types import Datatype
        from cross_db_benchmark.benchmark_tools.generate_workload import generate_workload
        print("✓ cross_db_benchmark dependencies")
    except Exception as e:
        print(f"✗ cross_db_benchmark dependencies: {e}")
        return False

    return True


def test_functionality():
    """Test basic functionality of the modules"""
    print("\nTesting basic functionality...")

    # Test get_column_type
    try:
        from get_column_type_for_databases import get_column_type

        # Simple test schema
        test_schema = """
CREATE TABLE test_table (
    id integer PRIMARY KEY,
    name varchar(255),
    age integer,
    salary decimal(10,2)
);
"""
        result = get_column_type(test_schema)
        assert 'test_table' in result
        assert result['test_table']['name'] == 'char'
        assert result['test_table']['age'] == 'int'
        print("✓ get_column_type function works correctly")
    except Exception as e:
        print(f"✗ get_column_type test failed: {e}")
        return False

    return True


def test_query_generation_help():
    """Test that query_generation.py can show help"""
    print("\nTesting query_generation.py...")

    import subprocess

    result = subprocess.run(
        [sys.executable, 'query_generation.py', '--help'],
        capture_output=True,
        text=True
    )

    if result.returncode == 0:
        print("✓ query_generation.py --help works")
        return True
    else:
        print(f"✗ query_generation.py --help failed: {result.stderr}")
        return False


def main():
    print("=" * 80)
    print("Query Generation Setup Verification")
    print("=" * 80)
    print()

    all_passed = True

    # Test imports
    if not test_imports():
        all_passed = False

    # Test functionality
    if not test_functionality():
        all_passed = False

    # Test query generation script
    if not test_query_generation_help():
        all_passed = False

    print()
    print("=" * 80)
    if all_passed:
        print("✓ All tests passed! Setup is working correctly.")
        print()
        print("To use the query generation script:")
        print("  python query_generation.py --help")
        print()
        print("Example usage:")
        print("  python query_generation.py \\")
        print("    --host localhost --port 15432 --user neurdb --database imdb_ori")
    else:
        print("✗ Some tests failed. Please check the errors above.")
    print("=" * 80)

    return 0 if all_passed else 1


if __name__ == '__main__':
    sys.exit(main())
