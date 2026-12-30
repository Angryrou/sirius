# Copyright 2026, Sirius Contributors. SPDX-License-Identifier: Apache-2.0
"""CPU-only checks of the samples, the YAML and SQL made from them, and the driver's
handling of failed passes."""
from collections import Counter
from contextlib import redirect_stdout
import csv
import hashlib
from io import StringIO
from itertools import combinations, product
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

import yaml

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import analyze_v2  # noqa: E402
import analyze_v3  # noqa: E402
import run  # noqa: E402
from cells import CELLS  # noqa: E402
from lhs_v2 import FOLLOW_UPS, SAMPLING  # noqa: E402
from lhs_v3 import MENUS, PICKED  # noqa: E402
from settings import ROOT  # noqa: E402

SAMPLES = ROOT / "samples"


class Samples(unittest.TestCase):
    def test_files_match_the_sampler(self):
        with tempfile.TemporaryDirectory() as folder:
            subprocess.run(
                [sys.executable, str(HERE / "sampler.py"), "--output", folder],
                check=True,
                stdout=subprocess.DEVNULL,
            )
            written = sorted(p.relative_to(folder) for p in Path(folder).rglob("*.csv"))
            kept = sorted(
                p.relative_to(SAMPLES)
                for p in (SAMPLES).rglob("*.csv")
                if p.name != "picks.csv"  # analyze_v3.py writes these from the results
            )
            self.assertEqual(written, kept)
            for path in kept:
                self.assertEqual(
                    (SAMPLES / path).read_text(),
                    (Path(folder) / path).read_text(),
                    path,
                )

    def test_every_bucket_and_pair_of_buckets_is_used(self):
        for name, cell in CELLS.items():
            if cell.follow_up:
                continue
            rows = [r for r in run.read(name, "sessions.csv") if r["run"][0] == "s"]
            self.assertEqual(len(rows), cell.samples)
            for setting, buckets in cell.session.items():
                counts = Counter(r[setting] for r in rows)
                self.assertEqual(
                    counts, {str(b): cell.samples // len(buckets) for b in buckets}
                )
            for a, b in combinations(cell.session, 2):
                pairs = {(r[a], r[b]) for r in rows}
                self.assertEqual(
                    len(pairs),
                    len(cell.session[a]) * len(cell.session[b]),
                    (name, a, b),
                )

    def test_a_follow_up_changes_only_the_settings_it_names(self):
        for name, (runs, _) in FOLLOW_UPS.items():
            published = run.read(name.rsplit("/", 1)[0] + "/sampling", "sessions.csv")[
                0
            ]
            for row in run.read(name, "sessions.csv"):
                changes = runs[row.pop("run")]
                for key, value in row.items():
                    self.assertEqual(value, str(changes.get(key, published[key])))

    def test_every_run_meets_every_query_once(self):
        for name in CELLS:
            sessions = [r["run"] for r in run.read(name, "sessions.csv")]
            pairs = run.order(name, sessions, sessions, list(range(1, 23)))
            self.assertEqual(len(pairs), len(set(pairs)))
            self.assertEqual(len(pairs), 22 * len(sessions))


class Menus(unittest.TestCase):
    def test_every_session_tries_the_same_sql(self):
        for name in [f"lhs-v3/{scale}/sampling" for scale in MENUS]:
            sql = [r["sql"] for r in run.read(name, "sql.csv")]
            for session in run.read(name, "sessions.csv"):
                scored = Counter(
                    r["sql"]
                    for r in run.read(name, "schedule.csv")
                    if r["run"] == session["run"] and r["role"] == "score"
                )
                # The session's own SQL runs twice, to show the noise.
                self.assertEqual(scored, {q: 1 + (q == "q00") for q in sql})

    def test_effects_are_net_of_the_session_and_the_other_settings(self):
        rows = list(product(("s1", "s2"), ("a", "b"), ("x", "y")))
        sql = {f"{a}{x}": {"one": a, "two": x} for a, x in product("ab", "xy")}
        cost = {"s2": 2.0, "b": 0.5, "y": 1.5}
        passes = [
            {
                "run": s,
                "sql": a + x,
                "query": q,
                "seconds": 10 * cost.get(s, 1) * cost.get(a, 1) * cost.get(x, 1),
            }
            for q in range(1, 23)
            for s, a, x in rows
            if q != 21 or a + x in ("ax", "by")  # too few to tell the settings apart
        ]
        found = analyze_v3.effects(passes, sql, [("one", "b"), ("two", "y")])
        self.assertAlmostEqual(math.exp(found[1]["one", "b"][0]), 0.5)
        self.assertAlmostEqual(math.exp(found[1]["two", "y"][0]), 1.5)
        self.assertEqual(found[21], {})

    def test_no_query_skips_the_sessions_own_sql(self):
        for name in [f"lhs-v3/{scale}/sampling" for scale in MENUS]:
            own = next(r for r in run.read(name, "sql.csv") if r["sql"] == "q00")
            for query in range(1, 23):
                self.assertTrue(CELLS[name].runs(query, own))

    def test_picks_run_with_their_own_sql(self):
        for name in [f"lhs-v3/{scale}/confirm" for scale in PICKED]:
            sql = {r.pop("sql"): r for r in run.read(name, "sql.csv")}
            picks = run.read(name, "picks.csv")
            for row in run.read(name, "schedule.csv"):
                mine = {k: str(v[0]) for k, v in CELLS[name].sql.items()}
                for p in picks:
                    if (p["pick"], p["query"]) == (row["run"], row["query"]):
                        mine = {k: p[k] for k in mine}
                self.assertEqual(sql[row["sql"]], mine)


class Spill(unittest.TestCase):
    def test_only_files_of_this_process_are_removed(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(
            run, "SPILL", folder
        ):
            old, new = (Path(folder) / f"batch_{n}.cucascade" for n in ("old", "new"))
            other = Path(folder) / "other.txt"
            for path, when in ((old, 100), (new, 300), (other, 300)):
                path.touch()
                os.utime(path, (when, when))
            run.clear_spill(200)
            self.assertEqual(set(Path(folder).iterdir()), {old, other})


class Settings(unittest.TestCase):
    def control(self, name):
        rows = run.read(name, "sessions.csv")
        doc = yaml.safe_load(run.config(CELLS[name], rows[0]))["sirius"]
        published = yaml.safe_load(CELLS[name].base_yaml.read_text())["sirius"]
        return doc, published

    def test_sf1000_control_is_the_published_yaml(self):
        doc, published = self.control("lhs-v2/sf1000-hot/sampling")
        self.assertEqual(
            doc.pop("operator_params"),
            {
                "scan_task_batch_size": 2421926461,
                "concat_batch_bytes": 2421926461,
                "use_hw_decompression": False,
                "enable_late_dimension_join": False,
            },
        )
        self.assertEqual(doc["executor"]["scan_manager"].pop("max_readahead_scans"), 8)
        host = doc["memory"]["host"]
        self.assertEqual((host.pop("block_size"), host.pop("pool_size")), ("1Mi", 128))
        self.assertEqual(doc, published)

    def test_larger_controls_are_the_published_yaml(self):
        for name in ("lhs-v2/sf3000-hot/sampling", "lhs-v2/sf10000-hot/sampling"):
            doc, published = self.control(name)
            if "sf10000" in name:  # sampled from the engine's default
                self.assertEqual(
                    doc["compression"].pop("spill_min_batch_bytes"), "64Mi"
                )
            self.assertEqual(doc, published)

    def test_published_sql_uses_the_derived_sizes(self):
        self.assertEqual(
            run.statements(run.read("lhs-v2/sf1000-hot/sampling", "sql.csv")[0])[1:],
            [
                "SET hash_partition_bytes = 2421926461",
                "SET max_build_hash_table_bytes = 19375411688",
                "SET max_build_probe_resident_bytes = 19375411688",
            ],
        )

    def test_startup_memory_does_not_follow_the_block_size(self):
        for name in ("lhs-v2/sf3000-hot/sampling", "lhs-v2/sf10000-hot/sampling"):
            for row in run.read(name, "sessions.csv"):
                doc = yaml.safe_load(run.config(CELLS[name], row))["sirius"]
                host = doc["memory"]["host"]
                block = int(host["block_size"].removesuffix("Mi"))
                pinned = block * host["pool_size"] * host["initial_number_pools"]
                self.assertEqual(f"{pinned // 1024}Gi", host["capacity_bytes"])

    def test_every_query_has_a_time_limit(self):
        for cell in CELLS.values():
            allowed = run.limits(cell)
            for query in range(1, 23):
                self.assertGreaterEqual(allowed[query, "fill"], 60)
                self.assertGreaterEqual(allowed[query, "score"], 60)


class Analyses(unittest.TestCase):
    """The published tables and figures are what the analyses make of the passes."""

    def rebuild(self, module, version, analyze):
        with tempfile.TemporaryDirectory() as folder:
            kept, made = ROOT / f"results/ktls-{version}", Path(folder)
            shutil.copytree(kept, made, dirs_exist_ok=True)
            before = {p: p.stat().st_mtime_ns for p in made.rglob("*.*")}
            where = lambda name: made / name.split("/")[1]  # noqa: E731
            with mock.patch.object(module, "results", where), redirect_stdout(
                StringIO()
            ):
                analyze(made)
            written = [p for p in before if p.stat().st_mtime_ns != before[p]]
            for path in written:
                same = (kept / path.relative_to(made)).read_bytes()
                self.assertEqual(path.read_bytes(), same, path.name)
            self.assertEqual(len(before), len(list(made.rglob("*.*"))))
            return len(written)

    def test_lhs_v2(self):
        def analyze(made):
            for scale in SAMPLING:
                analyze_v2.analyze(scale)

        self.assertEqual(self.rebuild(analyze_v2, "lhs-v2", analyze), 16)

    def test_lhs_v3(self):
        def analyze(made):
            for scale in MENUS:
                with mock.patch.object(sys, "argv", ["", "--scale", scale]):
                    analyze_v3.main()
            with mock.patch.object(analyze_v3, "OUT", made):
                analyze_v3.figure()

        self.assertEqual(self.rebuild(analyze_v3, "lhs-v3", analyze), 7)


class Published(unittest.TestCase):
    """results/ktls-lhs-v2 agrees with itself and with the confirmation cells."""

    folder = ROOT / "results/ktls-lhs-v2"

    def rows(self, name):
        with (self.folder / name).open() as stream:
            return list(csv.DictReader(stream))

    def test_sums_match_the_queries(self):
        sums, key = Counter(), ("scale_factor", "configuration", "run", "iteration")
        for row in self.rows("per-query.csv"):
            sums[tuple(row[k] for k in key)] += float(row["seconds"])
        passes = self.rows("iteration-sums.csv")
        self.assertEqual(len(passes), len(sums))
        for row in passes:
            total = sums[tuple(row[k] for k in key)]
            self.assertAlmostEqual(float(row["sum_s"]), total, 4)
        table = (self.folder / "README.md").read_text()
        for row in self.rows("summary.csv"):
            hot, london = float(row["hot_sum_s"]), float(row["december_16_hot_sum_s"])
            cells = f"{hot:,.3f} | {london:,.3f} | {(hot / london - 1) * 100:.2f}% |"
            self.assertIn(cells, table)

    def test_configs_are_the_confirmed_ones(self):
        for row in json.loads((self.folder / "manifest.json").read_text())["selected"]:
            for file, digest in (
                (row["configuration"], row["config_sha256"]),
                (row["session_sql"], row["session_sha256"]),
            ):
                data = (self.folder / file).read_bytes()
                self.assertEqual(hashlib.sha256(data).hexdigest(), digest)
            name = f"lhs-v2/sf{row['scale_factor']}-hot/confirm"
            candidate = run.read(name, "sessions.csv")[1]
            self.assertEqual(
                yaml.safe_load(run.config(CELLS[name], candidate)),
                yaml.safe_load((self.folder / row["configuration"]).read_text()),
            )


class FakeRunner:
    """Stands in for core/supervisor.py: fails the passes named in `bad`."""

    def __init__(self, bad):
        self.bad, self.calls = set(bad), []

    def run_worker(self, sf, kind, selected, config, **options):
        sql = [s[0].split("'")[1] for s in options["pass_sql"]]
        self.calls.append(sql)
        stop = next((i for i, s in enumerate(sql) if s in self.bad), len(sql))
        folder = options["output_root"]
        folder.mkdir(parents=True)
        (folder / "good.json").write_text(json.dumps(stop))
        return {"directory": str(folder), "timed_out": stop < len(sql)}


class FailedPasses(unittest.TestCase):
    def drive(self, bad):
        passes = [{"pass": "1", "role": "fill", "sql": "a"}]
        passes += [{"pass": "2", "role": "warm", "sql": "b"}]
        passes += [
            {"pass": str(i), "role": "score", "sql": s} for i, s in enumerate("cde", 3)
        ]
        good = lambda w: json.loads((w / "good.json").read_text())  # noqa: E731
        collect = types.SimpleNamespace(
            events=lambda w: [
                {"event": "query_end", "iteration": i + 1, "rows": 1}
                for i in range(good(w))
            ],
            timings=lambda w: {(9, i + 1): 1.0 for i in range(good(w))},
            verify_config=lambda w, c: True,
            gpu_evidence=lambda w, q, i, j: {"correct": True},
            answer=lambda w, e, q, i: w / "none",
        )
        rows, runner = [], FakeRunner(bad)
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(
            sys.modules, collect=collect
        ), mock.patch.object(run, "wait_for_gpu"), mock.patch.object(
            run, "statements", lambda s: [f"SET x = '{s}'"]
        ):
            args = types.SimpleNamespace(output=Path(folder))
            names = {s: s for s in "abcde"}
            allowed = {(9, role): 60 for role in ("fill", "warm", "score")}
            sample = 1000, "s01", 9, Path("y"), passes, names
            run.run_query(runner, args, *sample, allowed, rows.append)
        return runner.calls, [(r["sql"], r["status"]) for r in rows]

    def test_no_failure_uses_one_process(self):
        calls, rows = self.drive([])
        self.assertEqual(calls, [list("abcde")])
        self.assertEqual(rows, [(s, "ok") for s in "abcde"])

    def test_the_rest_runs_in_a_new_process(self):
        calls, rows = self.drive(["d"])
        self.assertEqual(calls, [list("abcde"), list("abe")])
        self.assertIn(("d", "timeout"), rows)
        self.assertEqual(rows[-1], ("e", "ok"))

    def test_a_configuration_that_never_runs_still_ends(self):
        calls, rows = self.drive(["a"])
        self.assertEqual(len(calls), 3)
        self.assertEqual(
            [r for r in rows if r[1] == "not-reached"],
            [(s, "not-reached") for s in "cde"],
        )


if __name__ == "__main__":
    unittest.main()
