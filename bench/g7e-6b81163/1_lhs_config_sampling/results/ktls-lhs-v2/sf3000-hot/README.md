# SF3000 hot

**Candidate: 285.1 → 174.0 s (−39.0%). Not adopted yet, 2026-12-27.** It needs no engine change.
The first pass, which reads everything from S3, also gets faster: 392.8 → 367.6 s (−6.4%).
[`candidate.yaml`](candidate.yaml) and [`candidate.sql`](candidate.sql) are what ran.

| Change from the published configuration | Published | Candidate |
| --- | ---: | ---: |
| `scan_manager.cache.eviction_threshold_fraction` | 0.80 | 0.95 |
| `memory.host.capacity_bytes` | 200 GiB | 224 GiB |
| `memory.host.initial_number_pools` | 400 | 448 |
| `memory.host.downgrade_trigger_fraction` / `downgrade_stop_fraction` | 0.90 / 0.80 | 0.98 / 0.96 |
| `scan_manager.cache.min_prefetching_budget_fraction` | 0.05 | 0.01 |
| `executor.pipeline.num_threads` | 4 | 8 |
| `SET parquet_metadata_cache` | false | true |
| `SET threads` | 24 | 96 |

![Every query at SF3000 hot: published against the candidate, with the change of each sampled configuration](latency.svg)

**The gain comes from nine queries.** Eight no longer read S3 again, and Q20 reads less than half as
much. They get 40–71% faster. The other thirteen change by −13% to +2%.

![The hot time of every sampled configuration against the host memory its cache may fill](cache.svg)

- **The host cache decides the hot time.** The published cache starts dropping data at 160 GiB,
  so 12 of the 22 queries read S3 again: 1,950 GB per hot pass. The candidate can fill 213 GiB
  and reads 650 GB again.
- **Four queries still do not fit:** Q7, Q8, Q9 and Q20 read 180–250 GB each.
- **Larger host blocks waste cache space.** Blocks of 2 MiB cost 22% and 4 MiB 37%, because some
  queries that fit with 1 MiB no longer do.
- **It leaves less spare memory.** 224 GiB of the 249 GiB are pinned. At least 12 GB stayed free in
  every run, but another large process on the machine could run out.

![Where the 285 s go: planning and setup, scans, other tasks, and idle time](breakdown.svg)

![The first pass at SF3000: published against the candidate](latency-first-pass.svg)

**The first pass gains mainly from planning,** which drops from 31 to 18 s with the footer cache and
96 DuckDB threads. Single queries change by −22% to +9%, part of it from the speed of S3.

[`confirm.csv`](confirm.csv) has the runs behind these figures: each configuration twice over all
22 queries, one first pass and two hot passes each time, all answers the same.

## What the sampling showed

18 sampled configurations and the published one twice, on December 27. All 880 passes completed
with the same answers.

![The change each sampled value makes to the hot time and to the first pass](effects.svg)

| Setting | Published | Sampled | Hot | First pass |
| --- | ---: | ---: | ---: | ---: |
| Cache starts evicting at | 80% | 90%, 95% | −12.5%, −16.8% | −2.5%, −2.4% |
| Host memory, GiB | 200 | 224 | −11.4% | no clear effect |
| Host block, MiB | 1 | 2, 4 | +21.8%, +37.4% | no clear effect |
| Footer cache / DuckDB threads | off / 24 | on / 96 | no clear effect | −2.3% |
| Pipeline threads | 4 | 8 | no clear effect | no clear effect |
| Prefetch reserve | 5% | 1% | no clear effect | no clear effect |
| Hash partition | 2 GB | 4 GB | no clear effect | no clear effect |
| Merge batch | 1 GB | 2 GB | no clear effect | no clear effect |
| Join budgets | 8 GB | 16 GB | no clear effect | no clear effect |

- **"No clear effect" at hot means less than about 5%.** Whether a query fits the cache moves the
  sum so much that smaller effects drown in it.
- **The candidate is the best sampled configuration,** s10 with 180.5 s, plus the footer cache and
  96 DuckDB threads. Those two cut planning from 7.8 to 4.4 s in the confirmation.
- **"Cache starts evicting at" changes three keys together.** Spilling must start above the cache's
  limit, or a full cache would push query data to disk.

[`sampling.csv`](sampling.csv) has every sampled pass, with the time split into planning, setup, scans, other
tasks and idle, and the bytes read from S3 and spilled.
