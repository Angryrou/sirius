# Run-to-run variance at SF100–SF1000, cold and hot

The S3-bound cells of the [guide reproduction](README.md) are SF100, SF300 and SF1000, cold and hot. The 20261210 campaign reran all six with 5 iterations each, instead of 2, to measure run-to-run variance. A 1 Hz sampler recorded the NIC counters alongside, so network throttling could be told apart from engine behaviour. This page compares every run of those cells with the [London `26b5caba` results](../../g7e/results/guide-ktls-20261123/README.md). Times are TPC-H Q1–Q22 sums in seconds. A cell's best is its best complete iteration: of 5 for 20261210, of 2 for London and 20261208. Ratios divide by London's best or by 20261208's best; below 1.00× is faster.

| Run | Engine | Iterations | Notes |
| --- | --- | ---: | --- |
| London 20261123 | `26b5caba` | 2 | g7e.8xlarge; [summary](../../g7e/results/guide-ktls-20261123/README.md) |
| 20261208 | `ee5c1d40` | 2 | This machine; [campaign page](results/20261208.md) |
| 20261210 | `ee5c1d40` | 5 | This machine, same commit, YAMLs, session SQL and inputs as 20261208. The engine was rebuilt at a new path, so the extension's SHA256 differs; the build embeds absolute paths |

Cold starts a new process for every query iteration, and its schedule is iteration-major: all 22 queries of iteration 1, then all of iteration 2, and so on. Hot starts one process per query and runs its 5 iterations back to back, so only iteration 1 reads the data from S3. `drop_caches=3` runs before every process.

![Q1–Q22 sum per iteration for SF100, SF300 and SF1000, cold 1–5 then hot 1–5 in execution order, for 20261210, 20261208 and London 26b5caba](results/variance-20261210/iterations.svg)

Each panel shows one SF's cold then hot iterations in execution order: 5 each for 20261210, 2 each for 20261208 and London. The tables below give the numbers. Data: [`iteration-sums.csv`](results/variance-20261210/iteration-sums.csv), every iteration of the six cells in London, 20261208 and 20261210. [`per-query.csv`](results/variance-20261210/per-query.csv), 20261210's per-query seconds. [`summary.json`](results/variance-20261210/summary.json), per-cell statistics, ratios, NIC totals and the follow-up numbers. [`scripts/plot_variance.py`](scripts/plot_variance.py) draws the figure from the CSV.

## Findings

1. **Every cell's best is closer to London than the published 20261208 bests.**
   - Cold, best of 5 ÷ London: 1.18×, 1.23× and 1.51× at SF100, SF300 and SF1000 (20261208:
     1.21×, 1.50×, 2.50×).
   - Hot: 1.24×, 1.16× and 1.06× (20261208: 1.29×, 1.23×, 1.10×).
   - The extra draws explain only the small SF100 gains. The large SF300 and SF1000 cold gains
     are a difference between campaigns: 20261210's best of its first two iterations is
     already 1.28× and 1.89×. Why 20261208 was slower is unexplained.
2. **Hot is stable; cold is not.**
   - Hot iterations 2–5 vary by CV 2.0%, 0.6% and 0.5%.
   - Cold varies by CV 4.8%, 9.2% and 17.3%, and its iteration 1 is always the slowest.
   - SF1000 cold never settles (273.44 s down to 178.32 s), so its best of 5 is not yet
     steady state.
3. **The slow first cold iteration is most likely S3 warming up per prefix.**
   - It is front-loaded: each cell's first query reads at 0.42–0.56× its later rate.
   - A fresh hot process on the same prefix, started right after the cold cell, runs at cold
     steady state from its first query (0.93–1.03× the cold median).
   - Each new SF, a new S3 prefix, is slow again, even after 69–160 GB of reads in the
     5 minutes before.
   - It is not EC2 throttling. Iteration 1 has the fewest allowance hits, and none of the 396
     worker logs holds an S3 retry, 503 or SlowDown.
   - Unproven: the S3-side mechanism.
4. **Hot iterations 2–5 read no table data from S3.** About 0.9 MB of metadata per query
   iteration remains, and the readahead issues nothing. An earlier version of this page
   reported 8.7 GB at SF100; that was an interpolation artefact. So the published hot bests,
   both iteration 2, are not inflated by S3 reads.
