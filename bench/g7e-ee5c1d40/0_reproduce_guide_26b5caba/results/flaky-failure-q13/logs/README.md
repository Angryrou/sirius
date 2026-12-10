# Q13 native log excerpts

Trimmed, redacted excerpts of three Sirius native logs (spdlog, info level) from TPC-H
SF10000 Q13 on `ee5c1d40`, so the failure can be read without the raw archives, which stay
on the benchmark machine. See [DETAILS.md](../DETAILS.md) for the analysis. Pipeline 0 is
the customer `GPU_SCAN` and pipeline 3 the orders `GPU_SCAN` (the query plan is in each
excerpt).

| Excerpt | Source: run, cell, worker, iteration | Kept |
| --- | --- | --- |
| [`hot-failure-ee5c1d40-q13.log`](hot-failure-ee5c1d40-q13.log) | `g7e-ee5c1d40-20261208`, `sf10000-hot`, `worker013`, Q13 iteration 1 (failed after 21.5 s at the retry limit) | From the read-cache reset before Q13 to the end of the log, including the retry-limit error |
| [`cold-failure-ee5c1d40-q13.log`](cold-failure-ee5c1d40-q13.log) | `g7e-ee5c1d40-20261208`, `sf10000-cold`, `worker013`, Q13 iteration 1 (killed at the 600 s timeout) | The first 30 s of the query, the first 73.7 GB reservation at +78.6 s, and the last 40 lines |
| [`pass-ee5c1d40-hot-q13.log`](pass-ee5c1d40-hot-q13.log) | `g7e-ee5c1d40-sf10000-rerun-20261209`, `sf10000-hot`, `worker013`, Q13 iteration 1 (passed in 130.0 s) | The whole of iteration 1, whose first 30 s compare with the hot failure |

Full logs, with paths relative to the runs root on the benchmark machine:

| Excerpt | Full log | Lines | Bytes | SHA256 |
| --- | --- | ---: | ---: | --- |
| hot failure | `g7e-ee5c1d40-20261208/sf10000-hot/worker013/runs/sf10000/hot/q13/benchmark/tpch_20261209_024515_grouped_gpu_iter2/log_dir/sirius_2026-12-09.log` | 1,747 | 656,994 | `dfaf049fcdc9709970a249dcc1c57050ca0e6f72022af9815c576238639b95de` |
| cold failure | `g7e-ee5c1d40-20261208/sf10000-cold/worker013/runs/sf10000/cold/q13/benchmark/tpch_20261209_020211_isolated_gpu_iter1/log_dir/sirius_2026-12-09.log` | 121,845 | 29,713,663 | `6f75df04f811e4c0479860fe60470bd44415e0b4943f89a5cbf88e1a00aa9766` |
| pass | `g7e-ee5c1d40-sf10000-rerun-20261209/sf10000-hot/worker013/runs/sf10000/hot/q13/benchmark/tpch_20261209_103950_grouped_gpu_iter2/log_dir/sirius_2026-12-09.log` | 539 | 161,175 | `abce866f880b0090f004a5fc8e54d450205b2146cf29b73f53cae7fe7e9d1706` |

The hashes are of the raw, unredacted files. A hot worker runs both iterations in one
process, so its benchmark directory ends in `iter2` even when iteration 1 failed. The cold
log's last line is incomplete because the process was killed while writing it.

How the excerpts differ from the raw logs:

- Lines that are kept are verbatim apart from redaction: the S3 bucket name becomes
  `<bucket>`, and trailing whitespace is stripped. The host name appears only in the
  start-up lines, which are cut.
- Runs of repetitive lines are replaced by one line of the form
  `--- excerpt: lines A-B cut (N lines: counts by kind) ---`, where A and B are line numbers
  in the raw log. A run of one or two lines is kept instead.
- Repetitive kinds are S3 staging failures, `GPU_SCAN` "threw" lines, "OOM at operator"
  lines, "reschedule" lines and downgrade-monitor lines, counted per pipeline. The first 3
  of each kind are kept, and so is every "OOM at operator" line that raises a pipeline's
  highest GPU reservation so far. Each excerpt's header lists what else it keeps.
