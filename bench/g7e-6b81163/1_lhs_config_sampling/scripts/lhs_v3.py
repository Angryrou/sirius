# Copyright 2026, Sirius Contributors. SPDX-License-Identifier: Apache-2.0
"""LHS v3: the best session configurations of v2, each with many SQL configurations.

Every process stays warm and runs one query with a menu of sampled SQL configurations. The
first value of a SQL setting is the default, or the candidate's where v2 changed it.
"""
from dataclasses import replace

from lhs_v2 import SAMPLING, SF1000_BEST, SF3000_BEST, SF10000_BASE
from settings import ROOT

SQL_SPACE = {
    "mark_join_ratio": (8, 0, 2),
    "filter_keep": (0.9, 0.5),
    "inlist_size": (0.125, 0),
    "runtime_sizes": ("false", "true"),
    "footer_statistics": ("true", "false"),
    "planning": ("true/96",),
}
MENUS = {
    "sf1000-hot": (
        {"best": SF1000_BEST},
        {
            "evaluator": ("ast_interpret", "nvrtc_jit"),
            "hash_partition": (2310, 4096),
            "join_budget": ("18478/18478", "8192/8192"),
            **SQL_SPACE,
        },
        18,
    ),
    # The top 4 of the 18 sampled sessions; s10 with this planning is v2's candidate. The
    # filter thresholds and the mark-join ratio did nothing at SF1000.
    "sf3000-hot": (
        {
            "s10": SF3000_BEST,
            "s07": {"cache_limit": 95, "host_memory": 224, "merge_batch": "2GB"},
            "s04": {
                "pipeline_threads": 8,
                "cache_limit": 90,
                "host_memory": 224,
                "merge_batch": "2GB",
            },
            "s02": {
                "pipeline_threads": 8,
                "cache_limit": 90,
                "prefetch_reserve": 1,
                "merge_batch": "2GB",
            },
        },
        {
            "evaluator": ("ast_interpret", "nvrtc_jit"),
            "sql_partition": ("2GB", "4GB", "8GB"),
            "sql_join": ("8GB", "16GB"),
            "runtime_sizes": ("false", "true"),
            "footer_statistics": ("true", "false"),
            "planning": ("true/96",),
        },
        12,
    ),
    # v2's candidate and the two sampled sessions that differ from it only in threads,
    # merge batch and cache eviction. SQL can give them the large partitions Q18 needs.
    "sf10000-hot": (
        {
            "best": {**SF10000_BASE, "cache_eviction": "idle"},
            "s06": {
                **SF10000_BASE,
                "cache_eviction": "idle",
                "pipeline_threads": 8,
                "merge_batch": "2GB",
            },
            "s11": {**SF10000_BASE, "pipeline_threads": 8},
        },
        {
            "sql_partition": ("8GB", "4GB", "2GB"),
            "sql_join": ("8GB", "16GB"),
            "runtime_sizes": ("false", "true"),
            "footer_statistics": ("true", "false"),
            "planning": ("true/96",),
        },
        6,
    ),
}
# Q18: 275-564 s in v2, against 65-83 s with 8 GB. Q21: 2.2 to 5.4 times slower in every
# SF3000 session, with timeouts.
SKIP = {
    "sf10000-hot": {18: ("sql_partition", "2GB"), 21: ("footer_statistics", "false")}
}
CELLS = {}
for _scale, (_runs, _sql, _menu) in MENUS.items():
    CELLS[f"lhs-v3/{_scale}/sampling"] = replace(
        SAMPLING[_scale],
        sql=_sql,
        order="query",
        follow_up={
            run: {k: v for k, v in changes.items() if k != "planning"}
            for run, changes in _runs.items()
        },
        menu=_menu,
        skip=SKIP.get(_scale, {}),
    )

# The runs of the picks: v2's candidate against the best session with each query's own SQL,
# in London's protocol: a new process per query and configuration, first pass included.
# analyze_v3.py writes picks.csv. Scale -> the best session, the hot passes per query, and
# the picks to run. At SF10000 `clear` differs from the session's own SQL in Q22 only, some
# 2 s of 1,170.
PICKED = {
    "sf1000-hot": ("best", 3, ("fastest", "clear")),
    "sf3000-hot": ("s10", 3, ("fastest", "clear")),
    "sf10000-hot": ("s06", 2, ("fastest",)),
}
for _scale, (_run, _passes, _labels) in PICKED.items():
    if (ROOT / f"samples/lhs-v3/{_scale}/confirm/picks.csv").exists():
        _menu = CELLS[f"lhs-v3/{_scale}/sampling"]
        _own = next(iter(_menu.follow_up.values()))
        CELLS[f"lhs-v3/{_scale}/confirm"] = replace(
            _menu,
            follow_up={
                "candidate": _own,
                **{pick: _menu.follow_up[_run] for pick in _labels},
            },
            menu=0,
            picks=True,
            scored_passes=_passes,
        )
