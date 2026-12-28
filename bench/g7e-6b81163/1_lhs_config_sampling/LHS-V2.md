# LHS v2: sample where the gap is

**Status, 2026-12-28: complete for the hot cells. [`results/ktls-lhs-v2/`](results/ktls-lhs-v2/README.md)
has the final timings and [`README.md`](README.md) the findings of every scale.** SF3000 hot and
SF10000 hot were parts B and C. S3 tuning (part A) is on hold, because S3 speed is unstable.
Whether to sample SF1000 hot again on a patched engine (part D) is open. The probes below are done,
including a run on a locally patched engine. Part of #3054.

[Version 1](results/sf1000-hot/README.md) sampled 11 settings at SF1000 hot and found 3.7%. This
plan starts from the hardware instead: measure what the machine can do, see how far each cell is
from it, and sample only the settings that act on that gap.

1. **Version 1 looked in the wrong place.** Its settings act on about 2 of the 47 s.
2. **At SF1000 hot most of the gain needs code.** The settings we had missed take 7–8% off Q1–Q22.
   A small engine patch and one more libcudf option bring it to 21.3%: 46.4 s becomes 36.5 s.
3. **In the other five cells the gap is S3.** They read at 44–54 Gbit/s on average, and this
   machine can read at 101. SF10000 also spends much of its time spilling. Settings can reach both.
4. **Sampling the two larger scales confirmed it:** settings alone take 39.0% off SF3000 hot and
   24.2% off SF10000 hot. SF1000 cold has not been sampled.

## Where the gap is

What the hardware delivers without the engine:

| Path | Limit |
| --- | ---: |
| S3 to host memory | 12.6 GB/s (101 Gbit/s) |
| Host memory to GPU, 1 MiB blocks | 50.6 GB/s |
| GPU memory, reading | 1,100 GB/s |
| Host memory, reading | 205 GB/s |
| Local disk, read / write | 3.6 / 1.8 GB/s |

What each cell needs from its busiest path ([`gaps.csv`](results/probes/gaps.csv), December 21 runs;
cold times are the mean of all iterations):

| Cell | Q1–Q22 (s) | Data over that path | Time at the limit (s) | What the engine reaches | Planning and setup (s) |
| --- | ---: | ---: | ---: | --- | ---: |
| SF1000 hot | 47 | 875 GB to the GPU | 17 | 22 GB/s, GPU 45% busy | 7 |
| SF1000 cold | 159 | 874 GB from S3 | 69 | 44 Gbit/s | 28 |
| SF3000 cold | 415 | 2,799 GB from S3 | 222 | 54 Gbit/s | 52 |
| SF3000 hot | 277 | 1,877 GB from S3 again | 149 | 54 Gbit/s | 9 |
| SF10000 cold | 1,558 | 9,572 GB from S3 | 760 | 49 Gbit/s | not computed |
| SF10000 hot | 1,570 | 9,275 GB from S3 | 736 | 47 Gbit/s | 16 |

SF1000 hot rates are from the five probe queries. Neither the CPU (17% busy at SF1000 cold, 33%
at SF3000 cold) nor GPU memory (21% busy at SF1000 hot) is a limit.

- **S3 reads are slow because each request is one host block.** With 1 MiB blocks the engine sends
  one million small requests per TB. In v1's fill passes, block size was the only setting that
  moved the load time by more than about 5%.
- **SF3000 hot falls off a cliff.** Queries that read up to 122 GB keep it all in the host cache;
  of the 12 that read 130 GB or more, all but Q17 fetch most of it again. The cache starts evicting
  at 80% of 200 GiB, and then drops a quarter at once.
- **SF10000 also spills.** Q9, Q13, Q18 and Q21 take 705 of the 1,570 s. Q18 alone writes 334 GB
  to a disk that takes 1.8 GB/s, in batches too small to be compressed.

## What the probes showed at SF1000 hot

