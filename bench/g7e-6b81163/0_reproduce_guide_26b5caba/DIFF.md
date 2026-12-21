# Differences from London's December 16 run on `6b81163`

This study replays London's December 16 G7e matrix,
[`guide-ktls-20261216`](../../g7e/results/guide-ktls-20261216/README.md), on Sirius main at
`6b81163` (2026-12-20). London ran Sirius `13470d33` (2026-12-15) with the `26b5caba` timing
harness, through the runner in [`bench/g7e/guide-26b5caba`](../../g7e/guide-26b5caba/README.md#december-matrix-on-13470d33).
`13470d33` is an ancestor of `6b81163`, 58 commits earlier. This file lists what differs
between that run and ours: the setup, the defaults that changed under the same YAML, the
notable changes that have no option, and the state of the SF10000 Q13 flaky failure. The
[earlier audit](nov23_configs/DIFF.md) compares `26b5caba` with `6b81163` for the November 23
presets.

## Setup differences

| | London, December 16 | This study |
| --- | --- | --- |
| Engine | `13470d33`; cuCascade `672f02e` | `6b81163`; cuCascade `d52e9b2` |
| DuckDB, cuDF, toolchain | DuckDB v2.0.1 (`8d78114e`), Python `duckdb` 2.0.1, libcudf 26.12.00 | Same: the submodule and libcudf pin are the same, and `pixi.lock` is unchanged between the two commits |
| Binaries (SHA-256) | libsirius `87e46987…`, extension `7ae35b21…` | libsirius `0c29871a…`, extension `52e01adc…` |
| Timing harness | `26b5caba`'s `test/tpch_performance`, passed with `--harness-dir` (`performance_test.py` `ad4af1a6…`) | The engine's own `test/performance` (`performance_test.py` `b3c0c9a7…`) |
| Runner | `bench/g7e/guide-26b5caba` at `5df2bd8c`; `76854c98` behaves the same, with one check moved into a function | [`bench/g7e-6b81163/core`](../core/), derived from it |
| Query timeout | 1,800 s per timed query | The guide's original limits: 300 s at SF1000, 600 s at SF3000 and SF10000 |
| Region | eu-west-2 | us-west-2 |
| Dataset manifests (SHA-256) | SF1000 `1a13f82e…`, SF3000 `6df57216…`, SF10000 `18eeeaf6…` | Regenerated: SF1000 `93cc85da…`, SF3000 `1f94dcd1…`, SF10000 `fc76e458…`. Same file counts (90, 263, 868); the file contents were not compared |
| Cells | SF100–SF10000 cold and hot; pinned through SF1000 | SF1000 cold, hot and pinned; SF3000 and SF10000 cold and hot |
| CPU validation | All 550 timings checked against independent CPU answers | None; reports say `cpu_validated: false` |
| Machine | g7e.8xlarge; its manifest does not record the driver or kernel | g7e.8xlarge, driver 595.112.07, kernel 6.12.115 |

The configs and session SQL are byte-identical to London's ([`test_study.py`](test_study.py)
checks this). London's `cpu-budget-pinned.yaml` has the same bytes as `cpu-budget-hot.yaml`,
and pinned cells run the hot YAML in both studies.

```text
066761955ae2162e48653283c8063dc403fc76bd30f18c2952caa2243c6cb676  cpu-budget-cold.yaml
30fcee36edab5c309f885ec7bd59f8c8dd767cca032d306135e5f371df3ccd8c  cpu-budget-hot.yaml
bc22b0ac094d01aec7581810dc2fd739fd4be62f9f1922681f28f31a55b069cf  balanced-cold.yaml
79b951b06bf8e1b3f2056e8c8aac22274a7b75b18612efc85ed4f45a053a35af  balanced-hot.yaml
a6d7e9768e62e7fc2d9209b65e3b677c1b74654d2f2f03838473586c3ceb3414  sf100-300.sql
3729a1c4b75fbaee7de1f120d5daca66832ab105cfb7e5a3a24fd4cd1df96635  sf1000-10000.sql
```

How the two runners compare (London's files are in `bench/g7e/guide-26b5caba/`, ours in
`../core/`):

- **Same process protocol.**
  - The shared schedule, `bench/common/replay.py`, is unchanged since `5df2bd8c`.
  - Cold starts a new process for every query iteration (`--mode isolated`); hot and pinned
    start one per query (`--mode grouped`). `drop_caches=3` runs before each process, and
    there is no warmup.
  - The worker environment is the same: inherited `SIRIUS_*` variables are dropped, and
    `SIRIUS_LOG_LEVEL=info`, `SIRIUS_LOG_BACKEND=spdlog`, `SIRIUS_PRE_SQL` (the session SQL),
    `SIRIUS_CONFIG_FILE` (the effective YAML) and, for pinned cells, `SIRIUS_PIN_TIER=host`
    are set.
