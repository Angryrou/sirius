#!/usr/bin/env python3
# Copyright 2026, Sirius Contributors. SPDX-License-Identifier: Apache-2.0
"""Publish one replay campaign of this study into ../results/ and compare it with the
London snapshot.

    python3 bench/g7e-6b81163/0_reproduce_20261216_guide_13470d33/scripts/publish_results.py \
      --run-dir /mnt/sirius-data/runs/g7e-6b81163-20261221

The campaign date defaults to the run directory's trailing YYYYMMDD. For every
sf<SF>-<profile>/ cell in the run directory this:
- archives the full raw output (native logs, Quent traces, answers, worker records)
  and its console log as <run-dir>/archives/<cell>.tar.zst, outside Git;
- copies the small run records into <campaign>-<cell>/ under that directory, with an
  archive.json;
- writes London-format CSVs (summary, iteration sums, per-query) for the campaign;
- writes <campaign>.md in that directory (the campaign's comparison with London); and
- replaces this campaign's entries in the study's manifest.json "results".
"""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

STUDY = Path(__file__).resolve().parents[1]
ROOT = STUDY.parent  # bench/g7e-6b81163, whose manifest.json pins the engine
RESULTS = STUDY / "results"
LONDON = ROOT.parent / "g7e/results/guide-ktls-20261216"
LONDON_COMMIT = "13470d33b90ec4f23063854fa9dd5f47139c513c"
RECORDS = (
    "summary.json",
    "per-query.csv",
    "plan.json",
    "provenance.json",
    "measurements.json",
    "session.sql",
    "dataset-manifest.json",
)
# The EC2 fields London published; account, instance, IP and launch time stay in the archive.
EC2_PUBLIC = ("architecture", "availabilityZone", "imageId", "instanceType", "region")
PROFILES = ("cold", "hot", "pinned")
# Published records name no bucket; the archive keeps the real one.
BUCKET = "YOUR_SAME_REGION_BUCKET"


def redact(text):
    """Replace the bucket in S3 URIs and in JSON "bucket" fields."""
    text = re.sub(r"s3://[^/\s\"'\\]+", f"s3://{BUCKET}", text)
    return re.sub(r'("bucket": )"[^"]*"', rf'\1"{BUCKET}"', text)


def write_json(path, value):
    """Write JSON as the pretty-format-json hook would, so lint leaves it alone.

    The byte-exact originals stay in the raw archive."""
    path.write_text(redact(json.dumps(value, indent=2, sort_keys=True)) + "\n")


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 22), b""):
            digest.update(block)
    return digest.hexdigest()


def cells(runs):
    pattern = re.compile(rf"sf(\d+)-({'|'.join(PROFILES)})")
    found = []
    for path in sorted(runs.iterdir()):
        match = pattern.fullmatch(path.name)
        if match and path.is_dir() and (path / "summary.json").is_file():
            found.append((int(match[1]), match[2], path))
    return sorted(found, key=lambda c: (c[0], PROFILES.index(c[1])))


def archive(runs, cell, archives):
    archives.mkdir(parents=True, exist_ok=True)
    target = archives / f"{cell.name}.tar.zst"
    members = [cell.name] + [
        p.name for p in (runs / f"{cell.name}.console.log",) if p.is_file()
    ]
    if not target.is_file():
        partial = target.with_suffix(".zst.partial")
        subprocess.run(
            ["tar", "-I", "zstd -T0 -10", "-cf", str(partial), "-C", str(runs)]
            + members,
            check=True,
        )
        partial.rename(target)
    return {
        "path": str(target),
        "bytes": target.stat().st_size,
        "sha256": sha256(target),
        "members": members,
    }


