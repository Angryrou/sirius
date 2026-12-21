# Copyright 2026, Sirius Contributors. SPDX-License-Identifier: Apache-2.0
"""CPU-only checks of the November 23 configs campaign: recipes, configs and its manifest."""

import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
MANIFEST = json.loads((HERE / "manifest.json").read_text())
sys.path.insert(0, str(HERE.parents[1] / "core"))  # replay.py imports its neighbours
spec = importlib.util.spec_from_file_location(
    "guide_reproduction", HERE.parents[1] / "core/replay.py"
)
reproduction = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reproduction)
study = reproduction.load_study(HERE)


class Recipes(unittest.TestCase):
    def test_sf3k_uses_sf10k_config_and_threads(self):
        cold, session = study.recipe(3000, "cold")
        self.assertEqual(cold, study.recipe(10000, "cold")[0])
        self.assertIn("threads = 24", session)
        self.assertIn("fallback = false", session)
        self.assertTrue(
            all(
                s["config"] == str(cold)
                for s in reproduction.plan(study, 3000, "cold", [1, 2], 1)["steps"]
            )
        )

    def test_hot_changes_only_eviction(self):
        cold, _ = study.recipe(3000, "cold")
        hot, _ = study.recipe(3000, "hot")
        self.assertEqual(
            cold.read_bytes().replace(b"eviction: idle", b"eviction: lru"),
            hot.read_bytes(),
        )

    def test_small_presets_keep_implicit_engine_defaults(self):
        cold, session = study.recipe(100, "cold")
        self.assertNotIn("threads =", session)
        self.assertNotIn("operator_params", cold.read_text())
        self.assertEqual(cold.name, "cpu-budget-cold.yaml")
        self.assertEqual(
            study.recipe(100, "pinned")[0].read_bytes(),
            study.recipe(100, "hot")[0].read_bytes(),
        )

    def test_default_iterations_match_london(self):
        for sf in (100, 300, 1000, 3000, 10000):
            for profile in ("cold", "hot", "pinned"):
                expected = 1 if (sf, profile) == (3000, "cold") else 2
                self.assertEqual(study.default_iterations(sf, profile), expected)


class Overlay(unittest.TestCase):
    """The study's YAMLs are the guide's plus one line; the guide copies stay identical."""

    def test_guide_copies_are_byte_identical(self):
        guide = HERE.parents[2] / "g7e/results/guide-ktls-20261123/configs"
        copies = sorted((HERE / "config/guide").glob("*.yaml"))
        self.assertEqual(len(copies), 4)
        for copy in copies:
            self.assertEqual(
                copy.read_bytes(), (guide / copy.name).read_bytes(), copy.name
            )

    def test_each_config_adds_only_the_file_cache_line(self):
        overlay = MANIFEST["overlay"]
        line = f"      {overlay['key'].rsplit('.', 1)[1]}: {str(overlay['value']).lower()}\n"
        for guide in sorted((HERE / "config/guide").glob("*.yaml")):
            config = HERE / "config" / guide.name
            self.assertEqual(
                config.read_text(),
                guide.read_text().replace(
                    "    scan_manager:\n", "    scan_manager:\n" + line
                ),
                guide.name,
            )

    def test_cache_off_control_runs_the_guide_yaml(self):
        control = reproduction.load_study(HERE / "controls/cache_off")
        config, session = control.recipe(1000, "hot")
        self.assertEqual(config, HERE / "config/guide/cpu-budget-hot.yaml")
        self.assertEqual(session, study.recipe(1000, "hot")[1])
        with self.assertRaises(ValueError):
            control.recipe(1000, "cold")


class Manifest(unittest.TestCase):
    """manifest.json describes this study's recipes and results; keep it true."""

    def test_config_hashes_match_and_cover_every_yaml(self):
        on_disk = {
            str(p.relative_to(HERE))
            for p in [
                *(HERE / "config").glob("*.yaml"),
                *(HERE / "config/guide").glob("*.yaml"),
            ]
        }
        self.assertEqual(set(MANIFEST["configs"]), on_disk)
        for path, digest in MANIFEST["configs"].items():
            self.assertEqual(
                hashlib.sha256((HERE / path).read_bytes()).hexdigest(), digest, path
            )

    def test_recipes_match_the_study(self):
        for sf, profiles in MANIFEST["recipes"].items():
            for profile, path in profiles.items():
                config, session = study.recipe(int(sf), profile)
                self.assertEqual(config, HERE / path, (sf, profile))
                self.assertIn(MANIFEST["session_sql"]["all"], session)
                self.assertEqual(
                    MANIFEST["session_sql"]["sf1000_and_above"] in session,
                    int(sf) >= 1000,
                )

    def test_published_results_exist(self):
        for result in MANIFEST["results"]:
            self.assertTrue((HERE / result["directory"] / "summary.json").is_file())


if __name__ == "__main__":
    unittest.main()
