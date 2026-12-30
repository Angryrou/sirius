# G7e benchmarks on main at `6b81163`

TPC-H studies of Sirius main at `6b81163c89e792ccf6366e16c0f3bbbfb12bf7fd` (2026-12-20)
on a `g7e.8xlarge`. Each study folder keeps its own configs, scripts and results; the
runner in `core/` and the setup scripts in `scripts/` are shared. `bench/g7e/` stays
the `26b5caba` London reproduction and is not modified.

| Study | Status |
| --- | --- |
| [`0_reproduce_20261216_guide_13470d33/`](0_reproduce_20261216_guide_13470d33/README.md) | London's December 16 guide matrix on `6b81163`: all 7 cells at SF1000–SF10000 complete; hot within 3% of London; SF10000 1.01× cold and 0.97× hot; cold 1.09× and 1.16× at SF1000 and SF3000, where SF1000 varies with S3's speed on the day ([variance](0_reproduce_20261216_guide_13470d33/VARIANCE.md)) |
| [`1_lhs_config_sampling/`](1_lhs_config_sampling/README.md) | Latin hypercube sampling of the hot cells, confirmed over all 22 queries with settings only: SF1000 −7.1%, SF3000 −39.0%, SF10000 −24.2%. No candidate is adopted yet ([timings](1_lhs_config_sampling/results/ktls-lhs-v2/README.md)). Choosing the SQL settings per query adds about 2% at SF1000 and less that is certain at the larger scales ([LHS v3](1_lhs_config_sampling/results/ktls-lhs-v3/README.md)) |
| [`2_tuning_session/`](2_tuning_session/README.md) | Planned: budgeted tuning sessions seeded by study 1 |

## Run a cell

On a `g7e.8xlarge`, from this runner checkout:

```bash
# Engine: a separate checkout at the pinned commit, built with its own pixi env.
bash bench/g7e-6b81163/scripts/build_engine.sh /mnt/sirius-data/worktrees/pin-6b81163-main-20261221
# Local NVMe spill (instance storage is wiped on stop) and kTLS.
sudo bash bench/g7e-6b81163/scripts/setup_nvme_spill.sh /dev/nvme1n1
sudo modprobe tls

bash bench/g7e-6b81163/scripts/replay.sh --study 0_reproduce_20261216_guide_13470d33 \
  --sf 1000 --profile hot \
  --source-dir /mnt/sirius-data/worktrees/pin-6b81163-main-20261221 \
  --input s3://YOUR_SAME_REGION_BUCKET/datasets/tpch_sf1000_regenerated/ \
  --output /path/to/new-run --dry-run
```

Remove `--dry-run` to run; the preview needs no build, AWS access or data.

- `--study` names a study folder; its `study.py` picks each cell's YAML, session SQL and
  default iterations.
- `--profile` is `cold`, `hot` or `pinned`; `pinned` also needs `--host-input`, a local
  copy byte-identical to the S3 data.
- `--queries 1,6` selects queries, and `--references <dir>` checks answers against
  independent CPU results after timing.

The runner refuses to start unless the engine checkout is at the pinned commit with no
tracked changes, the instance is a `g7e.8xlarge`, the bucket is in the same region, the
Parquet inventory matches the dataset's `manifest.json`, kTLS is active, and every spill
path is writable instance storage with enough free space. Each study's README gives its
full campaign.

## Layout

| Path | Contents |
| --- | --- |
| [`manifest.json`](manifest.json) | The shared pin: engine commit and submodules, toolchain, machine, spill mount, dataset format |
| [`core/`](core) | The runner: plan and preflight (`replay.py`), one process per step (`supervisor.py`), the harness driver (`worker.py`), evidence (`collect.py`, `validation.py`, `ktls_guard.py`) |
| [`scripts/`](scripts) | `replay.sh` (one cell), `run_matrix.sh` (cells in sequence, with `STUDY=<folder>`), `build_engine.sh`, `setup_nvme_spill.sh`, `stage_host_input.sh` |
| `<N>_<study>/` | `study.py`, `manifest.json` (recipes, config hashes, published results), `config/`, `scripts/`, `results/` and tests |

## Checks

CPU-only tests of the runner and of each study, including that every manifest matches
its configs and code:

```bash
pixi run python -m unittest discover -s bench/g7e-6b81163/core -p 'test_*.py'
pixi run python -m unittest discover -s bench/g7e-6b81163/0_reproduce_20261216_guide_13470d33 -p 'test_*.py'
```

## Reference machine

The campaigns used one directory per purpose under `/mnt/sirius-data`: `sirius/` (this
checkout), `worktrees/pin-<hash>-<alias>/` (built engines), `runs/<name>/` (raw campaign
outputs, `status.tsv` and `archives/`) and `scratch/`. A built engine records its
absolute path in its pixi environment, library RPATHs and CMake cache, so build it where
it will stay; moving it means `pixi install --locked` and rewriting the RPATHs.
