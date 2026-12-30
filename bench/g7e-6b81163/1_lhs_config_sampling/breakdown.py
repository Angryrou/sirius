#!/usr/bin/env python3
# Copyright 2026, Sirius Contributors. SPDX-License-Identifier: Apache-2.0
"""Turn a finished run into results/CELL/passes.csv: one row per pass, with where its
time went and what it moved.

    python3 bench/g7e-6b81163/1_lhs_config_sampling/breakdown.py RUN --cell sf3000-hot

A follow-up run such as sf3000-hot/confirm goes to results/sf3000-hot/confirm.csv, with the
round and the configuration of each pass, and the runs of LHS v3 to results/ktls-lhs-v3/. More
than one RUN of the same cell are its rounds. The seconds of a pass are split in order:
planning (until the engine starts), setup (until the first task), scan (at least one scan
task running), other tasks only, and idle
(no task running, including the time to return the answer). The task times come from the
engine's Quent events, S3 bytes and GPU use from the counters of counters.py, and spilled
bytes from the engine's [spill_io] log lines. Standard library only.
"""
import argparse
import bisect
import csv
from datetime import datetime, timezone
import hashlib
import json
from multiprocessing import Pool
from pathlib import Path
import re
from statistics import mean
import sys

from cells import CELLS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "core"))
from collect import answer  # noqa: E402

# Queries that cut a sorted list, and may keep any of the rows tied at the cut: the
# columns they sort by, as positions among the dates and decimals of a printed row.
CUT = {"3": (0, 1), "18": (0, 1)}
VALUE = re.compile(r"datetime\.date\([^)]*\)|Decimal\('[^']*'\)")
COLUMNS = (
    "run query pass role sql status seconds planning_s setup_s scan_s other_s idle_s "
    "s3_gb to_host_gb to_disk_gb retries gpu_busy_pct"
).split()
FOLLOW_UP = "test round engine configuration query".split() + ["pass", *COLUMNS[5:]]
STAMP = re.compile(r"\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d{3})\]")
GB = 1e9


def records(folder, kind):
    for path in folder.glob(f"quent/*/{kind}/*.ndjson"):
        with path.open() as stream:
            for line in stream:
                yield json.loads(line)


def covered(spans):
    """Nanoseconds covered by at least one of the spans."""
    total, end = 0, 0
    for a, b in sorted(spans):
        if b > end:
            total += b - max(a, end)
            end = b
    return total


def tasks_of(folder):
    """Query id -> (is a scan, begin, end) of each task, from Quent."""
    plans, operators, tasks = {}, {}, {}
    for r in records(folder, "Plan"):
        if "Declaration" in r["data"]:
            plans[r["id"]] = r["data"]["Declaration"]["query_id"]["target"]
    for r in records(folder, "Operator"):
        if "Declaration" in r["data"]:
            d = r["data"]["Declaration"]
            operators[r["id"]] = plans.get(d["plan_id"]["target"]), d["label"]
    for r in records(folder, "Task"):
        ((state, detail),) = r["data"].items()
        task = tasks.setdefault(r["id"], {})
        if "pipeline_uuid" in detail:
            task["pipeline"] = detail["pipeline_uuid"]["target"]
        task[state] = r["timestamp"]
    found = {}
    for t in tasks.values():
        query, label = operators.get(t.get("pipeline"), (None, ""))
        first = min(v for k, v in t.items() if k != "pipeline")
        span = t.get("Preparing"), t.get("Finalizing")
        found.setdefault(query, []).append(("GPU_SCAN" in label, first, *span))
    return found


def phases(begin, end, query, tasks):
    first = min((t[1] for t in tasks), default=query["Finished"])
    spans = [t for t in tasks if t[2] and t[3]]
    busy = covered([t[2:] for t in spans])
    scan = covered([t[2:] for t in spans if t[0]])
    planning, setup = query["Executing"] - begin, first - query["Executing"]
    rest = (end - begin) - planning - setup - busy
    return [v / GB for v in (planning, setup, scan, busy - scan, rest)]


def settled(path, query):
    """The part of an answer that ties cannot change: every row's sort columns, and the
    full rows above the ones tied at the cut."""
    if query not in CUT or not path.is_file():
        return ""
    lines = path.read_text().splitlines()
    keys = [tuple(VALUE.findall(line)[i] for i in CUT[query]) for line in lines]
    above = sorted(line for line, key in zip(lines, keys) if key != keys[-1])
    return hashlib.sha256(repr((keys, above)).encode()).hexdigest()


def spilled(folder, windows):
    """Pass -> GB written to host memory and to disk, and tasks that ran out of memory."""
    found = {n: [0.0, 0.0, 0] for n in windows}
    for path in folder.glob("benchmark/*/log_dir/*.log"):
        with path.open(errors="replace") as stream:
            for line in stream:
                io = "[spill_io] QueryEnd" in line
                if not io and "reschedule (retry" not in line:
                    continue
                stamp = datetime.strptime(
                    STAMP.match(line).group(1), "%Y-%m-%d %H:%M:%S.%f"
                )
                when = stamp.replace(tzinfo=timezone.utc).timestamp() * GB
                for n, (begin, end) in windows.items():
                    if begin <= when <= end + 0.5 * GB:
                        break
                else:
                    continue
                if io:
                    numbers = dict(re.findall(r"(\w+)=(\d+)", line))
                    found[n][0] += int(numbers["to_host_stored_bytes"]) / GB
                    found[n][1] += int(numbers["to_disk_stored_bytes"]) / GB
                else:
                    found[n][2] += 1
    return found


