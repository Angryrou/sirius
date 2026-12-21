# Copyright 2026, Sirius Contributors. SPDX-License-Identifier: Apache-2.0
"""CPU-only checks of the guide reproduction study: recipes, configs and its manifest."""

import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
MANIFEST = json.loads((HERE / "manifest.json").read_text())
LONDON = HERE.parents[2] / MANIFEST["reference"]
sys.path.insert(0, str(HERE.parent / "core"))  # replay.py imports its neighbours
spec = importlib.util.spec_from_file_location(
    "guide_reproduction", HERE.parent / "core/replay.py"
)
reproduction = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reproduction)
study = reproduction.load_study(HERE)


class Recipes(unittest.TestCase):
    def test_sf3k_uses_sf10k_config_and_session(self):
        cold, session = study.recipe(3000, "cold")
        self.assertEqual((cold, session), study.recipe(10000, "cold"))
        self.assertIn("threads = 24", session)
        self.assertIn("enable_duckdb_fallback = false", session)
        self.assertIn("enable_external_file_cache = false", session)

    def test_hot_changes_only_eviction(self):
        cold, _ = study.recipe(3000, "cold")
        hot, _ = study.recipe(3000, "hot")
        self.assertEqual(
            cold.read_bytes().replace(b"eviction: idle", b"eviction: lru"),
            hot.read_bytes(),
        )

    def test_pinned_runs_the_hot_recipe(self):
        self.assertEqual(study.recipe(1000, "pinned"), study.recipe(1000, "hot"))

    def test_default_iterations_match_london(self):
        for sf in (1000, 3000, 10000):
            for profile in ("cold", "hot", "pinned"):
                expected = 1 if (sf, profile) == (3000, "cold") else 2
                self.assertEqual(study.default_iterations(sf, profile), expected)


class London(unittest.TestCase):
    """The study's configs and session SQL are London's December 16 files, byte for byte."""

    def test_configs_are_londons(self):
        configs = sorted((HERE / "config").glob("*.yaml"))
        self.assertEqual(len(configs), 4)
        for config in configs:
            self.assertEqual(
                config.read_bytes(), (LONDON / "configs" / config.name).read_bytes()
            )
            guide = (
                HERE.parents[2] / MANIFEST["protocol_source"] / "configs" / config.name
            )
            self.assertEqual(config.read_bytes(), guide.read_bytes(), config.name)

    def test_session_sql_is_londons(self):
        sessions = sorted((HERE / "config/session").glob("*.sql"))
        self.assertEqual(len(sessions), 2)
        for session in sessions:
            self.assertEqual(
                session.read_bytes(), (LONDON / session.name).read_bytes(), session.name
            )


class Manifest(unittest.TestCase):
    """manifest.json describes this study's recipes and results; keep it true."""

    def test_hashes_match_and_cover_every_file(self):
        for key, folder, pattern in (
            ("configs", "config", "*.yaml"),
            ("session_sql", "config/session", "*.sql"),
        ):
            on_disk = {str(p.relative_to(HERE)) for p in (HERE / folder).glob(pattern)}
            self.assertEqual(set(MANIFEST[key]), on_disk)
            for path, digest in MANIFEST[key].items():
                self.assertEqual(
                    hashlib.sha256((HERE / path).read_bytes()).hexdigest(), digest, path
                )

    def test_recipes_match_the_study(self):
        for sf, profiles in MANIFEST["recipes"].items():
            for profile, path in profiles.items():
                config, _ = study.recipe(int(sf), profile)
                self.assertEqual(config, HERE / path, (sf, profile))

    def test_published_results_exist(self):
        for result in MANIFEST["results"]:
            self.assertTrue((HERE / result["directory"] / "summary.json").is_file())


if __name__ == "__main__":
    unittest.main()
