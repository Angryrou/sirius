#!/usr/bin/env python3
"""Find host-memory exhaustion episodes in replay worker logs, and how long they lasted.

    nice -n 19 ionice -c3 python3 host_zero_scan.py <run-dir>... > host-zero-scan.md

A run directory is a campaign (holding sf<SF>-<profile>/ cells) or a single cell. For
every native Sirius log (one per worker process), it counts the signals that mean
an unreserved host allocation found no free block (config-independent):
  - `Not enough free blocks available in fixed_size_host_memory_resource`;
  - `rest_reactor: pinned staging exhausted`;
  - GPU-pipeline OOMs whose message carries that host bad_alloc (the misrouted kind).
Events closer than GAP seconds form one episode. An episode is "resolved" when the
query that was running finished afterwards (query_end in the worker's events.jsonl).

For the balanced recipe (capacity 200 GiB, downgrade stop 0.8) it also derives the
host headroom from each HOST downgrade request (headroom = 40 GiB - request) and
reports the minimum and the number of samples at or below 0.5 MiB. CPU-budget cells
set capacity as a fraction, so their headroom is not derived.
"""
from datetime import datetime
import json
from pathlib import Path
import re
import sys

GAP = 5.0
TS = re.compile(r"^\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d{3})\]")
HOST_REQ = re.compile(
    r"\[HOST:0\] memory pressure: requesting downgrade of (\d+) bytes"
)
CELL = re.compile(r"sf(\d+)-(cold|hot|pinned)")
BALANCED_HEADROOM = 0.2 * 200 * 2**30


def when(line):
    m = TS.match(line)
    return datetime.strptime(m[1], "%Y-%m-%d %H:%M:%S.%f").timestamp() if m else None


def kind(line):
    # Task lines quote the staging error text, so classify them before staging.
    if "threw during" in line and (
        "Not enough free blocks" in line or "pinned staging exhausted" in line
    ):
        return "task"
    if "rest_reactor" in line and "pinned staging exhausted" in line:
        return "staging"
    if (
        "Not enough free blocks" in line
        and "reschedule" not in line
        and "OOM" not in line
    ):
        return "noblock"
    return None


def windows(worker):
    """(query, iteration, begin, end or None, failed) from events.jsonl."""
    out, open_ = [], {}
    path = worker / "events.jsonl"
    if not path.is_file():
        return out
    for line in path.read_text(errors="replace").splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if e.get("phase") != "measurement":
            continue
        t = datetime.fromisoformat(e["utc"]).timestamp()
        key = (e.get("query"), e.get("iteration"))
        if e["event"] == "query_begin":
            open_[key] = t
        elif e["event"] in ("query_end", "query_error") and key in open_:
            out.append((*key, open_.pop(key), t, e["event"] == "query_error"))
    out += [(*k, t, None, True) for k, t in open_.items()]  # killed mid-query
    return out


def scan_log(log, balanced):
    events, headroom = [], []
    with open(log, errors="replace") as f:
        for line in f:
            k = kind(line)
            m = HOST_REQ.search(line) if balanced and k is None else None
            if k is None and m is None:
                continue
            t = when(line)
            if t is None:
                continue
            if k:
                events.append((t, k))
            if m:
                headroom.append((t, (BALANCED_HEADROOM - int(m[1])) / 2**20))
    return events, headroom


def count_ooms(log):
    """(real GPU OOMs, host-allocation failures inside GPU tasks) in one log."""
    real = host = 0
    with open(log, errors="replace") as f:
        for line in f:
            if "OOM at operator" in line and "gpu_pipeline_task" in line:
                m = re.search(r"requested (\d+) bytes", line)
                if m and int(m[1]) > 0:
                    real += 1
            elif "reschedule (retry" in line and "OOM while preparing" in line:
                if "CUDA error" in line:
                    real += 1
                elif "Not enough free blocks" in line:
                    host += 1
            elif "threw during" in line and (
                "Not enough free blocks" in line or "pinned staging exhausted" in line
            ):
                host += 1
    return real, host


def episodes(events):
    out = []
    for t, k in sorted(events):
        if out and t - out[-1]["end"] <= GAP:
            out[-1]["end"] = t
            out[-1][k] = out[-1].get(k, 0) + 1
        else:
            out.append({"start": t, "end": t, k: 1})
    return out


