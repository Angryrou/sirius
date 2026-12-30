# SF1000 hot

**Candidate: settings only, 46.4 → 43.1 s (−7.1%). Not adopted yet, 2026-12-27.** It needs no engine
change. [`candidate.yaml`](candidate.yaml) and [`candidate.sql`](candidate.sql) are what ran.

| Change from the published configuration | Published | Candidate |
| --- | ---: | ---: |
| `executor.pipeline.num_threads` | 4 | 8 |
| `executor.scan_manager.num_threads` | 8 | 18 |
| `executor.task_creator.num_threads` | 2 | 4 |
| `SET parquet_metadata_cache` | false | true |
| `SET threads` | 24 | 96 |

![Every query at SF1000 hot: published against the settings-only candidate, with the change of each sampled configuration](latency.svg)

**Every query gets faster, by 4–17%.** The short ones gain most, because the candidate saves a
nearly fixed time per query.

![Where the 46.4 s go: planning and setup, scans, other tasks, and idle time, for four configurations](breakdown.svg)

- **The candidate shortens everything except the scans.** Planning and setup drop from 7.0 to
  4.4 s, and the time with no task running from 0.6 to 0.1 s. Scans stay at 34–35 s.
- **Only the engine patch shortens the scans:** to 31.3 s, and to 27.8 s with libcudf's copy
  threshold. That configuration takes 36.5 s in total (−21.3%). It is a local build, and whether to
  propose it is open ([details](../DESIGN.md#what-the-probes-showed-at-sf1000-hot)).

[`confirm.csv`](confirm.csv) has both full runs behind these figures (December 25, three passes per
query and round, all answers the same).

## What the sampling showed

18 sampled configurations and the published one twice, on December 23. All 4,356 scored passes
completed, with the same answers as the published configuration and nothing read from S3. The two
published sessions, five hours apart, took 46.68 and 46.70 s.

![The change each sampled value makes to the hot time and to the first pass, which loads the data from S3](effects.svg)

1. **The published YAML is already close to the best for SF1000 hot.** The fastest of the 18
   sampled sessions took 44.94 s, 3.7% less.
2. **More CPU threads help a little.** 8 pipeline threads save 1.8%, 18 scan-manager threads
   2.1% and 4 task-creator threads 0.9%. These are the engine's own defaults; the guide's YAML
   lowers all three. With the footer cache and
   more DuckDB threads they make the candidate above.
3. **The published sizes are the best ones tried.** A smaller or larger scan batch costs
   1.7–2.6%, and larger host blocks cost 2.8% (2 MiB) and 8.1% (4 MiB).
4. **The SQL settings barely matter, and the best ones hardly change with the session.** Each moves
   the sum by less than 1%. Picking the best ones per query saves 0.7%. Three queries do react:

   | Query | SQL setting | Change |
   | --- | --- | ---: |
   | Q22 | `nvrtc_jit` | −5.5% |
   | Q9 | larger join budgets | +9.1% |
   | Q13 | 1,024 MiB hash partitions | +17.2% |

5. **Larger host blocks load the data from S3 much faster.** The unscored first pass took
   230–278 s with 1 MiB blocks, 162–188 s with 2 MiB and 134–172 s with 4 MiB. The typical read
   speed rose from 28–36 to 48–58 and 59–82 Gbit/s, although larger blocks read 5–15% more
   data. S3 was slow that day: on December 21 the published 1 MiB blocks loaded in 134 s. So
   the gain may shrink on a fast day. Cold runs were not measured here.
6. **The merge batch and the late dimension join have no clear effect.**
7. **Hardware decompression was never tested.** The engine switches it on only if the GPU reports
   support. None of the nine sessions that asked for it logged that, so its −0.5% is noise.

### The best each session could do

For each session, the fastest SQL configuration of every query, added up:

![Q1–Q22 time of each session: the published SQL, every other SQL configuration, and the cherry-picked best, against the default of 46.7 s](sessions.svg)

| Session | Published SQL (s) | Cherry-picked (s) | Against the default | With luck removed |
| --- | ---: | ---: | ---: | ---: |
| s09, the best | 44.94 | 43.50 | −6.8% | −4.8% |
| s18 | 46.13 | 44.46 | −4.8% | −2.7% |
| s05 | 45.93 | 44.49 | −4.7% | −2.7% |
| Default YAML, two sessions | 46.69 | 44.91 | −3.9% | −1.1% |
| Median of the 18 samples | 47.63 | 46.26 | −0.9% | +1.1% |
| s07, the worst | 52.62 | 49.54 | +6.1% | +8.1% |

- **2–3 points of each gain are luck.** Picking the fastest of 9 or 18 noisy timings always looks
  better than it is. In the two default sessions, the picks from one gained 1.1–1.2% when timed
  in the other, not the 3.2–3.8% they had shown.
- **The ceiling is low.** The fastest pass of each query over all 198 adds up to 42.75 s, 8.4%
  below the default, with even more luck in it. These 11 settings cannot make SF1000 hot much
  faster than that.

## Why SF1000 hot first

- **It repeats.** The second hot iteration took 46.6, 46.7 and 47.1 s in three runs. SF1000
  cold varies by up to 35% ([variance study](../../../../0_reproduce_20261216_guide_13470d33/VARIANCE.md)).
- **It barely touches S3**, so the S3 settings can stay fixed.
- **It has room.** A table scan is running for 35 of its 48 s. With tables pinned in host
  memory, the same queries take 24 s.

## What we know about the settings

From an earlier study of all 272 settings on `ee5c1d40`, re-checked here on `6b81163`:

- **Seven settings can show at SF1000 hot**: scan batch, hash partition, the two join budgets,
  merge batch, expression evaluator and host block size. The rest act on S3, spilling,
  several GPUs or other table formats.
- **A join keeps one hash table only if both join budgets allow it.** So the two are sampled as
  one setting. At SF1000 an unfiltered `orders` needs 22.4 GiB, just above today's 18 GiB, so a
  larger budget can change plans.
- **The compiled evaluator** (`nvrtc_jit`) made six queries 8–27% faster on other hardware.
- **Hardware decompression** has never been measured. Reading cached Parquet is most of the
  time here, so it got one bucket. It turned out not to switch on with this GPU (result 7).
- **The four pipeline threads are always busy:** 3.8 scans run at once on average. GPU memory
  leaves room for more. A typical scan reserves 3–5 GB of 97.5 GB; only the first scans of a
  query reserve 19 GB.

## Config changes since that study

| Change | Effect on this study |
| --- | --- |
| `enable_late_dimension_join` is new and off (#2973) | Sampled. Reaches only Q9, through its `nation` join |
| `stream_right_joins` (#2979), `enable_narrowing_expression_pushdown` (#2978) and `enable_subquery_aggregate_reuse` (#2701) are new and on | Kept on |
| The YAML names a GPU limit of 0.95 | The derived batch sizes shrink from about 2,447 to 2,310 MiB, so every sample writes them out |
| Fewer or more S3 connections were tested | Kept at 4 × 128: neither change helped |
| `meld_units` now accepts decimals (#2930) | Left out: it needs a special build of the engine |
| `main` since `6b81163`, 23 commits | One new option, for distributed runs only (#3167). No need to move the pin |

## Buckets

The first value is the published one. Sizes are in MiB.

**Session settings: 8, full grid 864.**

| Setting | Buckets |
| --- | --- |
| `executor.pipeline.num_threads` | 4, 6, 8 |
| `operator_params.scan_task_batch_size` | 2310, 1024, 4096 |
| `memory.host.block_size` | 1, 2, 4 |
| `operator_params.concat_batch_bytes` | 2310, 1024 |
| `operator_params.use_hw_decompression` | false, true |
| `executor.scan_manager.num_threads` | 8, 18 |
| `executor.task_creator.num_threads` | 2, 4 |
| `operator_params.enable_late_dimension_join` | false, true |

**SQL settings: 3, full grid 18.**

| Setting | Buckets |
| --- | --- |
| `expression_evaluator_strategy` | `ast_interpret`, `nvrtc_jit` |
| `hash_partition_bytes` | 2310, 1024, 4096 |
| `max_build_hash_table_bytes` / `max_build_probe_resident_bytes` | 18478 / 18478, 8192 / 8192, 32768 / 24576 |

`scan_task_batch_size`, `concat_batch_bytes` and `enable_late_dimension_join` also have SQL
names, but only behind the engine's test switch. Users cannot `SET` them, so they are session
settings here.

16 MiB host blocks were dropped after a smoke test. Q9's 82 GB then filled about 200 GB of host
memory, so the cache overflowed and every pass read about 100 GB from S3 again.

**Couplings.** `pool_size` changes with `block_size`, so a pool stays 128 MiB.
`max_readahead_scans` is written as 8, because it would otherwise follow the pipeline threads.
Every pass sets all SQL settings, so nothing carries over from the pass before.

## How many configurations

| | Count |
| --- | ---: |
| Full grid, both layers | 15,552 |
| Sampled sessions | 18 |
| Control sessions (published YAML) | 2 |
| SQL combinations per sampled session | 9 of 18 |
| SQL combinations per control session | all 18 |
| **Distinct configurations measured** | **180** |
| Scored passes over Q1–Q22 | 198 |

[`sampler.py`](../../../scripts/sampler.py) writes them to
[`samples/lhs-v2/sf1000-hot/sampling/`](../../../samples/lhs-v2/sf1000-hot/sampling), with a fixed seed:

- **Session layer.** A Latin hypercube over the buckets. Each value of a three-bucket setting
  runs in 6 sessions and each value of a two-bucket setting in 9. Every pair of values from two
  settings meets in at least 2 sessions.
- **SQL layer.** Every session runs the published SQL settings, so sessions can be compared
  directly. The other eight differ from session to session, so that each of the 17 other
  combinations runs in 8 or 9 sessions. That shows whether the best SQL settings depend on the
  session.
- **Controls** run first and last. They show drift, and give the full SQL grid for the YAML
  used today.

## Protocol

A session is 22 processes, one per query, because the host cache cannot hold all of SF1000.
Each process runs:

1. **Fill:** reads the data from S3 into the host cache. Not scored.
2. **Settle:** loads the `nvrtc_jit` kernels. Not scored. The first pass after a fill also ran
   3–4% slow on four queries in the variance study, and this pass absorbs that.
3. **One scored pass per SQL combination,** in random order, with the published SQL settings
   somewhere among them.

**One scored pass each is enough,** because every bucket is averaged over many sessions. The
Q1–Q22 sum varies by 0.5% between passes of a process, and a single query by about 1.5%.

**Scoring:**

- **A SQL setting** is compared with the published SQL settings in the same session, so
  differences between sessions cancel. An effect counts from 1% of the Q1–Q22 sum, or 3% of a
  single query.
- **A session setting** is compared with the controls, averaged over its 6 or 9 sessions. An
  effect counts from 2% of the sum.
- The best SQL settings are reported per query, because a user can `SET` them per query. The
  best session settings are reported for the whole suite.

**Timeouts:** 300 s for the fill and 60 s for every other pass; the slowest hot query takes
4.3 s today. A pass that hits its limit is recorded and its process is stopped. A new process
then fills the cache again and runs that query's remaining SQL combinations.

**A pass counts** only if the query ran on the GPU, read almost nothing from S3, and returned
the same answer as the control, apart from the order of tied rows. A failed query is recorded
as a result, and the session goes on.

## Open questions

- Q13 is the one query that triggers the spill monitor at SF1000 hot. It takes only 1.5 of the
  47 s, so the spill settings stay fixed here.
- SF3000 and SF10000 need other settings than this candidate
  ([overview](../../../README.md#results)). Each scale gets its own configuration.
