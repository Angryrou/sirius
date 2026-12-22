# Results

TPC-H Q1–Q22 sums in seconds for the [December 16 reproduction on `6b81163`](../README.md),
next to [London's December 16 results](../../../g7e/results/guide-ktls-20261216/README.md) on
`13470d33`. A cell's value is its best complete iteration, never a mix of per-query minima.
Ratio is this run divided by London; below 1.00× is faster. All 7 cells are complete and
every query ran on the GPU. None is CPU-validated; London's were.

![Ratio to London 13470d33 and Q1–Q22 latency by scale factor for cold, hot and pinned: 6b81163 against London's December 16 run](sf-latency.svg)

The left panel is the Ratio column below.
[`../scripts/plot_sf_results.py`](../scripts/plot_sf_results.py) draws both panels from the
campaign CSVs.

## Best iteration per cell

| Scale factor | Profile | London `13470d33` (s) | `6b81163` (s) | Ratio | Run |
| --- | --- | ---: | ---: | ---: | --- |
| SF1000 | cold | 127.236905 | 138.867939 | 1.09× | [20261221-sf1000-cold](20261221-sf1000-cold/summary.json) |
| SF1000 | hot | 46.849995 | 47.149585 | 1.01× | [20261221-sf1000-hot](20261221-sf1000-hot/summary.json) |
| SF1000 | pinned | 24.798952 | 24.291980 | 0.98× | [20261221-sf1000-pinned](20261221-sf1000-pinned/summary.json) |
| SF3000 | cold | 359.512951 | 415.241922 | 1.16× | [20261221-sf3000-cold](20261221-sf3000-cold/summary.json) |
| SF3000 | hot | 276.126321 | 276.668104 | 1.00× | [20261221-sf3000-hot](20261221-sf3000-hot/summary.json) |
| SF10000 | cold | 1532.735593 | 1555.078231 | 1.01× | [20261221-sf10000-cold](20261221-sf10000-cold/summary.json) |
| SF10000 | hot | 1620.053409 | 1570.295050 | 0.97× | [20261221-sf10000-hot](20261221-sf10000-hot/summary.json) |

## Every iteration

| Scale factor | Profile | Iteration | London (s) | `6b81163` (s) | Ratio | Note |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| SF1000 | cold | 1 | 160.050664 | 178.423422 | 1.11× | Read 873 GB at 38.9 Gbit/s |
| SF1000 | cold | 2 | 127.236905 | 138.867939 | 1.09× | Best; read 874 GB at 50.0 Gbit/s |
| SF1000 | hot | 1 | 125.320602 | 133.713866 | 1.07× |  |
| SF1000 | hot | 2 | 46.849995 | 47.149585 | 1.01× | Best |
| SF1000 | pinned | 1 | 36.322257 | 31.701068 | 0.87× |  |
| SF1000 | pinned | 2 | 24.798952 | 24.291980 | 0.98× | Best |
| SF3000 | cold | 1 | 359.512951 | 415.241922 | 1.16× | Best; one iteration, as in London; read 2,799 GB at 53.5 Gbit/s |
| SF3000 | hot | 1 | 368.358879 | 390.885257 | 1.06× |  |
| SF3000 | hot | 2 | 276.126321 | 276.668104 | 1.00× | Best |
| SF10000 | cold | 1 | 1553.560464 | 1561.732061 | 1.01× | Read 9,573 GB at 48.7 Gbit/s; Q13 59.5 s |
| SF10000 | cold | 2 | 1532.735593 | 1555.078231 | 1.01× | Best; read 9,571 GB at 48.9 Gbit/s; Q13 59.0 s |
| SF10000 | hot | 1 | 1658.720930 | 1662.243715 | 1.00× | Q13 61.6 s |
| SF10000 | hot | 2 | 1620.053409 | 1570.295050 | 0.97× | Best; Q13 59.3 s |

Read rates come from the NIC's `rx_bytes`, sampled once a second, over each query's
window.

## Campaigns

| Campaign | Cells | Page | Raw outputs on the campaign machine |
| --- | --- | --- | --- |
| 20261221 | SF1000 cold, hot and pinned; SF3000 and SF10000 cold and hot | [20261221.md](20261221.md) | `/mnt/sirius-data/runs/g7e-6b81163-dec16-20261221/` |

The [earlier campaign](../nov23_configs/results/README.md) ran London's November 23 presets.
[`../scripts/publish_results.py`](../scripts/publish_results.py) writes each campaign's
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
| `…/provenance.json` | Engine, config, extension and library hashes, EC2 instance type and region, dataset and storage evidence. Published records name the bucket `YOUR_SAME_REGION_BUCKET` |
| `…/measurements.json` | One record per worker process: command, exit code, timeout, last event, kTLS evidence |
| `…/session.sql`, `…/dataset-manifest.json` | The session SQL and the dataset generation manifest |
| `…/archive.json` | Path, size and SHA256 of the raw archive (native logs, Quent traces, answers), kept outside Git |
| `sf-latency.svg` | The plot |

## Record

- Every cell ran the reference build in the common [`manifest.json`](../../manifest.json)
  (extension `52e01adc…`, native library `0c29871a…`) and passed the GPU-boundary,
  config, Quent, kTLS and host-pin checks.
- London ran in `eu-west-2`; this campaign ran in `us-west-2`.
- The data is regenerated, not proven identical: each inventory matched its own dataset
  `manifest.json`, and the file counts match London's, but every manifest hash differs
  ([DIFF.md](../diff-from-20261216-13470d33.md#setup-differences)).
