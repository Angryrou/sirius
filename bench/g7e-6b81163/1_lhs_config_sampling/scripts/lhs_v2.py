# Copyright 2026, Sirius Contributors. SPDX-License-Identifier: Apache-2.0
"""LHS v2: sample YAML and SQL settings together, one configuration for all queries.

SAMPLING has the sampled cells. Every setting has two or three buckets, and the first one
is the published value. FOLLOW_UPS has the runs that compare and confirm the best ones.
SF1000 hot was sampled first, as version 1; the later cells build on what it showed.
"""
from dataclasses import replace

from settings import Cell

SAMPLING = {
    # Sizes are MiB. scan_batch and concat_batch: the engine derives 2,310 here.
    "sf1000-hot": Cell(
        sf=1000,
        base="cpu-budget-hot.yaml",
        seed=20261223,
        samples=18,
        session={
            "pipeline_threads": (4, 6, 8),
            "scan_batch": (2310, 1024, 4096),
            "host_block": (1, 2, 4),
            "concat_batch": (2310, 1024),
            "hw_decompression": ("false", "true"),
            "scan_manager_threads": (8, 18),
            "task_creator_threads": (2, 4),
            "late_dimension_join": ("false", "true"),
        },
        sql={
            "evaluator": ("ast_interpret", "nvrtc_jit"),
            "hash_partition": (2310, 1024, 4096),
            "join_budget": ("18478/18478", "8192/8192", "32768/24576"),
        },
        order="session",
        seconds=(292, 134, 47),
        limits={"fill": 300, "warm": 60, "score": 60},
        # Unset, this follows the pipeline threads; 8 is what the published YAML gets.
        fixed={"executor.scan_manager.max_readahead_scans": 8},
        sql_per_session=9,
    ),
    "sf3000-hot": Cell(
        sf=3000,
        base="balanced-hot.yaml",
        seed=20261227,
        samples=18,
        session={
            "pipeline_threads": (4, 8),
            "host_block": (1, 2, 4),
            "cache_limit": (80, 90, 95),
            "host_memory": (200, 224),
            "prefetch_reserve": (5, 1),
            "partition_size": ("2GB", "4GB"),
            "merge_batch": ("1GB", "2GB"),
            "join_memory": ("8GB", "16GB"),
        },
        sql={"planning": ("false/24", "true/96")},
        order="query",
        seconds=(308, 390, 277),
    ),
    "sf10000-hot": Cell(
        sf=10000,
        base="balanced-hot.yaml",
        seed=20261228,
        samples=12,
        session={
            "pipeline_threads": (4, 8),
            "host_block": (1, 4),
            "cache_eviction": ("lru", "idle"),
            "partition_size": ("2GB", "8GB"),
            "merge_batch": ("1GB", "2GB"),
            "join_memory": ("8GB", "16GB"),
            "gpu_spill": ("80/60", "90/70"),
            "spill_compress_from": ("64Mi", "8Mi"),
        },
        sql={"planning": ("false/24", "true/96")},
        order="query",
        seconds=(330, 1522, 1510),
        starts=400,
    ),
}

# The best configuration of each scale, as changes from the published one.
SF1000_BEST = {
    "pipeline_threads": 8,
    "scan_manager_threads": 18,
    "task_creator_threads": 4,
    "planning": "true/96",
}
SF3000_BEST = {
    "pipeline_threads": 8,
    "cache_limit": 95,
    "host_memory": 224,
    "prefetch_reserve": 1,
    "planning": "true/96",
}
SF10000_BASE = {
    "host_block": 4,
    "partition_size": "8GB",
    "spill_compress_from": "8Mi",
    "planning": "true/96",
}


def confirm(changes):
    """The published configuration first and last, and the candidate twice between."""
    return {
        "control-start": {},
        "candidate-1": changes,
        "candidate-2": changes,
        "control-end": {},
    }


# Follow-up runs. They run query by query, in the order given.
FOLLOW_UPS = {
    "lhs-v2/sf1000-hot/confirm": (confirm(SF1000_BEST), 3),
    "lhs-v2/sf3000-hot/confirm": (confirm(SF3000_BEST), 2),
    # Run on Q9 and Q18 only, the two queries that react to these settings.
    "lhs-v2/sf10000-hot/finalists": (
        {
            "lru": SF10000_BASE,
            "idle": {**SF10000_BASE, "cache_eviction": "idle"},
            "idle-8-threads": {
                **SF10000_BASE,
                "cache_eviction": "idle",
                "pipeline_threads": 8,
            },
            "idle-merge-2gb": {
                **SF10000_BASE,
                "cache_eviction": "idle",
                "merge_batch": "2GB",
            },
            "idle-block-1mib": {
                **SF10000_BASE,
                "cache_eviction": "idle",
                "host_block": 1,
            },
        },
        1,
    ),
    "lhs-v2/sf10000-hot/confirm": (
        confirm({**SF10000_BASE, "cache_eviction": "idle"}),
        1,
    ),
}

CELLS = {f"lhs-v2/{scale}/sampling": cell for scale, cell in SAMPLING.items()}
for _name, (_runs, _passes) in FOLLOW_UPS.items():
    CELLS[_name] = replace(
        SAMPLING[_name.split("/")[1]],
        sql={"planning": ("false/24", "true/96")},
        order="query",
        follow_up=_runs,
        scored_passes=_passes,
    )