**All 22 queries, 2026-12-25, on a patched engine.** Two rounds, the second in reverse order. Each
time is the sum of the per-query medians of three passes, and all 880 answers match
([`confirm.csv`](results/sf1000-hot/confirm.csv), test 2):

| Engine | Configuration | Round 1 (s) | Round 2 (s) | Change | GPU busy |
| --- | --- | ---: | ---: | ---: | ---: |
| `6b81163`, unmodified | Published | 46.48 | 46.25 | | 41% |
| Patched, pool off | 8 / 18 / 4 threads, footer cache, 96 DuckDB threads | 42.69 | 42.93 | −7.7% | 44% |
| Patched, 1 GiB pool | The same | 40.04 | 40.02 | −13.7% | 48% |
| Patched, 1 GiB pool | The same, and the copy threshold | 36.47 | 36.48 | **−21.3%** | 65% |

- **The patch alone is worth 6.5%** in the same build with the same settings. The copy threshold
  takes another 8.9% off.
- **Every query is faster than published.** Against the settings alone, Q13, Q19 and Q3 gain most
  from the two fixes (20–26%), and Q2 and Q16 gain nothing.
- **The unmodified engine gives the same settings result:** 43.13 s in a separate run that day.
- **The patch** lets cuDF's pinned buffers above 8 KiB come from the pool that cuCascade already
  has. It adds one key, `memory.host.cudf_pinned_pool_bytes`. In five passes of Q6, slow driver
  allocations drop from 1,805 to 1. The C++ unit tests pass, and the aggregate, join and sorting
  tests passed ten times in a row. It is a local build, not a pull request.

**Which part does what,** on five queries:

Q1, Q6, Q9, Q14 and Q21, median of three passes. Answers matched in every pass
([`probes.csv`](results/probes/probes.csv)).

| Change | Five-query sum | Rounds |
| --- | ---: | ---: |
| 8 pipeline, 18 scan-manager, 4 task-creator threads | −2.7% | 1 |
| Footer cache (`SET parquet_metadata_cache = true`) | −2.6% | 1 |
| Footer cache and `SET threads = 96` | −3.3% | 1 |
| Reuse pinned buffers (test library) | −6.6% | 2 |
| `LIBCUDF_KERNEL_PINNED_COPY_THRESHOLD=16777216` | **+4.7%** | 2 |
| Pinned buffers and copy threshold | −12.1% | 1 |
| All of the above | **−18.4%** | 1 |

The published YAML repeated within 1% in each probe.

**Why:** copying to the GPU and computing on it mostly take turns, so neither is busy half the time.
Two things cause that:

- **Pinned buffers are not reused.** libcudf asks for 5–7 per scan task. Sirius pools them only up
  to 8 KiB and calls the driver above that, which holds up the other threads.
- **Small uploads queue behind big ones.** A task needs a 75 KB table on the GPU before it can
  decode, and that waits behind other tasks' 400–600 MB uploads. The copy threshold lets small
  uploads skip the queue.

With both fixed and the settings added, the GPU is 69% busy instead of 45% on these five queries.
**Do not set the copy threshold alone:** it is slower until the buffers are reused.

The five-query numbers and the other scales below used a test library that stands in for the patch.
On all 22 queries it predicted 36.79 s, and the patched engine takes 36.48 s.

**The pool already exists, but no setting turns it on.** cuCascade gained
`pinned_host_pool_memory_resource` in NVIDIA/cuCascade#311, and the pinned version contains it.
Sirius still installs the older allocator with its fixed 8 KiB limit, on `main` too.

**Other scales gain as well, as long as the data is in the cache.** The same test, against the mean
of two published runs:

| Hot, median of the timed passes | Reuse buffers | And the copy threshold |
| --- | ---: | ---: |
| SF100, the same five queries | −2.4% | −5.8% |
| SF1000, the same five queries | −6.6% | −12.1% |
| SF3000 Q1 and Q6, which fit the cache | −6.4%, −16.0% | −11.9%, −22.5% |
| SF3000 Q14, which reads S3 again | no clear effect | no clear effect |

