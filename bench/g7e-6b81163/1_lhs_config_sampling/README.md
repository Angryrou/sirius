# Latin hypercube sampling of the configuration space

**Status: planned; no runs yet.**
Part of #3054 (configure Sirius for a given workload, dataset and hardware).

The [guide reproduction](../0_reproduce_20261216_guide_13470d33/README.md) measures one point per
cell: the guide's YAML. This study samples the configuration space around it, so that
defaults and the guide YAMLs can be judged against the space rather than against one
point.

## Design

**Space.** The knobs the guide YAMLs set, plus the ones the reproductions showed matter:

| Knob | Range | Why |
| --- | --- | --- |
| `executor.scan_manager.rest_n_reactors` | 2–16 | S3 read concurrency: the CPU-budget YAML uses 4, balanced 8 |
| `executor.scan_manager.rest.max_connections` | 64–512 | CPU-budget 128, balanced 512 |
| `executor.scan_manager.num_threads` | 4–16 | Scan-metadata pool: CPU-budget 8, balanced 16 |
| `executor.scan_manager.max_readahead_scans` | unset, 4–32 | Balanced sets 16 |
| `executor.pipeline.num_threads` | 2–8 | GPU pipeline executors |
| `executor.task_creator.num_threads` | 1–4 | |
| `operator_params.scan_task_batch_size` | 512 MiB–4 GiB | Balanced sets 2 GiB |
| `executor.scan_manager.httpfs_external_file_cache` | false, true | Hot re-fetches Parquet metadata when false (#3187) |
| `executor.scan_manager.cache.eviction` | lru, idle | Hot keeps data in the host cache |

**Sampler.** A Latin hypercube with a fixed seed over the numeric knobs; categorical knobs
are stratified so that each value appears equally often. A sample is one YAML: the
cell's guide YAML with the sample's keys set.

**Protocol.** The shared runner in [`../core/`](../core), with a `study.py` that maps a
sample id to `config/samples/<id>.yaml`. Each sample runs cold and hot with 2
iterations, as the guide does. Two additions come from the `ee5c1d40` variance study:
- one unmeasured pass per dataset prefix before timing, because the first pass over a
  prefix after it sits idle reads at about half rate;
- NIC counters sampled at 1 Hz, to separate network from engine.

**Outputs.** `config/samples/*.yaml`, `samples.csv` (sample id and knob values), the run
records under `results/`, and a main-effects table per knob and cell.

**Budget.** At SF1000 a sample takes about 30 minutes (cold 20, hot 10). 32 samples take
about 16 GPU hours per scale factor.

## Open questions

- Which scale factors: SF1000 alone first, or SF1000 and SF10000.
- Whether pinned joins the sampled profiles.
- Whether 2 iterations are enough, given the ~3% drift between sessions.
