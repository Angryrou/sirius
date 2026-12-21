# Reproducing London's December 16 guide matrix on `6b81163`

We run Sirius main at `6b81163` with the [guide](../../g7e/guide-26b5caba/README.md)'s
presets and session SQL exactly as London ran them on December 16
([results](../../g7e/results/guide-ktls-20261216/README.md), Sirius `13470d33`). Those use a
0.95 GPU usage limit and turn DuckDB's external file cache off. This covers SF1000, SF3000 and
SF10000.

**Status: the campaign is running.** The results, plot and findings follow when it
completes.

The [earlier campaign](nov23_configs/README.md) ran London's November 23 presets, and
compares them with London's November 23 results.
