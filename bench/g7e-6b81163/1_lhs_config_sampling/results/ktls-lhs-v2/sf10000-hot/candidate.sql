-- SF10000 hot candidate: the published session settings, with the footer cache on and 96
-- DuckDB threads in place of 24.
SET enable_duckdb_fallback = false;
SET enable_external_file_cache = false;
SET parquet_metadata_cache = true;
SET threads = 96;
