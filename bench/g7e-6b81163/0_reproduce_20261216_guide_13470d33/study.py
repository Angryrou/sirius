# Copyright 2026, Sirius Contributors. SPDX-License-Identifier: Apache-2.0
"""Recipes of the G7e guide (bench/g7e/guide-26b5caba) as London ran it on December 16
(bench/g7e/results/guide-ktls-20261216), for core/replay.py.

A study folder gives the common runner two functions: recipe(sf, profile) returns the
config path and session SQL of a cell, and default_iterations(sf, profile) returns how
many iterations a cell runs when --iterations is not given.

config/<name>.yaml and config/session/<name>.sql are byte-identical to London's December
16 presets and session SQL: a 0.95 GPU usage limit, and DuckDB's external file cache off.
"""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def recipe(sf, profile):
    family = "balanced" if sf >= 3000 else "cpu-budget"
    suffix = "hot" if profile == "pinned" else profile
    session = "sf1000-10000.sql" if sf >= 1000 else "sf100-300.sql"
    return (
        HERE / "config" / f"{family}-{suffix}.yaml",
        (HERE / "config/session" / session).read_text(),
    )


def default_iterations(sf, profile):
    return 1 if sf == 3000 and profile == "cold" else 2