def london():
    best, sums, queries = {}, {}, {}
    with (LONDON / "summary.csv").open() as stream:
        for row in csv.DictReader(stream):
            for profile in PROFILES:
                value = row[f"{profile}_sum_s"]
                best[int(row["scale_factor"]), profile] = (
                    float(value) if value else None
                )
    with (LONDON / "iteration-sums.csv").open() as stream:
        for row in csv.DictReader(stream):
            sums[int(row["scale_factor"]), row["profile"], int(row["iteration"])] = (
                float(row["sum_s"])
            )
    with (LONDON / "per-query.csv").open() as stream:
        for row in csv.DictReader(stream):
            key = (int(row["scale_factor"]), row["profile"], int(row["iteration"]))
            queries[key + (int(row["query"]),)] = float(row["seconds"])
    return best, sums, queries


def failure(cell):
    """The first worker that exited non-zero: what it ran, how it ended and why."""
    records = json.loads((cell / "measurements.json").read_text())
    failed = sorted(
        (r for r in records if r["exit_code"] != 0), key=lambda r: r["started_utc"]
    )
    if not failed:
        return None
    record = failed[0]
    event = record.get("last_event") or {}
    log = Path(record["directory"]) / "stdout.log"
    lines = log.read_text(errors="replace").splitlines() if log.is_file() else []
    errors = [l for l in lines if re.match(r"^[\w.]+(Error|Exception): ", l)]
    return {
        "query": event.get("query", record["selected"][0]),
        "iteration": event.get("iteration"),
        "timed_out": record["timed_out"],
        "exit_code": record["exit_code"],
        "message": errors[-1][:400] if errors else None,
    }


def spans(queries):
    runs, start = [], None
    for q in queries + [None]:
        if start is None:
            start = prev = q
        elif q != prev + 1:
            runs.append(f"Q{start}" if start == prev else f"Q{start}–Q{prev}")
            start = prev = q
        else:
            prev = q
    return ", ".join(runs)


def fmt(value, digits=3):
    return "—" if value is None else f"{value:.{digits}f}"


