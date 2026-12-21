# Differences from `guide-26b5caba` on `6b81163`

This study replays the London G7e guide,
[`guide-26b5caba`](../../../g7e/guide-26b5caba/README.md), on Sirius main at `6b81163`
(2026-12-20). It uses the guide's four YAMLs, session SQL and process protocol. `6b81163` is
247 commits after the guide's engine, `26b5caba` (2026-11-19). This file lists what differs
between the two engines for these runs: the runner changes the newer engine needs, the
defaults that changed under the same YAML, the notable changes that have no option, and the
state of the SF10000 Q13 flaky failure. The earlier audit,
[`ee5c1d40` DIFFERENCES.md](../../../g7e-ee5c1d40/0_reproduce_guide_26b5caba/DIFFERENCES.md),
was used as a waypoint and each of its rows was re-checked at `6b81163`. Every comparison
below is `26b5caba` → `6b81163`. The guide README's timeouts, outputs and answer validation
apply unchanged.

## Runner changes

Only what the newer engine requires:

- The engine pin is `6b81163`, read from the common [`manifest.json`](../manifest.json).
- The TPC-H harness is read from `test/performance/`, where #2766 moved it from
  `test/tpch_performance/` (`HARNESS`, [`core/worker.py:22`](../../core/worker.py)).
- The worker's `time_query` and `open_connection` wrappers (`worker.py:160`, `:203`) forward
  the keyword arguments the harness added (`workload=`, `result_format=`).
- Host-pin evidence also treats the native message
  `pinned entry '<t>' cannot serve operator '<op>', trying the next` (#2811) as a scan that
  did not read from its pin ([`core/collect.py:161-170`](../../core/collect.py)). `26b5caba`'s
  `error while trying to assign cached entries` no longer exists.
- Each YAML is the guide's with one line added, `httpfs_external_file_cache: true` (see the
  table and [`study.py`](study.py)).
