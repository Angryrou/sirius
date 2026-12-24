"""The guide-26b5caba hot recipe with one change to the session SQL:
SET parquet_metadata_cache = true. DuckDB then keeps parsed Parquet footers between
queries, while httpfs_external_file_cache stays false, so it keeps no other bytes read
from S3. The YAML is the published one."""

import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
REAL = HERE.parents[2] / "study.py"
_spec = importlib.util.spec_from_file_location("guide_study", REAL)
_real = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_real)


def recipe(sf, profile):
    if sf not in (100, 300, 1000) or profile != "hot":
        raise ValueError("this study runs only SF100, SF300 and SF1000 hot")
    config, session = _real.recipe(sf, profile)
    assert config.name == "cpu-budget-hot.yaml", config
    return config, session.rstrip("\n") + " SET parquet_metadata_cache = true;\n"


def default_iterations(sf, profile):
    return 5
