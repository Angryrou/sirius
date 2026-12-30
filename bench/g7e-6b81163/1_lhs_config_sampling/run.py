#!/usr/bin/env python3
# Copyright 2026, Sirius Contributors. SPDX-License-Identifier: Apache-2.0
"""Run the sampled configurations of a cell on the pinned engine.

    pixi run python bench/g7e-6b81163/1_lhs_config_sampling/run.py --cell sf3000-hot \
      --source-dir ENGINE --input s3://YOUR_SAME_REGION_BUCKET/datasets/tpch_sf3000_regenerated/ \
      --output NEW_OR_UNFINISHED_RUN [--runs s01,s02] [--queries 1,9]

Each run of samples/CELL/sessions.csv is one YAML. Each query gets its own process, which
runs the passes of schedule.csv in order and SETs a pass's SQL settings before it,
untimed. A pass that fails or reaches its limit is recorded, and a new process fills the
cache again and runs the query's remaining passes. Results go to OUTPUT/passes.csv as they
finish; a (run, query) already there is skipped, so an interrupted campaign can be
resumed. counters.py records network, disk, memory and GPU use beside it.
"""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import resource
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
CORE = HERE.parent / "core"
sys.path[:0] = [str(CORE), str(HERE.parents[1] / "common")]
import counters  # noqa: E402
from cells import CELLS, SQL, STUDY, YAML, put  # noqa: E402

SPILL = "/opt/dlami/nvme/spill"  # as in the published YAML
SESSION_SQL = STUDY / "config/session/sf1000-10000.sql"
COLUMNS = (
    "run query pass role sql attempt status seconds rows answer_sha256 "
    "answer_sorted_sha256 begin_ns end_ns"
).split()


def read(cell, name):
    with (HERE / "samples" / cell / name).open() as stream:
        return list(csv.DictReader(stream))


def config(cell, session):
    """The cell's published YAML with a row of sessions.csv applied."""
    import yaml

    doc = yaml.safe_load(cell.base_yaml.read_text())
    for path, value in cell.fixed.items():
        put(doc["sirius"], path, value)
    for name, change in YAML.items():
        if name in session:
            change(doc["sirius"], session[name])
    return yaml.safe_dump(doc, sort_keys=False)


def statements(sql):
    """Every SQL setting of a row of sql.csv, so nothing carries over between passes."""
    return [line for name in sql if name != "sql" for line in SQL[name](sql[name])]


def limits(cell):
    """Seconds allowed per query and role. Without a fixed limit, twice the published
    time of the same pass, and at least a minute."""
    if cell.limits:
        return {(q, role): s for q in range(1, 23) for role, s in cell.limits.items()}
    with cell.published_times.open() as stream:
        rows = list(csv.DictReader(stream))
    columns = {"fill": "iteration1_s", "warm": "iteration2_s", "score": "iteration2_s"}
    return {
        (int(r["query"]), role): max(60, round(2 * float(r[column])))
        for r in rows
        for role, column in columns.items()
    }


def answers(path):
    """The answer's hash as written, and with its rows sorted to ignore tie order."""
    if not path.is_file():
        return "", ""
    data = path.read_bytes()
    lines = sorted(data.splitlines())
    return (
        hashlib.sha256(data).hexdigest(),
        hashlib.sha256(b"\n".join(lines)).hexdigest(),
    )


