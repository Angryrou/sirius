# G7e benchmarks on main at `ee5c1d40`

TPC-H studies of Sirius main at `ee5c1d4086ed4c5bd85fedd6d46c627987730ca3` (2026-12-08)
on a `g7e.8xlarge`. Each study folder keeps its own configs, scripts and results; the
runner in `core/` and the setup scripts in `scripts/` are shared. `bench/g7e/` stays
the `26b5caba` reproduction and is not modified.

| Study | Status |
| --- | --- |
| [`0_reproduce_guide_26b5caba/`](0_reproduce_guide_26b5caba/README.md) | London guide configs on `ee5c1d40`: all 13 cells complete; SF10000 runs 0.93× London cold and 0.85× hot; SF100–SF1000 are slower, bound by S3 reads |
| `1_lhs_config_sampling/` | Planned |
| `2_tuning_session/` | Planned |

## Run a cell

On a `g7e.8xlarge`, from this runner checkout:

```bash
# Engine: a separate checkout at the pinned commit, built with its own pixi env.
bash bench/g7e-ee5c1d40/scripts/build_engine.sh /mnt/sirius-data/worktrees/pin-ee5c1d40-main-20261208
# Local NVMe spill (instance storage is wiped on stop) and kTLS.
sudo bash bench/g7e-ee5c1d40/scripts/setup_nvme_spill.sh /dev/nvme1n1
sudo modprobe tls

bash bench/g7e-ee5c1d40/scripts/replay.sh --study 0_reproduce_guide_26b5caba \
  --sf 1000 --profile hot \
  --source-dir /mnt/sirius-data/worktrees/pin-ee5c1d40-main-20261208 \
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
pixi run python -m unittest discover -s bench/g7e-ee5c1d40/core -p 'test_*.py'
pixi run python -m unittest discover -s bench/g7e-ee5c1d40/0_reproduce_guide_26b5caba -p 'test_*.py'
```

## Reference machine

The campaigns used one directory per purpose under `/mnt/sirius-data`: `sirius/` (this
checkout), `worktrees/pin-<hash>-<alias>/` (built engines), `runs/<name>/` (raw campaign
outputs, `status.tsv` and `archives/`) and `scratch/`. A built engine records its
absolute path in its pixi environment, library RPATHs and CMake cache, so build it where
it will stay; moving it means `pixi install --locked` and rewriting the RPATHs.
