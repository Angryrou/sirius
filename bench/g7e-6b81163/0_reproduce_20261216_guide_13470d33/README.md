# Reproducing London's December 16 guide matrix on `6b81163`

We run Sirius main at `6b81163` with the [guide](../../g7e/guide-26b5caba/README.md)'s
presets and session SQL exactly as London ran them on December 16
([results](../../g7e/results/guide-ktls-20261216/README.md), Sirius `13470d33`), at SF1000,
SF3000 and SF10000. Those presets use a 0.95 GPU usage limit, and the session SQL turns
DuckDB's external file cache off. The plot below summarizes the results;
[`results/`](results/README.md) has every number.

## What differs from London's run

`6b81163` is [58 commits](https://github.com/sirius-db/sirius/compare/13470d33...6b81163)
after London's `13470d33`. The configs and session SQL are byte-identical. What differs:

- **Two new defaults, for two of the slowest SF10000 queries:** Q13 streams its RIGHT join
  (#2979), and Q9 computes its profit expression below the join (#2978).
- **Changes with no option:** GPU memory held across tasks (#2957, #3064, #3026); a new
  scheduling order (#2772); join changes (#2933, #2952, #2973); hash PARTITION input
  groups (#2980).
- **Setup:**
  - `us-west-2` rather than `eu-west-2`, with regenerated datasets: same file counts,
    different manifests;
  - the engine's own harness rather than `26b5caba`'s, with the same timed call and
    queries;
  - the guide's original timeouts (300 s and 600 s) rather than 1,800 s;
  - no CPU validation.

[diff-from-20261216-13470d33.md](diff-from-20261216-13470d33.md) has the full comparison: setup, runner, changed defaults, the changes with
no option, and the state of the SF10000 Q13 failure.

## Results and Findings

![Two panels by scale factor for cold, hot and pinned: 6b81163's best as a ratio to London's December 16 best on 13470d33, and both engines' best Q1–Q22 sums](results/sf-latency.svg)

SF1000 pinned is the only pinned cell, as in London; the YAML regions follow the
[recipes](#recipes).

1. **Hot matches London to within 3%, and SF1000 pinned is 2% faster (left panel).** Hot
   runs 1.01×, 1.00× and 0.97× at SF1000, SF3000 and SF10000; pinned runs 0.98×.
2. **SF10000 matches London cold (1.01×) and beats it hot (0.97×).**
   - The two queries with new defaults are faster. Q13 gains 74 s cold and 65 s hot; Q9
     gains 15 s cold and 96 s hot.
   - Other queries run slower, mostly Q20, Q21, Q8 and Q15, by 9–18 s each. Cold loses more
     than the whole gain this way, and hot about two thirds of it.
3. **Cold is slower at SF1000 and SF3000, 1.09× and 1.16×, and SF1000 depends on the day.**
   - A 5-iteration rerun a day later gave a best of 1.32× at SF1000 and 1.10× at SF3000
     ([VARIANCE.md](VARIANCE.md)).
   - SF1000 waits for its S3 reads, whose speed changes from run to run: the same YAML took
     186.8 and 138.3 s within half an hour. All of that difference is scan time.
   - The 1.09× itself is mostly not bandwidth: nearly every query is about 0.5 s slower,
     however much it reads. The cause is unknown.
4. **SF10000 Q13 completed in all four iterations,** in 59.0–61.6 s, against 123.8–147.1 s in
   London. The intermittent host-memory failure (#2977) did not recur. Nothing in `6b81163`
   fixes its cause ([diff-from-20261216-13470d33.md](diff-from-20261216-13470d33.md#sf10000-q13-flaky-failure)).

## Run the campaign

After the [common setup](../README.md#run-a-cell), stage the SF1000 pinned input, then run
the cells one after another; a failed cell does not stop the rest. S3 transfers must not
overlap timed runs.

```bash
B=s3://YOUR_SAME_REGION_BUCKET/datasets
bash bench/g7e-6b81163/scripts/stage_host_input.sh \
  $B/tpch_sf1000_regenerated/ /mnt/datasets/pinned-inputs/sf1000

STUDY=0_reproduce_20261216_guide_13470d33 \
ENGINE=/mnt/sirius-data/worktrees/pin-6b81163-main-20261221 \
INPUT_TEMPLATE="$B/tpch_sf{sf}_regenerated/" \
HOST_INPUT_TEMPLATE='/mnt/datasets/pinned-inputs/sf{sf}' \
  bash bench/g7e-6b81163/scripts/run_matrix.sh /mnt/sirius-data/runs/g7e-6b81163-YYYYMMDD \
    1000:cold 1000:hot 1000:pinned 3000:cold 3000:hot 10000:cold 10000:hot

# Archive the raw outputs; publish run records, CSVs and <campaign>.md into results/.
python3 bench/g7e-6b81163/0_reproduce_20261216_guide_13470d33/scripts/publish_results.py \
  --run-dir /mnt/sirius-data/runs/g7e-6b81163-YYYYMMDD
# Redraw results/sf-latency.svg.
python3 bench/g7e-6b81163/0_reproduce_20261216_guide_13470d33/scripts/plot_sf_results.py
```

## Recipes

London's December 16 recipes, at SF1000 and above:

| Scale | Cold YAML | Hot / pinned YAML | Session SQL |
| --- | --- | --- | --- |
| SF1000 | `cpu-budget-cold.yaml` | `cpu-budget-hot.yaml` | `sf1000-10000.sql` |
| SF3000 / SF10000 | `balanced-cold.yaml` | `balanced-hot.yaml` | `sf1000-10000.sql` |

The four YAMLs set `sirius.memory.gpu.usage_limit_fraction: 0.95`. The session SQL is
`SET enable_duckdb_fallback = false; SET enable_external_file_cache = false; SET threads = 24;`.
Each cell runs 2 iterations, except SF3000 cold with 1, as London did. Cold starts a new
process for every query iteration; hot and pinned start one per query and reuse it for both
iterations. `drop_caches=3` runs before each process. Only the balanced preset spills,
compressed, to local NVMe.

## Files

| Path | Contents |
| --- | --- |
| [`study.py`](study.py) | Each cell's YAML and session SQL, and its default iterations |
| [`manifest.json`](manifest.json) | Config and session hashes, the London reference, recipes, schedule and the published results |
| [`config/`](config) | London's four December 16 YAMLs, and [`config/session/`](config/session) its two session SQL files, byte-identical |
| [`diff-from-20261216-13470d33.md`](diff-from-20261216-13470d33.md) | What differs from London's December 16 run on `13470d33` |
| [`diff-from-20261123-26b5caba.md`](diff-from-20261123-26b5caba.md) | What differs from London's November 23 engine, `26b5caba`, for the archived November 23 campaign |
| [`VARIANCE.md`](VARIANCE.md) | Cold SF1000 and SF3000 repeated 5 times, and what limits them |
| [`scripts/`](scripts) | `publish_results.py`, and the figure scripts `plot_sf_results.py`, `plot_variance.py` and `plot_read_speed.py` |
| [`results/`](results/README.md) | Result tables, the campaign page, run records and the plot |
| [`nov23_configs/`](nov23_configs/README.md) | The earlier campaign on London's November 23 presets, kept as it ran |
| [`test_study.py`](test_study.py) | Recipe, London-identity, hash and manifest checks |
