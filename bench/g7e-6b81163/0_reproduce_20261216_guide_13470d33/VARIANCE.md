# Cold run-to-run variance at SF1000 and SF3000

Does S3 bandwidth limit the cold runs of the [reproduction](README.md)? The 20261222
campaign reran its two S3-heavy cold cells, SF1000 and SF3000, with 5 iterations each on
the same engine, YAMLs, session SQL and data as the published 20261221 campaign. Network,
GPU, CPU and spill-disk activity were sampled once a second. Times are TPC-H Q1–Q22 sums
in seconds; London is its [December 16 run](../../g7e/results/guide-ktls-20261216/README.md).

![SF1000 and SF3000 cold Q1–Q22 sums per iteration for 20261222, 20261221 and London, and the network read speed of each iteration against the 101 Gbit/s that S3 delivered without the engine](results/variance-20261222/variance.svg)

## Findings

1. **SF1000 cold is limited by how fast its S3 reads arrive.**
   - Every iteration reads 874–876 GB and keeps the GPU busy for 40–43 s, yet the time falls
     from 218.75 to 167.51 s as the read speed rises from 39 to 53 Gbit/s.
   - The GPU is under half busy for 83–94% of the seconds in which queries run.
2. **Its YAML's connection limit decides how much a slow S3 hurts.**
   - Without the engine, S3 delivered a steady 101 Gbit/s to this machine from both datasets.
   - With SF1000's 512 connections, each query runs at a flat ceiling that moves between runs,
     from 39 to 98 Gbit/s ([second by second](#second-by-second)). With 4,096 the speed is less
     even within a query but steadier between runs: 68–81 at SF3000, and 55 and 56 over two
     full SF1000 runs.
   - So the speed of each connection varies about twofold between runs. Why is not established.
3. **One SF1000 cold run is not a reliable number.** Best of the first two iterations: 138.87 s
   on 20261221, 196.93 s on 20261222. Later on 20261222, two runs 24 minutes apart took 186.83
   and 138.27 s. The published 1.09× London is a fast run; the best of 5 here is 1.32×.
4. **SF3000 cold is steady, because it allows 4,096 connections.** Its iterations stay within
   4.5% (CV 2.0%), at 69–73 Gbit/s. The best of 5 is 1.10× London.
5. **Keep both published connection limits.**
   - 512 at SF3000 ran 1.42× slower cold and 1.24× slower in the best hot iteration. An earlier
     test on six repeated queries had shown the opposite ([below](#512-connections-at-sf3000)).
   - 4,096 at SF1000 was steadier but not faster: 175.52 and 171.65 s, against 186.83 and
     138.27 s ([below](#4096-connections-at-sf1000)).
6. **SF1000's remaining gap to London is not a bandwidth gap.** On 20261221's best iteration,
   21 of 22 queries were slower, by 0.5 s each at the median, with little relation to the data
   they read (correlation 0.28). The slowdown from that day to 20261222 does follow the data
   read (0.86). The cause of the fixed part is unknown.
7. **The spread between runs is all scan time.** Between those two SF1000 runs, the time with a
   table scan running fell from 149.4 to 99.8 s; the rest stayed at 37.4 and 38.5 s.
8. **About 29 s of SF1000 cold passes before the first scan starts,** whatever the read speed:
   20 s of planning and 9 s of setup ([below](#before-the-first-scan)). When the same process
   runs a query again, the two take 7 s.

## Every iteration

| Scale | Run | 1 | 2 | 3 | 4 | 5 | Best ÷ London | Max ÷ min | CV |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SF1000 | London | 160.05 | 127.24 | | | | | 1.26× | |
| SF1000 | 20261221 | 178.42 | 138.87 | | | | 1.09× | 1.28× | |
| SF1000 | 20261222 | 218.75 | 196.93 | 186.23 | 172.30 | 167.51 | 1.32× | 1.31× | 10.9% |
| SF3000 | London | 359.51 | | | | | | | |
| SF3000 | 20261221 | 415.24 | | | | | 1.16× | | |
| SF3000 | 20261222 | 414.17 | 410.15 | 406.99 | 396.38 | 396.83 | 1.10× | 1.04× | 2.0% |

London and 20261221 ran SF3000 cold once, so like for like is iteration 1: 1.15× here.

## What the engine was waiting for

20261222, over the seconds in which queries ran. Read speed is the median and 90th
percentile of the one-second network rates. "Chunks that waited" are readahead splits whose
scan reached them before their S3 read finished. That share shows how far ahead the reads
run, not whether S3 is the limit: in the six-query test
[below](#512-connections-at-sf3000) it rose from about 35% to 90% while the queries got faster.

| Scale | Iteration | Data read (GB) | Read speed, median / p90 (Gbit/s) | Seconds at 80 Gbit/s or more | GPU busy (s) | Seconds with GPU under 50% | Chunks that waited |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SF1000 | 1 | 875 | 39 / 48 | 0 of 197 | 41 | 94% | 97% |
| SF1000 | 2 | 876 | 44 / 56 | 0 of 174 | 41 | 93% | 97% |
| SF1000 | 3 | 874 | 48 / 61 | 0 of 164 | 44 | 89% | 96% |
| SF1000 | 4 | 875 | 50 / 67 | 0 of 151 | 40 | 83% | 96% |
| SF1000 | 5 | 875 | 53 / 73 | 6 of 147 | 42 | 85% | 96% |
| SF3000 | 1 | 2,801 | 69 / 85 | 92 of 393 | 114 | 67% | 25% |
| SF3000 | 2 | 2,800 | 71 / 86 | 93 of 388 | 125 | 65% | 23% |
| SF3000 | 3 | 2,801 | 72 / 87 | 107 of 388 | 117 | 69% | 25% |
| SF3000 | 4 | 2,799 | 71 / 88 | 114 of 378 | 124 | 65% | 26% |
| SF3000 | 5 | 2,801 | 73 / 88 | 123 of 376 | 119 | 66% | 27% |

On 20261221 the same SF1000 cell read at 44 and then 66 Gbit/s. SF3000 also passes the
instance's network allowance far more often: about 153 million packets per iteration, against
at most 0.3 million at SF1000.

## Second by second

Each coloured band is one query. The first two SF1000 panels are the same YAML 24 minutes apart
([`read-speed.csv`](results/variance-20261222/read-speed.csv)).

![SF1000 cold: network read speed for every second of four runs, two with 512 and two with 4,096 connections, one coloured band per query](results/variance-20261222/sf1000-read-speed.svg)

![SF3000 cold: network read speed for every second with 4,096 and with 512 connections, one coloured band per query](results/variance-20261222/sf3000-read-speed.svg)

## Scan time and the rest

Scan time counts every moment in which at least one table scan was running, from the Quent task
events. It includes waiting for S3, copying to the GPU and decoding, which Quent does not
separate.

![SF1000 cold: total and scan time of every query with 512 and 4,096 connections, two rounds](results/variance-20261222/sf1000-scan-time.svg)

![SF3000 cold: total and scan time of every query with 512 and 4,096 connections](results/variance-20261222/sf3000-scan-time.svg)

Sums over Q1–Q22, in seconds ([`query-phases.csv`](results/variance-20261222/query-phases.csv)):

| Scale | Connections | Round | Total | Scan time | No scan running | Planning | Setup |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SF1000 | 512 | 1 | 186.8 | 149.4 | 37.4 | 19.5 | 9.4 |
| SF1000 | 512 | 2 | 138.3 | 99.8 | 38.5 | 19.7 | 9.6 |
| SF1000 | 4,096 | 1 | 175.5 | 128.2 | 47.3 | 20.1 | 18.3 |
| SF1000 | 4,096 | 2 | 171.6 | 124.7 | 46.9 | 19.7 | 18.3 |
| SF3000 | 4,096 | 1 | 402.1 | 329.7 | 72.3 | 35.3 | 16.1 |
| SF3000 | 512 | 1 | 571.8 | 509.8 | 62.0 | 33.4 | 8.5 |

## Before the first scan

Planning runs from the start of the query until its plan starts executing. Setup runs from there
until the first task is created. Sums over Q1–Q22, in seconds, from the 20261221 campaign:

| Scale | Cold, iteration 1: planning | Setup | Hot, iteration 2: planning | Setup |
| --- | ---: | ---: | ---: | ---: |
| SF1000 | 19.2 | 9.0 | 6.7 | 0.7 |
| SF3000 | 35.6 | 16.5 | 8.2 | 0.4 |
| SF10000 | 80.5 | 16.6 | 15.1 | 0.7 |

- **Most of it is first-time work.** Hot iteration 2 reuses its process, and needs about
  a quarter of the time or less. SF1000 pinned, which has no S3 files to open, plans in 3.0 s and then 0.2 s.
- **Planning grows with scale,** as the number of Parquet files does, so reading file metadata
  from S3 is the likely cause. That has not been traced.
- **Setup depends on the connection limit.** Allowing 4,096 connections instead of 512 doubles
  it, at both scales, which points to opening connections.
- London published no such timings, so whether this explains any of the gap to it is unknown.

## S3 without the engine

Ranged 8 MiB reads of the same Parquet files, discarded on arrival, right after the cold
cells ([`raw-s3-read.json`](results/variance-20261222/raw-s3-read.json)):

| Scale | Parallel reads | Median (Gbit/s) | CPU busy |
| --- | ---: | ---: | ---: |
| SF1000 | 128 | 61 | 49% |
| SF1000 | 512 | 101 | 93% |
| SF3000 | 512 | 101 | 90% |

101 Gbit/s is also the most the network card reached in any second of either campaign. The
data had just been read several times, so this does not show the speed of a first pass.

## Read settings test

SF1000 cold Q1, Q6, Q9 and Q14, alternating SF1000's YAML with a copy using SF3000's S3
settings: `max_connections: 512` (from 128), `rest_n_reactors: 8` (from 4), `num_threads: 16`
(from 8) and `max_readahead_scans: 16`. `max_connections` is per reactor, so the two allow
512 and 4,096 connections, and the engine opened about that many
([`read-settings.csv`](results/variance-20261222/read-settings.csv)).

| Round | SF1000 settings: sum (s) | Read speed (Gbit/s) | Chunks that waited | SF3000 settings: sum (s) | Read speed (Gbit/s) | Chunks that waited |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 42.29 | 48 | 98% | 32.84 | 70 | 29% |
| 2 | 28.23 | 89 | 94% | 33.17 | 76 | 28% |
| 3 | 27.06 | 94 | 87% | 33.54 | 71 | 26% |

SF3000's settings read at a steady 70–76 Gbit/s: they help when each connection is slow and
cost some speed when it is fast. They passed the network
allowance by about 12.5 million packets per round, against 0 to 4.7 million.

## 512 connections at SF3000

The published balanced YAMLs, against copies with `rest_n_reactors: 4` (from 8) and
`max_connections: 128` (from 512). `num_threads` and `max_readahead_scans` stay at 16
([`connections.csv`](results/variance-20261222/connections.csv)).

All 22 queries, one pass, in the order published cold, 512 cold, 512 hot, published hot:

| Run | 4,096 allowed (s) | ÷ London | 512 allowed (s) | ÷ London | 512 ÷ 4,096 | Read speed (Gbit/s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Cold | 402.09 | 1.12× | 571.81 | 1.59× | 1.42× | 72 → 44 |
| Hot, iteration 1 | 391.89 | 1.06× | 536.31 | 1.46× | 1.37× | 78 → 47 |
| Hot, iteration 2 | 265.14 | 0.96× | 328.54 | 1.19× | 1.24× | 79 → 50 |

21 of 22 queries were slower cold. Hot iteration 2 lost time only on queries that still read
from S3. Every query returned the same rows.

Q8, Q9, Q14, Q19, Q20 and Q21 only, medians of three alternating rounds, run first:

| Run | 4,096 allowed (s) | 512 allowed (s) | 512 ÷ 4,096 | Read speed (Gbit/s) |
| --- | ---: | ---: | ---: | ---: |
| Cold | 162.7 | 143.5 | 0.88× | 80 → 95 |
| Hot, iteration 1 | 164.2 | 145.0 | 0.88× | 77 → 90 |
| Hot, iteration 2 | 145.7 | 118.9 | 0.82× | 75 → 97 |

With 512 connections, the same six queries took 143–144 s cold here and 237 s in the full run.
The YAML and data were the same; only the read speed differed. Repeating a few queries minutes
apart may make S3 serve them faster, but that is not established. Read settings should be
compared on the full query set.

## 4,096 connections at SF1000

SF1000 cold, all 22 queries, with only `rest_n_reactors: 8` (from 4) and `max_connections: 512`
(from 128) changed. The first setting to run alternates by round:

| Round | 512 allowed (s) | ÷ London | 4,096 allowed (s) | ÷ London | 4,096 ÷ 512 | Read speed (Gbit/s) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 186.83 | 1.47× | 175.52 | 1.38× | 0.94× | 45 → 55 |
| 2 | 138.27 | 1.09× | 171.65 | 1.35× | 1.24× | 68 → 56 |

With 4,096 connections 10 of 22 queries were faster in round 1, and none in round 2. Every query
returned the same rows.

## Stalls and retries

- **Two reads stalled.** SF1000 Q2 iteration 5 took 9.0 s against 3.1–3.6 s, and SF3000 Q14
  iteration 2 took 30.1 s against 19–21 s. In both, a scan waited while the network was idle.
  The logs hold no retry for either, so the cause is unknown.
- **Three connection timeouts were retried** in 220 processes: SF1000 Q8 iteration 1, and
  SF3000 Q21 iterations 3 and 5. No 503 or SlowDown.

## Limits

- London published no read speeds, so its S3 conditions are unknown.
- The SF1000 settings test covers four repeated queries, the full SF3000 comparison is one pass
  and the full SF1000 one is two. No value between 512 and 4,096 connections has been tried.
- Hot SF3000 still reads about 1,880 GB from S3 per iteration, so it is not an S3-free
  baseline for cold.

## Reproduce

```bash
STUDY=0_reproduce_20261216_guide_13470d33 \
ENGINE=/mnt/sirius-data/worktrees/pin-6b81163-main-20261221 \
INPUT_TEMPLATE='s3://YOUR_SAME_REGION_BUCKET/datasets/tpch_sf{sf}_regenerated/' \
REPLAY_ARGS='--iterations 5' \
  bash bench/g7e-6b81163/scripts/run_matrix.sh /path/to/new-run 1000:cold 3000:cold
# Redraw the figures from the data files.
python3 bench/g7e-6b81163/0_reproduce_20261216_guide_13470d33/scripts/plot_variance.py
python3 bench/g7e-6b81163/0_reproduce_20261216_guide_13470d33/scripts/plot_read_speed.py
```

The runs took 40 minutes (SF1000) and 59 minutes (SF3000). Data, in
[`results/variance-20261222/`](results/variance-20261222):

| File | Contents |
| --- | --- |
| `iteration-sums.csv`, `per-query.csv` | Every cold Q1–Q22 sum (London, 20261221, 20261222) and query time (ours) |
| `iterations.csv` | Data read, read speed, GPU time, waiting chunks and allowance hits per iteration |
| `raw-s3-read.json`, `read-settings.csv`, `connections.csv` | The three follow-up tests |
| `read-speed.csv`, `query-phases.csv` | Read speed of every second, and planning, setup and scan time of every query, in the full connection tests |
| `variance.svg`, `sf*-read-speed.svg`, `sf*-scan-time.svg` | The figures |
