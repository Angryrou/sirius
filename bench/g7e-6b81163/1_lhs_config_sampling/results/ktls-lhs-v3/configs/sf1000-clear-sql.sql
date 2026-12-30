-- SF1000 hot, `clear-sql`: for a process started with sf1000-hot.yaml.

-- Once per session
SET enable_duckdb_fallback = false;
SET enable_external_file_cache = false;

-- Then before each query

-- Q1
SET expression_evaluator_strategy = 'ast_interpret';
SET hash_partition_bytes = 2421926461;
SET max_build_hash_table_bytes = 19375411688;
SET max_build_probe_resident_bytes = 19375411688;
SET mark_join_build_switch_ratio = 8;
SET dynamic_filter_keep_threshold = 0.9;
SET dynamic_filter_inlist_max_l2_fraction = 0.125;
SET enable_runtime_size_estimation = false;
SET parquet_footer_statistics = true;
SET parquet_metadata_cache = true;
SET threads = 96;

-- Q2
SET expression_evaluator_strategy = 'ast_interpret';
SET hash_partition_bytes = 2421926461;
SET max_build_hash_table_bytes = 19375411688;
SET max_build_probe_resident_bytes = 19375411688;
SET mark_join_build_switch_ratio = 8;
SET dynamic_filter_keep_threshold = 0.9;
SET dynamic_filter_inlist_max_l2_fraction = 0.125;
SET enable_runtime_size_estimation = false;
SET parquet_footer_statistics = false;
SET parquet_metadata_cache = true;
SET threads = 96;

-- Q3
SET expression_evaluator_strategy = 'ast_interpret';
SET hash_partition_bytes = 2421926461;
SET max_build_hash_table_bytes = 19375411688;
SET max_build_probe_resident_bytes = 19375411688;
SET mark_join_build_switch_ratio = 8;
SET dynamic_filter_keep_threshold = 0.9;
SET dynamic_filter_inlist_max_l2_fraction = 0.125;
SET enable_runtime_size_estimation = false;
SET parquet_footer_statistics = true;
SET parquet_metadata_cache = true;
SET threads = 96;

-- Q4
SET expression_evaluator_strategy = 'ast_interpret';
SET hash_partition_bytes = 2421926461;
SET max_build_hash_table_bytes = 19375411688;
SET max_build_probe_resident_bytes = 19375411688;
SET mark_join_build_switch_ratio = 8;
SET dynamic_filter_keep_threshold = 0.9;
SET dynamic_filter_inlist_max_l2_fraction = 0.125;
SET enable_runtime_size_estimation = false;
SET parquet_footer_statistics = true;
SET parquet_metadata_cache = true;
SET threads = 96;

-- Q5
SET expression_evaluator_strategy = 'ast_interpret';
SET hash_partition_bytes = 2421926461;
SET max_build_hash_table_bytes = 19375411688;
SET max_build_probe_resident_bytes = 19375411688;
SET mark_join_build_switch_ratio = 8;
SET dynamic_filter_keep_threshold = 0.9;
SET dynamic_filter_inlist_max_l2_fraction = 0.125;
SET enable_runtime_size_estimation = false;
SET parquet_footer_statistics = false;
SET parquet_metadata_cache = true;
SET threads = 96;

-- Q6
SET expression_evaluator_strategy = 'ast_interpret';
SET hash_partition_bytes = 2421926461;
SET max_build_hash_table_bytes = 19375411688;
SET max_build_probe_resident_bytes = 19375411688;
SET mark_join_build_switch_ratio = 8;
SET dynamic_filter_keep_threshold = 0.9;
SET dynamic_filter_inlist_max_l2_fraction = 0.125;
SET enable_runtime_size_estimation = false;
SET parquet_footer_statistics = true;
SET parquet_metadata_cache = true;
SET threads = 96;

-- Q7
SET expression_evaluator_strategy = 'ast_interpret';
SET hash_partition_bytes = 2421926461;
SET max_build_hash_table_bytes = 19375411688;
SET max_build_probe_resident_bytes = 19375411688;
SET mark_join_build_switch_ratio = 8;
SET dynamic_filter_keep_threshold = 0.9;
SET dynamic_filter_inlist_max_l2_fraction = 0.125;
SET enable_runtime_size_estimation = false;
SET parquet_footer_statistics = false;
SET parquet_metadata_cache = true;
SET threads = 96;