def ratio(ours, theirs):
    return "—" if ours is None or not theirs else f"{ours / theirs:.2f}×"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--campaign", help="YYYYMMDD; default: run directory suffix")
    parser.add_argument("--archives", type=Path)
    parser.add_argument(
        "--note", help="Markdown paragraph placed under the campaign heading"
    )
    args = parser.parse_args()
    runs = args.run_dir.resolve()
    if args.campaign is None:
        match = re.search(r"(\d{8})$", runs.name)
        if not match:
            raise SystemExit(
                "Pass --campaign; the run directory has no YYYYMMDD suffix"
            )
        args.campaign = match[1]
    archives = (args.archives or runs / "archives").resolve()
    found = cells(runs)
    if not found:
        raise SystemExit(f"No sf*-* cells with summary.json in {runs}")
    manifest_path = STUDY / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    shared = json.loads((ROOT / "manifest.json").read_text())
    london_best, london_sums, london_queries = london()

    entries, best, iteration_rows, query_rows = [], {}, [], []
    for sf, profile, cell in found:
        summary = json.loads((cell / "summary.json").read_text())
        plan = json.loads((cell / "plan.json").read_text())
        published = f"{args.campaign}-{cell.name}"
        out = RESULTS / published
        out.mkdir(parents=True, exist_ok=True)
        for name in RECORDS:
            if (cell / name).is_file():
                if name.endswith(".json"):
                    value = json.loads((cell / name).read_text())
                    if name == "provenance.json" and "ec2" in value:
                        value["ec2"] = {k: value["ec2"].get(k) for k in EC2_PUBLIC}
                    write_json(out / name, value)
                else:
                    shutil.copy2(cell / name, out / name)
        record = archive(runs, cell, archives)
        write_json(out / "archive.json", record)
        chosen = summary["best_complete_iteration_sum_s"]
        best[sf, profile] = chosen
        selected = None
        for total in summary["iteration_totals"]:
            if total["sum_s"] is not None:
                if (
                    chosen is not None
                    and abs(total["sum_s"] - chosen) < 5e-7
                    and selected is None
                ):
                    selected = total["iteration"]
                iteration_rows.append(
                    [
                        sf,
                        profile,
                        total["iteration"],
                        total["queries"],
                        round(total["sum_s"], 6),
                    ]
                )
        for row in iteration_rows:
            if row[:2] == [sf, profile]:
                row.append(row[2] == selected)
        for row in summary["per_query"]:
            for i, seconds in enumerate(row["iterations_s"], 1):
                if seconds is not None:
                    query_rows.append(
                        [
                            sf,
                            profile,
                            i,
                            row["query"],
                            seconds,
                            i == selected,
                            summary["cpu_validated"],
                        ]
                    )
        partial = []
        if not summary["complete"]:
            for i in range(1, len(summary["iteration_totals"]) + 1):
                timed = {
                    r["query"]: r["iterations_s"][i - 1]
                    for r in summary["per_query"]
                    if r["iterations_s"][i - 1] is not None
                }
                if timed:
                    theirs = [london_queries.get((sf, profile, i, q)) for q in timed]
                    partial.append(
                        {
                            "iteration": i,
                            "queries": sorted(timed),
                            "sum_s": round(sum(timed.values()), 6),
                            "london_sum_s": (
                                None if None in theirs else round(sum(theirs), 6)
                            ),
                        }
                    )
        entries.append(
            {
                "directory": (RESULTS / published).relative_to(STUDY).as_posix(),
                "run_dir": str(cell),
                "scale_factor": sf,
                "profile": profile,
                "engine_commit": plan["engine_commit"],
                "config": Path(plan["config"]).name,
                "complete": summary["complete"],
                "cpu_validated": summary["cpu_validated"],
                "errors": summary["errors"],
                "best_complete_iteration_sum_s": chosen,
                "full_suite": summary["expected_queries"] == 22,
                "selected_iteration": selected,
                "archive": {k: record[k] for k in ("path", "bytes", "sha256")},
                "failure": None if summary["complete"] else failure(cell),
                "partial_iterations": partial,
            }
        )

    prefix = RESULTS / args.campaign
    with Path(f"{prefix}-summary.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["scale_factor", "cold_sum_s", "hot_sum_s", "pinned_sum_s"])
        for sf in sorted({c[0] for c in found}):
            writer.writerow(
                [sf] + [fmt(best.get((sf, p)), 6).replace("—", "") for p in PROFILES]
            )
    with Path(f"{prefix}-iteration-sums.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "scale_factor",
                "profile",
                "iteration",
                "queries",
                "sum_s",
                "selected_iteration",
            ]
        )
        writer.writerows(iteration_rows)
    with Path(f"{prefix}-per-query.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "scale_factor",
                "profile",
                "iteration",
                "query",
                "seconds",
                "selected_iteration",
                "cpu_validated",
            ]
        )
        writer.writerows(query_rows)

    engine = shared["engine"]["commit"]
    link = os.path.relpath(LONDON / "README.md", RESULTS)
    lines = [f"# Reproducing the London results ({args.campaign})", ""]
    if args.note:
        lines += [args.note, ""]
    lines += [
        f"Same guide configs, session SQL and process protocol as the "
        f"[London snapshot]({link}) (Sirius `{LONDON_COMMIT[:8]}`), run on Sirius "
        f"`{engine[:8]}` (`{engine}`) on a `g7e.8xlarge` in "
        f"`{json.loads((found[0][2] / 'provenance.json').read_text())['ec2']['region']}`. "
        "Each cell is the best complete iteration's Q1–Q22 sum in seconds, never a sum "
        "of mixed per-query minima. Ratio is this run divided by London; below 1.00× is "
        "faster. Runs of fewer than 22 queries get no London comparison.",
        "",
        f"| Scale factor | Profile | London `{LONDON_COMMIT[:8]}` (s) | "
        f"This run `{engine[:8]}` (s) | Ratio | Complete | CPU-validated | Run |",
        "| --- | --- | ---: | ---: | ---: | --- | --- | --- |",
    ]
    for entry in entries:
        sf, profile = entry["scale_factor"], entry["profile"]
        theirs = london_best.get((sf, profile)) if entry["full_suite"] else None
        lines.append(
            f"| SF{sf} | {profile} | {fmt(theirs, 6)} | "
            f"{fmt(entry['best_complete_iteration_sum_s'], 6)} | "
            f"{ratio(entry['best_complete_iteration_sum_s'], theirs)} | "
            f"{'yes' if entry['complete'] else 'no'} | "
            f"{'yes' if entry['cpu_validated'] else 'no'} | "
            f"[{Path(entry['directory']).name}]({Path(entry['directory']).name}/summary.json) |"
        )
    lines += [
        "",
        "All iteration sums, both iterations kept:",
        "",
        "| Scale factor | Profile | Iteration | London (s) | This run (s) | Ratio |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for sf, profile, iteration, queries, total, _selected in iteration_rows:
        theirs = london_sums.get((sf, profile, iteration)) if queries == 22 else None
        lines.append(
            f"| SF{sf} | {profile} | {iteration} | {fmt(theirs, 6)} | {fmt(total, 6)} | "
            f"{ratio(total, theirs)} |"
        )
    incomplete = [e for e in entries if not e["complete"]]
    if incomplete:
        lines += [
            "",
            "Incomplete cells. The runner stops a cell at its first failure; the partial sums "
            "cover only the queries that finished, compared with London's times for the same "
            "queries and iteration:",
            "",
            "| Scale factor | Profile | Iteration | Queries timed | London, same queries (s) "
            "| This run (s) | Ratio |",
            "| --- | --- | ---: | --- | ---: | ---: | ---: |",
        ]
        for entry in incomplete:
            for part in entry["partial_iterations"]:
                lines.append(
                    f"| SF{entry['scale_factor']} | {entry['profile']} | {part['iteration']} | "
                    f"{spans(part['queries'])} ({len(part['queries'])} of 22) | "
                    f"{fmt(part['london_sum_s'], 3)} | {fmt(part['sum_s'], 3)} | "
                    f"{ratio(part['sum_s'], part['london_sum_s'])} |"
                )
        lines += ["", "First failure in each incomplete cell:", ""]
        for entry in incomplete:
            cause = entry["failure"] or {}
            how = (
                "killed at the per-query timeout"
                if cause.get("timed_out")
                else f"worker exited {cause.get('exit_code')}"
            )
            text = (
                f"- SF{entry['scale_factor']} {entry['profile']}: Q{cause.get('query')}"
            )
            if cause.get("iteration"):
                text += f" iteration {cause['iteration']}"
            text += f", {how}."
            if cause.get("message"):
                text += f" `{cause['message']}`"
            lines.append(text)
    lines += [
        "",
        f"Files: [`{args.campaign}-summary.csv`]({args.campaign}-summary.csv), "
        f"[`{args.campaign}-iteration-sums.csv`]({args.campaign}-iteration-sums.csv) and "
        f"[`{args.campaign}-per-query.csv`]({args.campaign}-per-query.csv) use the London "
        "CSV columns. Each run directory holds its summary, plan, provenance, measurement "
        "records and `archive.json`, which names the raw archive (native logs, Quent "
        "traces, answers) kept outside Git with its size and SHA256.",
    ]
    (RESULTS / f"{args.campaign}.md").write_text(redact("\n".join(lines)) + "\n")

    kept = [
        r
        for r in manifest["results"]
        if not Path(r["directory"]).name.startswith(f"{args.campaign}-")
    ]
    manifest["results"] = kept + entries
    write_json(manifest_path, manifest)
    for entry in entries:
        print(
            f"{Path(entry['directory']).name}: complete={entry['complete']} "
            f"best={entry['best_complete_iteration_sum_s']} archive={entry['archive']['bytes']} B"
        )


if __name__ == "__main__":
    main()
