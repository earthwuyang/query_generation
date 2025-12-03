import os
import sys
import time
import multiprocessing as mp

# Add zsce to path to import the workload generation module
_current_dir = os.path.dirname(os.path.abspath(__file__))
_project_root = os.path.dirname(os.path.dirname(_current_dir))
_zsce_path = os.path.join(_project_root, 'zsce')
if _zsce_path not in sys.path:
    sys.path.insert(0, _zsce_path)

from cross_db_benchmark.benchmark_tools.generate_workload import generate_workload

workload_defs = {
    'workload_100k_s1_group_order_by': dict(num_queries=100000,
                             max_no_predicates=5,
                             max_no_joins=5,
                             max_no_aggregates=3,
                             max_no_group_by=3,
                             max_cols_per_agg=2,
                             groupby_limit_prob=0.2,
                             groupby_having_prob=0.2,
                             seed=1),
    'workload_100k_s1_group_order_by_complex': dict(num_queries=100000,
                             max_no_predicates=5,
                             max_no_joins=5,
                             max_no_aggregates=3,
                             max_no_group_by=3,
                             max_cols_per_agg=2,
                             groupby_limit_prob=0.2,
                             groupby_having_prob=0.2,
                             complex_predicates = True,
                             seed=1),
    'workload_100k_s1_group_order_by_more_complex': dict(num_queries=100000,
                             max_no_predicates=20,
                             max_no_joins=10,
                             max_no_aggregates=3,
                             max_no_group_by=3,
                             max_cols_per_agg=2,
                             groupby_limit_prob=0.2,
                             groupby_having_prob=0.2,
                             complex_predicates = True,
                             seed=1)
}


def workload_gen(input_tuple):
    source_dataset, workload_path, workload_args, overwrite = input_tuple

    # Generate workload using the ZSCE library
    generate_workload(source_dataset, workload_path, force=overwrite, **workload_args)

    return 0