-- Q8
SET expression_evaluator_strategy = 'ast_interpret';
SET hash_partition_bytes = 2421926461;
SET max_build_hash_table_bytes = 19375411688;
SET max_build_probe_resident_bytes = 19375411688;
SET mark_join_build_switch_ratio = 8;
SET dynamic_filter_keep_threshold = 0.9;
SET dynamic_filter_inlist_max_l2_fraction = 0.125;
SET enable_runtime_size_estimation = false;
SET parquet_footer_statistics = false;
SET parquet_metadata_cache = true;
SET threads = 96;

-- Q9
SET expression_evaluator_strategy = 'ast_interpret';
SET hash_partition_bytes = 2421926461;
SET max_build_hash_table_bytes = 19375411688;
SET max_build_probe_resident_bytes = 19375411688;
SET mark_join_build_switch_ratio = 8;
SET dynamic_filter_keep_threshold = 0.9;
SET dynamic_filter_inlist_max_l2_fraction = 0.125;
SET enable_runtime_size_estimation = false;
SET parquet_footer_statistics = true;
SET parquet_metadata_cache = true;
SET threads = 96;

-- Q10
SET expression_evaluator_strategy = 'ast_interpret';
SET hash_partition_bytes = 2421926461;
SET max_build_hash_table_bytes = 19375411688;
SET max_build_probe_resident_bytes = 19375411688;
SET mark_join_build_switch_ratio = 8;
SET dynamic_filter_keep_threshold = 0.9;
SET dynamic_filter_inlist_max_l2_fraction = 0.125;
SET enable_runtime_size_estimation = false;
SET parquet_footer_statistics = true;
SET parquet_metadata_cache = true;
SET threads = 96;

-- Q11
SET expression_evaluator_strategy = 'ast_interpret';
SET hash_partition_bytes = 2421926461;
SET max_build_hash_table_bytes = 19375411688;
SET max_build_probe_resident_bytes = 19375411688;
SET mark_join_build_switch_ratio = 8;
SET dynamic_filter_keep_threshold = 0.9;
SET dynamic_filter_inlist_max_l2_fraction = 0.125;
SET enable_runtime_size_estimation = false;
SET parquet_footer_statistics = true;
SET parquet_metadata_cache = true;
SET threads = 96;

-- Q12
SET expression_evaluator_strategy = 'ast_interpret';
SET hash_partition_bytes = 2421926461;
SET max_build_hash_table_bytes = 19375411688;
SET max_build_probe_resident_bytes = 19375411688;
SET mark_join_build_switch_ratio = 8;
SET dynamic_filter_keep_threshold = 0.9;
SET dynamic_filter_inlist_max_l2_fraction = 0.125;
SET enable_runtime_size_estimation = false;
SET parquet_footer_statistics = true;
SET parquet_metadata_cache = true;
SET threads = 96;

-- Q13
SET expression_evaluator_strategy = 'ast_interpret';
SET hash_partition_bytes = 2421926461;
SET max_build_hash_table_bytes = 19375411688;
SET max_build_probe_resident_bytes = 19375411688;
SET mark_join_build_switch_ratio = 8;
SET dynamic_filter_keep_threshold = 0.9;
SET dynamic_filter_inlist_max_l2_fraction = 0.125;
SET enable_runtime_size_estimation = false;
SET parquet_footer_statistics = true;
SET parquet_metadata_cache = true;
SET threads = 96;

-- Q14
SET expression_evaluator_strategy = 'ast_interpret';
SET hash_partition_bytes = 2421926461;
SET max_build_hash_table_bytes = 19375411688;
SET max_build_probe_resident_bytes = 19375411688;
SET mark_join_build_switch_ratio = 8;
SET dynamic_filter_keep_threshold = 0.9;
SET dynamic_filter_inlist_max_l2_fraction = 0.125;
SET enable_runtime_size_estimation = false;
SET parquet_footer_statistics = true;
SET parquet_metadata_cache = true;
SET threads = 96;

