# TPC-H SF10000 Q13: host-memory failures retried as GPU OOMs (detailed facts)

The detailed record behind [README.md](README.md) and [ISSUE.md](ISSUE.md). It covers the
runs, the root-cause analysis, the configuration check, where each error-handling defect came
from, and the host-memory exhaustion found across every run. Analysis date 2026-12-09, from native logs,
configs, run records, source and git history; no experiments were run for it beyond the runs
listed in section 2. Tags: [C] confirmed by evidence, [L] likely, [S] speculative.

## Conventions

- Engines. `N` is Sirius
  [`ee5c1d40`](https://github.com/sirius-db/sirius/tree/ee5c1d4086ed4c5bd85fedd6d46c627987730ca3)
  (main, 2026-12-08; cuCascade `672f02e`). `O` is Sirius
  [`26b5caba`](https://github.com/sirius-db/sirius/tree/26b5caba3e2c96290fdc63d4cf40ac42572eaab8)
  (2026-11-19, the engine of the G7e guide's London results; cuCascade `3db0c56`). The third
  engine is v2.0.1,
  [`e6a43ebc`](https://github.com/sirius-db/sirius/tree/e6a43ebcde9d04524a80aa059e06727c03da578d)
  (2026-11-17; cuCascade `3db0c56`).
- Source references. `N/path:line` and `O/path:line` are files in those trees; cuCascade
  files are under `cucascade/`. A file named without a prefix is in `N`. On the benchmark
  machine the checkouts are `/mnt/sirius-data/worktrees/pin-ee5c1d40-main-20261208` (`N`),
  `/mnt/sirius-data/worktrees/pin-26b5caba-london-results` (`O`) and
  `/mnt/sirius-data/worktrees/pin-e6a43ebc-v2.0.1`.
- Runs. Run directories are relative to the runs root on the benchmark machine,
  `/mnt/sirius-data/runs/`. Each cell holds one `workerNNN/` per worker process; the native
  log of a worker is `workerNNN/runs/*/*/qNN/benchmark/*/log_dir/sirius_*.log`.
- Times. In README.md and in "+x s" offsets below, time is measured from the Q13 SQL
  `QueryBegin` unless a section says otherwise. Planning takes about 1.6 s, so GPU execution
  starts later: in the hot failure the SQL begins at 02:45:22.967 and GPU execution at
  02:45:24.529. Sections 3 and 6 quote offsets from GPU execution start, as marked.
- Host headroom. With the balanced recipe, a HOST downgrade request asks for
  allocated − 160 GiB, so free room in the 200 GiB tier is 40 GiB minus the request.
  [`analysis/headroom.py`](analysis/headroom.py) derives it from a native log.

## 1. Summary

The host memory tier (200 GiB of pinned memory) fills up within about 2 s of Q13's GPU
execution starting, in every run on both engines analysed in depth. The S3 read cache
allocates every chunk of a read up front, bounded only by tier capacity. Whether the query
survives depends on how much room that race leaves: a few MiB is enough, 0 MiB is fatal. At
0 MiB, 1 MiB host allocations made without a reservation fail. The engine treats that host
`bad_alloc` as a GPU OOM and retries by doubling the scan's GPU reservation. Nothing on that
path frees host memory, so the task exhausts its 100 retries (hot) or livelocks until the
timeout (cold).

The memory exhaustion is real. The handling is wrong: the error is reported as a GPU OOM and
recovered on the GPU. The same code paths exist in `26b5caba` and `e6a43ebc`; `26b5caba`
came within about 9 MiB of failing in the run analysed in depth, and both older engines hit
and recovered from the same host-allocation failures in other runs. This is a latent race
that `ee5c1d40` loses more often, not a clean regression.

## 2. Runs and flakiness

All runs used the same `g7e.8xlarge` (1× RTX PRO 6000 Blackwell 96 GB, 32 vCPUs, 249 GiB
RAM, NVMe instance store for spill), TPC-H SF10000 Parquet in a same-region S3 bucket read
natively over kTLS, the session SQL `SET enable_duckdb_fallback = false; SET threads = 24;`,
and the G7e guide's [`balanced-cold.yaml`](../../config/balanced-cold.yaml) or
[`balanced-hot.yaml`](../../config/balanced-hot.yaml). Every query ran in a fresh process
with the OS page cache dropped: cold runs one process per iteration; hot runs one process per
query, with the read cache reset (`CALL reset_sirius_cache()`) before iteration 1.

Flakiness of Q13 on `ee5c1d40`, counted two ways:

- 22-query SF10000 cells: 2 of 4 failed. Both cells of the
  [20261208 campaign](../20261208.md) failed at Q13
  and stopped there; the [20261209 rerun](../20261209.md)
  of both cells passed.
- Q13 runs that start with an empty read cache (cold iterations and hot iteration 1): 2 of
  7 failed. The same count is 0 of 3 for `26b5caba` and 0 of 2 for `e6a43ebc`. The guide's
  [London campaign](../../../../g7e/results/guide-ktls-20261123/README.md) of `26b5caba`
  (2026-11-23) also passed all 3 of its empty-cache Q13 runs: cold 204.4 s and 204.0 s, hot
  iteration 1 237.5 s.

### Per-run Q13 table

"Host failures" counts host-allocation failures inside GPU tasks: a GPU task that threw on
`Not enough free blocks available in fixed_size_host_memory_resource`, directly or through
a wrapped S3 staging failure. "Staging" counts `rest_reactor: pinned staging exhausted`
errors. Both are per iteration, from the worker's native log. Hot iteration 2 starts with a
warm read cache and is not counted in the flakiness tally.

| Engine | Run | Cell / worker | Queries in the run | Iter | Empty cache | Q13 | Host failures | Staging |
| --- | --- | --- | --- | ---: | --- | --- | ---: | ---: |
| `ee5c1d40` | `g7e-ee5c1d40-20261208` | `sf10000-cold` / `worker013` | Q1–Q22 cold | 1 | yes | killed at the 600 s timeout | 6,555 | 10,164 |
| `ee5c1d40` | `g7e-ee5c1d40-20261208` | `sf10000-hot` / `worker013` | Q1–Q22 hot | 1 | yes | failed after 21.5 s: retry limit (100) | 378 | 339 |
| `ee5c1d40` | `g7e-ee5c1d40-sf10000-rerun-20261209` | `sf10000-cold` / `worker013` | Q1–Q22 cold | 1 | yes | 135.7 s | 0 | 0 |
| `ee5c1d40` | `g7e-ee5c1d40-sf10000-rerun-20261209` | `sf10000-cold` / `worker035` | Q1–Q22 cold | 2 | yes | 137.7 s | 0 | 0 |
| `ee5c1d40` | `g7e-ee5c1d40-sf10000-rerun-20261209` | `sf10000-hot` / `worker013` | Q1–Q22 hot | 1 | yes | 130.0 s | 0 | 0 |
| `ee5c1d40` | `g7e-ee5c1d40-sf10000-rerun-20261209` | `sf10000-hot` / `worker013` | Q1–Q22 hot | 2 | no | 124.0 s | 0 | 0 |
| `ee5c1d40` | `q13-flaky-sf10000-cold-20261209` | `ee5c1d40-i1` / `worker013` | Q1–Q13 cold | 1 | yes | 136.7 s | 0 | 0 |
| `ee5c1d40` | `ab-engine-sf10000-hot-q13-20261209` | `ee5c1d40` / `worker001` | Q13 alone, hot | 1 | yes | 130.0 s | 0 | 0 |
| `ee5c1d40` | `ab-engine-sf10000-hot-q13-20261209` | `ee5c1d40` / `worker001` | Q13 alone, hot | 2 | no | 134.5 s | 0 | 0 |
| `26b5caba` | `q13-flaky-sf10000-cold-20261209` | `26b5caba-i2` / `worker013` | Q1–Q13 cold | 1 | yes | 264.5 s | 1 | 1 |
| `26b5caba` | `q13-flaky-sf10000-cold-20261209` | `26b5caba-i2` / `worker026` | Q1–Q13 cold | 2 | yes | 275.4 s | 0 | 0 |
| `26b5caba` | `ab-engine-sf10000-hot-q13-20261209` | `26b5caba` / `worker001` | Q13 alone, hot | 1 | yes | 237.7 s | 0 | 0 |
| `26b5caba` | `ab-engine-sf10000-hot-q13-20261209` | `26b5caba` / `worker001` | Q13 alone, hot | 2 | no | 313.8 s | 0 | 0 |
| `e6a43ebc` | `q13-flaky-sf10000-cold-20261209` | `e6a43ebc-i2` / `worker013` | Q1–Q13 cold | 1 | yes | 259.8 s | 2 | 3 |
| `e6a43ebc` | `q13-flaky-sf10000-cold-20261209` | `e6a43ebc-i2` / `worker026` | Q1–Q13 cold | 2 | yes | 269.4 s | 0 | 0 |

Notes:

- In both failed cells the runner stopped at the first failure, so Q13 iteration 2 and
  Q14–Q22 did not run. The hot failure's benchmark directory is named `..._iter2` because a
  hot worker runs both iterations in one process; the failure was in iteration 1.
- The rerun's hot Q13 also had real GPU OOMs, in `HASH_GROUP_BY` with a nonzero request
  (2 in iteration 1, 1 in iteration 2); they recovered. No other Q13 run had a real GPU OOM.
- In the two older-engine runs with host failures, every failing task was an orders
  `GPU_SCAN` task failing on S3 staging, and each was retried once and recovered. [C]

### Runs analysed in depth

| Name | Run directory | Engine | Profile | Result |
| --- | --- | --- | --- | --- |
| HOT-FAIL | `g7e-ee5c1d40-20261208/sf10000-hot/worker013/runs/sf10000/hot/q13/` | `ee5c1d40` | hot, Q13 of a 22-query cell | Failed after 21 s: GPU_SCAN OOM retry limit (100) |
| COLD-FAIL | `g7e-ee5c1d40-20261208/sf10000-cold/worker013/runs/sf10000/cold/q13/` | `ee5c1d40` | cold, Q13 of a 22-query cell | OOM retries until the 600 s timeout |
| NEW-PASS | `ab-engine-sf10000-hot-q13-20261209/ee5c1d40/worker001/runs/sf10000/hot/q13/` | `ee5c1d40` | hot, Q13 alone | 130.0 s, 134.5 s |
| OLD-PASS | `ab-engine-sf10000-hot-q13-20261209/26b5caba/worker001/runs/sf10000/hot/q13/` | `26b5caba` | hot, Q13 alone | 237.7 s, 313.8 s (London: 237.5 s, 240.4 s) |

Every run is a fresh process with the OS page cache dropped, and the effective configs are
identical apart from the Quent output path. Trimmed excerpts of HOT-FAIL, COLD-FAIL and a
passing rerun are in [`logs/`](logs/README.md).

## 3. What happened: the host tier filled, not the GPU

Timeline from HOT-FAIL; offsets in this section are from GPU execution start (02:45:24.529).
COLD-FAIL is the same within about 0.2 s, except for which scan fails (below).

1. Before the query starts, the host tier already counts 20.25 GiB as used while only
   256 MiB of blocks are handed out (02:45:24.529). All four runs show this. [C]
   - The 20 GiB is likely two idle 10 GiB reservations, one per read cache: the default
     local cache and the S3 cache (`N/cucascade/src/io/cache/types.cpp:58`,
     `N/src/scan_manager/sirius_scan_manager.cpp:1543,2626`). The 256 MiB is likely the
     io_uring bounce buffers (4 × 64 MiB). [L]
2. The S3 read cache allocates every 1 MiB chunk of a read when it prepares that read
   (`N/cucascade/src/io/cache/fs_cache.cpp:962`). Beyond its own reservation, the only
   limit is the tier's capacity (`fixed_size_host_memory_resource.cpp:158-174`). Chunks
   that are still downloading cannot be evicted. [C]
3. The tier hits its downgrade trigger 1.35 s into the query (02:45:25.881, a request of
   30,589,059,072 B). Free room is 1 MiB at 25.981 and 0 at 26.575, and it never
   recovers. At query end: `allocated=214748364800 ... free_blocks=10240`, exactly
   200 GiB accounted. [C]
4. Downgrade cannot help. At 25.891 it logs `nothing could be released`. [C]
   - The host-tier pass reclaims only the cache bound in
     `N/src/sirius_context.cpp:1592-1600`, which is the default local cache, never the S3
     cache (`N/src/downgrade/downgrade_executor.cpp:359-372`). [L]
   - No query data has been produced yet, so there is nothing else to spill.
5. First failure at 26.444: customer GPU_SCAN task 5 (pipeline 0) cannot get one 1 MiB
   block without a reservation: `Not enough free blocks ... upstream_tracked_bytes: 1048576,
   only 10240 free blocks available from 1 requested blocks`. All 101 of the customer scan's
   failures look like this. [C] The requester is likely cuDF's small pinned pool growing by
   one block (`small_pinned_host_memory_resource.cpp:310`). [L]
6. From 26.875, the orders scan's S3 reads fail too: 339 `rest_reactor: pinned staging
   exhausted` errors (`rest_reactor.cpp:1269,1288-1305`). This "pinned staging" is the host
   tier itself, borrowed without a reservation, not a separate pool. [C]
7. At 44.373, `task 836 (original task 5) exceeded 100 retries` and the query fails. [C]

In COLD-FAIL the failing tasks are the orders scan's (pipeline 3), not the customer
scan's. [C] All 6,555 host failures inside GPU tasks are orders `GPU_SCAN` attempts: 6,164 on
a wrapped S3 staging failure and 391 directly on `Not enough free blocks`. Each logs one "OOM
at operator" line and one "reschedule" line, 13,110 lines in all. The first staging
failure is at 02:02:23.671, 3.9 s after the SQL began. Retried orders tasks double their
reservation from about 2.9 GB through 5.9, 11.8, 23.5 and 47.1 GB to 73.7 GB, first granted
at 02:03:38.362 (+78.6 s) by spilling 6.0 GB of GPU data. 456 tasks reached retry 14 and 171
reached retry 15 before the kill.

## 4. Was the OOM real? Yes, but recovery acts on the wrong resource

- The host tier really was full by its own accounting. [C] The message is misleading: the
  capacity check fails (`fixed_size_host_memory_resource.cpp:174,214`) while 10 GiB of
  blocks are physically free, likely held by the idle local-cache reservation. [L]
- The engine treats it as a GPU OOM. [C]
  - `gpu_pipeline_task.cpp:566` catches every `rmm::out_of_memory`. The host error is not
    cuCascade's GPU-tracked `cucascade_out_of_memory`, so the log shows
    `requested 0 bytes, global usage 0` (`:581`).
  - cuCascade's `rest_reactor` turns staging failures into `rmm::out_of_memory` on purpose,
    so that the engine retries them (`rest_reactor.cpp:1288-1305`).
  - Each retry doubles the task's GPU reservation floor (`gpu_pipeline_task.hpp:100-108`).
    Retries wait 50 ms and stop after 100 (`gpu_pipeline_executor.cpp:474`, about 559).
- Task 5's GPU reservation grew from 153.7 MB to 73,677.6 MB by retry 10 (02:45:27.875)
  and stayed there until retry 100: 153.7, 307.4, 614.7, 1,229, 2,459, 4,918, 9,835,
  19,671, 39,341, then 73,678 MB. [C]
  - At 02:45:27.872: `[downgrade][reserve] pipeline 0 task 472: needed 73677552352 bytes
    (shortfall 5850981376), downgrade freed 5850980416 bytes`. So 5.85 GB of GPU data was
    spilled so that one customer scan, which needs about 150 MB, could hold the whole GPU
    budget.
  - The run's GPU peak (QueryEnd `peak=73677552352`) is exactly that reservation.
- GPU downgrade requests of 21,669,868,339 B free 0 bytes every time: 15 in HOT-FAIL and
  45,325 in COLD-FAIL, all `request done: 0 batches`. [C]
- COLD-FAIL is a livelock until the 600 s kill. 4,173 OOM lines carry the 73.7 GB
  reservation, and no task got past 15 retries. [C] That fits retried tasks queuing behind
  GPU-sized reservations. [L] From 02:04 on there are about 5,700 GPU monitor requests per
  minute (every 10 ms; the GPU monitor has no back-off) and 59 host requests per minute
  (backed off to 1 s). [C]
- The old engine has the same code (`O/src/pipeline/gpu_pipeline_task.cpp:540-563`,
  `O/src/pipeline/gpu_pipeline_task.hpp:105`), so this misrouting is not new. [C]
- Contrast: hot Q9 logged 54 OOMs and recovered. Those were real CUDA OOMs in HASH_JOIN
  and CONCAT, with requested bytes above zero (for example 327,347,424). [C]

## 5. Config: every key parsed and applied identically by both engines

Nothing was dropped, renamed or ignored. An unknown key stops the extension from loading in
either engine (`O/src/yaml_reader.hpp:500-511`; `N/src/config/block.hpp:274-281`). [C]
"Applied" means the old engine's log or resolved config shows the value; "resolved" means
`ee5c1d40`'s `resolved_config.yaml` shows the same value.

| Key | Value | Old applied | New resolved | Notes |
| --- | --- | --- | --- | --- |
| `memory.gpu.usage_limit_fraction` / `reservation_limit_fraction` | 0.85 / 0.85 | yes | yes | |
| `memory.gpu.downgrade_trigger_fraction` / `downgrade_stop_fraction` | 0.8 / 0.6 | yes | yes | |
| `memory.host.capacity_bytes` | 200Gi | yes | yes | |
| `memory.host.reservation_limit_fraction` | 1.0 | yes | yes | Reservations may take the whole tier; cache overflow and staging are bounded only by capacity |
| `memory.host.downgrade_trigger_fraction` / `downgrade_stop_fraction` | 0.9 / 0.8 | yes | yes | A host request is allocated − 160 GiB, so headroom = 40 GiB − request |
| `memory.host.block_size` / `pool_size` / `initial_number_pools` | 1Mi / 512 / 400 | yes | yes | 200 GiB pinned up front; 1 MiB is also the staging and cache-chunk unit |
| `memory.disk.disk_id` / `capacity_bytes` | 0 / 1Ti | yes | yes | |
| `memory.disk.downgrade_root_dirs` | `/opt/dlami/nvme/spill` | yes | yes | Symlink to the NVMe instance store at `/mnt/datasets`; both engines spilled there |
| `executor.task_creator` / `pipeline` / `downgrade` `.num_threads` | 4 / 4 / 2 | yes | yes | |
| `scan_manager.num_threads` / `backend` | 16 / native | yes | yes | |
| `scan_manager.rest_n_reactors` | 8 | yes | yes | Both logs: "8 reactors (configured)" |
| `scan_manager.max_readahead_scans` | 16 | yes | yes | |
| `scan_manager.rest.max_connections` / `min_mtu` / `conn_max_age_s` / `pin_to_irq_cpus` | 512 / 8000 / 300 / false | yes | yes | Units displayed differently only |
| `scan_manager.cache.mode` | cucs | yes | yes | |
| `scan_manager.cache.eviction` | lru (hot), idle (cold) | yes | yes | The only line that differs between the hot and cold YAMLs |
| `scan_manager.cache.min_prefetching_budget_fraction` | 0.05 | yes | yes | A 10 GiB host reservation per cache instance (`cucascade/src/io/cache/types.cpp:58`) |
| `scan_manager.cache.eviction_threshold_fraction` | 0.8 | yes | yes | Evicts idle chunks above 160 GiB (`types.cpp:183-187`); does not cap allocation |
| `scan_manager.memory_prefetcher.enable` | false | yes | yes | |
| `compression.enable_spill_compression` | true | yes | yes | |
| `operator_params` (scan batch, hash partition, concat, build, broadcast, sort partition) | 2Gi / 2GB / 1GB / 8GB / 8GB / 2GiB / 0 | yes | yes | |

Defaults or behaviour that changed in `ee5c1d40` (none of these are in the YAML):

- `sort_sample_bytes`: was batch-derived (about 2.17 GB), now 0, meaning sample all input
  (`N/src/sirius_config.cpp:103-109` vs `O/src/sirius_config.cpp:95-104`; 9365c364,
  [#2656](https://github.com/sirius-db/sirius/pull/2656)). Irrelevant: Q13 fails in its
  scans. [C]
- New `disk.allow_gds` (default true): disk spills go through a cuCascade io_uring
  O_DIRECT context with its own 256 MiB of staging instead of buffered `pwrite` (f112d078,
  [cuCascade #220](https://github.com/NVIDIA/cuCascade/pull/220)). [C for the code; L that
  GDS was not used]
- The host downgrade monitor now backs off up to 1 s even when a disk tier is configured
  (`N/src/downgrade/downgrade_executor.cpp:821` vs `O/src/downgrade/downgrade_executor.cpp:812`;
  f112d078). The old engine polled every 10 ms: 22,784 host requests in OLD-PASS vs 61 in
  NEW-PASS. [C]
- GPU monitor requests no longer spill the inputs of queued tasks
  (`N/src/downgrade/downgrade_executor.cpp:511`; 3744dcd4). [C]
- cuCascade added `eviction_batch_fraction`; its default of 0.25 equals the old hard-coded
  value and Sirius does not expose it. The new eviction priority is never set by Sirius, so
  all chunks stay at priority 0. [C]
- `uring.n_max_concurrent_scans = 4` is not new: the old log prints the same line
  (`sirius_config.cpp:1577`). It only affects local reads. [C]
- `resolved_config.yaml` omits options not marked "production", for example
  `n_max_concurrent_scans`, `allow_gds`, `queue_depth` and `copy_chunk_bytes`. [C]

## 6. Why it is intermittent

In every run analysed in depth, the host tier fills to within a few MiB of 200 GiB in the
first 1.4–2.3 s of GPU execution. The outcome depends on what is left. [C] Offsets in this
table are from GPU execution start.

| Run | First trigger | Samples at 0 MiB | Samples ≤ 16 MiB | Notes |
| --- | ---: | ---: | ---: | --- |
| HOT-FAIL | +1.35 s | 18 of 24 | 21 of 24 | 81, 31, 1, then 0 MiB from 02:45:26.575; first `bad_alloc` at 26.444 |
| COLD-FAIL | +1.47 s | 588 of 594 | 593 of 594 | 0 MiB from 02:02:23.603; first staging failure at 23.671 |
| NEW-PASS | +1.48 s | 1 of 59 | 9 of 59 | Settled near 102 MiB; touched 0 once, 71 s in |
| OLD-PASS | +2.32 s | 1 of 22,784 | 3,770 of 22,784 | Near 9 MiB for about 20 s (1,898 of the first 2,000 samples) |

Sample counts are not comparable across engines: the host monitor samples every 10 ms in
`26b5caba` and `e6a43ebc` but backs off to 1 s in `ee5c1d40` (section 5).

Mechanism [L]: concurrent cache prepares race for the last free blocks, and the leftover (0
to about 100 MiB) is set by timing. Unreserved 1 MiB requests (S3 staging, small-pinned pool
growth) need exactly that leftover. With a few MiB left, scans proceed and later spills
relieve the pressure; at 0 MiB the first scan fails and nothing on the host side can
recover.

Two questions raised during review:

- Cold Q13 started with an empty read cache. The log line
  `cache summary before reset: fs_cache: global[reads=0 ...]` is uninformative: it reports
  the default context's cache, not the S3 cache
  (`N/src/scan_manager/sirius_scan_manager.cpp:1568,1690,3011-3015`), and reads `reads=0`
  in every run, including at the end of runs that passed. [C] What matters is that every
  attempt starts with an empty S3 cache: each worker is a fresh process, and the runner
  calls `reset_sirius_cache()` before iteration 1. Hot failed in iteration 1, so hot and
  cold started from the same state. The tier fills with chunks still being read into an
  empty cache; no cached data is needed. [L]
- The only YAML difference is `cache.eviction` (idle for cold, lru for hot). It does not
  change the trigger. `idle` drops a chunk as soon as nobody reads it and runs the evictor
  every round (`cucascade/include/cucascade/io/cache/config.hpp:40-47,140`;
  `cucascade/src/io/cache/fs_cache.cpp:2055-2099`); `lru` keeps idle chunks until usage
  passes 160 GiB. [C] Both can only reclaim idle chunks, and in the first 2 s every chunk is
  loading or subscribed. Headroom reached 0 at about the same time either way: +2.0 s hot,
  +2.2 s cold. [C] Cold then stayed at 0 for 10 minutes despite disposing on idle, so the
  held memory is likely not idle cache chunks: they are in flight or subscribed by retried
  scans, or not from the cache at all. [L]

### Host-memory exhaustion across all runs

[`analysis/host-zero-scan.md`](analysis/host-zero-scan.md) lists every episode in which an
unreserved host allocation found no free block, or the derived headroom was at or below
0.5 MiB, across the 20261208 campaign, the Q1–Q13 runs, the Q13-alone pair and the reruns
(all SF100–SF10000 cells; SF100–SF3000 had none). [C] Findings:

- Free host memory hit 0 MiB in many SF10000 queries on all three engines (Q1, Q3–Q10,
  Q12, Q13 and Q17), for up to 16.5 s (rerun cold Q8) without a failed allocation.
- Host failures inside GPU tasks happened only in Q13, plus one `e6a43ebc` Q7 task (cold
  iteration 2: 1 staging failure, 1 task), which recovered.
- In the runs where Q13 exhausted host memory, the episode began 3.4–4.5 s after the SQL
  began, as the scans start: 3.5 s (HOT-FAIL), 3.8 s (COLD-FAIL), 4.2 s (`26b5caba` cold
  iteration 1), 3.4 s and 4.5 s (`e6a43ebc` cold iterations 1 and 2). In the other Q13 runs
  the headroom stayed at 7–24 MiB in the first 30 s, touching 0 at most once, late
  (40.7–72.8 s in).
- `e6a43ebc` cold iteration 1 spent 19.5 s at 0 MiB (1,931 samples) and still passed: its 3
  staging failures and 2 orders-scan task failures each recovered after one retry. In the
  two `ee5c1d40` failures, free memory never came back and every retry only grew the GPU
  reservation.
- Real GPU OOMs (an operator OOM with a nonzero request, or a CUDA allocation failure while
  preparing) occur only in Q9 and in the rerun's hot Q13, and all recovered.

## 7. Error-handling defects and where they came from

Traced from the git history of [sirius-db/sirius](https://github.com/sirius-db/sirius) and
[NVIDIA/cuCascade](https://github.com/NVIDIA/cuCascade) and read-only GitHub lookups; dates
are merge dates. Every defect below is already in `26b5caba`; only
[#2367](https://github.com/sirius-db/sirius/pull/2367) and
[#2744](https://github.com/sirius-db/sirius/pull/2744) are new in `ee5c1d40`. [C]

### Defects

| # | Defect (code at `ee5c1d40`) | Introduced by | Stated intent | Later changes |
| --- | --- | --- | --- | --- |
| D1 | `gpu_pipeline_task.cpp:566` catches every `rmm::out_of_memory` and reschedules it as a GPU OOM | 75b0c933, 2026-02-27, [#364](https://github.com/sirius-db/sirius/pull/364) "Retry mechanism for oom handling in tasks" | Deliberate, for GPU OOM: "When an operator throws rmm::out_of_memory ... reschedule the task". Host OOM not considered. [C]/[L] | [#462](https://github.com/sirius-db/sirius/pull/462) added the `cucascade_out_of_memory` cast, so other OOMs log "requested 0 / global usage 0"; [#2589](https://github.com/sirius-db/sirius/pull/2589) exempts `host_staging_out_of_memory`, but only in the prepare catch (`:783`) [C] |
| D2 | `gpu_pipeline_task.hpp:100-108` doubles the task's GPU reservation floor on every retry of an OOM without a size | b8e8c83b, 2026-08-26, [#1606](https://github.com/sirius-db/sirius/pull/1606) "fuse COUNT-grouped-by-join-key outer joins into a dense-count operator" | Not mentioned in the PR or reviews. Code comment: "Request-size fallback used when an OOM does not expose the failed allocation size." Doubling intended; doing it for host OOMs looks accidental. [L] | Unchanged [C] |
| D3 | 100 retries, 50 ms apart (`gpu_pipeline_executor.cpp:474`, about 559) | Back-off from [#364](https://github.com/sirius-db/sirius/pull/364); limit of 10 from [#462](https://github.com/sirius-db/sirius/pull/462); 100 × 50 ms from 2ac106b2, 2026-05-21, [#732](https://github.com/sirius-db/sirius/pull/732) | Tuned for SF100 Q11 cross-GPU BUILD_PROBE lock contention; [#462](https://github.com/sirius-db/sirius/pull/462): "so that the query does not hang" [C] | [#1253](https://github.com/sirius-db/sirius/pull/1253), [#1956](https://github.com/sirius-db/sirius/pull/1956), [#2007](https://github.com/sirius-db/sirius/pull/2007) moved or renamed it; values unchanged [C] |
| D4 | REST staging `bad_alloc` re-thrown as `rmm::out_of_memory` (`cucascade/src/io/rest/rest_reactor.cpp:1288-1305`) | 34f89bab, 2026-09-28, [#1908](https://github.com/sirius-db/sirius/pull/1908) "add frugal caching and dynamic I/O"; copied to [cuCascade #204](https://github.com/NVIDIA/cuCascade/pull/204) | Deliberate: "It stays an rmm::out_of_memory: the engine retries those, and treats a runtime_error as fatal." Written a month after D2 without addressing it. [C]/[L] | The same PR replaced the reactor's preallocated buffer with unreserved per-request host allocations [C]; [cuCascade #227](https://github.com/NVIDIA/cuCascade/pull/227) added parking when the reactor holds staging |
| D5 | Host downgrade reclaims only the default local I/O context's cache (`downgrade_executor.cpp:359-372`, `sirius_context.cpp:1592-1600`) | b9ac78f7, 2026-11-13, [#2581](https://github.com/sirius-db/sirius/pull/2581) (carries [#2362](https://github.com/sirius-db/sirius/pull/2362), porting [#1933](https://github.com/sirius-db/sirius/pull/1933); cuCascade side [cuCascade #218](https://github.com/NVIDIA/cuCascade/pull/218)) | Documented limit: "Routed (REST) caches are not reclaimed." Before this, host downgrade reclaimed no cache at all. [C] | Open [#2889](https://github.com/sirius-db/sirius/issues/2889) |
| D6a | The read cache allocates every chunk of a read up front (`cucascade/src/io/cache/fs_cache.cpp:962`) | 4c0f1aca, 2026-05-01, [#675](https://github.com/sirius-db/sirius/pull/675); current form 84543810, [#997](https://github.com/sirius-db/sirius/pull/997); copied to [cuCascade #157](https://github.com/NVIDIA/cuCascade/pull/157), [cuCascade #204](https://github.com/NVIDIA/cuCascade/pull/204) | Evictor documented as backpressure; cost under a shared tier not discussed [L] | Related: open [#2606](https://github.com/sirius-db/sirius/issues/2606); closed [#2155](https://github.com/sirius-db/sirius/pull/2155) |
| D6b | Unreserved allocations allowed up to tier capacity (`cucascade/src/memory/fixed_size_host_memory_resource.cpp:158-174`) | Host MR throws `rmm::out_of_memory` since 14aef790, 2025-10-31 ([#92](https://github.com/sirius-db/sirius/pull/92)); capacity-only check since cuCascade's first commit, 2025-12-17 | — | [cuCascade #245](https://github.com/NVIDIA/cuCascade/pull/245) changed reservation keys only [C] |

The code of each defect at `ee5c1d40` (cuCascade at `672f02e`):

- D1: [`src/pipeline/gpu_pipeline_task.cpp:566-589`](https://github.com/sirius-db/sirius/blob/ee5c1d4086ed4c5bd85fedd6d46c627987730ca3/src/pipeline/gpu_pipeline_task.cpp#L566-L589);
  the prepare-path exemption from [#2589](https://github.com/sirius-db/sirius/pull/2589) is at
  [`:783`](https://github.com/sirius-db/sirius/blob/ee5c1d4086ed4c5bd85fedd6d46c627987730ca3/src/pipeline/gpu_pipeline_task.cpp#L783).
- D2: [`src/pipeline/gpu_pipeline_task.hpp:100-108`](https://github.com/sirius-db/sirius/blob/ee5c1d4086ed4c5bd85fedd6d46c627987730ca3/src/pipeline/gpu_pipeline_task.hpp#L100-L108).
- D3: [`src/pipeline/gpu_pipeline_executor.cpp:474`](https://github.com/sirius-db/sirius/blob/ee5c1d4086ed4c5bd85fedd6d46c627987730ca3/src/pipeline/gpu_pipeline_executor.cpp#L474).
- D4: cuCascade [`src/io/rest/rest_reactor.cpp:1288-1305`](https://github.com/NVIDIA/cuCascade/blob/672f02e97e0662d38258fc40380cf726248dd673/src/io/rest/rest_reactor.cpp#L1288-L1305).
- D5: [`src/downgrade/downgrade_executor.cpp:359-372`](https://github.com/sirius-db/sirius/blob/ee5c1d4086ed4c5bd85fedd6d46c627987730ca3/src/downgrade/downgrade_executor.cpp#L359-L372)
  and [`src/sirius_context.cpp:1592-1600`](https://github.com/sirius-db/sirius/blob/ee5c1d4086ed4c5bd85fedd6d46c627987730ca3/src/sirius_context.cpp#L1592-L1600).
- D6a: cuCascade [`src/io/cache/fs_cache.cpp:962`](https://github.com/NVIDIA/cuCascade/blob/672f02e97e0662d38258fc40380cf726248dd673/src/io/cache/fs_cache.cpp#L962).
- D6b: cuCascade
  [`src/memory/fixed_size_host_memory_resource.cpp:158-174`](https://github.com/NVIDIA/cuCascade/blob/672f02e97e0662d38258fc40380cf726248dd673/src/memory/fixed_size_host_memory_resource.cpp#L158-L174).

Also confirmed: f112d078 is [#2367](https://github.com/sirius-db/sirius/pull/2367) (with
[cuCascade #220](https://github.com/NVIDIA/cuCascade/pull/220)); its diff makes the host
monitor back off ("nothing could be released") even with a disk tier, which the PR body
does not mention. 3744dcd4 is [#2744](https://github.com/sirius-db/sirius/pull/2744) "Don't
downgrade queued task inputs". 88502f15 ([#388](https://github.com/sirius-db/sirius/pull/388),
2026-03-05) made cuDF's pinned resource the host tier's `small_pinned_host_memory_resource`,
the earliest path found for an unreserved host-tier allocation inside a GPU operator. [L]

### Order of introduction

1. 2025-10-31, [#92](https://github.com/sirius-db/sirius/pull/92): the host pool throws
   `rmm::out_of_memory`; host and GPU OOMs share one type.
2. 2026-02-27, [#364](https://github.com/sirius-db/sirius/pull/364): D1.
3. 2026-03-05, [#388](https://github.com/sirius-db/sirius/pull/388): cuDF pinned allocations
   come from the host tier. [L]
4. 2026-03-16, [#462](https://github.com/sirius-db/sirius/pull/462): 10-retry limit.
5. 2026-05-01, [#675](https://github.com/sirius-db/sirius/pull/675): D6a.
6. 2026-05-21, [#732](https://github.com/sirius-db/sirius/pull/732): 100 retries × 50 ms.
7. 2026-07-02, [#1042](https://github.com/sirius-db/sirius/pull/1042): each routed S3
   context gets its own cache.
8. 2026-08-26, [#1606](https://github.com/sirius-db/sirius/pull/1606): D2.
9. 2026-09-28, [#1908](https://github.com/sirius-db/sirius/pull/1908): D4 and unreserved
   per-request staging.
10. 2026-11-13, [#2581](https://github.com/sirius-db/sirius/pull/2581): D5.
11. 2026-11-18, [#2589](https://github.com/sirius-db/sirius/pull/2589): host-staging
    exemption, prepare path only.
12. 2026-11-30, [#2744](https://github.com/sirius-db/sirius/pull/2744); 2026-12-02,
    [#2367](https://github.com/sirius-db/sirius/pull/2367).

Attribution [L]: no single commit. The shared error type ([#92](https://github.com/sirius-db/sirius/pull/92)) plus [#364](https://github.com/sirius-db/sirius/pull/364)'s catch-all
misroutes host OOMs; [#388](https://github.com/sirius-db/sirius/pull/388) and [#1908](https://github.com/sirius-db/sirius/pull/1908) make host OOMs reachable inside GPU tasks; [#1606](https://github.com/sirius-db/sirius/pull/1606) turns
each misrouted retry into a doubled GPU reservation; [#675](https://github.com/sirius-db/sirius/pull/675), [#1908](https://github.com/sirius-db/sirius/pull/1908) and [#2581](https://github.com/sirius-db/sirius/pull/2581) are why host
memory never comes back. [#2589](https://github.com/sirius-db/sirius/pull/2589) already states the rule the operator path lacks: "a caller
that sizes GPU reservations from out-of-memory failures should not grow them for this one".

### Existing reports (all open unless noted)

- [#2889](https://github.com/sirius-db/sirius/issues/2889) (2026-12-05) "Include routed S3
  file caches in HOST downgrade reclaim" (D5). A 2026-12-06 comment reproduces `exceeded
  maximum retry limit (100) … OOM at operator GPU_SCAN` on main a8f5293bb7 with the
  `[glob-scale]` S3 test. Closest match.
- [#2599](https://github.com/sirius-db/sirius/issues/2599) (2026-11-13) "GPU OOM retries a
  task 100 times without progress" (D1–D3 symptom, from fuzzing).
- [#2606](https://github.com/sirius-db/sirius/issues/2606): hot-run result collection fails
  under file-cache memory pressure (D6 family).
- [#2688](https://github.com/sirius-db/sirius/issues/2688): SF10000 Q18 stall logging
  `rest_reactor: pinned staging exhausted`.
- [#1621](https://github.com/sirius-db/sirius/issues/1621): the retry-exhaustion error omits
  the exhausted tier.
- [#2155](https://github.com/sirius-db/sirius/pull/2155) (closed unmerged 2026-11-19): would
  have parked staging and capped the cache; superseded by the new I/O code.
- [cuCascade #326](https://github.com/NVIDIA/cuCascade/issues/326): host reservation ledger,
  a broader redesign, not a fix.

## 8. Candidate changes

No commit is proven; the mechanism predates both engines.

Unchanged in `26b5caba` [C]: cache over-commit up to capacity
(`O/cucascade/src/io/cache/fs_cache.cpp:834`;
`O/cucascade/src/memory/fixed_size_host_memory_resource.cpp:171`); unreserved `rest_reactor`
staging (`O/cucascade/src/io/rest/rest_reactor.cpp:1268,1296`); small-pinned pool growth
from the host tier (`O/cucascade/src/memory/small_pinned_host_memory_resource.cpp:250`);
host downgrade bound only to the default cache (`O/src/sirius_context.cpp:1458-1464`); host
OOM handled as a GPU OOM with a doubling floor and 100 retries
(`O/src/pipeline/gpu_pipeline_task.cpp:540-563`, `O/src/pipeline/gpu_pipeline_task.hpp:105`,
`O/src/pipeline/gpu_pipeline_executor.cpp:474`).

Changes that plausibly tip the race [S]. The new engine reaches the trigger about 0.9 s
sooner (1.35–1.48 s vs 2.32 s, from one old run), which points at earlier or more concurrent
S3 reads at scan start:

- ede3b1cc ([#2611](https://github.com/sirius-db/sirius/pull/2611)): overlap bulk file
  reads, limit footer reads.
- 6c53654c ([#2463](https://github.com/sirius-db/sirius/pull/2463)): Parquet coalescing on
  NUMA metadata workers.
- 17c66159 ([#2147](https://github.com/sirius-db/sirius/pull/2147)) and f213cd7d
  ([#2818](https://github.com/sirius-db/sirius/pull/2818)): admission sized from real scan
  sizes.
- 2df01da5 ([#2220](https://github.com/sirius-db/sirius/pull/2220)): preparation payload
  release.
- cuCascade bump 3db0c56 → 672f02e (b46cca75, ebdd4236, f112d078, ce89bd5e; trees diffed
  because both submodule checkouts are shallow):
  - `fs_cache`: per-thread-stream pin retirement now polls its own event
    (`fs_cache.cpp:1556-1610`), which can change how long chunks stay pinned. [S]
  - [cuCascade #229](https://github.com/NVIDIA/cuCascade/pull/229): the eviction-priority
    sweep collects candidates once per round; ordering is unchanged at priority 0. [S, low]
  - `fixed_size_host_memory_resource`: reservations keyed by UUID instead of pointer; same
    accounting. [L]
  - `small_pinned` ([cuCascade #279](https://github.com/NVIDIA/cuCascade/pull/279)):
    changes which slab is chosen but grows the pool as often. [L, not a cause]
  - [cuCascade #311](https://github.com/NVIDIA/cuCascade/pull/311) (new pinned-host pool)
    is not selected by Sirius; [cuCascade #327](https://github.com/NVIDIA/cuCascade/pull/327)
    is a cuDF buffer-type compatibility fix. [C]

Changes that worsen recovery without causing the failure [C]: f112d078
([#2367](https://github.com/sirius-db/sirius/pull/2367), with
[cuCascade #220](https://github.com/NVIDIA/cuCascade/pull/220)) makes the host monitor back
off to 1 s with a disk tier configured, down from 10 ms; 3744dcd4
([#2744](https://github.com/sirius-db/sirius/pull/2744)) makes GPU monitor requests skip
queued-task inputs, so in the failures the GPU monitor freed 0 bytes every time.

## 9. Proposed experiments (not run)

These were proposed before the deterministic SF1 reproduction in
[REPRODUCE.md](REPRODUCE.md), which forces the same failure without the S3 race.

1. Fewer concurrent reads. Copy `balanced-hot.yaml` and set
   `executor.scan_manager.max_readahead_scans: 4` (0 disables readahead). Run hot Q13 on
   `ee5c1d40` five times. Expected: headroom stays at 1 GiB or more in the first 10 s, no
   `pinned staging exhausted` or `Not enough free blocks` lines, 5 of 5 pass. A failure with
   GiB of headroom refutes this root cause.
2. No cuCascade cache on the S3 path: `executor.scan_manager.cache.mode: none`. Expected: no
   host trigger in the first seconds, zero OOMs, a pass (possibly slower). A staging failure
   would refute "cache over-commit fills the tier".
3. Race check across engines. Run unchanged hot Q13 ten times on each engine (fresh process
   each), then `python3 analysis/headroom.py <native logs>`. Expected: every failure reaches
   0 MiB within about 2.2 s of GPU execution start with its first `bad_alloc` at about the
   same moment; every pass keeps a floor above 0; the old engine triggers later (about
   2.3 s) and fails rarely or never.

## 10. Not determined

- Which component holds about 170 GiB at +1.4 s of GPU execution (the logs are info level
  with no per-reservation breakdown).
- Which component makes the customer scan's direct 1 MiB request (small-pinned growth is
  likely).
- Any commit-level attribution for why `ee5c1d40` loses the race more often.
- Whether any host allocation was reachable inside GPU operators before [#388](https://github.com/sirius-db/sirius/pull/388).
- Which commit inside the [#1606](https://github.com/sirius-db/sirius/pull/1606) squash added the doubling.
- The [cuCascade #204](https://github.com/NVIDIA/cuCascade/pull/204) and [cuCascade #227](https://github.com/NVIDIA/cuCascade/pull/227) review discussions of D4 (not fetched).

## 11. Files

- [`logs/`](logs/README.md): trimmed, redacted excerpts of the HOT-FAIL and COLD-FAIL native
  logs and of a passing `ee5c1d40` Q13 run, with each full log's size and SHA256.
- [`analysis/`](analysis/): `host_zero_scan.py` (the scan in section 6), its output
  `host-zero-scan.md`, and `headroom.py` (host headroom over time from one native log).
- [`print_env.txt`](print_env.txt): the full `print_env.sh` output, with the host name
  redacted and the git author line removed; ISSUE.md shows a compact excerpt.
- Kept on the benchmark machine with the raw logs, not published here: the cuCascade source
  diffs between the two engines' submodule commits for `fs_cache` and `small_pinned`, and
  the Sirius commit log between `26b5caba` and `ee5c1d40`, used for section 8.
