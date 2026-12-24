# Ablation: `httpfs_external_file_cache` on hot SF100–SF1000

PR #2611 changed `executor.scan_manager.httpfs_external_file_cache` from not present, when DuckDB could cache the bytes it read from S3, to `false` ([DIFFERENCES.md](DIFFERENCES.md#defaults-that-changed-under-the-same-yaml)). None of the four guide YAMLs ([recipes](README.md#recipes)) sets it, so every `ee5c1d40` cell of this study runs with the cache off. The [variance study](VARIANCE.md) found that hot iterations 2–5 read no table data from S3, but still fetch about 0.9 MB of Parquet metadata per query. The hypothesis: with the cache off, every hot query re-fetches that metadata, and the round trips cost time. This ablation runs each S3-bound hot cell twice, back to back, with exactly one change between the arms: the knob set to `true`.

## Findings

![Two panels: hot best ÷ London per SF for the control and with the cache on, and per-query cache on ÷ control at SF100, SF300 and SF1000](results/ablation-file-cache/ablation.svg)

The grey circles are the variance campaign's cells, which ran the published recipe about
two hours before each pair, so their gap to the hollow circles is drift between sessions
(finding 5). The left panel shows finding 1, the right panel finding 2.
[`scripts/plot_ablation.py`](scripts/plot_ablation.py) draws both from the CSVs.

1. **Turning the cache on makes hot iterations 2–5 faster at every SF: 0.83×, 0.89× and
   0.95×** (SF100, SF300, SF1000; medians against the same-day control).
   - Against London's hot best, the cache-on bests are 1.05×, 1.06× and 1.03×, against
     1.25×, 1.20× and 1.09× for the controls.
2. **The saving is roughly constant in seconds, so the relative gain shrinks with SF.**
   - It is 1.84, 2.22 and 2.76 s per Q1–Q22 run.
   - 21, 22 and 20 of 22 queries get faster. Unchanged (≥ 0.99×): Q10 at SF100,
     none at SF300, Q1 and Q6 at SF1000.
3. **The cache removes the metadata bytes.** Per query iteration in iterations 2–5:
   - bytes fall from 0.85 to 0.02 MB, 0.96 to 0.03 MB and
     0.88 to 0.11 MB;
   - packets fall from 158 to 50, 243 to 69 and 654 to 545. At SF1000 the
     packets fall far less than the bytes.
4. **Nothing else changes.**
   - Answers are unchanged: 21 of 22 queries are byte-identical in every iteration of every
     arm, and Q11 differs only in the order of tied rows.
   - The readahead issues nothing in iterations 2–5, and iteration 1, which reads the table
     data, differs by 2.8–3.3% between the arms.
