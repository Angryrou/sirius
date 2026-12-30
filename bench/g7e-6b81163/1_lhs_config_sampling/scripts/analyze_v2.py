#!/usr/bin/env python3
# Copyright 2026, Sirius Contributors. SPDX-License-Identifier: Apache-2.0
"""LHS v2: what every sampled value does to a scale, and the figures of its page.

    python3 bench/g7e-6b81163/1_lhs_config_sampling/scripts/analyze_v2.py [--scale sf3000-hot]

Reads samples/lhs-v2/SCALE/sampling/ and results/ktls-lhs-v2/SCALE/sampling.csv, and
writes beside the latter:

    effects.csv, effects.svg   the change each value makes, net of the other settings
    q18.svg                    Q18's time by its two spill settings, where they were sampled
    cache.svg                  the hot time against the size of the host cache, where the
                               cache was sampled
    latency.svg                every query under the published and the best configuration
    latency-first-pass.svg     the same for the pass that reads everything from S3
    breakdown.svg              where the time goes in each configuration

The last three compare the full runs in confirm.csv.

YAML settings: least squares on the logarithm of a run's Q1-Q22 sum, so each effect is
net of the others. Where every run has one set of SQL settings, those are fitted with
them. Otherwise a SQL setting compares the passes with the value and with the published
value inside each run, averaged over the runs. Intervals are 95%. Standard library only.
"""
import argparse
import csv
import math
from statistics import mean, stdev

from cells import CELLS, results, samples
from lhs_v2 import SAMPLING
import plots
from regression import fit, t95

NAMES = {
    "pipeline_threads": "pipeline threads",
    "task_creator_threads": "task-creator threads",
    "scan_manager_threads": "scan-manager threads",
    "host_block": "host block, MiB",
    "host_memory": "host memory, GiB",
    "cache_limit": "cache evicts at, %",
    "cache_eviction": "cache eviction",
    "prefetch_reserve": "prefetch reserve, %",
    "scan_batch": "scan batch, MiB",
    "concat_batch": "merge batch, MiB",
    "merge_batch": "merge batch",
    "hw_decompression": "hardware decompression",
    "late_dimension_join": "late dimension join",
    "partition_size": "hash partition",
    "join_memory": "join budgets",
    "gpu_spill": "GPU spill start/stop, %",
    "spill_compress_from": "compress spills from",
    "evaluator": "evaluator",
    "hash_partition": "hash partition, MiB",
    "join_budget": "join budgets, MiB",
    "planning": "footer cache/threads",
}

# Scale -> the (engine, configuration) pairs of confirm.csv to show beside the published
# one, with a label. The first is the scale's candidate.
PUBLISHED = "6b81163", "published"
REPORT = {
    "sf1000-hot": [
        ("6b81163", "settings", "settings only"),
        ("patched", "settings+pool", "settings, engine patch"),
        (
            "patched",
            "settings+pool+copy_threshold",
            "settings, patch, copy threshold",
        ),
    ],
    "sf3000-hot": [("6b81163", "candidate", "candidate")],
    "sf10000-hot": [("6b81163", "candidate", "candidate")],
}


