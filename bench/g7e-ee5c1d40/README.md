# G7e guide runs on main at `ee5c1d40` (2026-12-08)

This folder runs the [`bench/g7e/guide-26b5caba`](../g7e/guide-26b5caba/README.md)
protocol against Sirius main at `ee5c1d4086ed4c5bd85fedd6d46c627987730ca3`. The YAML,
session SQL, process schedule, evidence checks and reports are unchanged, so results
compare directly with the
[November 23 London results](../g7e/results/guide-ktls-20261123/README.md) measured on
`26b5caba`. `bench/g7e/` stays the `26b5caba` reproduction and is not modified.

Everything a reproduction depends on is pinned in [`manifest.json`](manifest.json):
the engine commit and submodules, toolchain, machine, spill mount, recipes, schedule
and config hashes. The runner reads its engine pin from that file, and
`core/test_reproduction.py` fails if the manifest drifts from the configs or code.

## Layout

| Path | Contents |
| --- | --- |
| [`manifest.json`](manifest.json) | Pinned setup and the list of published results |
| [`config/`](config) | The four guide YAMLs, byte-identical to `guide-26b5caba/configs` |
| [`core/`](core) | Runner: `replay.py` (plan, preflight, report), `supervisor.py` (one process per step), `worker.py` (drives the engine harness), `collect.py` and `validation.py` (evidence), `ktls_guard.py`, and tests |
| [`scripts/`](scripts) | `replay.sh` (entry point), `build_engine.sh`, `setup_nvme_spill.sh` |
| [`results/`](results) | Published run summaries; see its README for the layout |

## Reproduce

On a `g7e.8xlarge`, from this runner checkout:

```bash
# 1. Engine: a separate checkout at the pinned commit, built with its own pixi env.
bash bench/g7e-ee5c1d40/scripts/build_engine.sh ../pin-ee5c1d40-main-20261208

# 2. Local NVMe spill, as in the London runs (instance storage is wiped on stop).
sudo bash bench/g7e-ee5c1d40/scripts/setup_nvme_spill.sh /dev/nvme1n1
sudo modprobe tls

# 3. Run. Preview first with --dry-run; it needs no build, AWS access or data.
bash bench/g7e-ee5c1d40/scripts/replay.sh --sf 1000 --profile hot \
  --source-dir ../pin-ee5c1d40-main-20261208 \
  --input s3://YOUR_SAME_REGION_BUCKET/datasets/tpch_sf1000/ \
  --output /path/to/new-run
```

- `--profile` is `cold`, `hot` or `pinned`. `pinned` also needs `--host-input`, a local
  copy byte-identical to the S3 data.
- `--queries 1,6` selects a subset. `--iterations` defaults to 2 (1 for SF3000 cold).
- `--references <dir>` checks answers against independent CPU results after timing.
- `--output` must not exist yet; without it, a timestamped directory under
  `test_datasets/g7e-guide-output/` is created.

The runner refuses to start unless the engine checkout is at the manifest commit with
no tracked changes, the instance is a `g7e.8xlarge`, the S3 bucket is in the same
region, the Parquet inventory matches the dataset's `manifest.json`, kTLS is active,
and every spill path is writable EC2 instance storage with enough free space.

## Recipes

| Scale | Cold YAML | Hot / pinned YAML | Session threads |
| --- | --- | --- | ---: |
| SF100 / SF300 | `cpu-budget-cold.yaml` | `cpu-budget-hot.yaml` | Engine default |
| SF1000 | `cpu-budget-cold.yaml` | `cpu-budget-hot.yaml` | 24 |
| SF3000 / SF10000 | `balanced-cold.yaml` | `balanced-hot.yaml` | 24 |

Every session also sets `enable_duckdb_fallback = false`. Cold starts a new process for
every query iteration (`--mode isolated`). Hot and pinned start one process per query
and reuse it for that query's iterations (`--mode grouped`). Linux `drop_caches=3`
runs before each process. The CPU-budget preset leaves disk spilling disabled; the
balanced preset spills compressed data to `/opt/dlami/nvme/spill`, which resolves to
`/mnt/datasets/spill`.

## Differences from `guide-26b5caba`

Only what the newer engine requires, plus the folder layout:

- The engine pin is `ee5c1d40`, read from `manifest.json`.
- The TPC-H harness is read from `test/performance/`, where #2766 moved it from
  `test/tpch_performance/` (`HARNESS` in `core/worker.py`). `queries.py` and
  `tpch_pin_columns.py` are byte-identical to `26b5caba`, so existing CPU references
  still match.
- The worker's `open_connection` and `time_query` wrappers forward the harness's new
  keyword arguments (`workload=`, `result_format=`).
- Host-pin evidence also treats the newer native message
  `pinned entry '<t>' cannot serve operator '<op>', trying the next` (#2811) as a scan
  that did not read from its pin.
- Files are grouped into `config/`, `core/` and `scripts/`. Not copied:
  `original-runner-sha256.json` (London campaign provenance) and
  `cpu-budget-pinned.yaml` (unused; `pinned` runs the hot YAML).

The `guide-26b5caba` README describes the timeouts, outputs and answer validation in
full; they apply here unchanged.

## Checks

CPU-only checks of recipe selection, scheduling, evidence parsing and the manifest:

```bash
pixi run python -m unittest discover -s bench/g7e-ee5c1d40/core -p 'test_*.py' -v
```
