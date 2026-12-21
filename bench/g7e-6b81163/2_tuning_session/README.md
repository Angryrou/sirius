# Tuning sessions

**Status: planned; depends on [study 1](../1_lhs_config_sampling/README.md).**
Part of #3054 (configure Sirius for a given workload, dataset and hardware).

Starting from study 1's samples, search for the best configuration of one cell (a scale
factor and profile) within a fixed GPU budget. Then compare the result with the guide's
YAML ([study 0](../0_reproduce_20261216_guide_13470d33/README.md)) and with the engine defaults.

## Design

- **A session** is one target cell, a budget (for example 8 GPU hours), a search method,
  and a stopping rule.
- **Search.** Seeded with study 1's samples for the cell. Each step proposes a
  configuration, which the shared runner in [`../core/`](../core) runs, then records it.
  Bayesian optimization and successive halving are the two candidates.
- **Confirmation.** The best configuration runs again with 5 iterations, after one
  unmeasured pass over the dataset. A gain counts only if it exceeds the ~3% drift seen
  between sessions on this machine.
- **Outputs.** `sessions/<cell>/` holds `proposals.csv` (every step with its
  configuration and time), the confirmed best YAML, and its run records.

## Open questions

- Objective: the Q1–Q22 sum, or a per-query mix weighted by the slowest queries.
- Whether a session may change only YAML keys, or session SQL settings too.
