# Config sampling: SF1000, SF3000 and SF10000 hot

**Status: LHS v2 and v3 are complete, 2026-12-29. All three scales are sampled and confirmed; no
candidate is adopted yet.** [`results/ktls-lhs-v2/`](results/ktls-lhs-v2/README.md) has the final
timings next to London's December 16 results. [`results/ktls-lhs-v3/`](results/ktls-lhs-v3/README.md)
shows what is left if every query gets its own SQL settings: about 2% at SF1000 and less that is
certain at the larger scales.
Part of #3054 (configure Sirius for a given workload, dataset and hardware).

Which settings make each hot cell faster than the published configuration, on the same engine and
machine? Each scale was sampled with a Latin hypercube. Its best configuration then ran all 22
queries against the published one.

## Results

Q1–Q22 in seconds, averaged over the repeated passes. The [final page](results/ktls-lhs-v2/README.md)
lists single passes, so its numbers differ a little. No candidate needs an engine change.

| Scale | Published | Candidate | Hot | First pass, from S3 | Where the gain comes from |
| --- | ---: | ---: | ---: | ---: | --- |
| [SF1000](results/ktls-lhs-v2/sf1000-hot/README.md) | 46.4 | 43.1 | **−7.1%** | not compared | Every query plans and starts faster |
| [SF3000](results/ktls-lhs-v2/sf3000-hot/README.md) | 285.1 | 174.0 | **−39.0%** | −6.4% | Eight queries no longer read S3 again |
| [SF10000](results/ktls-lhs-v2/sf10000-hot/README.md) | 1,544.6 | 1,171.4 | **−24.2%** | −25.8% | Q18 and Q9 spill far less to disk |

Each page has a plot of every query, the split of the time, and what the sampling showed.

1. **Each scale has its own limit, so each needs its own configuration.** At SF1000 every query's data
   fits the cache, at SF3000 the size of the cache decides, and at SF10000 it is spilling.
2. **A setting can help one scale and hurt another.** Host blocks of 4 MiB cost 8% at SF1000 and 37%
   at SF3000, but save 7% at SF10000.
3. **The footer cache and 96 DuckDB threads are in all three candidates.** They only shorten
   planning. That matters most in short queries and in the first pass.
4. **Not every query gains at SF10000.** Q2, Q11, Q16, Q21 and Q22 take 35 s longer together. At
   SF1000 every query is faster, and at SF3000 none is more than 2% slower.

What each candidate changes; a dash means it keeps the published value:

| Setting | SF1000 | SF3000 | SF10000 |
| --- | ---: | ---: | ---: |
| Pipeline threads | 4 → 8 | 4 → 8 | – |
| Scan-manager threads | 8 → 18 | – | – |
| Task-creator threads | 2 → 4 | – | – |
| Host memory | – | 200 → 224 GiB | – |
| Cache starts evicting at | – | 80 → 95% | – |
| Host memory spills from / to | – | 90 / 80 → 98 / 96% | – |
| Prefetch reserve | – | 5 → 1% | – |
| Host block | – | – | 1 → 4 MiB |
| Cache eviction | – | – | `lru` → `idle` |
| Hash partition | – | – | 2 → 8 GB |
| Compress spilled batches from | – | – | 64 → 8 MiB |
| Footer cache | off → on | off → on | off → on |
| DuckDB threads | 24 → 96 | 24 → 96 | 24 → 96 |

## Open decisions

1. **Whether to adopt the candidates,** SF1000 hot first.
2. **Whether to propose the engine patch.** At SF1000 hot, a local patch and a libcudf option bring
   the candidate to 36.5 s, 21.3% below the published time. The patched engine has not run at the
   other scales. [`DESIGN.md`](results/ktls-lhs-v2/DESIGN.md) has the cause and the measurements.

Not covered: the cold cells and the S3 network settings, which stayed at their published values.

## How it was measured

One process per query. Its first pass reads everything from S3 with the machine's file caches
dropped, and the passes after it are hot.

| | SF1000 | SF3000 | SF10000 |
| --- | ---: | ---: | ---: |
| Settings sampled | 11 | 9 | 9 |
| Configurations sampled | 18, each with 9 SQL variants | 18 | 12 |
| Published configuration, repeated | 2 | 2 | 2 |
| Order | one configuration after the other | one query after the other | one query after the other |
| Sampling time | 5.7 h | 5.3 h | 13.2 h |
| Confirming the published configuration, runs × hot passes | 2 × 3 | 2 × 2 | 2 × 1 |
| Confirming the candidate, runs × hot passes | 1 × 3 | 2 × 2 | 2 × 1 |

