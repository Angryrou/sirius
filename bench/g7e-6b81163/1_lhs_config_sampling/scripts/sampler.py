#!/usr/bin/env python3
# Copyright 2026, Sirius Contributors. SPDX-License-Identifier: Apache-2.0
"""Draw the configurations of a cell with a Latin hypercube over bucketed settings.

    python3 bench/g7e-6b81163/1_lhs_config_sampling/scripts/sampler.py [--cell lhs-v2/sf3000-hot/sampling] [--output DIR]

lhs_v2.py and lhs_v3.py list the settings and buckets. Writes these files to DIR/<cell>
(default: samples/ of this study) and prints the counts, for one cell or for all:

    sessions.csv   one row of YAML settings per run; control-start and control-end are the
                   published YAML
    sql.csv        the SQL settings, by name
    schedule.csv   the passes of every run and the SQL settings of each
    order.csv      only for cells that run query by query: the order of the runs

The seed is fixed, so the output is reproducible. Standard library only.
"""
import argparse
import csv
from itertools import combinations, product
from math import prod
from pathlib import Path
import random

from cells import CELLS, samples
from settings import ROOT

QUERIES = range(1, 23)


def imbalance(columns, space, count):
    """How far the pairs of buckets are from appearing equally often."""
    total = 0
    for a, b in combinations(space, 2):
        expected = count / (len(space[a]) * len(space[b]))
        seen = dict.fromkeys(product(space[a], space[b]), 0)
        for pair in zip(columns[a], columns[b]):
            seen[pair] += 1
        total += sum((n - expected) ** 2 for n in seen.values())
    return total


