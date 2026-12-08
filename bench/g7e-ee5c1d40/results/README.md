# Results

Published runs of this setup. None yet.

Each run is a directory named `YYYYMMDD-sf<SF>-<profile>[-<label>]`, for example
`20261209-sf1000-hot`, holding these files copied from the run's `--output`:

| File | Contents |
| --- | --- |
| `summary.json` | Iteration sums and coverage, per-query proofs, errors, `cpu_validated`, `complete` |
| `per-query.csv` | Per-query, per-iteration seconds |
| `plan.json` | The executed schedule, engine commit and config |
| `provenance.json` | Engine, config, extension and library hashes, EC2 identity, dataset and storage evidence |
| `session.sql` | Session SQL applied to every worker |
| `dataset-manifest.json` | The dataset generation manifest |

Raw worker directories (native logs, Quent traces, answers) stay in the run's output or
an archive; they are too large to commit. Add each published run to `results` in
[`../manifest.json`](../manifest.json) with its directory, scale factor, profile,
`complete` and `cpu_validated`, and only publish runs whose `summary.json` has
`complete: true`.
