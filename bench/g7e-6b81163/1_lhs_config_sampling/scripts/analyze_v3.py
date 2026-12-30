#!/usr/bin/env python3
# Copyright 2026, Sirius Contributors. SPDX-License-Identifier: Apache-2.0
"""LHS v3: what each SQL setting does to each query, and the best SQL for every query.

    python3 bench/g7e-6b81163/1_lhs_config_sampling/scripts/analyze_v3.py --scale sf3000-hot [--picks]
    python3 bench/g7e-6b81163/1_lhs_config_sampling/scripts/analyze_v3.py --figure

Reads samples/lhs-v3/SCALE/sampling/ and results/ktls-lhs-v3/SCALE/sampling.csv, and
writes beside the latter:

    effects.csv    per query and value, the change of the hot time in percent, net of the
                   session and of the other settings, with its 95% interval
    sessions.csv   per session, the Q1-Q22 time with its own SQL, with the best single SQL
                   configuration, and with the fastest one of every query

--picks also writes samples/lhs-v3/SCALE/confirm/picks.csv, the SQL to confirm. `fastest` takes
each query's fastest pass in the best session, luck included. `clear` changes a setting
only where the gain, over all sessions, is at least 1.5 times its 95% half-width: about
three standard errors, so that some 200 comparisons give about one false gain. Standard
library only.

--figure draws sessions.svg from the tables of all three scales and the runs of the picks.
"""
import argparse
import csv
import math
from statistics import mean

from cells import CELLS, results, samples
from lhs_v3 import MENUS, PICKED
import plots
from regression import fit
from settings import ROOT

OUT = ROOT / "results/ktls-lhs-v3"
QUERIES = range(1, 23)
CLEAR = 1.5


def read(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def write(path, header, rows):
    with path.open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def effects(passes, sql, columns):
    """query -> {(setting, value): (change, interval)} of the log of the hot time."""
    found = {}
    sessions = list(dict.fromkeys(p["run"] for p in passes))
    dummies = [("run", s) for s in sessions[1:]]
    for query in QUERIES:
        mine = [p for p in passes if int(p["query"]) == query]
        rows = {i: {**sql[p["sql"]], "run": p["run"]} for i, p in enumerate(mine)}
        logs = {i: math.log(float(p["seconds"])) for i, p in enumerate(mine)}
        # A value the query skips has no effect to estimate.
        used = [(k, v) for k, v in columns if any(r[k] == v for r in rows.values())]
        if len({p["sql"] for p in mine}) <= len(used):
            found[query] = {}  # too few configurations left to tell the settings apart
            continue
        fitted = fit(rows, dummies + used, logs)[len(dummies) :]
        found[query] = dict(zip(used, fitted))
    return found


def times(passes):
    """session -> SQL configuration -> query -> mean seconds."""
    seconds = {}
    for p in passes:
        key = seconds.setdefault(p["run"], {}).setdefault(p["sql"], {})
        key.setdefault(int(p["query"]), []).append(float(p["seconds"]))
    return {
        run: {c: {q: mean(v) for q, v in qs.items()} for c, qs in configs.items()}
        for run, configs in seconds.items()
    }


def confirmed(scale):
    """The best sum of `fastest` against v2's configuration, in percent: the lower of the
    first two passes, each averaged over the rounds."""
    total = {}
    for p in read(OUT / scale / "confirm.csv"):
        if p["pass"] in ("1", "2"):
            passes = total.setdefault(p["run"], {"1": 0, "2": 0})
            passes[p["pass"]] += float(p["seconds"])
    best = {run: min(passes.values()) for run, passes in total.items()}
    return 100 * (best["fastest"] / best["candidate"] - 1)


def figure():
    groups = []
    for scale, (best, *_) in PICKED.items():
        own = next(iter(CELLS[f"lhs-v3/{scale}/sampling"].follow_up))
        rows = []
        for r in read(OUT / scale / "sessions.csv"):
            keys = "own_sql_s best_single_sql_s fastest_per_query_s".split()
            name = "v2 configuration" if r["session"] == own else r["session"]
            real = confirmed(scale) if r["session"] == best else None
            rows.append((name, tuple(float(r[k]) for k in keys), real))
        rows.sort(key=lambda row: row[0] != "v2 configuration")
        groups.append((scale.split("-")[0].upper(), rows))
    svg = plots.sessions(
        "What SQL settings add to a session configuration (Q1–Q22, hot)",
        [
            "Each row is one session configuration (one YAML), whose warm processes ran "
            "every query with many SQL configurations.",
            "The fastest SQL per query adds up each query's fastest pass, so it also "
            "collects lucky passes.",
        ],
        groups,
        (
            "its own SQL",
            "best single SQL",
            "fastest SQL per query",
            "real run of the fastest SQL, best sum",
        ),
    )
    (OUT / "sessions.svg").write_text(svg)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--scale", choices=MENUS)
    group.add_argument("--figure", action="store_true")
    parser.add_argument("--picks", action="store_true")
    args = parser.parse_args()
    if args.figure:
        return figure()
    name = f"lhs-v3/{args.scale}/sampling"
    cell, folder = CELLS[name], results(name)
    sql = {row["sql"]: row for row in read(samples(name) / "sql.csv")}
    passes = [
        p
        for p in read(folder / "sampling.csv")
        if p["role"] == "score" and p["status"] == "ok"
    ]
    columns = [(k, str(v)) for k, values in cell.sql.items() for v in values[1:]]
    own = {k: str(v[0]) for k, v in cell.sql.items()}

    per_query = effects(passes, sql, columns)
    write(
        folder / "effects.csv",
        "query setting value default change_pct low_pct high_pct".split(),
        [
            [
                q,
                k,
                v,
                own[k],
                *(f"{100 * math.expm1(x):.2f}" for x in (b, b - e, b + e)),
            ]
            for q, found in per_query.items()
            for (k, v), (b, e) in found.items()
        ],
    )

    rows, best = [], {}
    for run, configs in times(passes).items():
        full = {c: sum(v.values()) for c, v in configs.items() if len(v) == 22}
        single = min(full, key=full.get)
        fastest = {
            q: min((v[q], c) for c, v in configs.items() if q in v) for q in QUERIES
        }
        total = sum(seconds for seconds, _ in fastest.values())
        rows.append(
            [run, *(f"{x:.3f}" for x in (full["q00"], full[single], total)), single]
        )
        best[run] = total, fastest
    rows.sort(key=lambda row: float(row[3]))
    header = "session own_sql_s best_single_sql_s fastest_per_query_s best_single_sql"
    write(folder / "sessions.csv", header.split(), rows)
    for row in rows:
        print(*row)

    clear = {}
    for query, found in per_query.items():
        clear[query] = dict(own)
        for setting in own:
            mine = [
                (b, v)
                for (k, v), (b, e) in found.items()
                if k == setting and b < -CLEAR * e
            ]
            if mine:
                clear[query][setting] = min(mine)[1]
        changes = {k: v for k, v in clear[query].items() if v != own[k]}
        print(f"Q{query}", changes or "-")
    if args.picks:
        fastest = best[rows[0][0]][1]
        write(
            samples(f"lhs-v3/{args.scale}/confirm") / "picks.csv",
            ["pick", "query", *own],
            [["fastest", q, *(sql[fastest[q][1]][k] for k in own)] for q in QUERIES]
            + [["clear", q, *clear[q].values()] for q in QUERIES],
        )


if __name__ == "__main__":
    main()