def cells(root):
    if CELL.fullmatch(root.name) or (root / "plan.json").is_file():
        return [root]
    return sorted(
        (p for p in root.iterdir() if p.is_dir() and CELL.fullmatch(p.name)),
        key=lambda p: (int(CELL.fullmatch(p.name)[1]), p.name),
    )


def main():
    print(
        "| Run | Cell | Query | Iter | Episode start (s into query) | Duration (s) | "
        "staging / no-block / task OOM | Resolved | Min headroom (MiB) | Samples ≤ 0.5 MiB |"
    )
    print("| --- | --- | ---: | ---: | ---: | ---: | --- | --- | ---: | ---: |")
    clean, summary = [], []
    for arg in sys.argv[1:]:
        root = Path(arg).resolve()
        for cell in cells(root):
            plan = cell / "plan.json"
            config = (
                json.loads(plan.read_text()).get("config", "") if plan.is_file() else ""
            )
            balanced = "balanced" in Path(config).name
            steps = (
                json.loads(plan.read_text()).get("steps", []) if plan.is_file() else []
            )
            found = False
            gpu_ooms, host_fails = {}, {}
            for log in sorted(
                cell.glob("worker*/runs/*/*/q*/benchmark/*/log_dir/sirius_*.log")
            ):
                worker = log.parents[3]
                number = int(re.search(r"/worker(\d+)/", str(log))[1])
                planned = (
                    steps[number - 1]["iterations"] if number <= len(steps) else []
                )
                real, host = count_ooms(log)
                query_id = int(re.search(r"/q(\d+)/", str(log))[1])
                if real:
                    gpu_ooms[query_id] = gpu_ooms.get(query_id, 0) + real
                if host:
                    host_fails[query_id] = host_fails.get(query_id, 0) + host
                events, headroom = scan_log(log, balanced)
                zero = [(t, "zero") for t, h in headroom if h <= 0.5]
                if not events and not zero:
                    continue
                found = True
                spans = windows(worker)
                for ep in episodes(events + zero):
                    q = next(
                        (
                            s
                            for s in spans
                            if s[2] - GAP <= ep["start"]
                            and (s[3] is None or ep["start"] <= s[3] + GAP)
                        ),
                        None,
                    )
                    near = [
                        h
                        for t, h in headroom
                        if ep["start"] - GAP <= t <= ep["end"] + GAP
                    ]
                    low = f"{min(near):.1f}" if near else "—"
                    counts = f"{ep.get('staging', 0)} / {ep.get('noblock', 0)} / {ep.get('task', 0)}"
                    if q:
                        query, iteration, begin, end, failed = q
                        if iteration and len(planned) >= iteration:
                            iteration = planned[iteration - 1]
                        resolved = "no (query failed)" if failed else "yes"
                        offset = f"{ep['start'] - begin:.1f}"
                    else:
                        query = iteration = "?"
                        resolved = offset = "—"
                    print(
                        f"| {root.name} | {cell.name} | {query} | {iteration} | {offset} | "
                        f"{ep['end'] - ep['start']:.1f} | {counts} | {resolved} | {low} | "
                        f"{ep.get('zero', 0)} |"
                    )
            if not found:
                clean.append(f"{root.name}/{cell.name}")
            summary.append((root.name, cell.name, gpu_ooms, host_fails))
    print()
    print(
        "Cells with no host-exhaustion signal and no balanced-recipe sample at or below 0.5 MiB:"
    )
    for name in clean:
        print(f"- {name}")
    print()
    print(
        "Out-of-memory reschedules per cell. Real GPU: an operator OOM that requested more than"
    )
    print(
        "0 bytes, or a prepare-step OOM from a CUDA allocation. Host: a GPU task that failed on a"
    )
    print("host `Not enough free blocks` allocation. Keys are query numbers.")
    print()
    print("| Run | Cell | Real GPU OOMs | Host-allocation failures in GPU tasks |")
    print("| --- | --- | --- | --- |")
    for run, cell, gpu, host in summary:
        fmt = lambda d: ", ".join(f"Q{k}: {v}" for k, v in sorted(d.items())) or "none"
        print(f"| {run} | {cell} | {fmt(gpu)} | {fmt(host)} |")


if __name__ == "__main__":
    main()
