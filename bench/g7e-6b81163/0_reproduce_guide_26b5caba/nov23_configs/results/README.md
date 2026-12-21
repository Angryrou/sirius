# Results

TPC-H Q1–Q22 sums in seconds for the [guide reproduction on `6b81163`](../README.md), next to
the [London snapshot](../../../../g7e/results/guide-ktls-20261123/README.md). A cell's value is
its best complete iteration, never a mix of per-query minima. Ratio is this run divided by
London; below 1.00× is faster. All 7 cells are complete and every query ran on the GPU.
None is CPU-validated, because London's CPU reference answers are not in the repository.

![Ratio to London and Q1–Q22 latency by scale factor for cold, hot and pinned: 6b81163 against London 26b5caba](sf-latency.svg)

The left panel is the Ratio column below. [`../scripts/plot_sf_results.py`](../../scripts/plot_sf_results.py)
draws both panels from the dated campaigns' CSVs and leaves out the control.

## Best iteration per cell

| Scale factor | Profile | London `26b5caba` (s) | `6b81163` (s) | Ratio | Run |
| --- | --- | ---: | ---: | ---: | --- |
| SF1000 | cold | 118.017201 | 132.814996 | 1.13× | [20261221-sf1000-cold](20261221-sf1000-cold/summary.json) |
| SF1000 | hot | 45.809267 | 46.553663 | 1.02× | [20261221-sf1000-hot](20261221-sf1000-hot/summary.json) |
| SF1000 | pinned | 26.244293 | 24.353087 | 0.93× | [20261221-sf1000-pinned](20261221-sf1000-pinned/summary.json) |
| SF3000 | cold | 362.445844 | 396.656873 | 1.09× | [20261221-sf3000-cold](20261221-sf3000-cold/summary.json) |
| SF3000 | hot | 273.535501 | 275.162526 | 1.01× | [20261221-sf3000-hot](20261221-sf3000-hot/summary.json) |
| SF10000 | cold | 1906.310348 | 1553.787073 | 0.82× | [20261221-sf10000-cold](20261221-sf10000-cold/summary.json) |
| SF10000 | hot | 2048.194464 | 1579.608721 | 0.77× | [20261221-sf10000-hot](20261221-sf10000-hot/summary.json) |

## Every iteration

| Scale factor | Profile | Iteration | London (s) | `6b81163` (s) | Ratio | Note |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| SF1000 | cold | 1 | 119.584266 | 192.163385 | 1.61× | Read 874 GB at 36.2 Gbit/s: the first pass over the dataset |
| SF1000 | cold | 2 | 118.017201 | 132.814996 | 1.13× | Best; read 871 GB at 52.1 Gbit/s |
| SF1000 | hot | 1 | 140.075371 | 130.117744 | 0.93× |  |
| SF1000 | hot | 2 | 45.809267 | 46.553663 | 1.02× | Best |
| SF1000 | pinned | 1 | 38.024536 | 55.430051 | 1.46× |  |
| SF1000 | pinned | 2 | 26.244293 | 24.353087 | 0.93× | Best |
| SF3000 | cold | 1 | 362.445844 | 396.656873 | 1.09× | Best; one iteration, as in London |
| SF3000 | hot | 1 | 371.765623 | 383.827890 | 1.03× |  |
| SF3000 | hot | 2 | 273.535501 | 275.162526 | 1.01× | Best |
| SF10000 | cold | 1 | 1915.140082 | 1553.787073 | 0.81× | Best; Q13 57.8 s |
| SF10000 | cold | 2 | 1906.310348 | 1554.110117 | 0.82× | Q13 59.2 s |
| SF10000 | hot | 1 | 2048.194464 | 1647.910488 | 0.80× | Q13 68.3 s |
| SF10000 | hot | 2 | 2121.381237 | 1579.608721 | 0.74× | Best; Q13 60.2 s |

Read rates come from the NIC's `rx_bytes`, sampled once a second, over each query's
window.

## Control: the file cache off

SF1000 hot with London's byte-identical `cpu-budget-hot.yaml`, so `httpfs_external_file_cache`
keeps `6b81163`'s default (`false`). It ran right after the study's SF1000 hot cell.

| Arm | Iteration 1 (s) | Iteration 2 (s) | S3 bytes per query, iteration 2 |
| --- | ---: | ---: | ---: |
| Cache on (study) | 130.117744 | 46.553663 | 0.02 MB |
| Cache off ([control](cacheoff-20261221-sf1000-hot/summary.json)) | 132.664050 | 46.665693 | 0.13 MB |

Bytes come from whole one-second samples inside iteration 2's query windows, which cover
27–28 s of its 47 s.

## Campaigns

| Campaign | Cells | Page | Raw outputs on the campaign machine |
| --- | --- | --- | --- |
| 20261221 | SF1000 cold, hot and pinned; SF3000 and SF10000 cold and hot | [20261221.md](20261221.md) | `/mnt/sirius-data/runs/g7e-6b81163-20261221/` |
| cacheoff-20261221 | SF1000 hot, control | [cacheoff-20261221.md](cacheoff-20261221.md) | `/mnt/sirius-data/runs/g7e-6b81163-20261221-control/` |

[`../scripts/publish_results.py`](../../scripts/publish_results.py) writes each campaign's
page, CSVs and run directories, and its entries in the study's
[`manifest.json`](../manifest.json). Incomplete cells are published too, with
`complete: false`, no sum and their first failure.

## Files

| File | Contents |
| --- | --- |
| `<campaign>-summary.csv`, `-iteration-sums.csv`, `-per-query.csv` | Best sums, every iteration sum and every query time, in the London CSV columns |
| `<campaign>-sf<SF>-<profile>/summary.json` | Iteration sums and coverage, per-query proofs, errors, `cpu_validated`, `complete` |
| `…/per-query.csv` | Per-query, per-iteration seconds |
| `…/plan.json` | The executed schedule, engine commit and config |
| `…/provenance.json` | Engine, config, extension and library hashes, EC2 identity, dataset and storage evidence |
| `…/measurements.json` | One record per worker process: command, exit code, timeout, last event, kTLS evidence |
| `…/session.sql`, `…/dataset-manifest.json` | The session SQL and the dataset generation manifest |
| `…/archive.json` | Path, size and SHA256 of the raw archive (native logs, Quent traces, answers), kept outside Git |
| `sf-latency.svg` | The plot |

## Record

- Every cell ran the reference build in the common [`manifest.json`](../../manifest.json)
  (extension `52e01adc…`, native library `0c29871a…`) and passed the GPU-boundary,
  config, Quent, kTLS and host-pin checks.
- London ran in `eu-west-2`; this campaign ran in `us-west-2`.
- The data is regenerated, not proven identical. Each inventory matched its dataset
  `manifest.json`, but the SF10000 manifest hash (`fc76e458…`) differs from London's
  (`18eeeaf6…`), and London recorded no hash for SF1000 or SF3000.
