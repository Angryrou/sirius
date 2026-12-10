# Intermittent TPC-H SF10000 Q13 failure on `ee5c1d40`

In the [20261208 campaign](../20261208.md), Q13 failed in iteration 1 of both SF10000 cells:
hot at the 100-retry limit after 21 s, cold looping until the 600 s timeout. The
[20261209 rerun](../20261209.md) passed both (Q13 in 124–138 s). Counting every SF10000 Q13
run that started with an empty read cache:

| Engine | Runs | Failed | Q13 time when passing (s) |
| --- | ---: | ---: | --- |
| `ee5c1d40` | 7 | 2 | 130.0–137.7 |
| `26b5caba` (London) | 3 | 0 | 237.7, 264.5, 275.4 |
| `e6a43ebc` (DuckDB v2.0.1's `INSTALL sirius`) | 2 | 0 | 259.8, 269.4 |

**What happened** (hot failure, times from the Q13 `QueryBegin`):

- +2.9 s: the 200 GiB host tier reaches its downgrade trigger, most likely filled by S3
  read-cache chunks still loading; the downgrade logs `memory pressure but nothing could be
  released`.
- +3.5 s: with 0 MiB left, the customer `GPU_SCAN` makes an unreserved 1 MiB host allocation,
  which fails with `Not enough free blocks available in fixed_size_host_memory_resource`.
- That host `bad_alloc` is handled as a GPU OOM. Each retry doubles the task's GPU reservation,
  from 153.7 MB to 73,678 MB by retry 10, and real GPU data is downgraded to grant it.
- +21.4 s: `GPU pipeline task exceeded maximum retry limit (100)`, and Q13 fails.

The cold failure hit the orders scan instead: 10,164 S3 staging failures, 6,555 host
allocation failures in GPU tasks, and 45,325 GPU downgrade requests that each freed 0 bytes,
until the timeout.

**Why only sometimes:** concurrent cache reads race for the last free blocks, and the room
they leave, 0 to about 100 MiB, is set by timing. A few MiB is enough to survive; at 0 MiB
the first scan fails and nothing on the host side can recover. All three engines have the
same handling; only `ee5c1d40` failed in these runs.

**It reproduces every time at SF1** when a pinned table leaves the host tier 1 MiB:
[REPRODUCE.md](REPRODUCE.md), on `ee5c1d40` and on DuckDB v2.0.1's released Sirius alike.
[ISSUE.md](ISSUE.md) reports it with that reproduction.

| File | Contents |
| --- | --- |
| [ISSUE.md](ISSUE.md) | The bug report to post; its first line is the title |
| [REPRODUCE.md](REPRODUCE.md) | The SF1 reproduction on `ee5c1d40` |
| [DETAILS.md](DETAILS.md) | The SF10000 runs, root cause, config check and where each defect came from |
| [logs/](logs/README.md) | Trimmed, redacted native-log excerpts of the SF10000 failures and a pass |
| [analysis/](analysis/) | The host-exhaustion scan and headroom script, and [every reproduction run](analysis/reproduce-runs.md) |
| [print_env.txt](print_env.txt) | The full `print_env.sh` output |
