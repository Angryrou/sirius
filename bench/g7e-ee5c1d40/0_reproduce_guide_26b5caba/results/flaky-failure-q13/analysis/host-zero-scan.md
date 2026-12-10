Output of [`host_zero_scan.py`](host_zero_scan.py) over every run in section 2 of
[DETAILS.md](../DETAILS.md): `python3 host_zero_scan.py <run-dir>... > host-zero-scan.md`.
`Run` is the directory passed in: a campaign, or a cell of `q13-flaky-sf10000-cold-20261209`
(`ee5c1d40-i1`, `26b5caba-i2`, `e6a43ebc-i2`) or `ab-engine-sf10000-hot-q13-20261209`
(`ee5c1d40`, `26b5caba`).

| Run | Cell | Query | Iter | Episode start (s into query) | Duration (s) | staging / no-block / task OOM | Resolved | Min headroom (MiB) | Samples ≤ 0.5 MiB |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- | ---: | ---: |
| g7e-ee5c1d40-20261208 | sf10000-cold | 4 | 1 | 13.4 | 11.8 | 0 / 0 / 0 | yes | 0.0 | 13 |
| g7e-ee5c1d40-20261208 | sf10000-cold | 6 | 1 | 9.6 | 0.3 | 0 / 0 / 0 | yes | 0.0 | 3 |
| g7e-ee5c1d40-20261208 | sf10000-cold | 13 | 1 | 3.8 | 596.3 | 10164 / 0 / 6555 | no (query failed) | 0.0 | 588 |
| g7e-ee5c1d40-20261208 | sf10000-hot | 3 | 1 | 20.9 | 0.1 | 0 / 0 / 0 | yes | 0.0 | 2 |
| g7e-ee5c1d40-20261208 | sf10000-hot | 4 | 2 | 8.0 | 0.0 | 0 / 0 / 0 | yes | 0.0 | 1 |
| g7e-ee5c1d40-20261208 | sf10000-hot | 7 | 1 | 86.0 | 0.0 | 0 / 0 / 0 | yes | 0.0 | 1 |
| g7e-ee5c1d40-20261208 | sf10000-hot | 8 | 1 | 23.6 | 15.5 | 0 / 0 / 0 | yes | 0.0 | 20 |
| g7e-ee5c1d40-20261208 | sf10000-hot | 9 | 2 | 241.0 | 0.0 | 0 / 0 / 0 | yes | 0.0 | 1 |
| g7e-ee5c1d40-20261208 | sf10000-hot | 10 | 1 | 17.2 | 0.0 | 0 / 0 / 0 | yes | 0.0 | 1 |
| g7e-ee5c1d40-20261208 | sf10000-hot | 13 | 1 | 3.5 | 17.9 | 339 / 0 / 378 | no (query failed) | 0.0 | 18 |
| ee5c1d40-i1 | ee5c1d40-i1 | 5 | 1 | 20.7 | 12.2 | 0 / 0 / 0 | yes | 0.0 | 13 |
| ee5c1d40-i1 | ee5c1d40-i1 | 13 | 1 | 52.9 | 0.0 | 0 / 0 / 0 | yes | 0.0 | 1 |
| 26b5caba-i2 | 26b5caba-i2 | 3 | 1 | 19.6 | 14.4 | 0 / 0 / 0 | yes | 0.0 | 1431 |
| 26b5caba-i2 | 26b5caba-i2 | 5 | 1 | 20.3 | 0.0 | 0 / 0 / 0 | yes | 0.0 | 3 |
| 26b5caba-i2 | 26b5caba-i2 | 6 | 1 | 7.3 | 0.0 | 0 / 0 / 0 | yes | 0.0 | 4 |
| 26b5caba-i2 | 26b5caba-i2 | 7 | 1 | 8.9 | 4.4 | 0 / 0 / 0 | yes | 0.0 | 42 |
| 26b5caba-i2 | 26b5caba-i2 | 12 | 1 | 9.9 | 0.1 | 0 / 0 / 0 | yes | 0.0 | 11 |
| 26b5caba-i2 | 26b5caba-i2 | 13 | 1 | 4.2 | 0.4 | 1 / 0 / 1 | yes | 0.0 | 8 |
| 26b5caba-i2 | 26b5caba-i2 | 1 | 2 | 6.3 | 2.2 | 0 / 0 / 0 | yes | 0.0 | 54 |
| 26b5caba-i2 | 26b5caba-i2 | 3 | 2 | 18.3 | 0.4 | 0 / 0 / 0 | yes | 0.0 | 38 |
| 26b5caba-i2 | 26b5caba-i2 | 4 | 2 | 11.7 | 0.1 | 0 / 0 / 0 | yes | 0.0 | 11 |
| 26b5caba-i2 | 26b5caba-i2 | 7 | 2 | 7.8 | 1.9 | 0 / 0 / 0 | yes | 0.0 | 71 |
| 26b5caba-i2 | 26b5caba-i2 | 12 | 2 | 11.0 | 1.3 | 0 / 0 / 0 | yes | 0.0 | 50 |
| e6a43ebc-i2 | e6a43ebc-i2 | 1 | 1 | 9.9 | 0.0 | 0 / 0 / 0 | yes | 0.0 | 1 |
| e6a43ebc-i2 | e6a43ebc-i2 | 4 | 1 | 13.9 | 0.2 | 0 / 0 / 0 | yes | 0.0 | 6 |
| e6a43ebc-i2 | e6a43ebc-i2 | 6 | 1 | 10.3 | 0.6 | 0 / 0 / 0 | yes | 0.0 | 9 |
| e6a43ebc-i2 | e6a43ebc-i2 | 7 | 1 | 9.1 | 3.4 | 0 / 0 / 0 | yes | 0.0 | 54 |
| e6a43ebc-i2 | e6a43ebc-i2 | 10 | 1 | 19.0 | 15.3 | 0 / 0 / 0 | yes | 0.0 | 1519 |
| e6a43ebc-i2 | e6a43ebc-i2 | 12 | 1 | 10.1 | 0.0 | 0 / 0 / 0 | yes | 0.0 | 1 |
| e6a43ebc-i2 | e6a43ebc-i2 | 13 | 1 | 3.4 | 19.5 | 3 / 0 / 2 | yes | 0.0 | 1931 |
| e6a43ebc-i2 | e6a43ebc-i2 | 1 | 2 | 9.8 | 0.4 | 0 / 0 / 0 | yes | 0.0 | 6 |
| e6a43ebc-i2 | e6a43ebc-i2 | 3 | 2 | 19.6 | 0.0 | 0 / 0 / 0 | yes | 0.0 | 2 |
| e6a43ebc-i2 | e6a43ebc-i2 | 5 | 2 | 19.2 | 0.7 | 0 / 0 / 0 | yes | 0.0 | 69 |
| e6a43ebc-i2 | e6a43ebc-i2 | 6 | 2 | 7.6 | 0.3 | 0 / 0 / 0 | yes | 0.0 | 5 |
| e6a43ebc-i2 | e6a43ebc-i2 | 7 | 2 | 8.2 | 0.4 | 1 / 0 / 1 | yes | 0.0 | 26 |
| e6a43ebc-i2 | e6a43ebc-i2 | 10 | 2 | 17.2 | 0.2 | 0 / 0 / 0 | yes | 0.0 | 9 |
| e6a43ebc-i2 | e6a43ebc-i2 | 12 | 2 | 9.0 | 2.3 | 0 / 0 / 0 | yes | 0.0 | 5 |
| e6a43ebc-i2 | e6a43ebc-i2 | 13 | 2 | 4.5 | 0.3 | 0 / 0 / 0 | yes | 0.0 | 33 |
| ee5c1d40 | ee5c1d40 | 13 | 1 | 72.8 | 0.0 | 0 / 0 / 0 | yes | 0.0 | 1 |
| 26b5caba | 26b5caba | 13 | 2 | 40.7 | 0.0 | 0 / 0 / 0 | yes | 0.0 | 1 |
| g7e-ee5c1d40-sf10000-rerun-20261209 | sf10000-cold | 8 | 1 | 20.8 | 16.5 | 0 / 0 / 0 | yes | 0.0 | 21 |
| g7e-ee5c1d40-sf10000-rerun-20261209 | sf10000-cold | 10 | 1 | 17.2 | 14.9 | 0 / 0 / 0 | yes | 0.0 | 16 |
| g7e-ee5c1d40-sf10000-rerun-20261209 | sf10000-cold | 17 | 1 | 10.8 | 0.0 | 0 / 0 / 0 | yes | 0.0 | 1 |
| g7e-ee5c1d40-sf10000-rerun-20261209 | sf10000-cold | 4 | 2 | 13.7 | 0.0 | 0 / 0 / 0 | yes | 0.0 | 1 |
| g7e-ee5c1d40-sf10000-rerun-20261209 | sf10000-cold | 6 | 2 | 9.8 | 0.0 | 0 / 0 / 0 | yes | 0.0 | 1 |
| g7e-ee5c1d40-sf10000-rerun-20261209 | sf10000-cold | 7 | 2 | 12.8 | 0.1 | 0 / 0 / 0 | yes | 0.0 | 3 |
| g7e-ee5c1d40-sf10000-rerun-20261209 | sf10000-cold | 12 | 2 | 11.3 | 0.0 | 0 / 0 / 0 | yes | 0.0 | 1 |
| g7e-ee5c1d40-sf10000-rerun-20261209 | sf10000-cold | 17 | 2 | 10.4 | 0.0 | 0 / 0 / 0 | yes | 0.0 | 1 |
| g7e-ee5c1d40-sf10000-rerun-20261209 | sf10000-hot | 12 | 1 | 51.1 | 16.4 | 0 / 0 / 0 | yes | 0.0 | 18 |