The buffers hold libcudf's lists of column chunks and pages, 8 KiB to 8 MiB each, and reusing
them takes 40–130 MiB of memory per query.

## What v2 samples

The first value is the published one.

**A. SF1000 cold: read S3 faster.** Full grid 288; 16 samples and the published YAML twice; 2.3 h.

| Setting | Values | The number it must move |
| --- | --- | --- |
| `memory.host.block_size` | 1, 2, 4, 8 MiB | S3 read rate |
| `rest_n_reactors` × `rest.max_connections` | 4 × 128, 8 × 128, 8 × 256 | S3 read rate |
| `max_readahead_scans` | 8, 16, 32 | share of chunks that waited for S3 |
| `executor.scan_manager.num_threads` | 8, 18 | setup time |
| `SET threads` | 24, 96 | planning time |
| `SET parquet_metadata_cache` | false, true | planning time |

**B. SF3000 hot: keep the data in the cache. Done:** 285.1 → 174.0 s, with
[a larger cache](results/sf3000-hot/README.md). It ran on all 22 queries, not only on the 12 that
read S3 again.

**C. SF10000: spill less. Done:** 1,544.6 → 1,171.4 s, with
[larger partitions, compressed spills, `idle` eviction and 4 MiB blocks](results/sf10000-hot/README.md).
It ran on all 22 queries, first pass and hot.

**D. SF1000 hot, on the patched engine.** Thread counts, scan batch, block size and copy
threshold may behave differently once copying and computing overlap. About 2.6 h.

**Dropped from v1:** merge batch and late dimension join (no effect), hardware decompression (not
supported here), the evaluator and the join budgets at SF1000 (under 1%; set them per query).

## What every pass records

Version 1 recorded only the time and the S3 bytes, so it could rank settings but not explain them.
Parts B and C recorded these for every pass, and part A should too:

| Recorded | Source |
| --- | --- |
| Planning, setup, scan, other and idle seconds | Quent events |
| GB read from S3 | network counter |
| GB spilled to host memory and to disk, retried tasks | engine log |
| GPU busy | `nvidia-smi dmon --gpm-metrics=2,3,10,20,21`, once a second |
| Network, disk and memory use over time | system counters, once a second (raw runs only) |

The plain `sm` column of `nvidia-smi dmon` is not usable: it showed 75–84% where the detailed
counters show 34–68%.

**How a row leads to the next step:**

| The row shows | The limit is | Try next |
| --- | --- | --- |
| S3 under 80 Gbit/s while scans wait | how S3 is asked | block size, connections, read-ahead |
| S3 bytes in a hot pass | the cache | capacity, eviction threshold |
| Disk writes near 1.8 GB/s | spilling | partition size, spill compression |
| Planning and setup over 10% | file metadata | DuckDB threads, footer cache |
| Link over 45 GB/s | the link | nothing: only fewer bytes help |
| GPU cores over 80% busy | GPU work | evaluator, join plans |
| None of these | the engine waits on itself | an nsys profile, then code |

## How it runs

Parts B and C ran query by query, with all configurations of a query back to back
([method](README.md#how-it-was-measured)). Part A should do the same, because S3 speed drifts by up
to 35% between passes. Part D can keep v1's order, because SF1000 hot does not read S3.

## Decided so far

- **One configuration per scale.**
- **S3 tuning waits** until the hot cells are settled.
- **The candidates are not adopted yet,** at any scale.
- **Engine patch: measured locally, not proposed yet.** The authors of related work should be asked
  first. The copy threshold is libcudf's answer to rapidsai/cudf#15620.

## Not known yet

- What the patched engine gains at SF100, SF3000 and SF10000. Only the test library has run at the
  first two, and nothing at SF10000.
- How much larger host blocks help S3 reads. With 4 MiB, v1's first passes took 40% less time at
  SF1000, on a slow day. On December 27 the first pass took 7% less at SF10000 and no less at
  SF3000. Part A should expect less than v1 suggests.
- Why 4 MiB host blocks slow the hot scan at SF1000 by 8%.