def preflight(args, parser, name):
    import boto3
    import replay
    import supervisor as runner
    from checks import ec2_identity, verify_s3
    from ktls_guard import snapshot

    source = args.source_dir.resolve()
    head = subprocess.check_output(
        ["git", "-C", str(source), "rev-parse", "HEAD"], text=True
    ).strip()
    if head != replay.PIN:
        parser.error(f"Use the built {replay.PIN[:8]} checkout")
    subprocess.run(
        ["git", "-C", str(source), "diff", "--exit-code", "HEAD"],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    identity = ec2_identity()
    if identity["instanceType"] != "g7e.8xlarge":
        parser.error("These measurements require g7e.8xlarge")
    verify_s3(args.input, identity["region"])
    client = boto3.client("s3", region_name=identity["region"])
    _, data, manifest = replay.inventory(client, args.input)
    cell = CELLS[name]
    if manifest["scale_factor"] != cell.sf:
        parser.error("Dataset manifest has a different scale factor")
    snapshot()
    runner.ROOT, runner.ENGINE = args.output, source
    runner.INPUT, runner.PINNED_INPUT = args.input, None
    runner.REGION = identity["region"]
    (args.output / "session.sql").write_text(SESSION_SQL.read_text())
    record = args.output / "provenance.json"
    if not record.exists():
        files = [*CORE.glob("*.py")]
        files += [HERE / f"{n}.py" for n in ("cells", "sampler", "counters", "run")]
        files += (HERE / "samples" / name).glob("*.csv")
        runner.save(
            record,
            {
                "source_commit": head,
                "ec2": identity,
                "manifest_sha256": hashlib.sha256(data).hexdigest(),
                "cell": name,
                "base_config_sha256": runner.digest(cell.base_yaml),
                "native_library_sha256": runner.digest(
                    source / "build/release/install/lib64/libsirius.so.0.0.0"
                ),
                "files_sha256": {p.name: runner.digest(p) for p in sorted(files)},
                "limits_s": {f"q{q:02d} {r}": s for (q, r), s in limits(cell).items()},
                "started_utc": datetime.now(timezone.utc).isoformat(),
            },
        )
    return runner


def wait_for_gpu(limit_s=120):
    """A stopped process can hold the GPU for a moment; the runner refuses a busy one."""
    deadline = time.monotonic() + limit_s
    while subprocess.check_output(
        ["nvidia-smi", "--query-compute-apps=pid", "--format=csv,noheader"], text=True
    ).strip():
        if time.monotonic() > deadline:
            raise RuntimeError("The GPU is still in use")
        time.sleep(1)


def clear_spill(since):
    """Remove the spill files a process left behind: they add up until the runner finds
    too little free space. Only one process at a time can use the GPU, so files newer
    than its start are its own."""
    for path in Path(SPILL).glob("batch_*.cucascade"):
        if path.stat().st_mtime >= since:
            path.unlink()


def fresh(folder):
    """The first of folder-1, folder-2, ... that does not exist yet."""
    n = 1
    while folder.with_name(f"{folder.name}-{n}").exists():
        n += 1
    return folder.with_name(f"{folder.name}-{n}")


def run_query(runner, args, sf, run, query, yaml_path, passes, sql, allowed, save):
    """Run a query's passes, in a new process after each pass that fails."""
    from collect import answer, events, gpu_evidence, timings, verify_config

    todo, attempt = passes, 0
    while any(p["role"] == "score" for p in todo):
        attempt += 1
        wait_for_gpu()
        runner.ITERATIONS = len(todo)
        started = time.time()
        try:
            record = runner.run_worker(
                sf,
                "hot",
                [query],
                yaml_path,
                output_root=fresh(args.output / run / f"q{query:02d}"),
                pass_sql=[statements(sql[p["sql"]]) for p in todo],
                pass_timeouts_s=[allowed[query, p["role"]] for p in todo],
            )
        finally:
            clear_spill(started)
        worker = Path(record["directory"])
        journal, values = events(worker), timings(worker)
        configured = verify_config(worker, yaml_path)
        failed = None
        for local, p in enumerate(todo, 1):
            row = dict.fromkeys(COLUMNS, "")
            row.update(run=run, query=query, attempt=attempt, role=p["role"])
            row.update({"pass": p["pass"], "sql": p["sql"]})
            seconds = values.get((query, local))
            if seconds is None:
                row["status"] = "timeout" if record["timed_out"] else "error"
                failed = local
                save(row)
                break
            gpu = gpu_evidence(worker, query, local, journal)
            path = answer(worker, "sirius", query, local)
            raw, ordered = answers(path)
            end = next(
                e
                for e in journal
                if e["event"] == "query_end" and e["iteration"] == local
            )
            row.update(
                status="ok" if gpu["correct"] and configured else "no-gpu-evidence",
                seconds=seconds,
                rows=end["rows"],
                answer_sha256=raw,
                answer_sorted_sha256=ordered,
                begin_ns=gpu.get("query_begin_ns", ""),
                end_ns=gpu.get("query_end_ns", ""),
            )
            save(row)
        if failed is None:
            return
        # A fill or warm pass that fails takes the next scored pass with it, so that a
        # configuration that cannot run at all still ends.
        rest = [p for p in todo[failed:] if p["role"] == "score"]
        if todo[failed - 1]["role"] != "score" and rest:
            row = dict.fromkeys(COLUMNS, "")
            row.update(run=run, query=query, attempt=attempt, role="score")
            row.update({"pass": rest[0]["pass"], "sql": rest[0]["sql"]})
            save({**row, "status": "not-reached"})
            rest = rest[1:]
        todo = [p for p in passes if p["role"] != "score"] + rest


def order(name, sessions, runs, queries):
    """The (run, query) pairs in the order they run."""
    if CELLS[name].order == "session":
        return [(run, q) for run in sessions for q in queries if run in runs]
    rows = [(r["run"], int(r["query"])) for r in read(name, "order.csv")]
    return [(run, q) for run, q in rows if run in runs and q in queries]


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--cell", choices=CELLS, required=True)
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--runs", help="Comma-separated runs (default: all)")
    parser.add_argument("--queries", default=",".join(map(str, range(1, 23))))
    args = parser.parse_args()
    args.output = args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=True)
    cell = CELLS[args.cell]
    queries = [int(q) for q in args.queries.split(",")]
    sessions = {row["run"]: row for row in read(args.cell, "sessions.csv")}
    sql = {row["sql"]: row for row in read(args.cell, "sql.csv")}
    schedule = {run: [] for run in sessions}
    for row in read(args.cell, "schedule.csv"):
        schedule[row["run"]].append(row)
    runs = args.runs.split(",") if args.runs else list(sessions)
    runner = preflight(args, parser, args.cell)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    table = args.output / "passes.csv"
    finished = args.output / "finished.txt"
    done = set(finished.read_text().split()) if finished.exists() else set()
    if not table.exists():
        table.write_text(",".join(COLUMNS) + "\n")
    (args.output / "config").mkdir(exist_ok=True)
    yamls = {run: args.output / "config" / f"{run}.yaml" for run in runs}
    for run, path in yamls.items():
        if not path.exists():
            path.write_text(config(cell, sessions[run]))
        elif path.read_text() != config(cell, sessions[run]):
            parser.error(f"{path} differs from this sample")
    allowed = limits(cell)
    todo = [
        (run, query)
        for run, query in order(args.cell, sessions, runs, queries)
        if f"{run}:{query}" not in done
    ]
    with counters.recorded(args.output, SPILL):
        for i, (run, query) in enumerate(todo, 1):
            passes = [
                p
                for p in schedule[run]
                if p.get("query") in (None, str(query))
                and cell.runs(query, sql[p["sql"]])
            ]
            rows, sample = [], (cell.sf, run, query, yamls[run], passes, sql)
            try:
                run_query(runner, args, *sample, allowed, rows.append)
            except Exception as error:  # not finished: a later start runs it again
                print(f"{run} q{query}: {type(error).__name__}: {error}", flush=True)
                continue
            with table.open("a", newline="") as stream:
                csv.DictWriter(stream, COLUMNS, lineterminator="\n").writerows(rows)
            with finished.open("a") as stream:
                stream.write(f"{run}:{query}\n")
            now = datetime.now(timezone.utc)
            print(f"[{now:%H:%M:%S}] {run} q{query} done, {i}/{len(todo)}", flush=True)


if __name__ == "__main__":
    main()
