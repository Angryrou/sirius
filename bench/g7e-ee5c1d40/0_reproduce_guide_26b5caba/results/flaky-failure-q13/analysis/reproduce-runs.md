# Runs behind the reproduction (2026-12-10)

How the [reproduction](../REPRODUCE.md) was found. Sirius `ee5c1d40` on the `g7e.8xlarge`,
TPC-H SF1 Q13, one fresh process per run. "Left" is the host tier's capacity minus its
`allocated` bytes after the filler pin. The native logs stay on the benchmark machine, under
`/mnt/sirius-data/scratch/q13-repro/`.

## Results

| Data | Filler | Tier | Left | Profile | Runs | Q13 |
| --- | --- | ---: | ---: | --- | ---: | --- |
| Generated, local, 1 MB files | `lineitem`, compressed (491 MiB) | 1 GiB | 225 MiB | hot | 1 | Passed; the downgrade freed the local read cache |
| S3 copy, customer and orders on S3 | `lineitem`, compressed (248 MiB) | 1 GiB | 416 MiB | hot | 1 | Passed; Q13 used about 3 MiB of the tier |
| S3 copy, on S3 | `lineitem`, uncompressed (563 MiB) | 506 MiB | | hot | 1 | Pin refused: it reserves its uncompressed 560 MiB first |
| S3 copy, on S3 | `lineitem`, uncompressed | 1 GiB | 101 MiB | hot | 1 | Passed, with downgrade pressure |
| S3 copy, on S3 | `lineitem`, uncompressed | 821–896 MiB | | hot | 3 | Pin refused |
| S3 copy, on S3 | `lineitem`, uncompressed | 960 MiB | 45 MiB | hot | 1 | Passed |
| S3 copy, on S3 | `lineitem`, uncompressed | 914 MiB | 3 MiB | hot | 1 | Passed |
| S3 copy, on S3 | `lineitem`, uncompressed | 913 MiB | 2 MiB | hot | 1 | Host `bad_alloc` outside the operator, reported correctly |
| S3 copy, on S3 | `lineitem`, uncompressed | **912 MiB** | **1 MiB** | hot | 3 | **Retry limit, 3 of 3** |
| S3 copy, local | `lineitem`, uncompressed | 912 MiB | 47 MiB | hot | 2 | Passed |
| S3 copy, local | `lineitem`, uncompressed | 865 MiB | 2 MiB | hot | 1 | Host reservation failure in the result collector |
| S3 copy, local | `lineitem`, uncompressed | **864 MiB** | **1 MiB** | hot, cold | 4, 3 | **Retry limit, 7 of 7** |
| Generated, local, one file | `lineitem`, uncompressed (563 MiB) | 866 MiB | 3 MiB | hot | 1 | Passed |
| Generated, local, one file | `lineitem`, uncompressed | 865 MiB | 2 MiB | hot | 1 | Host `bad_alloc`, reported correctly |
| Generated, local, one file | `lineitem`, uncompressed | **864 MiB** | **1 MiB** | hot, cold | 3, 2 | **Retry limit, 5 of 5**, one of them an earlier Q13 version of REPRODUCE.md, run verbatim |

## Minimizing (generated data, local, 864 MiB unless noted)

| Change from the run above | Runs | Result |
| --- | ---: | --- |
| Config with only the host tier (no executor, scan, disk or operator settings), no `SET threads = 24` | 1 | Retry limit |
| Also no `reset_sirius_cache()` | 1 | Retry limit |
| Config with only `capacity_bytes: 864Mi` (default pool layout) | 1 | Retry limit |
| Q13 replaced by `SELECT sum(c_custkey) FROM customer` | 1 | Passed: the small customer scan made no unreserved allocation |
| Q13 replaced by `SELECT sum(o_custkey) FROM orders` | 1 | Retry limit, 6 s |
| Q13 with `enable_duckdb_fallback` left on | 1 | Passed after 33 s on the CPU fallback; the retries are only in the log |
| [REPRODUCE.md](../REPRODUCE.md): config written from Python, no views, `orders` scan | 3 | Retry limit, 3 of 3, 12 s per process; reservation 97 MB → 96,877 MB |
| REPRODUCE.md at 865 MiB / 866 MiB | 1 / 1 | Host `bad_alloc`, reported correctly / passed |
| Config passed through a pipe (`SIRIUS_CONFIG_FILE=/proc/self/fd/N`) instead of a file | 3 | Retry limit, 3 of 3, 12 s per process |

`con.sql` results are lazy in this Python client: echoing a `CALL pin_table` result after
`SET enable_duckdb_fallback = false` raised a stray `LOGICAL_CHUNK_GET is not supported`
error. REPRODUCE.md uses `con.execute(...).fetchall()`, which runs each statement once.
`os.memfd_create` is missing from this conda Python build; a pipe worked, but REPRODUCE.md writes a
local `host.yaml` instead.

## Released software: DuckDB v2.0.1 CLI with `INSTALL sirius`

`INSTALL sirius` on the official DuckDB v2.0.1 CLI (`8d78114e90`) installs Sirius
`e6a43ebcde`, and `LOAD sirius` then fetches its 727 MB GPU backend, `sirius_cuda13`. Here
DuckDB's download of that backend dropped after 15–19 s (`Failed to read connection`), while
`curl` fetched the same file in 2.4 s. DuckDB accepts the backend's signature only when it
downloads the file itself, so the copy fetched by `curl` was installed with `duckdb -unsigned`.
The session was the REPRODUCE.md one in SQL: `INSTALL sirius; LOAD sirius;`, then the same
`SET`, `pin_table` and scan, with `SIRIUS_CONFIG_FILE` pointing at the same `host.yaml`.

| Tier | Runs | Result |
| --- | ---: | --- |
| 864 MiB | 4 | Retry limit, 4 of 4, 11–12 s per process; reservation 97 MB → 96,877 MB |
| 865 MiB | 1 | Host `bad_alloc`, reported correctly |
| 866 MiB | 1 | Passed, `112509060862` |

The same edge as `ee5c1d40`: the released build has the same defect.

## What the runs showed

- **The pool fails on its byte account, not on free blocks.** An allocation fails if it
  would take `allocated`, which includes reservations, past the capacity. The error still
  reports free blocks (`only 42 free blocks available from 1 requested blocks`), as the
  SF10000 failure did with 10,240.
- **The edge is 1 MiB left.** At 1 MiB the 1 MiB allocation fails inside `GPU_SCAN` and is
  retried as a GPU OOM. At 2 MiB it fails elsewhere and is reported as a host failure. At
  3 MiB or more, Q13 passed.
- **Before the pin,** `allocated` is 256 MiB plus 5% of the capacity, plus another 5% when
  the views read S3. That is why the S3 edge is 912 MiB and the local edge 864 MiB.
- **A compressed pin cannot fill the tier:** `pin_table` reserves the uncompressed size first.
- **Hot and cold fail the same way here.** `cache.eviction` does not matter, because the
  filler is a pin, not cache chunks.
- **Timing:** retries take 5.6 s in total with the S3 copy of the data and 33 s with the
  generated data. The GPU reservation doubles to the 73,678 MB ceiling by retry 10 in both:
  178 MB → … with the S3 copy, 280 MB → … with the generated data.
- **Not reproduced:** the SF10000 cold failure looped until the 600 s timeout on 10,164 S3
  staging failures in the orders scan. At SF1 every run ended at the retry limit.