- Nothing more is needed for `6b81163`. `git diff ee5c1d40 6b81163 -- test/performance/`
  touches only `README.md`, `tpcds_sirius.yaml` (TPC-DS) and the comments of
  `tpch_pin_columns.py` (#2956). `performance_test.py` and the modules it imports are
  unchanged, so the patched functions, the forwarded arguments and the CLI flags
  (`worker.py:240-260`) still match.
- `queries.py` is byte-identical to `26b5caba`'s, so existing CPU references still pass the
  provenance check ([`core/replay.py:328`](../../core/replay.py)). `tpch_pin_columns.py` is not,
  because #2956 rewrote its docstring and comments. Its code is unchanged: the AST is
  identical with the docstring removed, so `QUERY_COLUMNS` and the `CALL pin_table` text are
  the same. No runner check hashes this file.
- The native messages the runner parses are unchanged at `6b81163`:
  - GPU boundary: `physical plan replaced with GPU operator` and
    `Transparent GPU execution: query completed`.
  - Host pin: `assigned pinned entry` and `cannot serve operator`.
  - kTLS: `kTLS not engaged` and `kTLS disabled by policy`. cuCascade's `io/` tree is
    identical between the `ee5c1d40` and `6b81163` pins.

  `src/log/` is unchanged too, so the timestamp prefix `collect.py` reads is the same.
- Not copied: `original-runner-sha256.json` (London campaign provenance) and
  `cpu-budget-pinned.yaml` (unused; `pinned` runs the hot YAML).

## Defaults that changed under the same YAML

The four YAMLs and the session SQL leave these options unset, so the same YAML runs
differently on `6b81163`. The exception is `httpfs_external_file_cache`, which this study
sets:

| Option | `26b5caba` | `6b81163` | PR | Expected effect on these runs |
| --- | --- | --- | --- | --- |
| `operator_params.sort_sample_bytes` | Derived from the batch size: 2.55 GB (CPU-budget), 2.17 GB (balanced) | 0: sample all sorted input | #2656 | Plans add a `SORT_KEY_SAMPLE` step after each ORDER BY (seen on `ee5c1d40`) |
| `operator_params.enable_subquery_key_carry`, `enable_exists_from_aggregate` | false | true | #2643 | No plan change in the queries compared on `ee5c1d40` |
| `operator_params.enable_equal_join_sharing` | Not present (off) | true | #2798 | Q11 computes its partsupp–supplier–nation join once: 3 scans instead of 6 (seen on `ee5c1d40`) |
| `operator_params.enable_dynamic_filter_row_group_pruning` | Not present (off) | true | #2795 | Not measured; logged only at debug level |
| `operator_params.enable_subquery_aggregate_reuse` | Not present (off) | true | #2701 | Q18 takes its per-key sums from the IN subquery's aggregate instead of aggregating `lineitem` again. Not measured |
| `operator_params.enable_narrowing_expression_pushdown` | Not present (off) | true | #2978 | Q9 computes its profit expression below the join: one 16-byte column instead of four columns totalling 32 bytes. Not measured |
| `operator_params.stream_right_joins` | Not present (each probe partition folded into one batch) | true | #2979 | Q13's RIGHT hash join (build `customer`, probe `orders`) takes `orders` batch by batch. Not measured |
| `operator_params.parquet_footer_statistics_max_remote_reads` / `_max_local_reads` | No limit | 1024 / 16384 | #2611 | None: the largest table has 600 files |
| `executor.scan_manager.httpfs_external_file_cache` | Not present; DuckDB could cache bytes read from S3 | false. **Applied: this study sets it to true in all four YAMLs** (#3187; the fix, #3188, is not in `6b81163`) | #2611 | Expected to restore London's caching. When false, hot iterations 2–5 fetch about 0.9 MB of Parquet metadata per query from S3 again. On `ee5c1d40`, setting it to true made hot iterations 2–5 run 0.83×, 0.89× and 0.95× (SF100, SF300, SF1000; [ablation](../../../g7e-ee5c1d40/0_reproduce_guide_26b5caba/ABLATION-FILE-CACHE.md)). Pinned not measured |
| SQL settings `partial_aggregate_min_kept_share` / `_max_extra_keys` / `_min_rows_per_key` | Not present (push down whenever eligible) | 0.7 / 1 / 8 | #2727 | No plan change in Q10 (on `ee5c1d40`) |
| `memory.disk.allow_gds` (and `space.disk[].allow_gds`) | Not present | false; it was true on `ee5c1d40` | #2367, #3155 | None: spills use io_uring. On `ee5c1d40`, no spill mount here offered GPUDirect Storage. Only balanced has a disk tier |

These options are also new, but their defaults keep the old behaviour:

- `operator_params.enable_late_dimension_join`: false (#2973).
- `operator_params.iceberg_position_delete_max_files`: Iceberg only (#2789).
- The environment variable `SIRIUS_PRIORITY_DOWNSTREAM_FIRST`: off (#2772). The supervisor
  drops inherited `SIRIUS_*` variables ([`core/supervisor.py:71`](../../core/supervisor.py)), so
  it cannot be set by accident.

Each new operator option has a SQL setting with the same default.

How the rows were checked:

- The rows from `26b5caba` to `ee5c1d40` come from the earlier audit and were re-checked in
  the `6b81163` source.
- The new rows come from a full diff `ee5c1d40` → `6b81163` of `src/config/options/`,
  `sirius_config.{hpp,cpp}`, `scan_manager/config.hpp`, `creator/config.hpp` and the SQL
  setting registrations (`sirius_extension.cpp`, `meld/meld_units_pass.cpp`).
- cuCascade's memory defaults (`memory/config.hpp`) are the same at the `26b5caba` and
  `6b81163` pins.
- DuckDB's own setting defaults were not audited.

## Notable changes with no option

These can affect these runs. They are on by default unless noted:

- **DuckDB v2.0.0 → v2.0.1** (#2686): the `duckdb` submodule moved from `d54cbbe3` to
  `8d78114e`, the same commit as at `ee5c1d40`; `sirius-duckdb/Makefile:9` maps each commit
  to its version. CPU planning and cardinality estimates come from DuckDB.
- **RAPIDS 26.10 → 26.12** (#2615): `libcudf` moved from 26.10.02 to 26.12.00, which affects
  every GPU kernel. It fixes string concatenation over 2 GiB, which gave wrong string-key join
  results on 26.10. On 26.12 a refused CUB temporary allocation arrives as a `cuda_error`, and
  #3013 turns it back into an OOM retry, without a size hint (`gpu_pipeline_task.cpp:339-353`).
- **Disk spill I/O** (#2367): disk spills moved from buffered `pwrite` to `O_DIRECT` io_uring,
  with their own 256 MiB of pinned staging. Balanced only.
- **Overlapped bulk reads** (#2611): a bulk Parquet scan no longer waits for each file in
  turn. This affects scan time in every cell.
- **Join batches released early** (#2739): standard and mixed hash joins and nested-loop
  joins free a batch once it has met every batch on the other side of its partition, so less
  is spilled under pressure.
- **Downgrade order** (#2744, #2746, #2935): the monitor no longer spills queued task inputs.
  It first spills what the plan graph needs last, and unstarted joins are gated on their
  PARTIAL producers. This changes spill volume at SF3000 and SF10000.
- **Scheduler** (#2772): a ready GPU now takes the better-ranked of its pinned tasks and its
  unbound tasks, such as a join build. Before, it took every pinned task first. This changes
  task order, on one GPU too.
- **GPU memory held across tasks** (#2957, #3064, #3026; NVIDIA/cuCascade#330): a hash join's
  kept tables, match flags and key copies, and the dynamic-filter buffers, are leased instead
  of being counted in the peak of the task that built them. This shifts reservations, OOM
  retries and downgrade triggers.
- **Outer joins kept in batches** (#2952): hash joins that return unmatched rows (LEFT, RIGHT,
  ANTI, FULL) no longer merge a whole side of each partition into one batch. Q13 uses one.
- **Counted outer-join column** (#2979, the part with no setting): Q13's `o_orderkey` crosses
  the join as a one-byte flag, and the join emits `[c_custkey, count]` itself unless the fused
  `DENSE_COUNT_JOIN` takes the query.
- **Join build side** (#2973): an inner join is swapped to build on its filtered side when the
  unfiltered build's estimated rows × row bytes reach the GPU's downgrade threshold. Each
  decision is logged at info level as `[build_side_choice] … swapped` or `kept`. Whether it
  fires here is not known.
- **Hash PARTITION input groups** (#2980): one task now hashes all waiting batches, up to
  `concat_batch_bytes`, 2 GiB and an eighth of the GPU limit. Balanced sets 1 GB and
  CPU-budget uses the derived default; `0` restores one batch per task. This gives an
  existing YAML key a new effect.
- **Hash PARTITION peak** (#2970): output partitions are cloned one column at a time. The
  cloning peak drops from about 3N to about 2N + L, where N is the input size and L the size
  of its largest column.
- **128-bit SUM/AVG merge guard** (#3071, #3070): merges of HUGEINT and DECIMAL(19–38) sums,
  such as Q1's, now check for overflow. A merge the check cannot prove safe asks for DuckDB
  fallback, which these sessions disable. This is not expected at TPC-H magnitudes, and the
  check's cost was not measured.
- **Codec OOM** (#2801): a full device in the compression codec is now a retryable OOM rather
  than a fatal error. Spill compression is on in all four YAMLs, and pins compress by default.

The full commit list is at
<https://github.com/sirius-db/sirius/compare/26b5caba...6b81163>.

## SF10000 Q13 flaky failure

Nothing in `ee5c1d40..6b81163` addresses the
[failure](../../../g7e-ee5c1d40/0_reproduce_guide_26b5caba/results/flaky-failure-q13/ISSUE.md),
reported as #2977, which is still open.
The operator loop still reschedules every `rmm::out_of_memory` as a GPU OOM, including the
host tier's `Not enough free blocks` `bad_alloc` (`src/pipeline/gpu_pipeline_task.cpp:631`).
Each retry still doubles the floor (`gpu_pipeline_task.hpp:106`), up to 100 retries
(`gpu_pipeline_executor.cpp:474`). #3036 adds a `host_staging_out_of_memory` catch (`:611`),
but it covers only the staging for copies from another GPU (`src/cuda/device_transfer.cpp`),
which one GPU does not use. Its `shrink_for_retry()` hook has no override outside tests.
#3013 adds a second route into the same GPU-OOM retry. HOST downgrade still reclaims only the
default local cache, not the routed S3 caches (`src/sirius_context.cpp:1403`). cuCascade's
REST staging, read cache and fixed-size host memory resource are byte-identical between the
`ee5c1d40` and `6b81163` pins. No commit message in the range cites #2889, #2599 or #1621.
Q13's plan does change (#2979, #2952), which may change how much host memory the race
leaves; these runs will show whether the failure still occurs.