- **At SF3000 and SF10000, all configurations of a query run back to back** in random order. The
  speed of S3 drifts over hours, and this way they meet about the same speed.
- **The published configuration runs first and last,** which shows any drift that is left.
- **An effect is net of the other settings** and has a 95% interval. It counts only if the interval
  excludes zero.
- **A pass counts** if the query ran on the GPU and its answer matches the published
  configuration's. Rows that tie may differ.
- **Time limits:** at SF3000 and SF10000, twice the published time and at least 60 s. A pass that
  reaches its limit is recorded.

## Folders

`samples/` holds what to run and `results/` what came out. Both are sorted by study version, then
scale, then step:

```text
samples/lhs-v2/sf10000-hot/   sampling/  finalists/  confirm/
samples/lhs-v3/sf10000-hot/   sampling/  confirm/
results/ktls-lhs-v2/          README.md  configs/  sf1000-hot/  sf3000-hot/  sf10000-hot/  probes/
results/ktls-lhs-v3/          README.md  configs/  sf1000-hot/  sf3000-hot/  sf10000-hot/
scripts/
```

| Path | Contents |
| --- | --- |
| [`results/ktls-lhs-v2/`](results/ktls-lhs-v2/README.md) | One configuration per scale: the final timings, every pass and query, and the run manifest |
| `results/ktls-lhs-v2/sf<N>-hot/` | How each scale's configuration was found: its page, figures, `sampling.csv`, `effects.csv`, `confirm.csv`, `candidate.yaml` and `candidate.sql` |
| [`results/ktls-lhs-v2/DESIGN.md`](results/ktls-lhs-v2/DESIGN.md) | Why these settings were sampled, with the single-query probes in `probes/` |
| [`results/ktls-lhs-v3/`](results/ktls-lhs-v3/README.md) | Per-query SQL in the best sessions of v2: the timings, each query's SQL, and one folder of tables per scale |
| [`samples/`](samples) | Per cell: the sessions (`sessions.csv`), the SQL settings (`sql.csv`) and the order they ran in |

SF1000's sampling was version 1 of the study. Its result is part of LHS v2, so it is filed there.

| Script | What it does |
| --- | --- |
| [`lhs_v2.py`](scripts/lhs_v2.py), [`lhs_v3.py`](scripts/lhs_v3.py) | The cells of each version: which settings and values to sample, and the follow-up runs. A new cell starts here |
| [`settings.py`](scripts/settings.py), [`cells.py`](scripts/cells.py) | How each setting changes the YAML or the SQL; every cell by name |
| [`sampler.py`](scripts/sampler.py) → [`run.py`](scripts/run.py) → [`breakdown.py`](scripts/breakdown.py) | Draw the samples, run them, split each pass into its parts |
| [`analyze_v2.py`](scripts/analyze_v2.py), [`analyze_v3.py`](scripts/analyze_v3.py) | Fit the effects, draw the figures and, for v3, choose each query's SQL |
| [`regression.py`](scripts/regression.py), [`plots.py`](scripts/plots.py), [`counters.py`](scripts/counters.py) | The fit; the drawing code; network, disk, memory and GPU once a second |

## Run a cell

A cell is named `VERSION/SCALE/STEP`, like its folder in `samples/`. The engine is the shared pin,
built as in the [benchmark guide](../README.md#run-a-cell). From the repository root:

```bash
study=bench/g7e-6b81163/1_lhs_config_sampling
pixi run python $study/scripts/run.py --cell lhs-v2/sf10000-hot/sampling \
  --source-dir /mnt/sirius-data/worktrees/pin-6b81163-main-20261221 \
  --input s3://YOUR_SAME_REGION_BUCKET/datasets/tpch_sf10000_regenerated/ \
  --output /path/to/new-run
python3 $study/scripts/breakdown.py /path/to/new-run --cell lhs-v2/sf10000-hot/sampling
python3 $study/scripts/analyze_v2.py --scale sf10000-hot
```

An interrupted run resumes where it stopped. The other steps run the same way:

- **`lhs-v2/<scale>/confirm`** runs the published configuration and the candidate twice each.
- **`lhs-v3/<scale>/sampling`** tries the SQL configurations. Afterwards
  `analyze_v3.py --scale <scale> --picks` chooses each query's SQL, and `sampler.py` turns the
  choice into the samples of `lhs-v3/<scale>/confirm`.

The tests need no GPU: `python3 $study/scripts/test_sampling.py`.
