**Title:** bug: a host-memory `bad_alloc` inside a GPU operator is retried as a GPU OOM, doubling the task's GPU reservation until the retry limit

**Describe the bug**

When the pinned host memory tier has no room left, a host allocation that a GPU operator makes
without a reservation fails with `std::bad_alloc: out_of_memory: Not enough free blocks
available in fixed_size_host_memory_resource`. The operator catch in `gpu_pipeline_task.cpp`
handles it as a GPU OOM and reschedules the task with its GPU reservation doubled. Nothing on
that path frees host memory, so every retry fails the same way: the reservation grows to the
GPU's limit and the query fails at the 100-retry limit, with an error that names a GPU OOM
and not the host tier.

**Steps to reproduce**

Sirius `ee5c1d40` release build (`pixi run make`), TPC-H SF1 on local disk, about 12 s. A
pinned `lineitem` fills an 864 MiB host tier to its last MiB; a scan of `orders` then needs
1 MiB of host memory.

1. Data, from DuckDB's TPC-H generator:

   ```bash
   export SIRIUS=/path/to/sirius   # built at ee5c1d40
   DUCKDB=$SIRIUS/sirius-duckdb/build/release/duckdb
   "$DUCKDB" gen.duckdb -c "INSTALL tpch; LOAD tpch; CALL dbgen(sf = 1)"
   for t in orders lineitem; do
     mkdir -p data/$t && "$DUCKDB" gen.duckdb -c "COPY $t TO 'data/$t/part.0.parquet' (FORMAT parquet)"
   done
   ```

2. In the engine's Python, `$SIRIUS/.pixi/envs/default/bin/python`:

   ```python
   import duckdb, os
   open("host.yaml", "w").write("sirius:\n  memory:\n    host:\n      capacity_bytes: 864Mi\n")
   os.environ.update(SIRIUS_CONFIG_FILE=os.path.abspath("host.yaml"), SIRIUS_LOG_DIR=os.path.abspath("logs"))
   con = duckdb.connect(config={"allow_unsigned_extensions": "true"})
   con.execute(f"LOAD '{os.environ['SIRIUS']}/sirius-duckdb/build/release/extension/sirius/sirius.duckdb_extension'")
   con.execute("SET enable_duckdb_fallback = false")
   con.execute("CALL pin_table('data/lineitem/*.parquet', tier='host', name='lineitem', compression=false)").fetchall()
   con.execute("SELECT sum(o_custkey) FROM read_parquet('data/orders/*.parquet')").fetchall()
   ```

3. The last statement raises:

   ```text
   _duckdb.Error: Sirius GPU execution failed: GPU pipeline task exceeded maximum retry limit (100) for original task 0: OOM at operator GPU_SCAN (index 0)
   ```

   <details><summary>Native log (<code>logs/sirius_*.log</code>), timestamps and repeats cut</summary>

   ```text
   [info] [sirius_context.cpp:295] [host_pool] HOST:0 QueryEnd … query=2 allocated=904921088 bytes … free_blocks=77
   [warning] [gpu_pipeline_task.cpp:307] Pipeline 0: GPU_SCAN (id=0) threw during input materialization or execute: std::bad_alloc: out_of_memory: Not enough free blocks available in fixed_size_host_memory_resource. total_bytes: 1048576, upstream_tracked_bytes: 1048576, only 56 free blocks available from 1 requested blocks.
   [warning] [gpu_pipeline_task.cpp:591] Pipeline 0: OOM at operator GPU_SCAN (id=0, index 0/2), requested 0 bytes (0.00 MB), global usage 0 bytes (0.00 MB), peak allocated 18913024 bytes (18.04 MB), bytes to materialize input 0 bytes (0.00 MB), reservation 97499960 bytes (92.98 MB), rescheduling task 0
   [warning] [gpu_pipeline_executor.cpp:496] GPU Pipeline Executor: reschedule (retry 1/100) for task 0 (original task 0), resuming from operator index 0: OOM at operator GPU_SCAN (index 0)
   … retries 2–100 repeat these lines; the reservation goes 195 MB, 390 MB, … 49,920 MB, then 96,877 MB from retry 10 on …
   [error] [gpu_pipeline_executor.cpp:476] GPU Pipeline Executor: task 100 (original task 0) exceeded 100 retries at operator index 0 — terminating query: OOM at operator GPU_SCAN (index 0)
   ```

   </details>

   The first line is the pin's end: 863 MiB of the 864 MiB tier is allocated. With 2 MiB left,
   the same scan fails at once with a correctly reported host `bad_alloc`; with 3 MiB it
   passes. `compression=false` matters (a compressed pin reserves its full size first), and so
   does disabling fallback (otherwise the query falls back to the CPU and succeeds).