5. **The NIC allowance counters do not explain the variance.** Cold iterations with more
   `bw_in_allowance_exceeded` packets were faster, not slower (Pearson −0.91, −0.59 and
   −0.75). The counts mark bursts at high throughput, up to 96 Gbit/s over 1 s.
6. **Throughput does not decline over the 2 h campaign.** Queries get faster within each cold
   cell (Spearman −0.48 to −0.86 against elapsed time), hot shows no trend, and the best 10 s
   came in the last cell.

The follow-up sections below hold the evidence for findings 3–6.

## Best per cell

Spread is over iterations 1–5 for cold, and over 2–5 for hot, whose iteration 1 reads S3.

| Scale | Profile | London | 20261208 | 20261208 ÷ London | 20261210 (best of 5) | 20261210 ÷ London | 20261210 ÷ 20261208 | 20261210 max ÷ min | 20261210 CV |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SF100 | cold | 37.47 | 45.30 | 1.21× | 44.09 | 1.18× | 0.97× | 1.13× | 4.8% |
| SF100 | hot | 8.72 | 11.24 | 1.29× | 10.82 | 1.24× | 0.96× | 1.05× | 2.0% |
| SF300 | cold | 53.73 | 80.78 | 1.50× | 66.14 | 1.23× | 0.82× | 1.23× | 9.2% |
| SF300 | hot | 16.50 | 20.36 | 1.23× | 19.11 | 1.16× | 0.94× | 1.01× | 0.6% |
| SF1000 | cold | 118.02 | 294.79 | 2.50× | 178.32 | 1.51× | 0.60× | 1.53× | 17.3% |
| SF1000 | hot | 45.81 | 50.38 | 1.10× | 48.40 | 1.06× | 0.96× | 1.01× | 0.5% |

## Every iteration, cold

| Scale | London 1 | London 2 | 20261208 1 | 20261208 2 | 20261210 1 | 2 | 3 | 4 | 5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SF100 | 38.36 | 37.47 | 62.48 | 45.30 | 49.88 | 45.84 | 45.93 | 45.05 | 44.09 |
| SF300 | 57.16 | 53.73 | 80.78 | 88.44 | 81.29 | 68.64 | 66.52 | 66.14 | 66.96 |
| SF1000 | 119.58 | 118.02 | 336.25 | 294.79 | 273.44 | 223.36 | 205.25 | 190.60 | 178.32 |

## Every iteration, hot

| Scale | London 1 | London 2 | 20261208 1 | 20261208 2 | 20261210 1 | 2 | 3 | 4 | 5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SF100 | 37.38 | 8.72 | 46.53 | 11.24 | 44.50 | 11.34 | 11.01 | 10.93 | 10.82 |
| SF300 | 53.28 | 16.50 | 96.84 | 20.36 | 68.74 | 19.39 | 19.22 | 19.31 | 19.11 |
| SF1000 | 140.08 | 45.81 | 272.36 | 50.38 | 184.00 | 48.89 | 48.58 | 48.80 | 48.40 |

## Follow-up: why the first cold iteration is slow

The hypothesis is S3-side warm-up: S3 scales request capacity per prefix under sustained load, and each SF's dataset prefix had been idle for about 45 hours. The last reads from this machine were the 20261208 campaign and the 20261209 SF1000 A/B, both before 2026-12-09T01:16Z; other clients of the bucket are not visible to us. Three checks follow. Does the deficit ramp down within iteration 1, or stay uniformly low? Does hot iteration 1, a fresh process on the same prefix started right after the cold cell, read at the cold steady-state rate? Does each new SF, a new prefix, repeat the slow first pass even though the instance had just been reading?

**Within iteration 1.** Each query's iteration-1 time, and its mean rx rate, divided by its median over iterations 2–5. Summed by thirds of the schedule:

| Cell | Q1–Q7 | Q8–Q14 | Q15–Q22 | All 22 |
| --- | ---: | ---: | ---: | ---: |
| SF100 | 1.24× (3.4 s) | 1.08× (1.2 s) | 1.01× (0.2 s) | 1.10× (4.7 s) |
| SF300 | 1.47× (9.5 s) | 1.11× (2.5 s) | 1.10× (2.4 s) | 1.22× (14.4 s) |
| SF1000 | 1.56× (33.9 s) | 1.31× (22.1 s) | 1.29× (19.3 s) | 1.38× (75.3 s) |

