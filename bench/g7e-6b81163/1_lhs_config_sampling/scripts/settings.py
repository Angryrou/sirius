# Copyright 2026, Sirius Contributors. SPDX-License-Identifier: Apache-2.0
"""The settings: how each one changes the YAML or the SQL, and what a cell is made of.

lhs_v2.py and lhs_v3.py say which settings and values every cell uses.
"""
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]  # this study
STUDY = ROOT.parent / "0_reproduce_20261216_guide_13470d33"  # the published configs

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


def option(name):
    return lambda v: [f"SET {name} = {v}"]


def gigabytes(*options):
    """The value of all these options, in the decimal GB that the YAML uses too."""
    return lambda v: [f"SET {o} = {int(v.removesuffix('GB')) * 10**9}" for o in options]


# Setting -> the SQL statements that set a value.
SQL = {
    "evaluator": lambda v: [f"SET expression_evaluator_strategy = '{v}'"],
    "hash_partition": lambda v: [f"SET hash_partition_bytes = {mib(v)}"],
    "join_budget": join_bytes,
    "planning": planning,
    "sql_partition": gigabytes("hash_partition_bytes"),
    "sql_join": gigabytes(
        "max_build_hash_table_bytes", "max_build_probe_resident_bytes"
    ),
    "mark_join_ratio": option("mark_join_build_switch_ratio"),
    "filter_keep": option("dynamic_filter_keep_threshold"),
    "inlist_size": option("dynamic_filter_inlist_max_l2_fraction"),
    "runtime_sizes": option("enable_runtime_size_estimation"),
    "footer_statistics": option("parquet_footer_statistics"),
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
    # run -> changes from the published configuration, in place of a hypercube
    follow_up: dict = field(default_factory=dict)
    scored_passes: int = 1  # of a follow-up run
    # SQL configurations to sample. Every follow-up run then tries all of them in one
    # process per query, after one pass that fills the cache.
    menu: int = 0
    # query -> (setting, value) that the menu leaves out: known to be so much slower that
    # its passes would mostly end in timeouts.
    skip: dict = field(default_factory=dict)
    # Whether picks.csv, beside the samples, gives every query its own SQL settings.
    picks: bool = False

    def runs(self, query, sql):
        """Whether the query runs with this row of sql.csv."""
        setting, value = self.skip.get(query, (None, None))
        return setting is None or sql[setting] != value

    @property
    def base_yaml(self):
        return STUDY / "config" / self.base

    @property
    def published_times(self):
        return STUDY / f"results/20261221-sf{self.sf}-hot/per-query.csv"
