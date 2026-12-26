"""Offline-startup regression tests.

A fresh installation must be usable before any online data refresh succeeds.
All network attempts are forced to fail; the bundled baseline is the source of truth.
"""
import os
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import selector  # noqa: E402


class OfflineBaselineTests(unittest.TestCase):
    def test_domestic_mirror_is_first_and_total_sources_are_eleven(self):
        self.assertEqual(selector.DATA_URLS[0], "https://saveanna.org/data/swarm_triage.json")
        self.assertEqual(len(selector.DATA_URLS), 11)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="annaseed_offline_test_")
        self.addCleanup(self.tmp.cleanup)
        self.network = mock.patch.object(
            selector, "_fetch_url", side_effect=OSError("simulated offline")
        )
        self.network.start()
        self.addCleanup(self.network.stop)
        self.fetch = selector._fetch_url
        self.store = selector.DataStore(self.tmp.name)

    def test_fresh_install_loads_bundled_baseline_as_usable(self):
        self.assertGreater(len(self.store.rows), 25000)
        self.assertTrue(self.store.meta.get("ok"), self.store.meta)
        self.assertTrue(self.store.meta.get("stale"), self.store.meta)
        self.assertTrue(self.store.meta.get("warning"), self.store.meta)
        self.assertFalse(self.store.meta.get("error"), self.store.meta)
        self.assertEqual(self.store.meta.get("source"), "内置基线")

    def test_reload_with_missing_cache_does_not_invalidate_baseline(self):
        before = dict(self.store.meta)
        self.assertTrue(self.store.load())
        self.assertTrue(self.store.meta.get("ok"), self.store.meta)
        self.assertFalse(self.store.meta.get("error"), self.store.meta)
        self.assertEqual(self.store.meta.get("warning"), before.get("warning"))

    def test_refresh_uses_valid_mirror_when_first_source_fails(self):
        with open(os.path.join(HERE, "fixtures", "swarm_triage.sample.json"), "rb") as f:
            payload = f.read()

        def fetch(url, timeout=10):
            if "raw.githubusercontent.com" in url:
                raise OSError("primary blocked")
            return payload

        self.fetch.side_effect = fetch
        self.assertTrue(self.store.refresh())
        self.assertEqual(len(self.store.rows), 3194)
        self.assertNotIn("raw.githubusercontent.com", self.store.meta.get("source", ""))
        self.assertTrue(self.store.meta.get("ok"), self.store.meta)
        self.assertFalse(self.store.meta.get("stale"), self.store.meta)

    def test_app_startup_does_not_overwrite_usable_baseline(self):
        from app import App

        instance = App(data_dir=self.tmp.name, listen_port=0)
        try:
            snap = instance.snapshot()
            self.assertTrue(snap["data"].get("ok"), snap["data"])
            self.assertFalse(snap["data"].get("error"), snap["data"])
            self.assertGreater(snap["data"].get("count", 0), 25000)
        finally:
            instance.shutdown()

    def test_failed_refresh_preserves_usable_baseline_and_recommendations(self):
        self.assertTrue(self.store.refresh())
        self.assertGreater(len(self.store.rows), 25000)
        self.assertTrue(self.store.meta.get("ok"), self.store.meta)
        self.assertTrue(self.store.meta.get("stale"), self.store.meta)
        self.assertTrue(self.store.meta.get("warning"), self.store.meta)
        picks, used = selector.recommend(
            self.store.rows, 5.0, strategy="mixed-rescue", scope="critical"
        )
        self.assertTrue(picks)
        self.assertLessEqual(sum(p["size"] for p in picks), used + 0.001)
        self.assertTrue(all(1 <= p["seeders"] <= 2 for p in picks))


if __name__ == "__main__":
    unittest.main()
