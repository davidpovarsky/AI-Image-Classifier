"""Memory and persistent cache TTL regressions with a controlled clock."""
from __future__ import annotations

import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from local_image_filter.cache.store import AnalysisCache
from local_image_filter.domain.models import FilterAction, FilterDecision

# The bounded comparison runner substitutes only the exact parent cache class.
CACHE_CLASS = AnalysisCache


class AnalysisCacheTTLTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / "analysis.sqlite3"
        self.now = 100
        self.clock = patch("local_image_filter.cache.store.time.time", lambda: self.now)
        self.clock.start()
        self.decision = FilterDecision(FilterAction.ALLOW, ("synthetic",))

    def tearDown(self):
        self.clock.stop()
        self.directory.cleanup()

    def cache(self, *, ttl=10, entries=4, namespace="one"):
        return CACHE_CLASS(
            True, entries, self.path, ttl, namespace=namespace,
            policy_fingerprint="policy", manifest_fingerprint="manifest",
        )

    def put(self, cache, key="same", generation=1):
        cache.put(key, {"generation": generation}, self.decision)

    def get_while_refreshing(self, reader, writer):
        def refresh():
            self.put(writer, generation=2)

        class RefreshBeforeDelete(sqlite3.Connection):
            def execute(self, sql, parameters=()):
                if sql.lstrip().startswith("DELETE FROM analysis_cache_v2"):
                    refresh()
                return super().execute(sql, parameters)

        with closing(sqlite3.connect(self.path, factory=RefreshBeforeDelete)) as connection:
            with patch.object(reader, "_connect", return_value=connection):
                return reader.get("same")

    def corrupt_response(self):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute(
                "UPDATE analysis_cache_v2 SET response_json=? WHERE cache_key=?",
                ("{broken", "one:same"),
            )

    def test_memory_hit_obeys_existing_inclusive_ttl_boundary(self):
        store = self.cache()
        self.put(store)
        self.now = 110
        self.assertIsNotNone(store.get("same"))
        self.now = 111
        self.assertIsNone(store.get("same"))
        self.assertEqual(store.stats()["memoryEntries"], 0)
        self.assertEqual(store.stats()["sqliteEntries"], 0)

    def test_sqlite_promotion_retains_original_creation_time(self):
        self.put(self.cache())
        self.now = 106
        reader = self.cache()
        self.assertIsNotNone(reader.get("same"))
        self.now = 111
        self.assertIsNone(reader.get("same"))

    def test_memory_access_does_not_extend_ttl(self):
        store = self.cache()
        self.put(store)
        for self.now in [101, 104, 107, 110]:
            self.assertIsNotNone(store.get("same"))
        self.now = 111
        self.assertIsNone(store.get("same"))

    def test_expired_memory_uses_fresh_value_from_another_writer(self):
        reader, writer = self.cache(), self.cache()
        self.put(reader)
        self.now = 109
        self.put(writer, generation=2)
        self.now = 111
        result = reader.get("same")
        self.assertIsNotNone(result)
        self.assertEqual(result.response, {"generation": 2})
        self.now = 119
        self.assertIsNotNone(reader.get("same"))
        self.now = 120
        self.assertIsNone(reader.get("same"))

    def test_expiration_cleanup_preserves_a_concurrent_refresh(self):
        writer = self.cache()
        self.put(writer)
        self.now = 111

        self.assertIsNone(self.get_while_refreshing(self.cache(), writer))
        refreshed = self.cache().get("same")
        self.assertIsNotNone(refreshed)
        self.assertEqual(refreshed.response, {"generation": 2})

    def test_invalid_cleanup_preserves_a_repair_in_the_same_second(self):
        writer = self.cache()
        self.put(writer)
        self.corrupt_response()

        self.assertIsNone(self.get_while_refreshing(self.cache(), writer))
        refreshed = self.cache().get("same")
        self.assertIsNotNone(refreshed)
        self.assertEqual(refreshed.response, {"generation": 2})

    def test_invalid_row_is_removed_when_it_has_not_changed(self):
        self.put(self.cache())
        self.corrupt_response()

        reader = self.cache()
        self.assertIsNone(reader.get("same"))
        self.assertEqual(reader.stats()["sqliteEntries"], 0)

    def test_zero_ttl_has_same_memory_and_sqlite_deadline(self):
        store = self.cache(ttl=0)
        self.put(store)
        self.assertIsNotNone(store.get("same"))
        self.assertIsNotNone(self.cache(ttl=0).get("same"))
        self.now = 101
        self.assertIsNone(store.get("same"))
        self.assertIsNone(self.cache(ttl=0).get("same"))

    def test_reducing_ttl_applies_to_remembered_entries(self):
        store = self.cache(ttl=60)
        self.put(store)
        self.now = 105
        store.ttl_seconds = 4
        self.assertIsNone(store.get("same"))

    def test_expiration_does_not_remove_other_fresh_entries(self):
        store = self.cache()
        self.put(store, "old")
        self.now = 108
        self.put(store, "fresh")
        self.now = 111
        self.assertIsNone(store.get("old"))
        self.assertIsNotNone(store.get("fresh"))
        self.assertEqual(store.stats()["memoryEntries"], 1)
        self.assertEqual(store.stats()["sqliteEntries"], 1)

    def test_lru_namespace_and_clear_behavior_is_preserved(self):
        store = self.cache(entries=2)
        other = self.cache(namespace="other")
        self.put(store, "a")
        self.put(store, "b")
        self.assertIsNotNone(store.get("a"))
        self.put(store, "c")
        self.assertEqual(list(store._memory), ["one:a", "one:c"])
        self.assertIsNotNone(store.get("b"))
        self.assertEqual(list(store._memory), ["one:c", "one:b"])
        self.put(other, "a", generation=7)
        self.assertEqual(other.get("a").response, {"generation": 7})
        self.assertEqual(store.clear(), 3)
        self.assertIsNone(store.get("a"))
        self.assertIsNotNone(other.get("a"))


if __name__ == "__main__":
    unittest.main()