5. **The size of the SF1000 gain is within the drift between sessions** (see [Caveats](#caveats)).

## Setup

- **Engine:** `ee5c1d40` (`ee5c1d4086ed4c5bd85fedd6d46c627987730ca3`), the same build as the
  [variance campaign](VARIANCE.md). All nine runs load the same extension (SHA256 `fdd67f220604baaf…`).
- **The one change:** the treatment's YAML is the study's `cpu-budget-hot.yaml` plus one line:

  ```diff
       scan_manager:
         ...
         rest_n_reactors: 4
  +      httpfs_external_file_cache: true
         cache:
           eviction: lru
  ```

- **Session SQL**, from the study's `recipe()` in both arms: SF100 and SF300
  `SET enable_duckdb_fallback = false;`; SF1000 `SET enable_duckdb_fallback = false; SET threads = 24;`.
- **Iterations:** 5 per arm, hot profile, so one process per query runs its 5 iterations back to
  back after `drop_caches=3`. Iteration 1 reads the table data from S3; the statistics use
  iterations 2–5.
- **Order:** for each SF, the treatment (cache on) ran first and the control (the published
  recipe, cache off) started as soon as it finished. A 1 Hz NIC sampler ran throughout, and
  nothing else ran on the machine.
- **Third reference:** the variance campaign's hot cell for the same SF, cache off, from
  20261210.
- **London:** hot bests of 2 iterations, 8.72, 16.50 and 45.81 s
  ([London summary](../../g7e/results/guide-ktls-20261123/README.md)).

| Scale | Arm | Run directory | UTC |
| --- | --- | --- | --- |
| SF100 | cache on | `g7e-ee5c1d40-efc-20261210` | 2026-12-10 23:12:44–23:19:00 |
| SF100 | control | `g7e-ee5c1d40-efc-20261210-control` | 2026-12-10 23:19:00–23:25:21 |
| SF100 | campaign 20261210 | `g7e-ee5c1d40-variance-20261210` | 2026-12-10 21:31:51–21:38:10 |
| SF300 | cache on | `g7e-ee5c1d40-efc-20261211-sf300` | 2026-12-11 00:20:46–00:28:40 |
| SF300 | control | `g7e-ee5c1d40-efc-20261211-sf300-control` | 2026-12-11 00:28:40–00:36:36 |
| SF300 | campaign 20261210 | `g7e-ee5c1d40-variance-20261210` | 2026-12-10 22:08:04–22:15:24 |
| SF1000 | cache on | `g7e-ee5c1d40-efc-20261211-sf1000` | 2026-12-11 00:36:36–00:50:05 |
| SF1000 | control | `g7e-ee5c1d40-efc-20261211-sf1000-control` | 2026-12-11 00:50:05–01:03:49 |
| SF1000 | campaign 20261210 | `g7e-ee5c1d40-variance-20261210` | 2026-12-10 22:57:28–23:08:42 |

## Results

Q1–Q22 sums in seconds over iterations 2–5, and iteration 1 on its own:

| Scale | Arm | Median | Best | CV | Iteration 1 | Median ÷ control | Saved vs control (s) | Median ÷ London | Best ÷ London |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SF100 | cache on | 9.24 | 9.18 | 0.6% | 45.18 | 0.83× | 1.84 | 1.06× | 1.05× |
| SF100 | control | 11.08 | 10.89 | 1.3% | 46.67 | 1.00× | 0.00 | 1.27× | 1.25× |
| SF100 | campaign 20261210 | 10.97 | 10.82 | 2.0% | 44.50 | 0.99× | 0.11 | 1.26× | 1.24× |
| SF300 | cache on | 17.67 | 17.55 | 1.1% | 101.52 | 0.89× | 2.22 | 1.07× | 1.06× |
| SF300 | control | 19.89 | 19.82 | 1.0% | 98.67 | 1.00× | 0.00 | 1.21× | 1.20× |
| SF300 | campaign 20261210 | 19.27 | 19.11 | 0.6% | 68.74 | 0.97× | 0.62 | 1.17× | 1.16× |
| SF1000 | cache on | 47.56 | 47.40 | 0.8% | 310.35 | 0.95× | 2.76 | 1.04× | 1.03× |
| SF1000 | control | 50.32 | 50.10 | 0.5% | 319.15 | 1.00× | 0.00 | 1.10× | 1.09× |
| SF1000 | campaign 20261210 | 48.69 | 48.40 | 0.5% | 184.00 | 0.97× | 1.63 | 1.06× | 1.06× |

## Per query

Each query's median over iterations 2–5 with the cache on, divided by its median in the control:

| Query | SF100 | SF300 | SF1000 |
| --- | ---: | ---: | ---: |
| Q1 | 0.93× | 0.93× | 1.00× |
| Q2 | 0.81× | 0.87× | 0.87× |
| Q3 | 0.81× | 0.93× | 0.93× |
| Q4 | 0.84× | 0.92× | 0.90× |
| Q5 | 0.83× | 0.72× | 0.95× |
| Q6 | 0.86× | 0.98× | 1.01× |
| Q7 | 0.89× | 0.90× | 0.88× |
| Q8 | 0.87× | 0.87× | 0.92× |
| Q9 | 0.68× | 0.92× | 0.97× |
| Q10 | 0.99× | 0.95× | 0.94× |
| Q11 | 0.72× | 0.74× | 0.83× |
| Q12 | 0.86× | 0.94× | 0.98× |
| Q13 | 0.82× | 0.86× | 0.95× |
| Q14 | 0.90× | 0.95× | 0.95× |
| Q15 | 0.80× | 0.91× | 0.97× |
| Q16 | 0.68× | 0.83× | 0.88× |
| Q17 | 0.78× | 0.93× | 0.92× |
| Q18 | 0.85× | 0.85× | 0.94× |
| Q19 | 0.84× | 0.94× | 0.98× |
| Q20 | 0.76× | 0.88× | 0.97× |
| Q21 | 0.96× | 0.90× | 0.94× |
| Q22 | 0.82× | 0.85× | 0.88× |

- SF100: from 0.68× (Q16) to 0.99× (Q10); unchanged (≥ 0.99×): Q10.
- SF300: from 0.72× (Q5) to 0.98× (Q6); unchanged (≥ 0.99×): none.
- SF1000: from 0.83× (Q11) to 1.01× (Q6); unchanged (≥ 0.99×): Q1 and Q6.
- At SF1000, Q1 and Q6 read only `lineitem`; at SF100 and SF300 the same two queries run at 0.93× and 0.86× (SF100), 0.93× and 0.98× (SF300).

## Network

Iteration 2 begins about 10 ms after iteration 1 ends, so interpolating the 1 Hz counters at a window's ends would hand it part of iteration 1's last, busy second; that artefact once showed 8.7 GB in SF100 hot iteration 2 ([VARIANCE.md](VARIANCE.md)). Only sample intervals that lie wholly inside a query's iterations 2–5 are counted here, and the per-query figure is scaled to the full span and divided by 4. With no job running, the NIC idles at 0.01–0.09 Mbit/s. The ENA allowance counters did not move inside any of these windows.

| Scale | Arm | Whole samples (s of span) | rx (MB) | rx packets | Mean rate (Mbit/s) | MB per query iteration | Packets per query iteration |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| SF100 | cache on | 17 of 38 | 0.67 | 1,528 | 0.32 | 0.022 | 50 |
| SF100 | control | 22 of 45 | 30.11 | 7,041 | 10.95 | 0.848 | 158 |
| SF100 | campaign 20261210 | 27 of 45 | 40.47 | 7,748 | 11.99 | 0.923 | 177 |
| SF300 | cache on | 53 of 73 | 7.12 | 7,686 | 1.07 | 0.033 | 69 |
| SF300 | control | 59 of 82 | 54.71 | 17,795 | 7.42 | 0.962 | 243 |
| SF300 | campaign 20261210 | 57 of 79 | 53.62 | 14,314 | 7.53 | 0.892 | 207 |
| SF1000 | cache on | 175 of 197 | 9.46 | 37,978 | 0.43 | 0.109 | 545 |
| SF1000 | control | 183 of 207 | 63.11 | 46,239 | 2.76 | 0.882 | 654 |
| SF1000 | campaign 20261210 | 179 of 200 | 63.93 | 49,554 | 2.86 | 0.843 | 675 |

The per-query-iteration columns are medians over the 22 queries.

## Checks

- **Config.** Every worker's `resolved_config.yaml` shows `httpfs_external_file_cache: true`
  in the treatment. The control's and the campaign's do not list the key, so they run with its
  default, `false` ([configuration reference](../../../docs/super-sirius/configuration.md)).
- **Runs.** All nine exited 0 with 110 of 110 measurements. The runner's GPU, config and Quent
  evidence checks passed for every query iteration. CPU validation was not requested, as in the
  published campaigns.
- **Readahead.** Every hot iteration 2–5 in all nine runs logged `issued=0`. Every candidate
  split was `nothing_to_issue`, apart from 6 `fell_behind` outcomes in total.
- **S3.** None of the 198 native worker logs holds a retry, 503 or SlowDown line. cuCascade's
  REST reactor logs every retry at WARN.
- **Answers.** Per SF there are 330 answer files: 22 queries × 5 iterations × 3 runs. 21 of the
  22 queries are byte-identical across all 15 of their files. Q11, which orders by `value`
  descending, differs only in the order of tied rows. Its files hold a single set of rows at
  each SF: 92,698 rows at SF100 (10 distinct files of 15),
  280,725 at SF300 (15 of 15) and 936,989 at SF1000 (15 of 15).
- **Study files.** SF300 and SF1000 ran the treatment study copied to
  [`results/ablation-file-cache/efc_on/`](results/ablation-file-cache/efc_on/study.py).
  - `config/cpu-budget-hot-efc.yaml` is byte-identical to the one that ran: SHA256
    `0984616ac09b0439bc9fd5acc72e3109441d5095b1de60be5d179c585e3e5fdb`, the `config_sha256` in all three treatment run records.
  - `study.py` ran with SHA256 `b2352525b219623a6b5399929feed1912ed05727da0ee54402dfa67d3bb8a0b8`, the `study_sha256` in the SF300 and SF1000 run
    records. The copy differs from it in two ways: `REAL` is `HERE.parents[2] / "study.py"`
    instead of the reference machine's absolute path, and this repository's black formatting
    adds a blank line after the docstring. Its own SHA256 is
    `ea8caf6b70634574ab5271136db577cf90bdb3bfbdb79dda39d43bf66fdc347f`.
  - SF100 ran an earlier `study.py` (`577d072bb6024993e47ce71d35e12907c129c04dc991f0d59dcb9f59e0ae3048`) that accepted only SF100 and returned the same
    YAML and the same session SQL.
  - The controls ran this study's `study.py` (`8a5f8767ad09fd7556badd847c1b9fd56dbacb81331bca04ced21f3c74f8d38d`).

## Caveats

- **The SF1000 gain is within drift.** The controls ran 3.2% (SF300) and 3.3% (SF1000) slower than the
  campaign's cells about two hours earlier (1.0% at SF100), against a within-arm CV of
  0.5–1.3%. Against the campaign's cell the cache-on median is 0.92× at SF300 and 0.98× at SF1000. So the
  size of the SF1000 gain, 2.3–5.5%, is no larger than the drift; its direction holds in 20 of 22 queries.
- **Iteration 1 was slow on 20261211 in both arms**, and why is unexplained: 101.52 and 98.67 s at SF300, 310.35 and 319.15 s at SF1000, against the campaign's
  68.74 and 184.00 s. The campaign's hot cells ran right after their cold cells; these ran
  after the prefixes had been idle for 1.5–2 hours, which fits the per-prefix S3 warm-up in
  [VARIANCE.md](VARIANCE.md). But each control's iteration 1, right after the treatment's, was
  not faster. Iterations 2–5 read no table data, so this does not touch the comparison.
- **SF1000's remaining packets are unverified.** With the cache on, SF1000 still exchanges
  545 packets per query iteration, against 50 at SF100. The
  configuration reference says the cache leaves ETag and size checks unaffected, and SF1000 has
  90 files against 14 at SF100, so per-file checks would fit. The logs do not show it.
- **Cold and pinned were not tested.** The cache lives in the DuckDB process, and cold starts a
  new process for every query iteration, so cold is not expected to gain across iterations.
- **One pair per SF**, with 4 timed iterations per arm. The treatment always ran first, so if S3
  warm-up favoured either arm, it favoured the control.

## How it was measured

- The runner (`bench/g7e-ee5c1d40/core/`) at this commit ran each arm as a `run_matrix.sh` cell.
  Each query iteration's time is the harness's `query_end` seconds from the workers'
  `events.jsonl`, the same value as in `summary.json`.
- An arm's median and best are over the Q1–Q22 sums of iterations 2–5. A query's ratio divides
  its median over iterations 2–5 with the cache on by its median in the control.
- The NIC sampler read `/sys/class/net/<nic>/statistics/{rx_bytes,rx_packets}` and the ENA
  counters from `ethtool -S` once per second, and logged them with the same clock as the events'
  `wall_ns`.
- The readahead numbers come from the per-query `[readahead]` line in each worker's native log.
  The S3 check scans every native log line, with its timestamp removed, for 503, SlowDown, retry
  and throttle.
- The answers come from the answer files the runner records for every query iteration.
- The analysis scripts ran on the reference machine and are not part of this repository; the
  CSVs and `summary.json` below hold their output.

## Reproduce

After the [common setup](../README.md#run-a-cell), run each pair back to back.
[`efc_on/study.py`](results/ablation-file-cache/efc_on/study.py) finds this study's `study.py`
relative to itself, so it works from any checkout; new run records carry its SHA256 as
`study_sha256`.

```bash
S=bench/g7e-ee5c1d40/0_reproduce_guide_26b5caba
ENGINE=/path/to/pin-ee5c1d40   # built with scripts/build_engine.sh
INPUT='s3://YOUR_SAME_REGION_BUCKET/datasets/tpch_sf{sf}_regenerated/'
for sf in 100 300 1000; do
  # Treatment: the cache on.
  STUDY=$PWD/$S/results/ablation-file-cache/efc_on ENGINE=$ENGINE INPUT_TEMPLATE=$INPUT \
    REPLAY_ARGS='--iterations 5' \
    bash bench/g7e-ee5c1d40/scripts/run_matrix.sh /path/to/runs/efc-sf$sf $sf:hot
  # Control: the published recipe, straight after, into its own run directory.
  STUDY=0_reproduce_guide_26b5caba ENGINE=$ENGINE INPUT_TEMPLATE=$INPUT \
    REPLAY_ARGS='--iterations 5' \
    bash bench/g7e-ee5c1d40/scripts/run_matrix.sh /path/to/runs/efc-sf$sf-control $sf:hot
done
```

Both arms write a cell named `sf<SF>-hot`, so keep them in separate run directories.

## Files

| Path | Contents |
| --- | --- |
| [`results/ablation-file-cache/ablation.svg`](results/ablation-file-cache/ablation.svg) | The figure, drawn by [`scripts/plot_ablation.py`](scripts/plot_ablation.py) from the CSVs |
| [`results/ablation-file-cache/iteration-sums.csv`](results/ablation-file-cache/iteration-sums.csv) | Q1–Q22 sum per SF, arm (`cache-on`, `control`, `campaign-20261210`), run directory and iteration |
| [`results/ablation-file-cache/per-query.csv`](results/ablation-file-cache/per-query.csv) | Seconds per SF, arm, query and iteration |
| [`results/ablation-file-cache/network.csv`](results/ablation-file-cache/network.csv) | Per SF, arm, query and window (iterations 1–5, and `2-5` for the span from iteration 2's start to iteration 5's end): the window's length, the whole-sample seconds inside it, and the rx bytes, rx packets and five ENA allowance-counter deltas over those whole samples. Most single hot iterations 2–5 are shorter than one sample, so their rows hold zeros; use the `2-5` rows |
| [`results/ablation-file-cache/summary.json`](results/ablation-file-cache/summary.json) | Per SF and arm: run window, config and study evidence, iteration sums, median, best, CV, ratios to the control, the campaign and London, readahead and S3 checks, network totals; per-query ratios and the answer checks |
| [`results/ablation-file-cache/efc_on/`](results/ablation-file-cache/efc_on/study.py) | The treatment study that ran for SF300 and SF1000: `study.py` (with a relative `REAL` path, see [Checks](#checks)) and `config/cpu-budget-hot-efc.yaml`. It is not under this study's `config/`, which `test_study.py` pins to `manifest.json` |

## Update 2026-12-23: the footer cache

**Recommendation: use the footer cache and keep `httpfs_external_file_cache` at `false`.** It is
as fast as cache on, without the extra downloads on small files.

A [reply on #3187](https://github.com/sirius-db/sirius/issues/3187#issuecomment-7911380526)
proposed it as a third setup, next to the two compared above:

| Setup | `httpfs_external_file_cache` | Session SQL added | What DuckDB keeps between queries |
| --- | --- | --- | --- |
| Control, cache off | `false` | none | nothing it read from S3 |
| Cache on | `true` | none | the bytes it read from S3 |
| **Footer cache (recommended)** | `false` | `SET parquet_metadata_cache = true;` | only the parsed Parquet footers |

![Left: hot best ÷ London at SF100, SF300 and SF1000 for cache on, the control with the cache off, and the footer cache. Right: GET requests of the first EXPLAIN over 1,000 small files for the same three setups](results/ablation-file-cache/footer_cache/footer-cache.svg)

Names and marks are those of the first figure; the footer cache is green.

### Hot speed

All three setups were run again, 5 iterations each, in two rounds of opposite order. So these
numbers compare with each other, not with the tables above. Statistics are over iterations 2–5
of both rounds.

| Scale | Setup | Median (s) | Median ÷ control | Saved vs control (s) | Best ÷ London | S3 per query (MB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| SF100 | control, cache off | 10.65 | 1.00× | 0.00 | 1.20× | 0.90 |
| SF100 | cache on | 8.87 | 0.83× | 1.78 | 1.00× | 0.02 |
| SF100 | **footer cache** | 8.83 | 0.83× | 1.82 | 1.00× | 0.02 |
| SF300 | control, cache off | 19.00 | 1.00× | 0.00 | 1.14× | 0.89 |
| SF300 | cache on | 17.08 | 0.90× | 1.92 | 1.03× | 0.03 |
| SF300 | **footer cache** | 17.05 | 0.90× | 1.96 | 1.03× | 0.03 |
| SF1000 | control, cache off | 48.45 | 1.00× | 0.00 | 1.05× | 0.91 |
| SF1000 | cache on | 46.73 | 0.96× | 1.72 | 1.01× | 0.11 |
| SF1000 | **footer cache** | 46.36 | 0.96× | 2.09 | 1.01× | 0.11 |

- **The footer cache is as fast as cache on.** Their medians differ by 0.2–0.8%, too little to
  rank them.
- **Both help almost every query:** 22 of 22 at SF100 and SF300, and 20 of 22 at SF1000.
- **The rounds agree** within about 1% for every setup, so drift does not explain the gains.

### Many small files

The first `EXPLAIN` over a glob of 1,000 Parquet files of 0.55 MB, below the 1,024-file limit
for reading footer statistics. A local server stood in for S3 and counted every request:

| Setup | Footer reads | Whole-file reads | Data read (MB) |
| --- | ---: | ---: | ---: |
| control, cache off | 1,001 | 0 | 525 |
| cache on | 1,001 | 1,000 | 1,072 |
| **footer cache** | 1,001 | 0 | 525 |

Cache on brings back the whole-file reads that #2611 removed; the footer cache does not. A second
`EXPLAIN` read one footer in every setup, and running the query made the same requests in all
three.

### Checks and limits

- All 18 cells completed with 110 of 110 measurements. Answers are identical across the three
  setups, apart from the order of tied rows in Q11.
- Two SF1000 processes, both with the footer cache, retried a table-data read after a connection
  reset. That affects only iteration 1, which is not scored.
- The small-files counts are exact, but they come from a local server, so its times mean
  nothing for S3 and are not reported.
- Like the runs above, this is `ee5c1d40`. On the later `6b81163`, SF1000 hot no longer gained
  from cache on (46.55 against 46.67 s), because each query re-read only 0.13 MB. SF100 and SF300
  have not been run there.

### Reproduce this update

```bash
S=bench/g7e-ee5c1d40/0_reproduce_guide_26b5caba
# One footer-cache cell; the other two setups are under "Reproduce" above.
STUDY=$PWD/$S/results/ablation-file-cache/footer_cache ENGINE=$ENGINE INPUT_TEMPLATE=$INPUT \
  REPLAY_ARGS='--iterations 5' \
  bash bench/g7e-ee5c1d40/scripts/run_matrix.sh /path/to/runs/footer-cache-sf100 100:hot
# The small-files counts.
pixi run --manifest-path $ENGINE/pixi.toml python $S/scripts/count_footer_requests.py \
  --source-dir $ENGINE
```

| Path | Contents |
| --- | --- |
| [`footer_cache/study.py`](results/ablation-file-cache/footer_cache/study.py) | The published recipe plus the one line of session SQL |
| [`iteration-sums.csv`](results/ablation-file-cache/footer_cache/iteration-sums.csv), [`per-query.csv`](results/ablation-file-cache/footer_cache/per-query.csv), [`network.csv`](results/ablation-file-cache/footer_cache/network.csv) | The three setups in both rounds, as `control`, `cache-on` and `footer-cache` |
| [`small-files.csv`](results/ablation-file-cache/footer_cache/small-files.csv) | Requests per setup and step, from [`scripts/count_footer_requests.py`](scripts/count_footer_requests.py) |
| [`footer-cache.svg`](results/ablation-file-cache/footer_cache/footer-cache.svg) | The figure, from [`scripts/plot_footer_cache.py`](scripts/plot_footer_cache.py) |
