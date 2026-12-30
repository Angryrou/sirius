# Per-query SQL on the tuned hot configurations (LHS v3), December 29, 2026

LHS v2 found one configuration per scale, with the same SQL settings for all 22 queries. LHS v3 asks what is left if every query gets its own SQL settings inside one session configuration. It took the best session configurations of v2, tried many SQL configurations in each one's warm processes, and then ran the best possible session for real.

**By best sum, the best possible session is 2.0% faster than v2 at SF1000, 3.5% at SF3000 and 0.8% at SF10000.** Only the gain at SF1000 is clearly larger than the noise. The session configurations of v2 stay the ones to use.

Each pass sums Q1–Q22 in seconds. The best sum is the lower of the two passes. A star marks the best possible session: one YAML, and for each query the SQL settings that were fastest in the sampling. All numbers are real runs, not sums of earlier timings.

| Scale | Profile | Best sum, v2 | Pass 1\* | Pass 2\* | Best sum\* | December 16 | Change, v2 | Change\* |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1000 | hot | 43.066 | 158.099 | 42.220 | 42.220 | 46.850 | -8.08% | -9.88% |
| 3000 | hot | 174.428 | 356.233 | 168.258 | 168.258 | 276.126 | -36.83% | -39.06% |
| 10000 | hot | 1,209.193 | 1,199.208 | 1,219.646 | 1,199.208 | 1,620.053 | -25.36% | -25.98% |

The changes are against December 16, and negative ones mean shorter execution times. SF3000 and SF10000 ran two rounds, and the table has their averages. The v2 configuration ran again beside the best possible session, so its times differ a little from [its own page](../ktls-lhs-v2/README.md). The [December 16 snapshot](../../../../g7e/results/guide-ktls-20261216/README.md) ran London's presets on an older engine, `13470d33`, in another region.

## What the sampling promised, and what the real run gave

| Scale | Sessions × SQL configurations | Fastest SQL per query, added up | Best sum\*, real run |
| --- | ---: | ---: | ---: |
| 1000 | 1 × 19 | -5.7% | **-2.0%** |
| 3000 | 4 × 13 | -7.3% | **-3.5%** |
| 10000 | 3 × 7 | -6.2% | **-0.8%** |

Both changes are against the v2 configuration in the same run. Adding up each query's fastest pass promises too much, because the fastest of many noisy passes is partly luck. The real run has noise as well. Over all of its hot passes, the change is -2.1% ± 0.8 at SF1000, -2.3% ± 3.3 at SF3000 and -0.8% ± 3.7 at SF10000 (95% intervals).

![Hot time of every session configuration with its own SQL, the best single SQL and the fastest SQL per query](sessions.svg)

The row names are v2's sample numbers. Their settings are listed for [SF3000](../../samples/lhs-v3/sf3000-hot/sampling/sessions.csv), where `s10` is the v2 configuration, and for [SF10000](../../samples/lhs-v3/sf10000-hot/sampling/sessions.csv), where `best` is.

1. **The session configuration decides, not the SQL.** At SF3000 the other three sessions stay slower than v2's even with the fastest SQL for every query. At SF10000 the three sessions are about 3% apart, which is within the noise.
2. **`parquet_footer_statistics = false` helps short queries, but only per query.** It shortens planning: Q2 by 14% and Q16, Q7 and Q22 by 7–8% at SF1000, Q2 by 10% and Q11 by 8% at SF3000. The planner then also knows less about table sizes, and Q21 takes 1.5 times as long at SF1000 and more than 3 times at SF3000. So it must stay on for a session that shares one SQL configuration.
3. **`hash_partition_bytes` of 8 GB makes Q13 15–21% faster at SF3000.** `nvrtc_jit` makes Q22 8–9% faster at SF1000 and SF3000.
4. **At SF10000 most queries take the same time under every SQL configuration.** The effects that stand out are mostly losses: runtime size estimation costs Q18 49%, footer statistics off cost Q10 35%, and 2 GB partitions cost Q9 23%.
5. **The noise that remains comes from data movement.** At SF3000 a hot pass of Q20 reads 47 to 154 GB from S3 again and takes 9 to 18 s. At SF10000 a pass of Q9 or Q18 spills 14 to 104 GB to disk, and Q18 takes 68 to 128 s. No sampled SQL setting controls this. By best sum, the first SF10000 round was 3.4% faster than v2 and the second 4.5% slower, with 30 s of that in Q9 alone.

## Measurement protocol

The [shared runner](../../../core) used Sirius `6b81163` with that commit's own timing harness. The [session configurations](configs/) are v2's at SF1000 and SF3000. At SF10000 the best sampled session has 8 pipeline threads in place of 4 and 2 GB merge batches in place of 1 GB. The SQL files beside them list the statements for every query.

**Sampling.** SF1000 used v2's session only, because its study had already tried nine SQL configurations in each of 18 sessions. SF3000 used the best 4 of v2's 18 sessions, and SF10000 the best 3 of 12. For each query and session, one process loaded the data from S3 and then ran every SQL configuration in random order, with the session's own SQL twice. All sessions of a query ran back to back. SF10000 left out Q18 with 2 GB partitions and Q21 without footer statistics, which were already known to be far slower. The sampling took 0.4, 4.6 and 9.2 hours.

**Real runs.** Every query ran in a fresh process with the machine's file caches cleared, and executed two or three hot passes after the first one. The two pass columns are the first and second executions. The configurations took turns query by query, in random order. There were no warmup queries.

All data came from same-region S3 using kTLS. SF3000 and SF10000 used a 1 TiB local NVMe spill tier. Each query had a time limit. Six sampled passes reached it, five of them Q21 at SF3000 without footer statistics, and none in the real runs. All 1,056 timings of these runs were on the GPU, and their answers match those of v2, apart from rows that tie. The answers have no independent CPU check.

## Saved evidence

[Table above](summary.csv) · [Every pass](iteration-sums.csv) · [Per-query timings](per-query.csv) · [Run manifest](manifest.json) · [Reproduction instructions](../../README.md#run-a-cell)

| File | Contents |
| --- | --- |
| `sf<N>-hot/sampling.csv` | Every sampled pass, with its time split into phases and the bytes it moved |
| `sf<N>-hot/sessions.csv` | Per session: its own SQL, the best single SQL and the fastest SQL per query |
| `sf<N>-hot/effects.csv` | Per query and setting: the change of the hot time and its 95% interval |
| `sf<N>-hot/confirm.csv` | Every pass of the real runs, in the same form as the sampling |
| `configs/sf<N>-fastest-sql.sql` | The SQL of each query in the starred runs |

In the CSVs, `lhs-v2` or `candidate` is the v2 configuration and `fastest` the starred run. SF1000 and SF3000 also have rows named `clear`, a second set of picks that changes a setting only where its gain was well above the noise. Its SQL is in `configs/sf<N>-clear-sql.sql`. The manifest records the engine and harness revisions, config and SQL hashes, dataset fingerprints and the checksums of the locally retained logs.
