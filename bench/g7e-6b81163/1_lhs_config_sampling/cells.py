# Copyright 2026, Sirius Contributors. SPDX-License-Identifier: Apache-2.0
"""The cells this study samples: each one's published YAML and the settings to vary.

A cell is a scale factor and a cache state. Every setting has two or three buckets, and
the first bucket is the published value. sampler.py, run.py and analyze.py read this file,
so a new cell needs an entry here and nothing else.
"""
from dataclasses import dataclass, field, replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent / "0_reproduce_20261216_guide_13470d33"

# The buckets that stand for the published values at SF1000, in the bytes the engine
# derives there.
DERIVED = {"2310": 2421926461, "18478": 19375411688}


def mib(value):
    return DERIVED.get(value, int(value) * 2**20)


def at(path, convert=str):
    """Write the value to one YAML path below `sirius`."""
    return lambda root, value: put(root, path, convert(value))


def put(root, path, value):
    *parents, last = path.split(".")
    for key in parents:
        root = root.setdefault(key, {})
    root[last] = value


def host_block(root, value):
    # A pool keeps its size, so the memory pinned at startup does not change.
    host = root["memory"]["host"]
    pool = host.get("pool_size", 128)
    host["block_size"], host["pool_size"] = f"{value}Mi", pool // int(value)


def host_memory(root, value):
    host = root["memory"]["host"]
    host["capacity_bytes"] = f"{value}Gi"
    host["initial_number_pools"] = 2 * int(value)  # pools of 512 MiB


def cache_limit(root, value):
    """Percent of host memory at which the cache evicts. Spilling must start above that,
    or a full cache would push query data to disk."""
    evict, trigger, stop = {
        "80": (0.8, 0.9, 0.8),
        "90": (0.9, 0.95, 0.9),
        "95": (0.95, 0.98, 0.96),
    }[value]
    put(root, "executor.scan_manager.cache.eviction_threshold_fraction", evict)
    put(root, "memory.host.downgrade_trigger_fraction", trigger)
    put(root, "memory.host.downgrade_stop_fraction", stop)


def gpu_spill(root, value):
    """Percent of GPU memory at which spilling starts and stops."""
    trigger, stop = (int(v) / 100 for v in value.split("/"))
    put(root, "memory.gpu.downgrade_trigger_fraction", trigger)
    put(root, "memory.gpu.downgrade_stop_fraction", stop)


def join_budget(root, value):
    """Both budgets together: a join keeps one hash table only if it fits both."""
    put(root, "operator_params.max_build_hash_table_bytes", value)
    put(root, "operator_params.max_build_probe_resident_bytes", value)


# Setting -> how a value changes the YAML. The order here is the order of application.
YAML = {
    "pipeline_threads": at("executor.pipeline.num_threads", int),
    "task_creator_threads": at("executor.task_creator.num_threads", int),
    "scan_manager_threads": at("executor.scan_manager.num_threads", int),
    "host_block": host_block,
    "host_memory": host_memory,
    "cache_limit": cache_limit,
    "cache_eviction": at("executor.scan_manager.cache.eviction"),
    "prefetch_reserve": at(
        "executor.scan_manager.cache.min_prefetching_budget_fraction",
        lambda v: int(v) / 100,
    ),
    "scan_batch": at("operator_params.scan_task_batch_size", mib),
    "concat_batch": at("operator_params.concat_batch_bytes", mib),
    "hw_decompression": at(
        "operator_params.use_hw_decompression", lambda v: v == "true"
    ),
    "late_dimension_join": at(
        "operator_params.enable_late_dimension_join", lambda v: v == "true"
    ),
    "merge_batch": at("operator_params.concat_batch_bytes"),
    "partition_size": at("operator_params.hash_partition_bytes"),
    "join_memory": join_budget,
    "gpu_spill": gpu_spill,
    "spill_compress_from": at("compression.spill_min_batch_bytes"),
}


def planning(value):
    """Footer cache and DuckDB threads: both only shorten planning."""
    cache, threads = value.split("/")
    return [f"SET parquet_metadata_cache = {cache}", f"SET threads = {threads}"]


def join_bytes(value):
    table, resident = value.split("/")
    return [
        f"SET max_build_hash_table_bytes = {mib(table)}",
        f"SET max_build_probe_resident_bytes = {mib(resident)}",
    ]


# Setting -> the SQL statements that set a value.
SQL = {
    "evaluator": lambda v: [f"SET expression_evaluator_strategy = '{v}'"],
    "hash_partition": lambda v: [f"SET hash_partition_bytes = {mib(v)}"],
    "join_budget": join_bytes,
    "planning": planning,
}


@dataclass(frozen=True)
class Cell:
    sf: int
    base: str  # the published YAML, in study 0
    seed: int
    samples: (
        int  # a multiple of the bucket counts, so every bucket is used equally often
    )
    session: dict  # YAML settings, fixed when a process starts
    sql: dict  # SQL settings, changed by SET before a pass
    # "session": all queries of one configuration, then the next one. Each session also
    #   runs several SQL configurations.
    # "query": all configurations of one query, then the next one, so that they meet the
    #   same S3 speed. Each configuration has one set of SQL settings.
    order: str
    seconds: tuple  # of the published cell: process starts, first pass, hot pass
    limits: dict = field(default_factory=dict)  # role -> seconds; else 2x published
    fixed: dict = field(default_factory=dict)  # YAML path -> value in every sample
    sql_per_session: int = 1
    starts: int = 12  # restarts of the search for an even spread
    follow_up: dict = field(default_factory=dict)  # run -> changes, see FOLLOW_UPS
    scored_passes: int = 1  # of a follow-up run

    @property
    def base_yaml(self):
        return STUDY / "config" / self.base

    @property
    def published_times(self):
        return STUDY / f"results/20261221-sf{self.sf}-hot/per-query.csv"


CELLS = {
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

# Follow-up runs, each as changes from the published configuration. They run query by
# query, in the order given, and are named like their cell: CELL/finalists, CELL/confirm.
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


FOLLOW_UPS = {
    "sf1000-hot/confirm": (confirm(SF1000_BEST), 3),
    "sf3000-hot/confirm": (confirm(SF3000_BEST), 2),
    # Run on Q9 and Q18 only, the two queries that react to these settings.
    "sf10000-hot/finalists": (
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
    "sf10000-hot/confirm": (
        confirm({**SF10000_BASE, "cache_eviction": "idle"}),
        1,
    ),
}
for _name, (_runs, _passes) in FOLLOW_UPS.items():
    CELLS[_name] = replace(
        CELLS[_name.split("/")[0]],
        sql={"planning": ("false/24", "true/96")},
        order="query",
        follow_up=_runs,
        scored_passes=_passes,
    )