def worker(folder):
    """Pass number within the process -> its phases and spills."""
    folder = Path(folder)
    windows, starts, timed, number = {}, {}, {}, None
    with (folder / "events.jsonl").open() as stream:
        for event in map(json.loads, stream):
            if event["event"] == "query_begin":
                starts[event["iteration"]] = event["wall_ns"]
                number = event["query"]
            elif event["event"] == "query_end":
                n = event["iteration"]
                windows[n] = starts[n], event["wall_ns"]
                # The rest of the window converts the answer, which is not timed.
                timed[n] = starts[n] + int(event["seconds"] * GB)
    queries = {}
    for r in records(folder, "Query"):
        ((state, _),) = r["data"].items()
        queries.setdefault(r["id"], {})[state] = r["timestamp"]
    tasks, spills = tasks_of(folder), spilled(folder, windows)
    found = {}
    for n, (begin, end) in windows.items():
        mine = [i for i, q in queries.items() if begin <= q.get("Executing", 0) <= end]
        split = (
            phases(begin, timed[n], queries[mine[0]], tasks.get(mine[0], []))
            if len(mine) == 1
            else [""] * 5
        )
        kept = settled(answer(folder, "sirius", number, n), str(number))
        found[begin] = [*split, *spills[n]], kept
    return found


def follow_up(row):
    """A row of a follow-up run. Pass 0 reads everything from S3; the others are hot."""
    names = {"control-start": "published", "control-end": "published"}
    names.update({"candidate-1": "candidate", "candidate-2": "candidate"})
    return {
        **row,
        "test": 1,
        "round": 2 if row["run"] in ("candidate-2", "control-end") else 1,
        "engine": "6b81163",
        "configuration": names.get(row["run"], row["run"]),
        "pass": int(row["pass"]) - 1,
    }


class Counters:
    def __init__(self, folder):
        with (folder / "counters.csv").open() as stream:
            rows = list(csv.DictReader(stream))
        self.times = [int(r["wall_ns"]) for r in rows]
        self.received = [int(r["rx_bytes"]) for r in rows]
        self.busy = {}
        for line in (folder / "gpu.dmon").read_text().splitlines():
            if "#" in line:  # a header, or a line cut off where a later start appended
                continue
            cells = line.split()
            if len(cells) >= 8 and cells[0].isdigit() and cells[-5] != "-":
                when = datetime.strptime(cells[0] + cells[1], "%Y%m%d%H:%M:%S")
                second = int(when.replace(tzinfo=timezone.utc).timestamp())
                self.busy[second] = float(cells[-5])

    def at(self, moment):
        i = min(max(bisect.bisect_left(self.times, moment), 1), len(self.times) - 1)
        a, b = self.times[i - 1], self.times[i]
        done = min(max((moment - a) / (b - a), 0), 1)
        return self.received[i - 1] + done * (self.received[i] - self.received[i - 1])

    def use(self, begin, end):
        seconds = range(int(begin / GB) + 1, int(end / GB) + 1)
        busy = [self.busy[s] for s in seconds if s in self.busy]
        return (self.at(end) - self.at(begin)) / GB, mean(busy) if busy else ""


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("folders", type=Path, nargs="+", metavar="RUN")
    parser.add_argument("--cell", choices=CELLS, required=True)
    args = parser.parse_args()
    passes, folders, counters = [], [], {}
    for n, folder in enumerate(args.folders, 1):
        with (folder / "passes.csv").open() as stream:
            passes += [{"round": n, **row} for row in csv.DictReader(stream)]
        folders += [p.parent for p in folder.glob("*/q*/runs/**/events.jsonl")]
        counters[n] = Counters(folder)
    details = {}
    with Pool(4) as pool:
        for part in pool.imap_unordered(worker, map(str, folders)):
            details.update(part)

    def answered(p):
        """The rows in any order, or what ties leave of them."""
        return details[int(p["begin_ns"])][1] or p["answer_sorted_sha256"]

    # The first run that finished a query; the published configuration, where there is one.
    right = {p["query"]: answered(p) for p in reversed(passes) if p["status"] == "ok"}
    rows = []
    for p in passes:
        row = {c: p.get(c, "") for c in ["round", *COLUMNS]}
        if p["status"] == "ok":
            if answered(p) != right[p["query"]]:
                row["status"] = "wrong-answer"
            begin = int(p["begin_ns"])
            end = begin + int(float(p["seconds"]) * GB)
            values = [*details[begin][0], *counters[p["round"]].use(begin, end)]
            names = COLUMNS[7:12] + ["to_host_gb", "to_disk_gb", "retries"]
            row.update(zip([*names, "s3_gb", "gpu_busy_pct"], values))
        rows.append(
            {k: round(v, 3) if isinstance(v, float) else v for k, v in row.items()}
        )
    target, columns = HERE / "results" / args.cell / "passes.csv", COLUMNS
    base, _, kind = args.cell.partition("/")
    if kind.startswith("v3"):
        kind = "confirm" if kind.endswith("confirm") else "sampling"
        columns = ["round", *COLUMNS] if kind == "confirm" else COLUMNS
        target = HERE / f"results/ktls-lhs-v3/{base.split('-')[0]}-{kind}.csv"
    elif CELLS[args.cell].follow_up:
        target, columns = target.parent.with_suffix(".csv"), FOLLOW_UP
        rows = [follow_up(row) for row in rows]
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, columns, "", "ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    bad = [r for r in rows if r["status"] != "ok"]
    print(f"{len(rows)} passes, {len(bad)} not ok -> {target}")
    for r in bad:
        print(r["run"], f"q{r['query']}", r["role"], r["status"])


if __name__ == "__main__":
    main()
