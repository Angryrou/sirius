# Copyright 2026, Sirius Contributors. SPDX-License-Identifier: Apache-2.0
"""CPU-only checks for pinned recipe selection and measurement boundaries."""

import contextlib
from datetime import datetime, timezone
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent  # bench/g7e-ee5c1d40
MANIFEST = json.loads((ROOT / "manifest.json").read_text())
spec = importlib.util.spec_from_file_location("guide_reproduction", HERE / "replay.py")
reproduction = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reproduction)


class Recipes(unittest.TestCase):
    def test_completed_worker_events_are_read_from_saved_journal(self):
        spec = importlib.util.spec_from_file_location(
            "guide_collect", HERE / "collect.py"
        )
        collector = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(collector)
        events = [
            {"event": "query_begin", "query": 1, "iteration": 1},
            {"event": "query_end", "query": 1, "iteration": 1},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            worker = Path(tmp)
            self.assertEqual(collector.events(worker), [])
            (worker / "events.jsonl").write_text(
                "".join(json.dumps(event) + "\n" for event in events)
            )
            self.assertEqual(collector.events(worker), events)

    def test_sf3k_uses_sf10k_config_and_threads(self):
        cold, session = reproduction.recipe(3000, "cold")
        self.assertEqual(cold, reproduction.recipe(10000, "cold")[0])
        self.assertIn("threads = 24", session)
        self.assertIn("fallback = false", session)
        self.assertTrue(
            all(
                s["config"] == str(cold)
                for s in reproduction.plan(3000, "cold", [1, 2], 1)["steps"]
            )
        )

    def test_hot_changes_only_eviction(self):
        cold, _ = reproduction.recipe(3000, "cold")
        hot, _ = reproduction.recipe(3000, "hot")
        self.assertEqual(
            cold.read_bytes().replace(b"eviction: idle", b"eviction: lru"),
            hot.read_bytes(),
        )

    def test_small_presets_keep_implicit_engine_defaults(self):
        cold, session = reproduction.recipe(100, "cold")
        self.assertNotIn("threads =", session)
        self.assertNotIn("operator_params", cold.read_text())
        self.assertEqual(cold.name, "cpu-budget-cold.yaml")
        self.assertEqual(
            reproduction.recipe(100, "pinned")[0].read_bytes(),
            reproduction.recipe(100, "hot")[0].read_bytes(),
        )

    def test_cold_is_one_process_per_query_iteration(self):
        p = reproduction.plan(3000, "cold", [1, 3], 2)
        self.assertEqual(
            [(s["queries"], s["iterations"]) for s in p["steps"]],
            [([1], [1]), ([3], [1]), ([1], [2]), ([3], [2])],
        )
        self.assertEqual(p["worker_mode"], "isolated")
        self.assertIsNone(p["harness_profile"])

    def test_hot_is_one_process_per_query_with_paired_iterations(self):
        p = reproduction.plan(3000, "hot", [1, 3], 2)
        self.assertEqual(
            [(s["queries"], s["iterations"]) for s in p["steps"]],
            [([1], [1, 2]), ([3], [1, 2])],
        )
        self.assertEqual(p["worker_mode"], "grouped")
        self.assertFalse(p["warmup"])

    def test_incomplete_iteration_never_gets_full_suite_sum(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = reproduction.report(
                Path(tmp), [1, 2], 2, {(1, 1): 3, (2, 1): 4, (1, 2): 1}, [], []
            )
        self.assertEqual(s["iteration_totals"][0]["sum_s"], 7)
        self.assertIsNone(s["iteration_totals"][1]["sum_s"])
        self.assertEqual(s["iteration_totals"][1]["available_sum_s"], 1)
        self.assertEqual(s["best_complete_iteration_sum_s"], 7)
        self.assertFalse(s["cpu_validated"])
        self.assertFalse(s["complete"])

    def test_dry_run_does_not_create_output_or_require_engine(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "must-not-exist"
            result = subprocess.run(
                [
                    "bash",
                    str(ROOT / "scripts/replay.sh"),
                    "--sf",
                    "3000",
                    "--profile",
                    "hot",
                    "--source-dir",
                    "/nonexistent-engine",
                    "--input",
                    "s3://unused/data/",
                    "--output",
                    str(output),
                    "--dry-run",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            p = json.loads(result.stdout)
            self.assertEqual(len(p["steps"]), 22)
            self.assertFalse(output.exists())

    def test_zero_iterations_are_rejected(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            reproduction.main(
                [
                    "--sf",
                    "3000",
                    "--profile",
                    "hot",
                    "--source-dir",
                    "/unused",
                    "--input",
                    "s3://unused/data/",
                    "--iterations",
                    "0",
                    "--dry-run",
                ]
            )

    def test_own_entrypoint_targets_the_manifest_engine(self):
        plan = json.loads(
            subprocess.check_output(
                [
                    "bash",
                    str(ROOT / "scripts/replay.sh"),
                    "--sf",
                    "3000",
                    "--profile",
                    "hot",
                    "--source-dir",
                    "/unused-engine",
                    "--input",
                    "s3://unused/data/",
                    "--dry-run",
                ],
                text=True,
            )
        )
        self.assertEqual(plan["engine_commit"], MANIFEST["engine"]["commit"])
        self.assertEqual(Path(plan["config"]).parent, ROOT / "config")
        self.assertEqual(Path(plan["config"]).name, "balanced-hot.yaml")
        self.assertEqual(len(plan["steps"]), 22)
        self.assertTrue(all(s["config"] == plan["config"] for s in plan["steps"]))

    def test_custom_config_override_is_rejected(self):
        command = [
            "bash",
            str(ROOT / "scripts/replay.sh"),
            "--sf",
            "3000",
            "--profile",
            "cold",
            "--source-dir",
            "/unused-engine",
            "--input",
            "s3://unused/data/",
            "--config",
            "/unused-custom.yaml",
            "--dry-run",
        ]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("unrecognized arguments: --config", result.stderr)

    def test_gpu_evidence_uses_each_iteration_window(self):
        from collect import gpu_evidence

        epoch = int(datetime(2026, 11, 23, tzinfo=timezone.utc).timestamp() * 1e9)
        journal = [
            {
                "event": event,
                "phase": "measurement",
                "query": 1,
                "iteration": i,
                "wall_ns": epoch + ms * 1_000_000,
            }
            for i, start in [(1, 0), (2, 20)]
            for event, ms in [("query_begin", start), ("query_end", start + 10)]
        ]
        with tempfile.TemporaryDirectory() as tmp:
            worker = Path(tmp)
            log = worker / "benchmark/tpch_run/log_dir/native.log"
            log.parent.mkdir(parents=True)
            lines = [
                f"[2026-11-23 00:00:00.{ms:03}] {text}\n"
                for ms, text in [
                    (1, "physical plan replaced with GPU operator"),
                    (9, "Transparent GPU execution: query completed"),
                    (21, "physical plan replaced with GPU operator"),
                    (29, "Transparent GPU execution: query completed"),
                ]
            ]
            log.write_text("".join(lines))
            self.assertTrue(gpu_evidence(worker, 1, 1, journal)["correct"])
            self.assertTrue(gpu_evidence(worker, 1, 2, journal)["correct"])
            log.write_text("".join(lines[:2]))
            self.assertFalse(gpu_evidence(worker, 1, 2, journal)["correct"])

    def test_pin_fallback_detects_current_main_message(self):
        sys.path.insert(0, str(HERE.parents[2] / "test/performance"))
        from collect import pinned_evidence

        epoch = int(datetime(2026, 12, 8, tzinfo=timezone.utc).timestamp() * 1e9)
        journal = [
            {
                "event": "pin_begin",
                "sql": "CALL pin_table(tier='host', name='lineitem')",
            },
            {"event": "pin_end"},
            {"event": "query_begin", "iteration": 1, "wall_ns": epoch},
            {"event": "query_end", "iteration": 1, "wall_ns": epoch + 10_000_000},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            worker = Path(tmp)
            log = worker / "benchmark/tpch_run/log_dir/native.log"
            log.parent.mkdir(parents=True)
            served = (
                "[2026-12-08 00:00:00.002] [info] [sirius_scan_manager] "
                "assigned pinned entry 'lineitem' to operator '3'\n"
            )
            log.write_text(served)
            self.assertTrue(pinned_evidence(worker, 6, journal, 1)["correct"])
            log.write_text(
                served + "[2026-12-08 00:00:00.005] [error] [sirius_scan_manager] "
                "pinned entry 'lineitem' cannot serve operator '4', trying the next\n"
            )
            self.assertFalse(pinned_evidence(worker, 6, journal, 1)["correct"])

    def test_ktls_requires_new_connections_and_no_fallback(self):
        from ktls_guard import validate

        before = {"module_loaded": True, "counters": {"TlsTxSw": 100, "TlsRxSw": 100}}
        after = {"module_loaded": True, "counters": {"TlsTxSw": 101, "TlsRxSw": 101}}
        with tempfile.TemporaryDirectory() as tmp:
            worker = Path(tmp)
            log = worker / "benchmark/run/log_dir/native.log"
            log.parent.mkdir(parents=True)
            log.write_text("native connection\n")
            self.assertFalse(validate(worker, before, before)["correct"])
            self.assertTrue(validate(worker, before, after)["correct"])
            log.write_text("kTLS not engaged\n")
            self.assertFalse(validate(worker, before, after)["correct"])

    def test_interrupt_cleans_up_the_real_child_process(self):
        import supervisor

        children = []
        real_popen = subprocess.Popen

        def launch(*args, **kwargs):
            process = real_popen(*args, **kwargs)
            children.append(process)
            return process

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            engine = root / "engine"
            engine.mkdir()
            (root / "session.sql").write_text("SET enable_duckdb_fallback=false;\n")
            worker = root / "fake.py"
            worker.write_text("import time; time.sleep(30)\n")
            with patch.multiple(
                supervisor,
                ROOT=root,
                ENGINE=engine,
                REGION="eu-west-2",
                INPUT="s3://unused/data/",
                WORKER=worker,
            ), patch.object(supervisor, "storage_for", return_value={}), patch.object(
                supervisor, "tls_snapshot", return_value={}
            ), patch.object(
                supervisor.os, "sync"
            ), patch.object(
                subprocess, "check_output", return_value=""
            ), patch.object(
                subprocess, "run"
            ), patch.object(
                subprocess, "Popen", side_effect=launch
            ), patch.object(
                supervisor.queue.Queue, "get", side_effect=KeyboardInterrupt
            ):
                with self.assertRaises(KeyboardInterrupt):
                    supervisor.run_worker(
                        3000, "hot", [1], ROOT / "config/balanced-hot.yaml"
                    )
            self.assertEqual(len(children), 1)
            self.assertIsNotNone(children[0].poll())


class Manifest(unittest.TestCase):
    """manifest.json is the pinned description of this setup; keep it true."""

    def test_folder_name_matches_engine_pin(self):
        self.assertEqual(ROOT.name, f"g7e-{MANIFEST['engine']['commit'][:8]}")
        self.assertEqual(reproduction.PIN, MANIFEST["engine"]["commit"])

    def test_config_hashes_match_and_cover_every_yaml(self):
        on_disk = {f"config/{p.name}" for p in (ROOT / "config").glob("*.yaml")}
        self.assertEqual(set(MANIFEST["configs"]), on_disk)
        for path, digest in MANIFEST["configs"].items():
            self.assertEqual(
                hashlib.sha256((ROOT / path).read_bytes()).hexdigest(), digest, path
            )

    def test_recipes_match_the_runner(self):
        for sf, profiles in MANIFEST["recipes"].items():
            for profile, path in profiles.items():
                config, session = reproduction.recipe(int(sf), profile)
                self.assertEqual(config, ROOT / path, (sf, profile))
                self.assertIn(MANIFEST["session_sql"]["all"], session)
                self.assertEqual(
                    MANIFEST["session_sql"]["sf1000_and_above"] in session,
                    int(sf) >= 1000,
                )

    def test_worker_reads_the_manifest_harness(self):
        import worker

        self.assertEqual(worker.HARNESS, MANIFEST["engine"]["harness"])


if __name__ == "__main__":
    unittest.main()
