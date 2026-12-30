# SF10000 hot

**Candidate: 1,544.6 → 1,171.4 s (−24.2%). Not adopted yet, 2026-12-28.** It needs no engine change.
The first pass, which reads everything from S3, gains as much: 1,651.6 → 1,226.3 s (−25.8%).
[`candidate.yaml`](candidate.yaml) and [`candidate.sql`](candidate.sql) are what ran.

| Change from the published configuration | Published | Candidate |
| --- | ---: | ---: |
| `operator_params.hash_partition_bytes` | 2 GB | 8 GB |
| `compression.spill_min_batch_bytes` | 64 MiB | 8 MiB |
| `scan_manager.cache.eviction` | `lru` | `idle` |
| `memory.host.block_size` / `pool_size` | 1 MiB / 512 | 4 MiB / 128 |
| `SET parquet_metadata_cache` | false | true |
| `SET threads` | 24 | 96 |

![Every query at SF10000 hot: published against the candidate, with the change of each sampled configuration](latency.svg)

**Q18 and Q9 bring 345 of the 373 s saved.** Q18 drops from 320 to 74 s and Q9 from 214 to 114 s.
Fourteen other queries get 2–22% faster, and six get slower:

- **Q2, Q11, Q16 and Q22 lose 23 s together.** They are the only queries that fit the published
  cache. `idle` drops data as soon as a scan has finished with it, so they read S3 again.
- **Q21 loses 12 s** (+11%). It reads 15% more from S3 and spends longer outside scans. Which
  setting causes it was not tested.
- **Q3 is 1% slower,** which is within the noise.

![Where the 1,545 s go: planning and setup, scans, other tasks, and idle time](breakdown.svg)

- **The gain is less spilling.** A hot pass writes 98 GB to disk instead of 585 GB. The time with no
  task running drops from 203 to 31 s, almost all of it in Q18 and Q9.
- **Scans get only 5% shorter,** and they are now 86% of the time. With `idle`, every hot pass reads
  its data from S3 again, so hot is only 4% faster than the first pass. Both follow the speed of S3.
- **Q18 still varies:** 66, 69, 83 and 129 s in its four passes. The slow one spilled 100 GB to disk,
  the others 21–36 GB. Q9 took 114–116 s every time.
- **Memory is not tight:** at least 37 GB of host memory stayed free.

![The first pass at SF10000: published against the candidate](latency-first-pass.svg)

[`confirm.csv`](confirm.csv) has the runs behind these figures: each configuration twice over all
22 queries, one first pass and one hot pass each time, all 176 answers the same. Q3 and Q18 may
return other rows where rows tie, which counts as the same answer. Ties are common
here: in the top rows, the same order appears again every 8,589,934,590 order keys.

## What the sampling showed

12 sampled configurations and the published one twice, on December 27. Of 616 passes, 611
completed with the same answers. Three reached the time limit of twice the published time, and two
hot passes were then not run.

**Q18 needs two changes together:** 8 GB partitions, and compressing spilled batches from 8 MiB.
Either one alone leaves it at 275–345 s or at the time limit. Both together bring it to 112–179 s.

![Hot Q18 time by partition size, spill compression and GPU spill threshold](q18.svg)

- **Do not let the GPU fill to 90% before it spills.** All three timeouts are Q18 with that setting,
  and a fourth configuration with it took 564 s.
- **Larger host blocks help everything else.** On the 20 queries without Q9 and Q18, 4 MiB blocks
  save 6.0% (±1.3).

![The change each sampled value makes to the hot time and to the first pass, without Q18](effects.svg)

| Setting, all queries but Q18 | Published | Sampled | Hot | First pass |
| --- | ---: | ---: | ---: | ---: |
| Host block, MiB | 1 | 4 | −7.3% | −7.1% |
| Cache eviction | `lru` | `idle` | no clear effect | −3.5% |
| Hash partition | 2 GB | 8 GB | no clear effect | no clear effect |
| Compress spills from | 64 MiB | 8 MiB | no clear effect | no clear effect |
| GPU spill start / stop | 80 / 60% | 90 / 70% | no clear effect | no clear effect |
| Merge batch | 1 GB | 2 GB | no clear effect | no clear effect |
| Join budgets | 8 GB | 16 GB | no clear effect | no clear effect |
| Pipeline threads | 4 | 8 | no clear effect | no clear effect |
| Footer cache / DuckDB threads | off / 24 | on / 96 | no clear effect | no clear effect |

"No clear effect" means less than about 4% hot and 3% in the first pass. Q18 is left out because it
varies more than all other queries together. The footer cache and 96 threads are in the candidate
because they cut planning from 14 to 6 s hot and from 74 to 31 s in the first pass.

## Choosing between the finalists

Five configurations ran Q9 and Q18 once more. All have 8 GB partitions, compression from 8 MiB, the
footer cache and 96 DuckDB threads. Seconds, first pass / hot:

| Cache eviction | Other changes | Q9 | Q18 |
| --- | --- | ---: | ---: |
| `lru` | 4 MiB blocks | 135 / 137 | 134 / 115 |
| **`idle`** | **4 MiB blocks: the candidate** | **115 / 115** | **77 / 70** |
| `idle` | 4 MiB blocks, 8 pipeline threads | 145 / 118 | 118 / 65 |
| `idle` | 4 MiB blocks, 2 GB merge batch | 114 / 108 | 68 / 81 |
| `idle` | 1 MiB blocks | 129 / 129 | 113 / 114 |

- **`idle` saves about 68 s on these two hot queries,** more than the 23 s it costs the four short ones.
- **A 2 GB merge batch does about as well.** The published 1 GB was kept, because one pass each
  cannot tell them apart.

[`sampling.csv`](sampling.csv) has every sampled pass and [`finalists.csv`](finalists.csv) the runs
above, with the time split into planning, setup, scans, other tasks and idle, and the bytes read
from S3 and spilled.
