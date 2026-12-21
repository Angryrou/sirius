# Copyright 2026, Sirius Contributors. SPDX-License-Identifier: Apache-2.0
"""Control arm: the guide recipe with the guide's byte-identical YAML, so
httpfs_external_file_cache keeps 6b81163's default (false). Only SF1000 hot, to check
the study's one deliberate YAML change on this engine."""

import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDY = HERE.parents[1]
_spec = importlib.util.spec_from_file_location("guide_study", STUDY / "study.py")
_study = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_study)


def recipe(sf, profile):
    if (sf, profile) != (1000, "hot"):
        raise ValueError("the cache-off control runs only SF1000 hot")
    config, session = _study.recipe(sf, profile)
    return config.parent / "guide" / config.name, session


def default_iterations(sf, profile):
    return _study.default_iterations(sf, profile)
