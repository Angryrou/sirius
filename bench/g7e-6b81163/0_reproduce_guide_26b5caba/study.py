# Copyright 2026, Sirius Contributors. SPDX-License-Identifier: Apache-2.0
"""Recipes of the November 23 G7e guide (bench/g7e/guide-26b5caba), for core/replay.py.

A study folder gives the common runner two functions: recipe(sf, profile) returns the
config path and session SQL of a cell, and default_iterations(sf, profile) returns how
many iterations a cell runs when --iterations is not given.

Each config/<name>.yaml is the guide's config/guide/<name>.yaml with one line added under
sirius.executor.scan_manager, `httpfs_external_file_cache: true` (issue #3187, PR #3188):
6b81163 still defaults it to false, which makes every hot query fetch its Parquet
metadata from S3 again.
"""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def recipe(sf, profile):
    family = "balanced" if sf >= 3000 else "cpu-budget"
    suffix = "pinned" if profile == "pinned" and family == "cpu-budget" else profile
    if suffix == "pinned":
        suffix = "hot"
    session = "SET enable_duckdb_fallback = false;"
    if sf >= 1000:
        session += " SET threads = 24;"
    return HERE / "config" / f"{family}-{suffix}.yaml", session + "\n"


def default_iterations(sf, profile):
    return 1 if sf == 3000 and profile == "cold" else 2