-- Q15
SET expression_evaluator_strategy = 'ast_interpret';
SET hash_partition_bytes = 2421926461;
SET max_build_hash_table_bytes = 19375411688;
SET max_build_probe_resident_bytes = 19375411688;
SET mark_join_build_switch_ratio = 8;
SET dynamic_filter_keep_threshold = 0.9;
SET dynamic_filter_inlist_max_l2_fraction = 0.125;
SET enable_runtime_size_estimation = false;
SET parquet_footer_statistics = true;
SET parquet_metadata_cache = true;
SET threads = 96;

-- Q16
SET expression_evaluator_strategy = 'ast_interpret';
SET hash_partition_bytes = 2421926461;
SET max_build_hash_table_bytes = 19375411688;
SET max_build_probe_resident_bytes = 19375411688;
SET mark_join_build_switch_ratio = 8;
SET dynamic_filter_keep_threshold = 0.9;
SET dynamic_filter_inlist_max_l2_fraction = 0.125;
SET enable_runtime_size_estimation = false;
SET parquet_footer_statistics = false;
SET parquet_metadata_cache = true;
SET threads = 96;

-- Q17
SET expression_evaluator_strategy = 'ast_interpret';
SET hash_partition_bytes = 2421926461;
SET max_build_hash_table_bytes = 19375411688;
SET max_build_probe_resident_bytes = 19375411688;
SET mark_join_build_switch_ratio = 8;
SET dynamic_filter_keep_threshold = 0.9;
SET dynamic_filter_inlist_max_l2_fraction = 0.125;
SET enable_runtime_size_estimation = false;
SET parquet_footer_statistics = false;
SET parquet_metadata_cache = true;
SET threads = 96;

-- Q18
SET expression_evaluator_strategy = 'ast_interpret';
SET hash_partition_bytes = 2421926461;
SET max_build_hash_table_bytes = 19375411688;
SET max_build_probe_resident_bytes = 19375411688;
SET mark_join_build_switch_ratio = 8;
SET dynamic_filter_keep_threshold = 0.9;
SET dynamic_filter_inlist_max_l2_fraction = 0.125;
SET enable_runtime_size_estimation = false;
SET parquet_footer_statistics = true;
SET parquet_metadata_cache = true;
SET threads = 96;

-- Q19
SET expression_evaluator_strategy = 'ast_interpret';
SET hash_partition_bytes = 2421926461;
SET max_build_hash_table_bytes = 19375411688;
SET max_build_probe_resident_bytes = 19375411688;
SET mark_join_build_switch_ratio = 8;
SET dynamic_filter_keep_threshold = 0.9;
SET dynamic_filter_inlist_max_l2_fraction = 0.125;
SET enable_runtime_size_estimation = false;
SET parquet_footer_statistics = true;
SET parquet_metadata_cache = true;
SET threads = 96;

-- Q20
SET expression_evaluator_strategy = 'ast_interpret';
SET hash_partition_bytes = 2421926461;
SET max_build_hash_table_bytes = 19375411688;
SET max_build_probe_resident_bytes = 19375411688;
SET mark_join_build_switch_ratio = 8;
SET dynamic_filter_keep_threshold = 0.9;
SET dynamic_filter_inlist_max_l2_fraction = 0.125;
SET enable_runtime_size_estimation = false;
SET parquet_footer_statistics = true;
SET parquet_metadata_cache = true;
SET threads = 96;

-- Q21
SET expression_evaluator_strategy = 'ast_interpret';
SET hash_partition_bytes = 2421926461;
SET max_build_hash_table_bytes = 19375411688;
SET max_build_probe_resident_bytes = 19375411688;
SET mark_join_build_switch_ratio = 8;
SET dynamic_filter_keep_threshold = 0.9;
SET dynamic_filter_inlist_max_l2_fraction = 0.125;
SET enable_runtime_size_estimation = false;
SET parquet_footer_statistics = true;
SET parquet_metadata_cache = true;
SET threads = 96;

-- Q22
SET expression_evaluator_strategy = 'nvrtc_jit';
SET hash_partition_bytes = 2421926461;
SET max_build_hash_table_bytes = 19375411688;
SET max_build_probe_resident_bytes = 19375411688;
SET mark_join_build_switch_ratio = 8;
SET dynamic_filter_keep_threshold = 0.9;
SET dynamic_filter_inlist_max_l2_fraction = 0.125;
SET enable_runtime_size_estimation = false;
SET parquet_footer_statistics = false;
SET parquet_metadata_cache = true;
SET threads = 96;