def read(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def percent(runs, columns, seconds):
    """The effects on a sum of seconds, in percent."""
    logs = {run: math.log(seconds[run]) for run in runs}
    return [(100 * math.expm1(b), 100 * e) for b, e in fit(runs, columns, logs)]


def buckets(cell):
    """(layer, setting, value, published value) of every bucket but the published one."""
    for layer, space in (("session", cell.session), ("sql", cell.sql)):
        for name, values in space.items():
            for value in map(str, values[1:]):
                yield layer, name, value, str(values[0])


def totals(passes, role, column="seconds"):
    """(run, SQL settings) -> the column's sum over Q1-Q22."""
    found = {}
    for p in passes:
        if p["role"] == role:
            key = p["run"], p["sql"]
            found[key] = found.get(key, 0.0) + float(p[column] or 0)
    return found


def effects(cell, runs, sql, passes):
    """One row per bucket: layer, setting, value, published value, and the change and
    interval of the hot pass and of the first pass, in percent."""
    hot, first = totals(passes, "score"), totals(passes, "fill")
    load = {run: seconds for (run, _), seconds in first.items()}
    rows, columns = [], list(buckets(cell))
    if cell.order == "query":
        one = {run: seconds for (run, _), seconds in hot.items()}
        names = [(c, v) for _, c, v, _ in columns]
        pairs = zip(columns, percent(runs, names, one), percent(runs, names, load))
        return [(*c, *h, *f) for c, h, f in pairs]
    yamls = [(c, v) for layer, c, v, _ in columns if layer == "session"]
    published = percent(runs, yamls, {run: hot[run, "q00"] for run in runs})
    loading = percent(runs, yamls, load)
    for i, (layer, c, v, before) in enumerate(columns):
        if layer == "session":
            rows.append((layer, c, v, before, *published[i], *loading[i]))
            continue
        ratios = []
        for run in runs:
            mine = {q: s for (r, q), s in hot.items() if r == run}
            a = [s for q, s in mine.items() if sql[q][c] == v]
            b = [s for q, s in mine.items() if sql[q][c] == before]
            ratios.append(100 * (mean(a) / mean(b) - 1))
        wide = t95(len(ratios) - 1) * stdev(ratios) / math.sqrt(len(ratios))
        rows.append((layer, c, v, before, mean(ratios), wide, "", ""))
    return rows


def sampled(passes, role):
    """query or "sum" -> [(run, change against the published runs in percent)]."""
    seconds = {}
    for p in passes:
        wanted = p["role"] == role and (role == "fill" or p["published_sql"])
        if wanted and p["status"] == "ok":
            seconds[p["run"], int(p["query"])] = float(p["seconds"])
    runs = sorted({run for run, _ in seconds})
    queries = sorted({q for _, q in seconds})
    base = {
        q: mean(seconds[run, q] for run in runs if run.startswith("control"))
        for q in queries
    }
    found = {"sum": []}
    for run in [r for r in runs if not r.startswith("control")]:
        mine = {q: seconds[run, q] for q in queries if (run, q) in seconds}
        if len(mine) == len(queries):
            change = sum(mine.values()) / sum(base.values()) - 1
            found["sum"].append((run, 100 * change))
        for q in mine:
            found.setdefault(q, []).append((run, 100 * (mine[q] / base[q] - 1)))
    return found


def middle(passes):
    """The pass with the median time, or the mean of the two around it."""
    ordered, n = sorted(passes), len(passes)
    return [mean(v) for v in zip(ordered[(n - 1) // 2], ordered[n // 2])]


def confirmed(rows, columns):
    """(engine, configuration) -> query -> the columns of the round's median pass,
    averaged over the rounds."""
    groups = {}
    for r in rows:
        key = r["engine"], r["configuration"]
        rounds = groups.setdefault(key, {}).setdefault(int(r["query"]), {})
        rounds.setdefault((r["test"], r["round"]), []).append(
            [float(r["seconds"]), *(float(r[c]) for c in columns)]
        )
    return {
        key: {
            q: [
                mean(middle(passes)[i] for passes in rounds.values())
                for i in range(1, len(columns) + 1)
            ]
            for q, rounds in queries.items()
        }
        for key, queries in groups.items()
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--scale", choices=SAMPLING, help="default: all")
    args = parser.parse_args()
    for scale in [args.scale] if args.scale else SAMPLING:
        analyze(scale)


def without(queries):
    left_out = ", ".join(f"Q{q}" for q in queries)
    return f"Q1–Q22 without {left_out}" if queries else "Q1–Q22"


def analyze(scale):
    name = f"lhs-v2/{scale}/sampling"
    cell, folder = CELLS[name], results(name)
    runs = {r["run"]: r for r in read(samples(name) / "sessions.csv")}
    sql = {r["sql"]: r for r in read(samples(name) / "sql.csv")}
    passes = read(folder / "sampling.csv")
    failed = [p for p in passes if p["status"] != "ok"]
    for p in failed:
        print(f"{scale}: {p['run']} Q{p['query']} {p['role']} {p['status']}")
    # The effects leave out a query that any configuration failed, so that every sum
    # holds the same queries.
    apart = sorted({int(p["query"]) for p in failed})
    for p in passes:
        p["published_sql"] = cell.order == "query" or p["sql"] == "q00"
    if cell.order == "query":  # one set of SQL settings per run
        chosen = {p["run"]: sql[p["sql"]] for p in passes}
        runs = {run: {**row, **chosen[run]} for run, row in runs.items()}

    kept = [p for p in passes if int(p["query"]) not in apart]
    rows = effects(cell, runs, sql, kept)
    with (folder / "effects.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            "layer setting value published hot_pct hot_ci95 first_pct first_ci95".split()
        )
        for row in rows:
            writer.writerow([f"{v:.2f}" if isinstance(v, float) else v for v in row])
    place = f"SF{cell.sf} hot, g7e.8xlarge"
    (folder / "effects.svg").write_text(
        plots.effects(
            f"What each setting does at {place}",
            [
                f"{cell.samples} sampled configurations and 2 published ones. Lines are "
                "95% intervals; a hollow dot means no clear effect."
            ],
            [
                (
                    f"{NAMES[c]}: {before} → {v}",
                    layer,
                    (h, he),
                    (f, fe) if isinstance(f, float) else None,
                )
                for layer, c, v, before, h, he, f, fe in rows
            ],
            (f"Hot {without(apart)} (%)", "First pass, from S3 (%)"),
        )
    )
    hot = totals(kept, "score")
    print(scale, without(apart))
    shown = [(s, r) for (r, q), s in hot.items() if q == "q00" or cell.order == "query"]
    print("  hot sums:", ", ".join(f"{r} {s:.1f}" for s, r in sorted(shown)))
    for row in rows:
        print("  ", *[f"{v:+.1f}" if isinstance(v, float) else v for v in row])
    if (folder / "confirm.csv").exists():
        figures(scale, folder, place, passes)
    if "spill_compress_from" in cell.session:
        (folder / "q18.svg").write_text(q18(place, runs, passes))
    if "cache_limit" in cell.session:
        (folder / "cache.svg").write_text(cache(place, runs, passes))


def q18(place, runs, passes):
    """Q18 spills most: its time by partition size and spill compression."""
    names = [(p, c) for p in ("2GB", "8GB") for c in ("64Mi", "8Mi")]
    fills = ("80/60", "90/70")
    points = [
        (
            p["run"],
            names.index((row["partition_size"], row["spill_compress_from"])),
            fills.index(row["gpu_spill"]),
            float(p["seconds"]) if p["status"] == "ok" else None,
        )
        for p in passes
        for row in [runs[p["run"]]]
        if p["query"] == "18" and p["role"] == "score"
    ]
    return plots.groups(
        f"{place}: Q18 needs large partitions and compressed spills together",
        ["One mark per configuration. The two published runs are in the first group."],
        "Hot Q18 time (s)",
        [f"{p} partitions\ncompress from {c}" for p, c in names],
        [f"GPU spills at {f.split('/')[0]}% full" for f in fills],
        points,
        633,  # run.py stops a pass at twice its published time
    )


def cache(place, runs, passes):
    """The hot time of every run against the host memory its cache may fill."""
    hot = {run: seconds for (run, _), seconds in totals(passes, "score").items()}
    again = {run: gb for (run, _), gb in totals(passes, "score", "s3_gb").items()}
    points = [
        (
            run,
            int(row["cache_limit"]) * int(row["host_memory"]) / 100,
            int(row["host_block"]),
            hot[run],
            again[run],
        )
        for run, row in runs.items()
    ]
    control = [p for p in points if p[0].startswith("control")]
    return plots.cache(
        f"{place}: the time follows the size of the cache",
        ["One dot per configuration. Larger blocks waste cache space."],
        points,
        (control[0][1], mean(p[3] for p in control)),
    )


def figures(scale, folder, place, passes):
    """The full runs of confirm.csv, against the published configuration."""
    full = read(folder / "confirm.csv")
    confirm = [r for r in full if r["pass"] != "0"]
    engine, chosen, label = REPORT[scale][0]
    # The published time drifts a little from day to day, so compare within one test.
    tests = {
        r["test"]
        for r in confirm
        if (r["engine"], r["configuration"]) == (engine, chosen)
    }
    same = confirmed([r for r in confirm if r["test"] in tests], ["seconds"])
    before, after = same[PUBLISHED], same[engine, chosen]
    pairs = {q: (before[q][0], after[q][0]) for q in sorted(before)}
    (folder / "latency.svg").write_text(
        plots.latency(
            f"{place}: every query, published against {label}",
            ["Bars: the full runs. Dots: the sampled configurations."],
            pairs,
            ("published", label),
            sampled(passes, "score"),
        )
    )
    cold = [r for r in full if r["pass"] == "0"]
    if cold:
        same = confirmed(cold, ["seconds"])
        before, after = same[PUBLISHED], same[engine, chosen]
        (folder / "latency-first-pass.svg").write_text(
            plots.latency(
                f"{place}: the first pass, which reads everything from S3",
                ["Bars: the full runs. Dots: the sampled configurations."],
                {q: (before[q][0], after[q][0]) for q in sorted(before)},
                ("published", label),
                sampled(passes, "fill"),
            )
        )
    columns = "planning_s setup_s scan_s other_s idle_s".split()
    parts, bars = confirmed(confirm, columns), []
    for engine, configuration, label in [(*PUBLISHED, "published"), *REPORT[scale]]:
        queries = parts[engine, configuration].values()
        total = [sum(v[i] for v in queries) for i in range(len(columns))]
        bars.append((label, [total[0] + total[1], *total[2:]]))
    (folder / "breakdown.svg").write_text(
        plots.breakdown(
            f"{place}: where the Q1–Q22 time goes",
            ["Seconds over all 22 queries, split by what was running."],
            bars,
        )
    )


if __name__ == "__main__":
    main()