The first query (Q1) of every cold cell reads at about half its later rate: SF100 0.56×, SF300 0.45×, SF1000 0.42×. Second by second inside a long query, iteration 1 levels off at a lower plateau than iteration 2 instead of climbing to its rate. SF1000 Q1, for example, holds about 23 against 44 Gbit/s. Rx Gbit/s by second since `query_begin`:

| Cell | Query | It | Gbit/s, second 0, 1, 2, … |
| --- | --- | ---: | --- |
| SF100 | Q1 | 1 | 2 19 14 |
| SF100 | Q1 | 2 | 11 31 |
| SF100 | Q9 | 1 | 1 19 33 |
| SF100 | Q9 | 2 | 2 28 36 |
| SF300 | Q1 | 1 | 3 15 23 24 23 19 |
| SF300 | Q1 | 2 | 21 52 48 |
| SF300 | Q3 | 1 | 0 12 24 28 28 13 |
| SF300 | Q3 | 2 | 4 31 52 21 |
| SF1000 | Q1 | 1 | 0 1 18 22 23 23 23 23 22 22 23 22 23 23 22 22 19 |
| SF1000 | Q1 | 2 | 1 36 43 44 44 45 44 43 30 |
| SF1000 | Q9 | 1 | 0 4 17 26 31 37 39 39 39 38 40 41 38 41 42 40 39 39 35 15 |
| SF1000 | Q9 | 2 | 0 2 22 31 37 53 50 50 53 57 56 48 52 52 53 23 |

Query by query, iteration 1 ÷ median of iterations 2–5:

| Position | SF100 time | SF100 rate | SF300 time | SF300 rate | SF1000 time | SF1000 rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 (Q1) | 1.80× | 0.56× | 2.37× | 0.45× | 2.36× | 0.42× |
| 2 (Q2) | 1.19× | 0.70× | 1.18× | 0.75× | 1.25× | 0.83× |
| 3 (Q3) | 1.42× | 0.77× | 1.61× | 0.63× | 1.53× | 0.66× |
| 4 (Q4) | 1.07× | 0.99× | 1.22× | 0.79× | 1.28× | 0.79× |
| 5 (Q5) | 1.14× | 0.93× | 1.54× | 0.65× | 1.53× | 0.66× |
| 6 (Q6) | 1.15× | 1.04× | 1.31× | 0.79× | 1.42× | 0.69× |
| 7 (Q7) | 1.06× | 0.93× | 1.16× | 0.89× | 1.47× | 0.67× |
| 8 (Q8) | 1.08× | 0.96× | 1.15× | 0.86× | 1.42× | 0.71× |
| 9 (Q9) | 1.13× | 0.83× | 1.13× | 0.88× | 1.39× | 0.72× |
| 10 (Q10) | 0.99× | 0.98× | 1.09× | 0.94× | 1.25× | 0.79× |
| 11 (Q11) | 0.98× | 0.98× | 0.97× | 1.06× | 0.95× | 1.01× |
| 12 (Q12) | 1.07× | 0.96× | 1.10× | 0.90× | 1.32× | 0.76× |
| 13 (Q13) | 1.20× | 0.96× | 1.11× | 0.92× | 1.04× | 0.96× |
| 14 (Q14) | 1.07× | 0.98× | 1.13× | 0.88× | 1.45× | 0.69× |
| 15 (Q15) | 1.04× | 0.89× | 1.12× | 0.89× | 1.48× | 0.68× |
| 16 (Q16) | 1.05× | 0.98× | 1.03× | 1.04× | 1.05× | 0.89× |
| 17 (Q17) | 0.94× | 0.97× | 1.06× | 1.02× | 1.42× | 0.70× |
| 18 (Q18) | 0.96× | 1.01× | 1.15× | 0.87× | 1.15× | 0.87× |
| 19 (Q19) | 1.01× | 1.06× | 1.03× | 0.98× | 1.31× | 0.77× |
| 20 (Q20) | 0.97× | 0.81× | 1.26× | 0.83× | 1.36× | 0.74× |
| 21 (Q21) | 1.06× | 0.98× | 1.06× | 0.94× | 1.18× | 0.85× |
| 22 (Q22) | 1.07× | 0.94× | 1.03× | 1.01× | 1.10× | 0.98× |

**Hot iteration 1 on the same prefix, right after the cold cell.** It reads at or above the cold steady-state rate from its first query on. SF300 Q1, for example, takes 2.32 s at 39.3 Gbit/s, against 5.74 s at 17.8 Gbit/s in cold iteration 1, and 2.43 s for the cold median. At SF1000, hot iteration 1 beats the cold median of 2–5, because cold was still speeding up when hot started.