def hypercube(space, rng, count, starts):
    """Balanced columns, with values swapped within a column until no swap spreads the
    pairs more evenly; the best of several starts."""
    best = None
    for _ in range(starts):
        columns = {}
        for name, buckets in space.items():
            columns[name] = list(buckets) * (count // len(buckets))
            rng.shuffle(columns[name])
        score, improved = imbalance(columns, space, count), True
        while improved:
            improved = False
            for name in space:
                column = columns[name]
                for i, j in combinations(range(count), 2):
                    if column[i] == column[j]:
                        continue
                    column[i], column[j] = column[j], column[i]
                    new = imbalance(columns, space, count)
                    if new < score - 1e-9:
                        score, improved = new, True
                    else:
                        column[i], column[j] = column[j], column[i]
        rows = [dict(zip(space, values)) for values in zip(*columns.values())]
        if len({tuple(r.values()) for r in rows}) == count and (
            best is None or score < best[0]
        ):
            best = score, rows
            if score < 1e-9:
                break  # every pair of buckets appears equally often
    return best


def pair_sql(combos, rng, count, per_session):
    """For each session: the published SQL settings plus others. Each choice takes the
    combinations used least so far, then the ones least like those already chosen."""
    others, used, chosen = combos[1:], dict.fromkeys(combos[1:], 0), []
    for _ in range(count):
        picked = [combos[0]]
        while len(picked) < per_session:
            free = [c for c in others if c not in picked]
            rng.shuffle(free)
            free.sort(
                key=lambda c: (
                    used[c],
                    sum(x == y for p in picked for x, y in zip(c, p)),
                )
            )
            picked.append(free[0])
            used[free[0]] += 1
        chosen.append(rng.sample(picked, len(picked)))
    return chosen


def follow_up(cell, names):
    """The runs named in cells.py, query by query."""
    default = {k: v[0] for k, v in {**cell.session, **cell.sql}.items()}
    runs, schedule = [], []
    for run, changes in cell.follow_up.items():
        values = {**default, **changes}
        sql = names[tuple(values[k] for k in cell.sql)]
        runs.append((run, [values[k] for k in cell.session], []))
        passes = enumerate(("fill", *["score"] * cell.scored_passes), 1)
        schedule += [(run, n, role, sql) for n, role in passes]
    order = [(q, i, run) for q in QUERIES for i, (run, *_) in enumerate(runs, 1)]
    return runs, schedule, names, order, 0.0


def menu(cell, rng):
    """Every run tries the same sampled SQL configurations, in its own random order. The
    first pass fills the cache. Where nvrtc_jit is sampled, a second one loads its
    kernels. The candidate's own SQL settings run twice, to show the noise."""
    _, rows = hypercube(cell.sql, rng, cell.menu, cell.starts)
    own = tuple(v[0] for v in cell.sql.values())
    combos = [own, *(c for c in (tuple(r.values()) for r in rows) if c != own)]
    names = {c: f"q{i:02d}" for i, c in enumerate(combos)}
    before = [("fill", own)] + [("warm", c) for c in combos if "nvrtc_jit" in c][:1]
    default = {k: v[0] for k, v in cell.session.items()}
    runs, schedule, order = [], [], []
    for run, changes in cell.follow_up.items():
        runs.append((run, [{**default, **changes}[k] for k in cell.session], []))
        scored = [("score", c) for c in rng.sample([own, *combos], len(combos) + 1)]
        passes = enumerate([*before, *scored], 1)
        schedule += [(run, n, role, names[c]) for n, (role, c) in passes]
    for query in QUERIES:
        mixed = rng.sample(list(cell.follow_up), len(cell.follow_up))
        order += [(query, i, run) for i, run in enumerate(mixed, 1)]
    return runs, schedule, names, order, 0.0


def picked(name, cell, rng):
    """The candidate's SQL for every query, against each query's own picks."""
    with (samples(name) / "picks.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    own = tuple(str(v[0]) for v in cell.sql.values())
    chosen = {("candidate", q): own for q in QUERIES}
    for row in rows:
        if row["pick"] in cell.follow_up:
            chosen[row["pick"], int(row["query"])] = tuple(row[k] for k in cell.sql)
    names = {c: f"p{i:02d}" for i, c in enumerate(dict.fromkeys(chosen.values()))}
    default = {k: v[0] for k, v in cell.session.items()}
    runs, schedule, order = [], [], []
    for run, changes in cell.follow_up.items():
        runs.append((run, [{**default, **changes}[k] for k in cell.session], []))
        for query in QUERIES:
            for n, role in enumerate(("fill", *["score"] * cell.scored_passes), 1):
                schedule.append((run, n, role, names[chosen[run, query]], query))
    for query in QUERIES:
        mixed = rng.sample(list(cell.follow_up), len(cell.follow_up))
        order += [(query, i, run) for i, run in enumerate(mixed, 1)]
    return runs, schedule, names, order, 0.0


def draw(name, cell):
    """The runs, their passes, the SQL names, the run order and how even the spread is."""
    rng = random.Random(cell.seed)
    if cell.menu:
        return menu(cell, rng)
    if cell.picks:
        return picked(name, cell, rng)
    combos = list(product(*cell.sql.values()))  # the published combination is first
    names = {c: f"q{i:02d}" for i, c in enumerate(combos)}
    published = [buckets[0] for buckets in cell.session.values()]
    order = []
    if cell.follow_up:
        return follow_up(cell, names)
    if cell.order == "session":
        score, sampled = hypercube(cell.session, rng, cell.samples, cell.starts)
        chosen = pair_sql(combos, rng, cell.samples, cell.sql_per_session)
        runs = [("control-start", published, rng.sample(combos, len(combos)))]
        for i, (row, sql) in enumerate(zip(sampled, chosen), 1):
            runs.append((f"s{i:02d}", list(row.values()), sql))
        runs.append(("control-end", published, rng.sample(combos, len(combos))))
        # Unscored: fill the host cache from S3, then load the nvrtc_jit kernels. The
        # second also absorbs the slower first pass after a fill.
        warm = ("nvrtc_jit", *(buckets[0] for buckets in list(cell.sql.values())[1:]))
        before = lambda sql: [("fill", combos[0]), ("warm", warm)]  # noqa: E731
    else:
        space = {**cell.session, **cell.sql}
        score, sampled = hypercube(space, rng, cell.samples, cell.starts)
        runs = [("control-start", published, combos[:1])]
        for i, row in enumerate(sampled, 1):
            values = list(row.values())
            cut = len(cell.session)
            runs.append((f"s{i:02d}", values[:cut], [tuple(values[cut:])]))
        runs.append(("control-end", published, combos[:1]))
        # The first pass reads everything from S3, with the settings of the scored one.
        before = lambda sql: [("fill", sql[0])]  # noqa: E731
        middle = [run for run, _, _ in runs[1:-1]]
        for query in QUERIES:
            mixed = ["control-start", *rng.sample(middle, len(middle)), "control-end"]
            order += [(query, i, run) for i, run in enumerate(mixed, 1)]
    schedule = [
        (run, n, role, names[c])
        for run, _, sql in runs
        for n, (role, c) in enumerate([*before(sql), *(("score", c) for c in sql)], 1)
    ]
    return runs, schedule, names, order, score


def write(path, header, rows):
    with path.open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--cell", choices=CELLS, help="default: all")
    parser.add_argument("--output", type=Path, default=ROOT / "samples")
    args = parser.parse_args()
    for name in [args.cell] if args.cell else CELLS:
        cell, folder = CELLS[name], args.output / name
        runs, schedule, sql, order, score = draw(name, cell)
        folder.mkdir(parents=True, exist_ok=True)
        write(
            folder / "sessions.csv",
            ["run", *cell.session],
            [[run, *values] for run, values, _ in runs],
        )
        write(
            folder / "sql.csv",
            ["sql", *cell.sql],
            [[label, *c] for c, label in sql.items()],
        )
        header = ["run", "pass", "role", "sql", "query"][: len(schedule[0])]
        write(folder / "schedule.csv", header, schedule)
        if order:
            write(folder / "order.csv", ["query", "position", "run"], order)

        start, fill, hot = cell.seconds
        passes = len(schedule) / (len(QUERIES) if cell.picks else 1)
        scored = sum(row[2] == "score" for row in schedule) * passes / len(schedule)
        scored = round(scored)
        others = passes - scored - len(runs)
        seconds = len(runs) * (start + fill) + (scored + others) * hot
        if cell.follow_up:
            hours = f"{seconds / 3600:.1f} h over all queries"
            print(f"{name}: {len(runs)} runs, {scored} scored passes; {hours}")
            continue
        grid = prod(map(len, cell.session.values()))
        print(
            f"{name}: {len(cell.session)} session settings (full grid {grid:,}), "
            f"{len(cell.sql)} SQL (full grid {len(sql)}); {cell.samples} sampled "
            f"sessions and 2 published; {scored} scored passes over Q1-Q22; "
            f"imbalance {score:.1f}; about {seconds / 3600:.1f} h"
        )


if __name__ == "__main__":
    main()
