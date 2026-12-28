import datetime
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import marktplaats_search as mp
import recheck_listings as links
import sync_listings as sync
from publish_inventory import transfer
from test_sync_listings import candidate, NOW, BASE


class FreshnessTests(unittest.TestCase):
    def test_partition(self):
        queries = sum(mp.query_groups().values(), [])
        self.assertCountEqual(queries, list(mp.FACET_QUERIES) + mp.TEXT_QUERIES)
        self.assertEqual(len(set(queries)), len(queries))

    def test_seen_again_and_partial(self):
        base = '<span id="search-coverage-256">old</span>' + BASE + '[];'
        first = sync.merge(base, [candidate(1), candidate(2)], now=NOW)[0]
        later = NOW + datetime.timedelta(hours=24)
        data = dict(group="256", network_stopped=True, stop_reason="HTTP 403",
                    successful_pages=1, incomplete_queries=["text"])
        result = sync.merge(first, [candidate(1)], now=later, coverage=data)[0]
        merged = transfer(first, result, first, now=later)
        rows = sync.read_rows(merged)[2]
        self.assertEqual([x["lastSeen"] for x in rows], [later.timestamp(), NOW.timestamp()])
        self.assertIn("HTTP 403", merged)
        self.assertIn("old coverage", merged)

    def test_independent_links(self):
        base = '<span id="availability-update">old</span><span id="link-attempt">old</span>' + BASE + '[];'
        first = sync.merge(base, [candidate(1), candidate(2)], now=NOW)[0]
        confirmed = links.apply_results(first, {"m1": ("zichtbaar", "OK")}, NOW)[0]
        later = NOW + datetime.timedelta(hours=24)
        refreshed = links.apply_results(confirmed, {"m1": ("zichtbaar", "OK")}, later)[0]
        self.assertEqual(sync.read_rows(refreshed)[2][0]["availabilityCheck"]["epoch"], later.timestamp())
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "index.html"
            file.write_text(refreshed)
            with patch.object(links, "SITE", file), patch("sys.argv", ["check", "--apply"]), \
                 patch.object(links, "check", return_value=("onzeker", "HTTP 403", True)) as check:
                links.main()
                self.assertEqual(check.call_count, 1)
            merged = transfer(refreshed, file.read_text(), refreshed, now=later)
            self.assertIn("HTTP 403", merged)
            self.assertEqual(sync.read_rows(merged)[2][0]["status"], "zichtbaar")
            self.assertIn("lastAttempt", sync.read_rows(merged)[2][0])
        removed = links.apply_results(refreshed, {"m1": ("niet_beschikbaar", "HTTP 404")}, later)[0]
        self.assertEqual(sync.read_rows(removed)[2][0]["status"], "niet_beschikbaar")
