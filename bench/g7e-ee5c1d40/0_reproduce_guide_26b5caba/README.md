# Reproducing the guide-26b5caba configs on `ee5c1d40`

We run Sirius main at `ee5c1d40`, unmodified, with the
[`guide-26b5caba`](../../g7e/guide-26b5caba/README.md) YAMLs, session SQL and process
protocol, so the results compare directly with the
[November 23 London results](../../g7e/results/guide-ktls-20261123/README.md) on
`26b5caba`. The plot below summarizes them; [`results/`](results/README.md) has every
number.

## Engine changes since `26b5caba`

The [146 commits](https://github.com/sirius-db/sirius/compare/26b5caba...ee5c1d40) that
`ee5c1d40` adds to `26b5caba` change what the same YAMLs and session SQL
([recipes](#recipes)) run: options the YAMLs leave unset have new defaults, and some
paths changed with no option at all.

- Sorts sample all their input to pick range boundaries; plans add a `SORT_KEY_SAMPLE`
  step after each ORDER BY (#2656).
- Equal joins are computed once: Q11 runs 3 scans instead of 6 (#2798).
- Scans skip Parquet row groups outside a dynamic filter's key range (#2795).
- DuckDB's external file cache is off, so every hot query fetches about 0.9 MB of
  Parquet metadata from S3 again; turning it back on saved 1.8–2.8 s per hot Q1–Q22
  run, 5–17% (#2611).
- Compressed disk spills, used only by the balanced YAMLs, moved to an `O_DIRECT`
  io_uring path (#2367).
- The DuckDB submodule moved from v2.0.0 to v2.0.1 (#2686).

[DIFFERENCES.md](DIFFERENCES.md) has the full list: every changed default with its old
and new values and its effect in these runs, plus the few runner changes the newer
engine needed.

## Results and Findings

![Two panels by scale factor for cold, hot and pinned: ee5c1d40's best as a ratio to London 26b5caba's best, and both engines' best Q1–Q22 sums](results/sf-latency.svg)

SF10000 points are from the 20261209 rerun; the YAML regions follow the
[recipes](#recipes).

1. **At SF100–SF1000, S3 reads cause the slowdown, not query execution.** Cold and hot
   run 1.10–2.50× London, but pinned, which reads host memory, runs 0.96–0.97× (left
   panel).
   - Cold reads its table data from S3 at this machine's rate. London's own engine,
     `26b5caba`, is as slow here: SF1000 cold Q1 + Q6 + Q14 takes 40.0–41.3 s on it and
     41.9 s on `ee5c1d40`, against 14.2 s in London. The rate also varies by day: a
     5-iteration rerun brought the cold bests to 1.18×, 1.23× and 1.51× London
     ([VARIANCE.md](VARIANCE.md)).
   - Hot's best iteration reads its table data from the hot YAML's host cache. From S3
     it fetches only about 0.9 MB of Parquet metadata per query, which DuckDB's file
     cache no longer keeps (#2611). With that cache back on, hot's best came to 1.05×,
     1.06× and 1.03× London (SF100, SF300, SF1000) in back-to-back A/Bs, from 1.25×, 1.20×
     and 1.09× without it ([ABLATION-FILE-CACHE.md](ABLATION-FILE-CACHE.md)). The
     SF1000 change is about the size of the 3% drift between runs two hours apart.
2. **Scanning is 50–77% of the best hot time at SF100–SF1000.** Best pinned ÷ best hot,
   a proxy for the share after the scan, rises from 23% (SF100) to 36% (SF300) to 50%
   (SF1000), the brackets in the right panel. The metadata round trips in finding 1 are
   11–21% of the gap between hot and pinned; the rest is the scan reading from the host
   cache instead of from pinned tables.
3. **At SF3000 the gap narrows, and at SF10000 `ee5c1d40` beats London.** SF3000: 1.22×
   cold, 1.03× hot. SF10000: 0.93× cold, 0.85× hot (left panel).
4. **SF10000 Q13 fails intermittently, because a host-memory shortage is handled as a GPU
   out-of-memory error.** Q13 failed in 2 of the 4 SF10000 cells, once cold and once
   hot (both in 20261208; the 20261209 rerun passed both). See
   [`flaky-failure-q13/`](results/flaky-failure-q13/README.md).

## Run the campaign

After the [common setup](../README.md#run-a-cell), stage the pinned inputs, then run the
cells one after another; a failed cell does not stop the rest. S3 transfers must not
overlap timed runs.

```bash
B=s3://YOUR_SAME_REGION_BUCKET/datasets
for sf in 100 300 1000; do
  bash bench/g7e-ee5c1d40/scripts/stage_host_input.sh \
    $B/tpch_sf${sf}_regenerated/ /mnt/datasets/pinned-inputs/sf$sf
done

STUDY=0_reproduce_guide_26b5caba \
ENGINE=/mnt/sirius-data/worktrees/pin-ee5c1d40-main-20261208 \
INPUT_TEMPLATE="$B/tpch_sf{sf}_regenerated/" \
HOST_INPUT_TEMPLATE='/mnt/datasets/pinned-inputs/sf{sf}' \
  bash bench/g7e-ee5c1d40/scripts/run_matrix.sh /mnt/sirius-data/runs/g7e-ee5c1d40-YYYYMMDD \
    100:cold 100:hot 100:pinned 300:cold 300:hot 300:pinned \
    1000:cold 1000:hot 1000:pinned 3000:cold 3000:hot 10000:cold 10000:hot

# Archive the raw outputs; publish run records, CSVs and <campaign>.md into results/.
python3 bench/g7e-ee5c1d40/0_reproduce_guide_26b5caba/scripts/publish_results.py \
  --run-dir /mnt/sirius-data/runs/g7e-ee5c1d40-YYYYMMDD
# Redraw results/sf-latency.svg.
python3 bench/g7e-ee5c1d40/0_reproduce_guide_26b5caba/scripts/plot_sf_results.py
```

London also staged byte-identical local copies before timing. The staging order does not
affect pinned timings: each pinned cell checks every file's SHA256, the page cache is
dropped before every worker, and pinning is not timed.

## Recipes

Unchanged from `guide-26b5caba`:

| Scale | Cold YAML | Hot / pinned YAML | Session threads |
| --- | --- | --- | ---: |
| SF100 / SF300 | `cpu-budget-cold.yaml` | `cpu-budget-hot.yaml` | Engine default |
| SF1000 | `cpu-budget-cold.yaml` | `cpu-budget-hot.yaml` | 24 |
| SF3000 / SF10000 | `balanced-cold.yaml` | `balanced-hot.yaml` | 24 |

Every session sets `enable_duckdb_fallback = false`. Each cell runs 2 iterations, except
SF3000 cold with 1, as London did. Cold starts a new process for every query iteration;
hot and pinned start one per query and reuse it for both iterations. `drop_caches=3`
runs before each process. Only the balanced preset spills, compressed, to local NVMe.

## Files

| Path | Contents |
| --- | --- |
| [`study.py`](study.py) | Each cell's YAML and session SQL, and its default iterations |
| [`manifest.json`](manifest.json) | Config hashes, recipes, schedule and the published results |
| [`config/`](config) | The four guide YAMLs as of November 23, byte-identical to [`guide-ktls-20261123/configs`](../../g7e/results/guide-ktls-20261123/configs) |
| [`scripts/`](scripts) | `publish_results.py`, and the figure scripts `plot_sf_results.py`, `plot_variance.py` and `plot_ablation.py` |
| [`DIFFERENCES.md`](DIFFERENCES.md) | Runner changes and the defaults that changed under the same YAMLs |
| [`VARIANCE.md`](VARIANCE.md) | Run-to-run variance at SF100–SF1000, 5 iterations per cell |
| [`ABLATION-FILE-CACHE.md`](ABLATION-FILE-CACHE.md) | Hot A/B of `httpfs_external_file_cache` at SF100–SF1000 |
| [`results/`](results/README.md) | Result tables, campaign pages, run records, the variance and ablation data, and the [Q13 failure](results/flaky-failure-q13/README.md) |
| [`test_study.py`](test_study.py) | Recipe, config-hash and manifest checks |