Cells with no host-exhaustion signal and no balanced-recipe sample at or below 0.5 MiB:
- g7e-ee5c1d40-20261208/sf100-cold
- g7e-ee5c1d40-20261208/sf100-hot
- g7e-ee5c1d40-20261208/sf100-pinned
- g7e-ee5c1d40-20261208/sf300-cold
- g7e-ee5c1d40-20261208/sf300-hot
- g7e-ee5c1d40-20261208/sf300-pinned
- g7e-ee5c1d40-20261208/sf1000-cold
- g7e-ee5c1d40-20261208/sf1000-hot
- g7e-ee5c1d40-20261208/sf1000-pinned
- g7e-ee5c1d40-20261208/sf3000-cold
- g7e-ee5c1d40-20261208/sf3000-hot

Out-of-memory reschedules per cell. Real GPU: an operator OOM that requested more than
0 bytes, or a prepare-step OOM from a CUDA allocation. Host: a GPU task that failed on a
host `Not enough free blocks` allocation. Keys are query numbers.

| Run | Cell | Real GPU OOMs | Host-allocation failures in GPU tasks |
| --- | --- | --- | --- |
| g7e-ee5c1d40-20261208 | sf100-cold | none | none |
| g7e-ee5c1d40-20261208 | sf100-hot | none | none |
| g7e-ee5c1d40-20261208 | sf100-pinned | none | none |
| g7e-ee5c1d40-20261208 | sf300-cold | none | none |
| g7e-ee5c1d40-20261208 | sf300-hot | none | none |
| g7e-ee5c1d40-20261208 | sf300-pinned | none | none |
| g7e-ee5c1d40-20261208 | sf1000-cold | none | none |
| g7e-ee5c1d40-20261208 | sf1000-hot | none | none |
| g7e-ee5c1d40-20261208 | sf1000-pinned | none | none |
| g7e-ee5c1d40-20261208 | sf3000-cold | none | none |
| g7e-ee5c1d40-20261208 | sf3000-hot | none | none |
| g7e-ee5c1d40-20261208 | sf10000-cold | Q9: 37 | Q13: 6555 |
| g7e-ee5c1d40-20261208 | sf10000-hot | Q9: 60 | Q13: 378 |
| ee5c1d40-i1 | ee5c1d40-i1 | Q9: 53 | none |
| 26b5caba-i2 | 26b5caba-i2 | Q9: 12 | Q13: 1 |
| e6a43ebc-i2 | e6a43ebc-i2 | Q9: 32 | Q7: 1, Q13: 2 |
| ee5c1d40 | ee5c1d40 | none | none |
| 26b5caba | 26b5caba | none | none |
| g7e-ee5c1d40-sf10000-rerun-20261209 | sf10000-cold | Q9: 28 | none |
| g7e-ee5c1d40-sf10000-rerun-20261209 | sf10000-hot | Q9: 41, Q13: 3 | none |