| Cell | Queries | Cold it1 sum | Cold median(2–5) sum | Hot it1 sum | Hot it1 ÷ cold 2–5 | Hot it1 ÷ cold it1 | Queries where hot it1 < cold it1 | Cold it1 median Gbit/s | Cold 2–5 median Gbit/s | Hot it1 median Gbit/s | Cold it1 rx GB | Hot it1 rx GB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SF100 | 22 | 49.88 | 45.20 | 44.50 | 0.98× | 0.89× | 18 of 22 | 13.8 | 14.6 | 15.3 | 79.6 | 76.5 |
| SF300 | 22 | 81.29 | 66.87 | 68.74 | 1.03× | 0.85× | 18 of 22 | 25.3 | 32.1 | 29.2 | 255.7 | 252.0 |
| SF1000 | 22 | 273.44 | 198.14 | 184.00 | 0.93× | 0.67× | 20 of 22 | 24.4 | 35.4 | 40.2 | 878.8 | 873.7 |

**A new prefix after a busy instance.** SF300 and SF1000 started minutes after the previous cell had been reading S3. Their Q1 still read at 0.45× and 0.42× of its later rate:

| Cell | Mean rx, previous 60 s (Gbit/s) | Mean rx, previous 5 min | rx previous 5 min (GB) |
| --- | ---: | ---: | ---: |
| SF100 | 0.00 | 0.00 | 0.0 |
| SF300 | 1.40 | 1.85 | 69.4 |
| SF1000 | 1.95 | 4.27 | 160.1 |

**Errors and retries.** cuCascade's REST reactor retries HTTP 408, 429 and 5xx (503 included), and logs every retry at WARN (`rest_reactor: retrying …`). Its log lines reach every native log. All 396 worker logs of the campaign hold no retry and no 503, SlowDown or throttling line.

**20261208, without NIC data.** The slow first pass is not consistent there. Iteration 1 ÷ iteration 2, summed by thirds of the schedule:

| Cell | Q1–Q7 | Q8–Q14 | Q15–Q22 | All 22 |
| --- | ---: | ---: | ---: | ---: |
| SF100 | 1.46× (+6.0 s) | 1.66× (+10.8 s) | 1.02× (+0.3 s) | 1.38× (+17.2 s) |
| SF300 | 1.07× (+1.8 s) | 0.84× (-4.8 s) | 0.85× (-4.7 s) | 0.91× (-7.7 s) |
| SF1000 | 1.16× (+15.5 s) | 1.12× (+12.0 s) | 1.15× (+14.0 s) | 1.14× (+41.5 s) |

**What the data shows, and what stays unproven.** The slow first pass is a read-rate effect tied to the dataset prefix. It is concentrated at the start of the first pass over a prefix, does not recur for a fresh process on a prefix that was just read, and returns for every new prefix whatever the instance did before. That fits S3-side per-prefix warm-up, and does not fit an instance-wide cause: an EC2 burst allowance would make the first pass after idle faster, not slower, and iteration 1 has the fewest allowance hits. It is still not proven to be S3 request-capacity scaling. We have no S3-side metrics, and S3 returned no 503 or SlowDown, so any throttling showed up only as lower throughput. These data cannot separate request-rate partitioning from other per-object S3 state, such as server-side caching. At SF1000 the warm-up lasts the whole cell, about 42 minutes. 20261208's SF300 cold had its slow iteration second, so other episodic slowdowns exist too.

## Follow-up: what hot iterations 2–5 read

An earlier version of this page said hot iteration 2 still read 8.7 GB (SF100) and 7.7 GB (SF300) from S3. Those bytes were iteration 1's. Iteration 2 begins about 10 ms after iteration 1 ends, so interpolating the 1 Hz counters gave it part of iteration 1's last, busy second. Counting only sample intervals that lie wholly inside iterations 2–5:

| Cell | Queries | Iterations 2–5 span (s) | Covered by whole samples (s) | Bytes in those samples (MB) | Mean rate (Mbit/s) | Largest per query | Interpolated iteration-2 rx (GB) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SF100 | 22 | 45.1 | 27.0 | 40.5 | 11.99 | Q22 2.7 MB in 1.0 s | 8.70 |
| SF300 | 22 | 79.1 | 57.0 | 53.6 | 7.53 | Q13 3.6 MB in 1.0 s | 7.71 |
| SF1000 | 22 | 200.3 | 179.0 | 63.9 | 2.86 | Q2 2.7 MB in 2.0 s | 6.66 |

