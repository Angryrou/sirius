# Tuned G7e TPC-H hot results (LHS v2), December 28, 2026

One tuned configuration per scale, found by Latin hypercube sampling, on Sirius `6b81163` and an Oregon `g7e.8xlarge`. Each pass sums Q1–Q22 in seconds. The best sum is the lower of the two passes. All 22 queries of a scale share one YAML and one session SQL.

| Scale | Profile | Pass 1 (s) | Pass 2 (s) | Best sum (s) | December 16 (s) | Time change |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1000 | hot | 149.199 | 42.855 | 42.855 | 46.850 | -8.53% |
| 3000 | hot | 373.712 | 173.515 | 173.515 | 276.126 | -37.16% |
| 10000 | hot | 1,251.579 | 1,157.797 | 1,157.797 | 1,620.053 | -28.53% |

Negative changes mean shorter execution times. The [December 16 snapshot](../../../../g7e/results/guide-ktls-20261216/README.md) ran London's presets on an older engine, `13470d33`, in another region. So the comparison does not isolate the effect of the tuned settings. On this engine and machine, the tuned configurations take 7%, 39% and 24% less time than those presets, averaged over all repeats.

## Measurement protocol

The [shared runner](../../../core) used Sirius `6b81163` with that commit's own timing harness. All [three configurations](configs/) keep the 0.95 GPU usage limit. The [session SQL](sf1000-10000.sql) is the same at every scale: 96 DuckDB threads instead of London's 24, the Parquet footer cache on instead of off, and the DuckDB external file cache and CPU fallback off as in London. The YAMLs differ from London's presets in these settings, and each has a diff:

- **SF1000** ([diff](configs/sf1000-hot.yaml-vs-20261216.diff)): 8 pipeline, 18 scan-manager and 4 task-creator threads. It also writes out sizes that London's preset leaves to the engine, with the same values.
- **SF3000** ([diff](configs/sf3000-hot.yaml-vs-20261216.diff)): 224 GiB of host memory, a cache that evicts only at 95% full, host-memory spilling from 98%, a 1% prefetch reserve and 8 pipeline threads.
- **SF10000** ([diff](configs/sf10000-hot.yaml-vs-20261216.diff)): 8 GB hash partitions, compression of spilled batches from 8 MiB, `idle` cache eviction and 4 MiB host blocks.

Every query ran in a fresh process with the machine's file caches cleared, and the process executed it at least twice before the next query. The two pass columns are the first and second executions. There were no warmup queries. Each query had a time limit, and none reached it.

All data came from same-region S3 using kTLS. The datasets have the same file counts as London's but were generated separately. SF1000 had disk spilling disabled. SF3000 and SF10000 used a 1 TiB local NVMe spill tier.

SF1000 ran on December 25, SF3000 on December 27 and SF10000 on December 28. The table shows the first confirmation run of each scale. The repeats agree: later passes took 42.8–43.5 s at SF1000, 169.8–177.8 s at SF3000 and 1,185.1 s at SF10000. London's presets ran before and after each tuned configuration. All 770 timings returned the same answers as those presets, apart from rows that tie. Unlike London's, the answers have no independent CPU check.

## Saved evidence

[Selected sums](summary.csv) · [Every pass](iteration-sums.csv) · [Per-query timings](per-query.csv) · [Run manifest](manifest.json) · [Reproduction instructions](../../README.md#run-a-cell)

The manifest records the engine and harness revisions, selected pass, config and session hashes, dataset fingerprints and the checksums of the locally retained logs and Quent archives. All 10,683 archived files were checked before publication. In the CSVs, `candidate` is the tuned configuration and `published` is London's preset.

How the configurations were found: [SF1000](sf1000-hot/README.md), [SF3000](sf3000-hot/README.md) and [SF10000](sf10000-hot/README.md). [`DESIGN.md`](DESIGN.md) has the measurements that chose the settings to sample.
