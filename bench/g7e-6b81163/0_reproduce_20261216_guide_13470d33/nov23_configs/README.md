# November 23 presets on `6b81163` (earlier campaign)

**Superseded by the [December 16 reproduction](../README.md).** This campaign ran London's
November 23 presets with `httpfs_external_file_cache: true` added, and compares them with
London's November 23 results. It is kept as it ran. The study scripts now publish against
the December 16 reference, so to repeat this campaign, pass
`--study bench/g7e-6b81163/0_reproduce_20261216_guide_13470d33/nov23_configs` and publish with the
scripts as they were at commit `8d1374ab`.


We run Sirius main at `6b81163` with the
[`guide-26b5caba`](../../../g7e/guide-26b5caba/README.md) YAMLs, session SQL and process
protocol, plus one YAML line, `httpfs_external_file_cache: true`
([#3187](https://github.com/sirius-db/sirius/issues/3187); its fix is not in `6b81163`). The
results compare directly with the
[November 23 London results](../../../g7e/results/guide-ktls-20261123/README.md) on
`26b5caba`, at SF1000, SF3000 and SF10000. The plot below summarizes them;
[`results/`](results/README.md) has every number.

## Engine changes since `26b5caba`

`6b81163` is [247 commits](https://github.com/sirius-db/sirius/compare/26b5caba...6b81163)
after London's engine, so the same YAMLs run a different engine. The changes that line up
with the results:

- **New defaults for three of the slowest SF10000 queries:**
  - Q9 computes its profit expression below the join (#2978).
  - Q13 streams its RIGHT join and keeps outer joins in batches (#2979, #2952).
  - Q18 reuses the IN subquery's aggregate (#2701).
- **New defaults seen on earlier engines:** Q11 computes its repeated join once (#2798), and
  sorts sample all their input (#2656).
- **Changes with no option:**
  - RAPIDS 26.10 → 26.12 (#2615), and DuckDB v2.0.0 → v2.0.1 (#2686);
  - a new downgrade and scheduling order (#2744, #2746, #2935, #2772);
  - GPU memory held across tasks (#2957, #3064, #3026).

[diff-from-20261123-26b5caba.md](../diff-from-20261123-26b5caba.md) has the full list: every default that changed under the same YAML, the
changes with no option, the runner check and the state of the SF10000 Q13 failure.

## Results and Findings

![Two panels by scale factor for cold, hot and pinned: 6b81163's best as a ratio to London 26b5caba's best, and both engines' best Q1–Q22 sums](results/sf-latency.svg)

SF1000 pinned is the only pinned cell, as in London; the YAML regions follow the
[recipes](#recipes).

1. **SF10000 beats London: 0.82× cold and 0.77× hot (left panel).** Three queries account for
   more than the whole gain. Q9, Q13 and Q18 run 191, 146 and 102 s faster cold, and 154, 177
   and 141 s faster hot. Those are the queries the new defaults above target. The knobs were
   not ablated one by one.
2. **Hot is at parity at SF1000 and SF3000: 1.02× and 1.01×. SF1000 pinned is faster: 0.93×
   (left panel).**
3. **Cold is still slower at SF1000 and SF3000, 1.13× and 1.09×, because of the S3 read rate.**
   - SF1000 cold read the same 871–874 GB in both iterations: 36.2 Gbit/s in the first, 52.1
     in the second, the best.
   - London's 118 s on the same bytes would take about 59 Gbit/s.
   - SF3000 cold has a single iteration, which is the first pass over its dataset.
4. **SF10000 Q13 completed in all four iterations,** in 57.8–68.3 s against 204–240 s in
   London. The intermittent host-memory failure (#2977) did not recur. Nothing in `6b81163`
   fixes its cause ([diff-from-20261123-26b5caba.md](../diff-from-20261123-26b5caba.md#sf10000-q13-flaky-failure)), so one clean campaign does
   not show it is gone.
5. **The file-cache line makes no measurable difference at SF1000 hot on `6b81163`.**
   - The cache-off control took 46.67 s, against 46.55 s with the cache on (0.998×).
   - With the cache off, the best hot iteration fetched about 0.13 MB per query from S3, far
     less than the ~0.9 MB #3187 reported. Most of that re-fetch is already gone here.
   - SF100 and SF300, where #3187 measured the largest effect, were not rerun.

## Run the campaign

After the [common setup](../../README.md#run-a-cell), stage the SF1000 pinned input, then run
the cells one after another; a failed cell does not stop the rest. S3 transfers must not
overlap timed runs. The cache-off control runs right after its treatment cell.

```bash
B=s3://YOUR_SAME_REGION_BUCKET/datasets
bash bench/g7e-6b81163/scripts/stage_host_input.sh \
  $B/tpch_sf1000_regenerated/ /mnt/datasets/pinned-inputs/sf1000

export ENGINE=/mnt/sirius-data/worktrees/pin-6b81163-main-20261221
export INPUT_TEMPLATE="$B/tpch_sf{sf}_regenerated/"
export HOST_INPUT_TEMPLATE='/mnt/datasets/pinned-inputs/sf{sf}'
R=/mnt/sirius-data/runs/g7e-6b81163-YYYYMMDD
STUDY=$PWD/bench/g7e-6b81163/0_reproduce_20261216_guide_13470d33/nov23_configs bash bench/g7e-6b81163/scripts/run_matrix.sh $R 1000:cold 1000:hot
STUDY=$PWD/bench/g7e-6b81163/0_reproduce_20261216_guide_13470d33/nov23_configs/controls/cache_off \
  bash bench/g7e-6b81163/scripts/run_matrix.sh $R-control 1000:hot
STUDY=$PWD/bench/g7e-6b81163/0_reproduce_20261216_guide_13470d33/nov23_configs bash bench/g7e-6b81163/scripts/run_matrix.sh $R \
  1000:pinned 3000:cold 3000:hot 10000:cold 10000:hot

# Archive the raw outputs; publish run records, CSVs and <campaign>.md into results/.
P=bench/g7e-6b81163/0_reproduce_20261216_guide_13470d33/scripts
python3 $P/publish_results.py --run-dir $R
python3 $P/publish_results.py --run-dir $R-control --campaign cacheoff-YYYYMMDD
# Redraw results/sf-latency.svg from the dated campaigns.
python3 $P/plot_sf_results.py
```

## Recipes

The guide's, at SF1000 and above, with one line added to each YAML:

| Scale | Cold YAML | Hot / pinned YAML | Session threads |
| --- | --- | --- | ---: |
| SF1000 | `cpu-budget-cold.yaml` | `cpu-budget-hot.yaml` | 24 |
| SF3000 / SF10000 | `balanced-cold.yaml` | `balanced-hot.yaml` | 24 |

Each `config/<name>.yaml` is `config/guide/<name>.yaml`, byte-identical to London's, with
`httpfs_external_file_cache: true` under `sirius.executor.scan_manager`. Every session sets
`enable_duckdb_fallback = false`. Each cell runs 2 iterations, except SF3000 cold with 1,
as London did. Cold starts a new process for every query iteration; hot and pinned start
one per query and reuse it for both iterations. `drop_caches=3` runs before each process.
Only the balanced preset spills, compressed, to local NVMe.

## Files

| Path | Contents |
| --- | --- |
| [`study.py`](study.py) | Each cell's YAML and session SQL, and its default iterations |
| [`manifest.json`](manifest.json) | Config hashes, the one-line overlay, recipes, schedule, the control and the published results |
| [`config/`](config) | The four YAMLs the study runs; [`config/guide/`](config/guide) holds London's, byte-identical |
| [`controls/cache_off/`](controls/cache_off/study.py) | SF1000 hot with London's YAML, so the cache keeps `6b81163`'s default |
| [`../diff-from-20261123-26b5caba.md`](../diff-from-20261123-26b5caba.md) | What differs from London's engine: runner, defaults, no-option changes, Q13 |
| [`../scripts/`](../scripts) | `publish_results.py` and `plot_sf_results.py` |
| [`results/`](results/README.md) | Result tables, campaign pages, run records and the plot |
| [`test_study.py`](test_study.py) | Recipe, overlay, config-hash and manifest checks |
