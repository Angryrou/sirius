"""Scratch study: the guide-26b5caba hot recipe with one change,
executor.scan_manager.httpfs_external_file_cache: true (DuckDB's external file
cache back on, as before #2611). Session SQL comes from the real study, so only
the YAML differs. Not part of the repository."""

import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
REAL = HERE.parents[2] / "study.py"
_spec = importlib.util.spec_from_file_location("guide_study", REAL)
_real = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_real)


def recipe(sf, profile):
    if sf not in (100, 300, 1000) or profile != "hot":
        raise ValueError("this scratch study runs only SF100, SF300 and SF1000 hot")
    config, session = _real.recipe(sf, profile)
    assert config.name == "cpu-budget-hot.yaml", config
    return HERE / "config" / "cpu-budget-hot-efc.yaml", session


def default_iterations(sf, profile):
    return 5