The NIC is near idle otherwise: 0.01–0.09 Mbit/s with no job running. The readahead's per-query `[readahead]` line agrees. In every hot iteration 2–5 it issued nothing, and every candidate split was `nothing_to_issue`, meaning no range was left to prepare because the data was already cached (`readahead_scan_manager.cpp`). Summed over the 22 queries:

| Cell | Iteration | Queries | Candidates | Issued | nothing_to_issue | fell_behind | executor_reads |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SF100 | 1 | 22 | 135 | 127 | 8 | 0 | 56 |
| SF100 | 2 | 22 | 110 | 0 | 110 | 0 | 182 |
| SF100 | 3 | 22 | 113 | 0 | 113 | 0 | 182 |
| SF100 | 4 | 22 | 112 | 0 | 112 | 0 | 182 |
| SF100 | 5 | 22 | 106 | 0 | 106 | 0 | 182 |
| SF300 | 1 | 22 | 404 | 380 | 23 | 1 | 80 |
| SF300 | 2 | 22 | 369 | 0 | 369 | 0 | 451 |
| SF300 | 3 | 22 | 369 | 0 | 368 | 1 | 449 |
| SF300 | 4 | 22 | 370 | 0 | 370 | 0 | 448 |
| SF300 | 5 | 22 | 369 | 0 | 369 | 0 | 452 |
| SF1000 | 1 | 22 | 1449 | 1360 | 89 | 0 | 186 |
| SF1000 | 2 | 22 | 1398 | 0 | 1398 | 0 | 1522 |
| SF1000 | 3 | 22 | 1395 | 0 | 1395 | 0 | 1523 |
| SF1000 | 4 | 22 | 1402 | 0 | 1402 | 0 | 1522 |
| SF1000 | 5 | 22 | 1395 | 0 | 1394 | 1 | 1523 |

