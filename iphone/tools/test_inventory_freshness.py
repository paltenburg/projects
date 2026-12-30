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
    def test_partial_coverage_reason(self):
        reasons = ["unique_count_below_total"]
        data = dict(incomplete_queries=["text"], successful_pages=18,
                    query_diagnostics=[dict(incomplete=True, incomplete_reasons=reasons)])
        self.assertIn("minder unieke advertenties", sync.coverage_label(data, "now"))
        reasons.append("query_page_limit")
        self.assertIn("paginagrens", sync.coverage_label(data, "now"))
        data["finalized"] = False
        self.assertIn("verwerking niet afgerond", sync.coverage_label(data, "now"))

    def test_partition(self):
        queries = sum(mp.query_groups().values(), [])
        self.assertCountEqual(queries, list(mp.FACET_QUERIES) + mp.TEXT_QUERIES)
        self.assertEqual(len(set(queries)), len(queries))

    def test_grouped_search(self):
        for group, queries in mp.query_groups().items():
            with tempfile.TemporaryDirectory() as tmp, patch.dict(mp.FACET_QUERIES), patch.dict(mp.STORAGE_IDS):
                report = Path(tmp) / 'data.json'
                args = ["scan", "--full", "--group", group, "--output", str(report)]
                with patch("sys.argv", args), patch.object(mp, "existing", return_value={}), \
                     patch.object(mp, "discover_facets", return_value=(mp.MODEL_IDS, dict(mp.STORAGE_IDS))), \
                     patch.object(mp.time, "sleep"), patch.object(mp, "search", return_value={"listings": [], "totalResultCount": 0}):
                    mp.main()
                data = json.loads(report.read_text())
                self.assertEqual(data["group"], group)
                self.assertCountEqual([d["query"] for d in data["query_diagnostics"]], queries)
                self.assertEqual(data["incomplete_queries"], [])
                page = sync.SITE.read_text()
                result = sync.merge(page, [], coverage=data)[0]
                self.assertIn(f'id="search-coverage-{group}">'+sync.GROUPS[group]+' · Geplande', transfer(page, result, page))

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