P.S. Earlier releases fail the same way: DuckDB v2.0.1 with its Sirius release
(`INSTALL sirius`, `e6a43ebc`) gives the same error at the same 864 MiB edge.

**Expected behavior**

A host-tier allocation failure inside a GPU task should not be treated as a GPU OOM: no GPU
reservation growth and no GPU spill. It should trigger host reclaim or wait for host memory,
and an unrecoverable failure should name the host tier.

**Environment details**

Excerpt of `bash print_env.sh` from the `ee5c1d40` checkout:

```text
Sirius      ee5c1d4086ed4c5bd85fedd6d46c627987730ca3, release build
            refactor(transparent): share CPU fallback rules during prepare (#2837)
Submodules  cucascade 672f02e97e0662d38258fc40380cf726248dd673
            duckdb, sirius-duckdb/duckdb 8d78114e90a53823803660bf821f6073ac87da8c
            substrait 922489d3c8c77140b189ad3847554de141378b04
OS          Amazon Linux release 2023.12.20261119
Kernel      6.12.115-140.210.amzn2023.x86_64
CPU         Intel(R) Xeon(R) Platinum 8559C, 32 CPUs, 1 NUMA node
GPU         NVIDIA RTX PRO 6000 Blackwell Server Edition, 97887 MiB
Driver      595.112.07 (CUDA Version: 13.2)
nvcc        Cuda compilation tools, release 13.2, V13.2.51
DuckDB      v2.0.1 (Cyanoptera) 8d78114e90
pixi        0.86.0, environment default (linux-64-cuda13)
libcudf     26.10.02   cuda13_261020221108_2cd6c6c0
librmm      26.10.00   cuda13_261007164415_5ab04250
libkvikio   26.10.00   cuda13_261007164455_5530d767
libnvcomp   5.3.0.16   h7bcfba5_0
cuda        cuda-version 13.5, cuda-nvcc 13.5.37, cuda-cudart 13.5.37
```

**Additional context**

This was first seen as an intermittent failure of TPC-H SF10000 Q13 in G7e benchmark runs on
`ee5c1d40`, with the data on S3 and a 200 GiB host tier. There the S3 read cache filled the
tier, and Q13 failed in 2 of 7 runs: hot at the retry limit after 21 s, cold looping until a
600 s timeout. Runs, native logs and the root-cause analysis:
https://github.com/Angryrou/sirius/tree/g7e-config-tune/bench/g7e-ee5c1d40/0_reproduce_guide_26b5caba/results/flaky-failure-q13

The error message is misleading on its own: the pool refuses an allocation that would take its
`allocated` bytes, which include reservations, past the capacity, but it reports free blocks
(`only 56 free blocks available`; 10,240 at SF10000).

Code involved (at `ee5c1d40`; cuCascade at `672f02e`):

| What | Where | Introduced by |
| --- | --- | --- |
| Every `rmm::out_of_memory` in an operator is rescheduled as a GPU OOM | `src/pipeline/gpu_pipeline_task.cpp:566-589` | #364; host pool throws `rmm::out_of_memory` since #92 |
| GPU reservation floor doubles on each retry of an OOM without a size | `src/pipeline/gpu_pipeline_task.hpp:100-108` | #1606 |
| 100 retries, 50 ms apart | `src/pipeline/gpu_pipeline_executor.cpp:474` | #462, #732 |
| REST staging `bad_alloc` re-thrown as `rmm::out_of_memory`; staging is unreserved | cuCascade `src/io/rest/rest_reactor.cpp:1288-1305` | #1908, NVIDIA/cuCascade#204 |
| HOST downgrade reclaims only the default local cache, never routed S3 caches | `src/downgrade/downgrade_executor.cpp:359-372`, `src/sirius_context.cpp:1592-1600` | #2581 |
| Read cache allocates every chunk of a read up front, bounded only by tier capacity | cuCascade `src/io/cache/fs_cache.cpp:962`, `src/memory/fixed_size_host_memory_resource.cpp:158-174` | #675 |

Possible fixes (for discussion):

1. Treat host-tier exhaustion in the operator catch as #2589 treats `host_staging_out_of_memory` in the prepare catch (`:783`): keep the GPU floor, back off, request HOST downgrade.
2. Include routed S3 caches in HOST downgrade reclaim (#2889).
3. Reserve S3 staging and small-pinned growth, or cap the read cache's up-front allocation.
4. Name the exhausted tier in the retry-limit error (#1621).

Related:

- #2889: routed S3 caches missing from HOST reclaim; a comment shows the same retry-limit signature.
- #2599: GPU OOM retries a task 100 times without progress.
- #2606: hot-run result collection fails under file-cache memory pressure.
- #2688: SF10000 Q18 stall with `rest_reactor: pinned staging exhausted`.
- #1621: the retry-exhaustion error omits the exhausted tier.
- #2155 (closed): parked staging and capped the cache.