What remains is about 0.85–0.95 MB per query iteration, at every SF and the same in iterations 2 to 5. That is metadata-sized. It is not a re-read of every Parquet footer of the tables a query uses: those total 1.2 MB (SF100), 3.5 MB (SF300), 11.7 MB (SF1000) per query (median; from the files' tails), and grow with the file count while the reads do not. The native logs do not say which ranges these are. Hot iteration 2 is within 0.52 s, 0.28 s, 0.49 s of the best of iterations 3–5 (SF100, SF300, SF1000). So both published hot bests, which are iteration 2, are not inflated by S3 data reads.

## Follow-up: NIC counters

`rx_bytes` and `rx_packets` come from `/sys/class/net/enp39s0/statistics`. The ENA allowance counters come from `ethtool -S enp39s0`. Both were sampled once per second. A query iteration's window runs from its `query_begin` event to its `query_end` event (`wall_ns`), and the cumulative counters are interpolated at both ends. `bw_in` and `pps` are the deltas of `bw_in_allowance_exceeded` and `pps_allowance_exceeded`. These count packets queued or dropped because the instance exceeded its inbound bandwidth or packet-rate allowance. `bw_out`, `conntrack` and `linklocal` stayed at zero. Cold iterations:

| Scale | Iteration | Sum (s) | Starts at (min into campaign) | rx (GB) | Mean rx in windows (Gbit/s) | bw_in | pps |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SF100 | 1 | 49.88 | 0.1 | 79.6 | 12.7 | 189,286 | 7,394 |
| SF100 | 2 | 45.84 | 5.8 | 79.3 | 13.8 | 437,955 | 23,642 |
| SF100 | 3 | 45.93 | 11.4 | 79.5 | 13.8 | 457,648 | 20,648 |
| SF100 | 4 | 45.05 | 17.0 | 79.9 | 14.1 | 569,749 | 32,178 |
| SF100 | 5 | 44.09 | 22.5 | 78.5 | 14.2 | 850,781 | 45,409 |
| SF300 | 1 | 81.29 | 34.4 | 255.7 | 25.0 | 100,851 | 3,506 |
| SF300 | 2 | 68.64 | 40.6 | 251.5 | 29.1 | 345,800 | 10,804 |
| SF300 | 3 | 66.52 | 46.5 | 251.4 | 30.1 | 680,587 | 34,683 |
| SF300 | 4 | 66.14 | 52.4 | 253.4 | 30.5 | 2,102,847 | 46,344 |
| SF300 | 5 | 66.96 | 58.3 | 253.2 | 30.1 | 790,711 | 21,444 |
| SF1000 | 1 | 273.44 | 71.6 | 878.8 | 25.6 | 0 | 0 |
| SF1000 | 2 | 223.36 | 81.0 | 877.4 | 31.3 | 0 | 0 |
| SF1000 | 3 | 205.25 | 89.6 | 877.2 | 34.0 | 810 | 0 |
| SF1000 | 4 | 190.60 | 97.9 | 875.1 | 36.5 | 21,798 | 0 |
| SF1000 | 5 | 178.32 | 105.9 | 875.1 | 39.0 | 30,120 | 1,120 |

Correlations (Pearson / Spearman). Iteration sums against the iteration's allowance counts and mean rate (cold n = 5, hot iterations 2–5 n = 4). Each query's time is normalised to its own median in the cell and set against the elapsed campaign time:

| Scale | Profile | Sum vs bw_in | Sum vs mean rx rate | Normalised time vs elapsed |
| --- | --- | ---: | ---: | ---: |
| SF100 | cold | -0.91 / -0.90 | -0.99 / -0.90 | -0.45 / -0.48 |
| SF100 | hot | 0.93 / 0.77 | 0.95 / 1.00 | -0.07 / 0.01 |
| SF300 | cold | -0.59 / -0.90 | -1.00 / -0.90 | -0.46 / -0.53 |
| SF300 | hot | 0.72 / 0.77 | 0.73 / 0.80 | -0.06 / -0.03 |
| SF1000 | cold | -0.75 / -0.97 | -0.99 / -1.00 | -0.75 / -0.86 |
| SF1000 | hot |  | 0.68 / 0.80 | -0.07 / -0.04 |

Per cell, over its whole wall-clock time, process start-up included:

| Cell | Minutes | rx (GB) | Peak 1 s (Gbit/s) | Best 10 s | Best 60 s | bw_in | pps | Seconds with bw_in > 0 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| sf100-cold | 27.9 | 431 | 57.57 | 6.09 | 3.34 | 2,675,549 | 140,063 | 82 of 1671 |
| sf100-hot | 6.2 | 86 | 55.52 | 6.09 | 3.28 | 803,471 | 43,512 | 22 of 374 |
| sf300-cold | 29.8 | 1301 | 96.22 | 18.65 | 10.23 | 4,091,854 | 117,068 | 89 of 1788 |
| sf300-hot | 7.3 | 260 | 82.21 | 18.65 | 8.31 | 681,419 | 20,364 | 20 of 435 |
| sf1000-cold | 42.0 | 4406 | 76.46 | 61.01 | 28.31 | 52,728 | 1,120 | 10 of 2519 |
| sf1000-hot | 11.2 | 881 | 74.02 | 62.24 | 20.59 | 50,481 | 739 | 6 of 669 |

Throughput over the whole campaign (Gbit/s):

| Measure | Gbit/s |
| --- | ---: |
| peak 1 s | 96.22 |
| best 5 s mean | 74.08 |
| best 10 s mean | 62.24 |
| best 30 s mean | 32.23 |
| best 60 s mean | 28.31 |
| best 300 s mean | 16.85 |
| p50 of seconds > 1 Gbps (n=1669) | 35.79 |
| p90 of seconds > 1 Gbps (n=1669) | 59.51 |
| p99 of seconds > 1 Gbps (n=1669) | 78.47 |
| query windows >= 10 s (n=58): median / max mean rx | 34.95 / 49.40 |

## Queries that carry the variance (20261210)

A query's share is its covariance with the iteration sum divided by the sum's variance, over the spread iterations (cold 1–5, hot 2–5). The shares of all 22 queries add up to 100%. The three largest per cell:

| Scale | Profile | Query | 1 | 2 | 3 | 4 | 5 | CV | Share |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SF100 | cold | Q1 | 2.86 | 1.56 | 1.62 | 1.56 | 1.69 | 30.3% | 23.3% |
| SF100 | cold | Q3 | 3.09 | 2.18 | 2.24 | 2.18 | 2.11 | 17.3% | 18.0% |
| SF100 | cold | Q5 | 2.82 | 2.47 | 2.52 | 2.50 | 2.39 | 6.5% | 7.4% |
| SF100 | hot | Q2 | 2.02 | 0.90 | 0.65 | 0.64 | 0.63 | 18.6% | 55.8% |
| SF100 | hot | Q7 | 2.52 | 0.69 | 0.66 | 0.64 | 0.63 | 4.1% | 11.8% |
| SF100 | hot | Q8 | 2.91 | 0.88 | 0.90 | 0.84 | 0.84 | 3.4% | 8.1% |
| SF300 | cold | Q1 | 5.74 | 2.56 | 2.58 | 2.29 | 2.23 | 48.5% | 23.0% |
| SF300 | cold | Q3 | 5.76 | 3.56 | 3.79 | 3.17 | 3.59 | 25.8% | 15.5% |
| SF300 | cold | Q5 | 5.16 | 3.58 | 3.35 | 3.29 | 3.34 | 21.3% | 12.4% |
| SF300 | hot | Q9 | 4.62 | 1.60 | 1.51 | 1.49 | 1.50 | 3.4% | 31.2% |
| SF300 | hot | Q12 | 3.01 | 0.93 | 0.83 | 0.85 | 0.84 | 5.7% | 30.7% |
| SF300 | hot | Q19 | 4.48 | 1.04 | 0.97 | 0.95 | 0.96 | 4.1% | 22.9% |
| SF1000 | cold | Q1 | 17.08 | 8.92 | 7.62 | 6.83 | 6.31 | 47.4% | 11.6% |
| SF1000 | cold | Q7 | 18.99 | 14.87 | 14.11 | 11.75 | 11.20 | 21.8% | 8.3% |
| SF1000 | cold | Q5 | 17.51 | 13.79 | 12.02 | 10.82 | 10.11 | 23.0% | 7.9% |
| SF1000 | hot | Q14 | 9.46 | 2.01 | 1.93 | 1.97 | 1.88 | 2.8% | 24.5% |
| SF1000 | hot | Q21 | 13.04 | 4.48 | 4.33 | 4.46 | 4.39 | 1.6% | 23.5% |
| SF1000 | hot | Q1 | 5.75 | 2.78 | 2.71 | 2.80 | 2.70 | 1.8% | 20.4% |

## Per query, cold: 20261210 best of 5 against London

Each cell gives the best seconds of 5 iterations, then the ratio to that query's time in London's best iteration.

| Query | SF100 | SF300 | SF1000 |
| --- | ---: | ---: | ---: |
| Q1 | 1.56 · 0.92× | 2.23 · 1.00× | 6.31 · 1.32× |
| Q2 | 1.96 · 1.48× | 2.24 · 1.57× | 3.36 · 1.31× |
| Q3 | 2.11 · 1.15× | 3.17 · 1.34× | 9.52 · 1.68× |
| Q4 | 1.54 · 1.17× | 2.51 · 1.32× | 7.03 · 1.76× |
| Q5 | 2.39 · 1.29× | 3.29 · 1.24× | 10.11 · 1.71× |
| Q6 | 1.22 · 0.92× | 1.92 · 1.07× | 5.61 · 1.51× |
| Q7 | 2.39 · 1.23× | 3.72 · 1.27× | 11.20 · 1.75× |
| Q8 | 2.74 · 1.31× | 4.20 · 1.28× | 12.42 · 1.58× |
| Q9 | 2.83 · 1.08× | 4.37 · 1.05× | 12.97 · 1.29× |
| Q10 | 2.37 · 1.24× | 3.66 · 1.26× | 10.53 · 1.55× |
| Q11 | 1.59 · 1.16× | 1.90 · 1.15× | 2.74 · 1.03× |
| Q12 | 1.90 · 1.23× | 2.95 · 1.41× | 8.04 · 1.61× |
| Q13 | 1.67 · 1.34× | 2.77 · 1.00× | 8.45 · 1.39× |
| Q14 | 1.69 · 0.97× | 2.88 · 1.17× | 8.93 · 1.58× |
| Q15 | 1.73 · 1.02× | 2.54 · 1.09× | 8.49 · 1.54× |
| Q16 | 1.56 · 1.21× | 1.67 · 1.10× | 2.54 · 1.30× |
| Q17 | 1.88 · 1.02× | 2.71 · 1.18× | 7.71 · 1.42× |
| Q18 | 2.08 · 1.25× | 3.04 · 1.17× | 7.81 · 1.47× |
| Q19 | 1.93 · 1.04× | 3.25 · 1.21× | 9.43 · 1.61× |
| Q20 | 2.17 · 1.06× | 3.65 · 1.25× | 10.17 · 1.37× |
| Q21 | 2.41 · 1.22× | 3.82 · 1.27× | 11.28 · 1.51× |
| Q22 | 1.63 · 1.25× | 1.86 · 1.07× | 2.89 · 1.50× |

## Per query, hot: 20261210 best of 5 against London

Each cell gives the best seconds of 5 iterations, then the ratio to that query's time in London's best iteration.

| Query | SF100 | SF300 | SF1000 |
| --- | ---: | ---: | ---: |
| Q1 | 0.39 · 1.11× | 0.90 · 1.03× | 2.70 · 0.99× |
| Q2 | 0.63 · 1.40× | 0.56 · 1.14× | 0.81 · 1.23× |
| Q3 | 0.42 · 1.18× | 0.84 · 1.12× | 2.29 · 1.05× |
| Q4 | 0.31 · 1.31× | 0.54 · 1.16× | 1.38 · 1.06× |
| Q5 | 0.62 · 1.25× | 1.04 · 1.25× | 2.30 · 1.07× |
| Q6 | 0.22 · 1.06× | 0.49 · 1.02× | 1.37 · 1.02× |
| Q7 | 0.63 · 1.16× | 1.11 · 1.10× | 2.82 · 1.07× |
| Q8 | 0.84 · 1.23× | 1.28 · 1.16× | 3.01 · 1.06× |
| Q9 | 0.80 · 1.16× | 1.49 · 1.13× | 4.20 · 1.07× |
| Q10 | 0.56 · 1.22× | 0.99 · 1.10× | 2.63 · 1.04× |
| Q11 | 0.39 · 1.10× | 0.42 · 1.05× | 0.66 · 0.84× |
| Q12 | 0.38 · 1.18× | 0.83 · 1.21× | 2.11 · 1.10× |
| Q13 | 0.27 · 1.20× | 0.55 · 1.13× | 1.96 · 1.06× |
| Q14 | 0.36 · 1.19× | 0.71 · 1.11× | 1.88 · 1.00× |
| Q15 | 0.35 · 1.17× | 0.72 · 1.12× | 1.97 · 1.00× |
| Q16 | 0.28 · 1.26× | 0.36 · 1.44× | 0.61 · 1.20× |
| Q17 | 0.36 · 1.26× | 0.68 · 1.21× | 1.77 · 1.13× |
| Q18 | 0.64 · 1.24× | 1.27 · 1.11× | 3.42 · 1.06× |
| Q19 | 0.43 · 1.09× | 0.95 · 1.07× | 2.70 · 1.00× |
| Q20 | 0.59 · 1.29× | 0.98 · 1.15× | 2.29 · 1.00× |
| Q21 | 0.81 · 1.23× | 1.61 · 1.13× | 4.33 · 1.02× |
| Q22 | 0.27 · 1.34× | 0.36 · 1.27× | 0.70 · 1.10× |

## How it was measured

On the reference machine, with paths under `/mnt/sirius-data`:

```bash
STUDY=0_reproduce_guide_26b5caba \
ENGINE=/mnt/sirius-data/worktrees/pin-ee5c1d40-main-20261208 \
INPUT_TEMPLATE='s3://YOUR_SAME_REGION_BUCKET/datasets/tpch_sf{sf}_regenerated/' \
REPLAY_ARGS='--iterations 5' \
  bash bench/g7e-ee5c1d40/scripts/run_matrix.sh /mnt/sirius-data/runs/g7e-ee5c1d40-variance-20261210 \
    100:cold 100:hot 300:cold 300:hot 1000:cold 1000:hot
```

The campaign ran 2026-12-10 from 21:03 to 23:09 UTC. All six cells exited 0, with every measurement present and the runner's GPU, config and kTLS evidence checks passing. Like 20261208, the cells were not CPU-validated. Raw outputs are in `runs/g7e-ee5c1d40-variance-20261210/`. The NIC sampler, the analysis scripts, a fuller report and its CSVs are in `scratch/variance-20261210/`, outside this repository: iteration sums, per-query times, the per-window NIC join, correlations, a 10 s timeline and the readahead counters. We ran no S3 transfer, build or other job during the campaign.
