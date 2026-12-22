# Results

TPC-H Q1–Q22 sums in seconds for the [guide reproduction](../README.md), next to the
[London snapshot](../../../g7e/results/guide-ktls-20261123/README.md). A cell's value is
its best complete iteration, never a mix of per-query minima. Ratio is this run divided
by London; below 1.00× is faster. All 13 cells are complete. None is CPU-validated,
because London's CPU reference answers are not in the repository.

![Two panels by scale factor for cold, hot and pinned: ee5c1d40's best as a ratio to London 26b5caba's best, and both engines' best Q1–Q22 sums](sf-latency.svg)

Left: each cell's best ÷ London's best, the Ratio column below; under 1× is faster.
Right: the best Q1–Q22 sums, filled dots for `ee5c1d40` and hollow diamonds for London;
brackets mark best pinned ÷ best hot. The divider marks the switch from the CPU-budget
to the balanced [recipe](../README.md#recipes). The SF10000 points are from the 20261209
rerun, because both 20261208 cells stopped at the [Q13 failure](flaky-failure-q13/README.md).
Both panels are log-scaled.
[`../scripts/plot_sf_results.py`](../scripts/plot_sf_results.py) draws them from the
campaign CSVs.

## Best iteration per cell

| Scale factor | Profile | London `26b5caba` (s) | `ee5c1d40` (s) | Ratio | Run |
| --- | --- | ---: | ---: | ---: | --- |
| SF100 | cold | 37.473543 | 45.302091 | 1.21× | [20261208-sf100-cold](20261208-sf100-cold/summary.json) |
| SF100 | hot | 8.718906 | 11.236100 | 1.29× | [20261208-sf100-hot](20261208-sf100-hot/summary.json) |
| SF100 | pinned | 2.691681 | 2.601348 | 0.97× | [20261208-sf100-pinned](20261208-sf100-pinned/summary.json) |
| SF300 | cold | 53.731252 | 80.782695 | 1.50× | [20261208-sf300-cold](20261208-sf300-cold/summary.json) |
| SF300 | hot | 16.496861 | 20.356126 | 1.23× | [20261208-sf300-hot](20261208-sf300-hot/summary.json) |
| SF300 | pinned | 7.642228 | 7.377845 | 0.97× | [20261208-sf300-pinned](20261208-sf300-pinned/summary.json) |
| SF1000 | cold | 118.017201 | 294.789280 | 2.50× | [20261208-sf1000-cold](20261208-sf1000-cold/summary.json) |
| SF1000 | hot | 45.809267 | 50.382438 | 1.10× | [20261208-sf1000-hot](20261208-sf1000-hot/summary.json) |
| SF1000 | pinned | 26.244293 | 25.308822 | 0.96× | [20261208-sf1000-pinned](20261208-sf1000-pinned/summary.json) |
| SF3000 | cold | 362.445844 | 443.218263 | 1.22× | [20261208-sf3000-cold](20261208-sf3000-cold/summary.json) |
| SF3000 | hot | 273.535501 | 282.593658 | 1.03× | [20261208-sf3000-hot](20261208-sf3000-hot/summary.json) |
| SF10000 | cold | 1906.310348 | 1766.908020 | 0.93× | [20261209-sf10000-cold](20261209-sf10000-cold/summary.json) |
| SF10000 | hot | 2048.194464 | 1733.026538 | 0.85× | [20261209-sf10000-hot](20261209-sf10000-hot/summary.json) |

## Every iteration

An iteration that stopped before Q22 has no sum; its note gives the queries that
finished, next to London's time for the same queries. The two SF10000 failures are the
intermittent [Q13 failure](flaky-failure-q13/README.md).

| Scale factor | Profile | Campaign | Iteration | London (s) | `ee5c1d40` (s) | Ratio | Note |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| SF100 | cold | [20261208](20261208-sf100-cold/summary.json) | 1 | 38.364677 | 62.479097 | 1.63× | |
| SF100 | cold | [20261208](20261208-sf100-cold/summary.json) | 2 | 37.473543 | 45.302091 | 1.21× | Best |
| SF100 | hot | [20261208](20261208-sf100-hot/summary.json) | 1 | 37.379796 | 46.528504 | 1.24× | |
| SF100 | hot | [20261208](20261208-sf100-hot/summary.json) | 2 | 8.718906 | 11.236100 | 1.29× | Best |
| SF100 | pinned | [20261208](20261208-sf100-pinned/summary.json) | 1 | 33.634397 | 26.572776 | 0.79× | |
| SF100 | pinned | [20261208](20261208-sf100-pinned/summary.json) | 2 | 2.691681 | 2.601348 | 0.97× | Best |
| SF300 | cold | [20261208](20261208-sf300-cold/summary.json) | 1 | 57.164075 | 80.782695 | 1.41× | Best |
| SF300 | cold | [20261208](20261208-sf300-cold/summary.json) | 2 | 53.731252 | 88.440673 | 1.65× | |
| SF300 | hot | [20261208](20261208-sf300-hot/summary.json) | 1 | 53.281879 | 96.842649 | 1.82× | |
| SF300 | hot | [20261208](20261208-sf300-hot/summary.json) | 2 | 16.496861 | 20.356126 | 1.23× | Best |
| SF300 | pinned | [20261208](20261208-sf300-pinned/summary.json) | 1 | 14.178257 | 14.126366 | 1.00× | |
| SF300 | pinned | [20261208](20261208-sf300-pinned/summary.json) | 2 | 7.642228 | 7.377845 | 0.97× | Best |
| SF1000 | cold | [20261208](20261208-sf1000-cold/summary.json) | 1 | 119.584266 | 336.253384 | 2.81× | |
| SF1000 | cold | [20261208](20261208-sf1000-cold/summary.json) | 2 | 118.017201 | 294.789280 | 2.50× | Best |
| SF1000 | hot | [20261208](20261208-sf1000-hot/summary.json) | 1 | 140.075371 | 272.360555 | 1.94× | |
| SF1000 | hot | [20261208](20261208-sf1000-hot/summary.json) | 2 | 45.809267 | 50.382438 | 1.10× | Best |
| SF1000 | pinned | [20261208](20261208-sf1000-pinned/summary.json) | 1 | 38.024536 | 37.159110 | 0.98× | |
| SF1000 | pinned | [20261208](20261208-sf1000-pinned/summary.json) | 2 | 26.244293 | 25.308822 | 0.96× | Best |
| SF3000 | cold | [20261208](20261208-sf3000-cold/summary.json) | 1 | 362.445844 | 443.218263 | 1.22× | Best; one iteration, as in London |
| SF3000 | hot | [20261208](20261208-sf3000-hot/summary.json) | 1 | 371.765623 | 411.626426 | 1.11× | |
| SF3000 | hot | [20261208](20261208-sf3000-hot/summary.json) | 2 | 273.535501 | 282.593658 | 1.03× | Best |
| SF10000 | cold | [20261208](20261208-sf10000-cold/summary.json) | 1 | 1915.140082 | — | — | Q13 killed at the 600 s timeout. Q1–Q12: 779.063 s (London 829.149 s) |
| SF10000 | cold | [20261208](20261208-sf10000-cold/summary.json) | 2 | 1906.310348 | — | — | Not run: the cell stopped at its first failure |
| SF10000 | hot | [20261208](20261208-sf10000-hot/summary.json) | 1 | 2048.194464 | — | — | Q13 hit the GPU_SCAN out-of-memory retry limit (100) after 21 s. Q1–Q12: 885.040 s (London 919.117 s) |
| SF10000 | hot | [20261208](20261208-sf10000-hot/summary.json) | 2 | 2121.381237 | — | — | Q1–Q12 only: 875.331 s (London 1004.304 s); Q13 failed in iteration 1 of its process |
| SF10000 | cold | [20261209](20261209-sf10000-cold/summary.json) | 1 | 1915.140082 | 1766.908020 | 0.92× | Best; Q13 135.7 s |
| SF10000 | cold | [20261209](20261209-sf10000-cold/summary.json) | 2 | 1906.310348 | 1808.481955 | 0.95× | Q13 137.7 s |
| SF10000 | hot | [20261209](20261209-sf10000-hot/summary.json) | 1 | 2048.194464 | 1769.075609 | 0.86× | Q13 130.0 s |
| SF10000 | hot | [20261209](20261209-sf10000-hot/summary.json) | 2 | 2121.381237 | 1733.026538 | 0.82× | Best; Q13 124.0 s |

## Campaigns

| Campaign | Cells | Page | Raw outputs on the campaign machine |
| --- | --- | --- | --- |
| 20261208 | All 13; SF10000 cold and hot stopped at Q13 | [20261208.md](20261208.md) | `/mnt/sirius-data/runs/g7e-ee5c1d40-20261208/` |
| 20261209 | SF10000 cold and hot, rerun | [20261209.md](20261209.md) | `/mnt/sirius-data/runs/g7e-ee5c1d40-sf10000-rerun-20261209/` |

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
| `sf-latency.svg` | The plot, drawn by [`../scripts/plot_sf_results.py`](../scripts/plot_sf_results.py) |

## Record

- Every cell ran the reference build in the common [`manifest.json`](../../manifest.json)
  (extension `6c45138e…`, native library `17e53d9f…`) and passed the GPU-boundary,
  config, Quent, kTLS and host-pin checks.
- London ran in `eu-west-2`; these campaigns ran in `us-west-2`. During the SF1000 S3
  comparison in the study's first finding, the NIC's `bw_in_allowance_exceeded` and
  `pps_allowance_exceeded` counters rose.
- The data is regenerated, not proven identical. Each inventory matched its dataset
  `manifest.json` (London's generator commit `8e9a6ef3`), but the SF10000 manifest hash
  (`fc76e458…`) differs from London's (`18eeeaf6…`), and London recorded no hash for the
  other scale factors.
