# Differences from `guide-26b5caba`

The [`guide-26b5caba`](../../g7e/guide-26b5caba/README.md) README describes the timeouts,
outputs and answer validation in full; they apply here unchanged.

## Runner changes

Only what the newer engine requires:

- The engine pin is `ee5c1d40`, read from the common [`manifest.json`](../manifest.json).
- The TPC-H harness is read from `test/performance/`, where #2766 moved it from
  `test/tpch_performance/` (`HARNESS` in `../core/worker.py`). `queries.py` and
  `tpch_pin_columns.py` are byte-identical to `26b5caba`, so existing CPU references
  still match.
- The worker's `open_connection` and `time_query` wrappers forward the harness's new
  keyword arguments (`workload=`, `result_format=`).
- Host-pin evidence also treats the newer native message
  `pinned entry '<t>' cannot serve operator '<op>', trying the next` (#2811) as a scan
  that did not read from its pin.
- Not copied: `original-runner-sha256.json` (London campaign provenance) and
  `cpu-budget-pinned.yaml` (unused; `pinned` runs the hot YAML).

## Defaults that changed under the same YAML

None of the four YAMLs sets these options, so the same YAML runs differently on
`ee5c1d40`:

| Option | `26b5caba` | `ee5c1d40` | PR | Effect in these runs |
| --- | --- | --- | --- | --- |
| `operator_params.sort_sample_bytes` | Derived from the batch size: 2.55 GB (CPU-budget), 2.17 GB (balanced) | 0: sample all sorted input | #2656 | Plans add a `SORT_KEY_SAMPLE` step after each ORDER BY |
| `operator_params.enable_subquery_key_carry`, `enable_exists_from_aggregate` | false | true | #2643 | No plan change in the queries compared |
| `operator_params.enable_equal_join_sharing` | Not present (off) | true | #2798 | Q11 computes its partsupp–supplier–nation join once: 3 scans instead of 6 |
| `operator_params.enable_dynamic_filter_row_group_pruning` | Not present (off) | true | #2795 | Not measured; logged only at debug level |
| `operator_params.parquet_footer_statistics_max_remote_reads` / `_max_local_reads` | No limit | 1024 / 16384 | #2611 | None: the largest table has 600 files |
| `executor.scan_manager.httpfs_external_file_cache` | Not present; DuckDB could cache bytes read from S3 | false | #2611 | Hot iterations 2–5 fetch about 0.9 MB of Parquet metadata per query from S3. Set to true, hot iterations 2–5 ran 0.83×, 0.89× and 0.95× (SF100, SF300, SF1000; medians, back-to-back A/Bs), saving 1.8–2.8 s per Q1–Q22 run at every SF. At SF1000 that is about the size of the drift between sessions: the SF300 and SF1000 controls ran 3% slower than the same cells two hours earlier. Pinned not measured ([ablation](ABLATION-FILE-CACHE.md)) |
| SQL settings `partial_aggregate_min_kept_share` / `_max_extra_keys` / `_min_rows_per_key` | Not present (push down whenever eligible) | 0.7 / 1 / 8 | #2727 | No plan change in Q10 |
| `memory.disk.allow_gds` | Not present | true | #2367 | None: no spill mount supports GPUDirect Storage |

The balanced recipe's disk spills also changed with no option: they moved from buffered
`pwrite` to an `O_DIRECT` io_uring path with its own 256 MiB of pinned staging (#2367).
Plans were compared for Q1–Q13 at SF10000 and for Q1, Q6 and Q14 at SF1000, the queries
with old-engine logs on this machine. DuckDB itself moved to v2.0.1 (#2686); its own
setting defaults were not audited.

The other `perf` PRs among the
[146 commits](https://github.com/sirius-db/sirius/compare/26b5caba...ee5c1d40) change
code with no setting and were not measured one by one.