- **DuckDB external file cache.** Both turn it off, but London does it more thoroughly:
  - London's worker also passes `enable_external_file_cache=false` to `duckdb.connect`
    (`worker.py:116-123`).
  - After the connection opens, London runs `SET … = false`, reads the setting back and
    records a `duckdb_cache_policy` event (`worker.py:236-242`). London's `replay.py:310-315`
    rejects any worker without that event.
  - Ours relies on the session SQL alone, which the harness runs after it loads Sirius and
    registers the views. Ours records no read-back; the native logs show the `SET` running in
    all 198 workers of the 20261221 campaign.
  - Expected effect on S3 reads: none, not measured. `sirius_httpfs` keeps DuckDB from caching
    its bytes while Sirius's `httpfs_external_file_cache` is false, which is the default in
    both engines.
- **Harness.**
  - London imports `26b5caba`'s harness and points its `REPO_ROOT` at the engine
    (`worker.py:106-113`).
  - Ours imports the engine's own harness. For TPC-H Parquet input, its changes since
    `26b5caba` restructure the code for TPC-DS, scale_bench and Iceberg. The timed call is
    still `perf_counter` around `con.execute`, with rows fetched afterwards, and the
    connection setup order, cache flushes and pin calls are the same. `queries.py` and
    `parquet_output.py` are byte-identical; `tpch_pin_columns.py` differs only in comments.
  - The `6b81163` harness also sets `SIRIUS_WRITE_EFFECTIVE_CONFIG`, so the engine writes
    `resolved_config.yaml` at startup, outside the timer.
- **Timeouts.**
  - London takes 1,800 s from its plan whenever `--harness-dir` is given (`replay.py:191`,
    `supervisor.py:227-233`). Ours uses the guide's limits (`core/supervisor.py:219-221`).
  - London's slowest timed query took 317 s (SF10000 hot Q9), under our 600 s.
  - The setup timeout (1,800 s) and pin timeouts (600 s at SF1000, 300 s otherwise) are the
    same in both.
- **Checks before a run.**
  - Both require a clean engine checkout at the pinned commit.
  - London also checks the harness files against the hashes it recorded, that the harness's
    `queries.py` matches the engine's, and the DuckDB Python revision (`replay.py:135-148`).
- **Config checks are the same in both.**
  - Each worker gets a copy of the source YAML plus an effective YAML that adds only Quent
    telemetry.
  - The source YAML is hashed before and after every worker, and the harness's saved config
    is compared with it.
  - The config, extension, native library and `performance_test.py` are hashed at the start
    and checked again at the end. London's list also includes `queries.py`.
- **Pinned preflight.** London rejects missing or extra Parquet files in the local mirror, and
  hashes the S3 objects when the dataset manifest lacks per-file SHA-256s
  (`replay.py:109-132`). Ours requires the per-file SHA-256s, which our manifests carry.
  London's storage preflight checks the mirror's device; ours checks the spill mount.
- **Host-pin evidence.** Ours also treats `cannot serve operator` as a scan that missed its pin
  (`core/collect.py:161-170`). This affects validation only.

## Defaults that changed under the same YAML

The configs and session SQL leave these options unset, so the same YAML runs differently on
`6b81163`:

| Option | `13470d33` | `6b81163` | PR | Expected effect on these runs |
| --- | --- | --- | --- | --- |
| `operator_params.stream_right_joins` | Not present (each probe partition folded into one batch) | true | #2979 | Q13's RIGHT hash join (build `customer`, probe `orders`) takes `orders` batch by batch. Not measured |
| `operator_params.enable_narrowing_expression_pushdown` | Not present (off) | true | #2978 | Q9 computes its profit expression below the join: one 16-byte column instead of four columns totalling 32 bytes. Not measured |
| `memory.disk.allow_gds` (and `space.disk[].allow_gds`) | true | false | #3155 | Balanced only. No effect here: spills use io_uring either way, because no spill mount on this machine offers GPUDirect Storage (earlier audit). With true, `13470d33` spills through cuFile on a mount that offers it and reserves a cuFile arena before the GPU pools (`src/sirius_context.cpp:1153-1168` at `13470d33`). Whether London's mount offered it is not recorded |

Some changes listed in the earlier audit are already in `13470d33`, so they apply to both
runs: #2701 (`enable_subquery_aggregate_reuse`), #2615 (RAPIDS 26.12), #3013 and #2801.
`executor.scan_manager.httpfs_external_file_cache` is false in both, and DuckDB's own cache is
off through the session SQL.

These options are also new, but their defaults keep the old behaviour:

- `operator_params.enable_late_dimension_join`: false (#2973).
- `operator_params.iceberg_position_delete_max_files`: Iceberg only (#2789).
- The environment variable `SIRIUS_PRIORITY_DOWNSTREAM_FIRST`: off (#2772). The supervisor
  drops inherited `SIRIUS_*` variables, so it cannot be set by accident.

Each new operator option has a SQL setting with the same default.

How the rows were checked:

- A full diff `13470d33` → `6b81163` of `src/config/options/`, `sirius_config.{hpp,cpp}`,
  `creator/config.hpp` and the SQL setting registrations (`sirius_extension.cpp`,
  `meld/meld_units_pass.cpp`).
- `scan_manager/config.hpp` is unchanged.
- cuCascade's sources differ between the two pins only in the pinned host pool, the
  reservation adaptor and NUMA parsing, all from #2957. The memory defaults in
  `memory/config.hpp` and the `io/` tree are unchanged.

## Notable changes with no option

These can affect these runs, and are on by default:

- **GPU memory held across tasks** (#2957, #3064, #3026; NVIDIA/cuCascade#330): a hash join's
  kept tables, match flags and key copies, and the dynamic-filter buffers, are leased instead
  of being counted in the peak of the task that built them. This shifts reservations, OOM
  retries and downgrade triggers.
- **Scheduler** (#2772): a ready GPU now takes the better-ranked of its pinned tasks and its
  unbound tasks, such as a join build. Before, it took every pinned task first. This changes
  task order, on one GPU too.
- **Hash join probe ranges** (#2933): INNER and LEFT hash joins first count each probe row's
  matches. They then join in ranges of about the larger of `hash_partition_bytes` and 256 MiB
  of output, each range in its own task.
- **Outer joins kept in batches** (#2952): hash joins that return unmatched rows (LEFT, RIGHT,
  ANTI, FULL) no longer merge a whole side of each partition into one batch. Q13 uses one.
- **Counted outer-join column** (#2979, the part with no setting): Q13's `o_orderkey` crosses
  the join as a one-byte flag, and the join emits `[c_custkey, count]` itself unless the fused
  `DENSE_COUNT_JOIN` takes the query.
- **Join build side** (#2973): an inner join is swapped to build on its filtered side when the
  unfiltered build's estimated rows × row bytes reach the GPU's downgrade threshold. Each
  decision is logged at info level as `[build_side_choice] … swapped` or `kept`.
- **Hash PARTITION input groups** (#2980): one task now hashes all waiting batches, up to
  `concat_batch_bytes`, 2 GiB and an eighth of the GPU limit. Balanced sets 1 GB and
  CPU-budget uses the derived default. This gives an existing YAML key a new effect.
- **Hash PARTITION peak** (#2970): output partitions are cloned one column at a time. The
  cloning peak drops from about 3N to about 2N + L, where N is the input size and L the size
  of its largest column.
- **128-bit SUM/AVG merge guard** (#3071, #3070): merges of HUGEINT and DECIMAL(19–38) sums,
  such as Q1's, now check for overflow. A merge the check cannot prove safe asks for DuckDB
  fallback, which these sessions disable. This is not expected at TPC-H magnitudes, and the
  check's cost was not measured.
- **Spill counters** (#3035): spilling counts what it stores and reads back, and logs one
  `[spill_io]` line per query. London's logs have no such line.

The full commit list is at
<https://github.com/sirius-db/sirius/compare/13470d33...6b81163>.

## SF10000 Q13 flaky failure

Neither engine fixes the host-memory failure reported as #2977
([analysis](../../g7e-ee5c1d40/0_reproduce_guide_26b5caba/results/flaky-failure-q13/ISSUE.md));
#2977 was open when the earlier audit was written. `13470d33` handles it as `ee5c1d40` did:

- An operator's `rmm::out_of_memory`, including the host tier's `bad_alloc`, is rescheduled as
  a GPU OOM (`src/pipeline/gpu_pipeline_task.cpp:593` at `13470d33`).
- The reservation floor doubles on each retry (`gpu_pipeline_task.hpp:105`), up to 100 retries
  (`gpu_pipeline_executor.cpp:474`).
- HOST downgrade reclaims only the default local cache (`src/sirius_context.cpp:1351`).
- Its cuCascade pin, `672f02e`, is the one the failure was diagnosed on.
- It already has #3013, which turns libcudf's `cuda_error` allocation failures into the same
  GPU-OOM retry.

`6b81163` keeps the same handling ([earlier audit](nov23_configs/DIFF.md#sf10000-q13-flaky-failure)):

- #3036's new host-staging catch covers only copies from another GPU.
- Its shrink-before-retry hook has no override outside tests.
- cuCascade's REST staging, read cache and host memory resource are byte-identical between the
  two pins.

What has been observed:

- London's December run finished SF10000 Q13 in all four passes: 147.1 s and 132.9 s cold,
  127.7 s and 123.8 s hot.
- The November-preset campaign on `6b81163` also finished it in all four iterations.

Q13's plan differs between the engines (#2979, #2952), which can change how much host memory
the race leaves. A failure in either run is this race, not a regression. Under our 600 s
timeout, a cold run that livelocks fails sooner than under London's 1,800 s.
