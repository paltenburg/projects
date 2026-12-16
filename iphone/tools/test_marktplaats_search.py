import json
import tempfile
import unittest
from urllib.parse import urlsplit, parse_qs
from urllib.error import HTTPError
from pathlib import Path
from unittest.mock import patch
import marktplaats_search as mp

def example():
    return {
        "itemId": "m1234567890", "title": "iPhone 15 Pro 256GB",
        "description": "Good condition", "categoryId": 1953, "reserved": False,
        "priceInfo": {"priceType": "FIXED", "priceCents": 45000},
        "extendedAttributes": [{"key":"storage","value":"256 GB"},
                               {"key":"type","value":"iPhone 15 Pro"}],
        "location": {"cityName": "Testplaats"},
        "vipUrl": "/v/telecommunicatie/mobiele-telefoons-apple-iphone/m1234567890-test"
    }

class Tests(unittest.TestCase):
    def test_browser_facet_request(self):
        query = next(iter(mp.FACET_QUERIES))
        params = parse_qs(urlsplit(mp.search_url(query, 30, 30)).query)
        self.assertEqual(params["l2CategoryIds[]"], ["1953"])
        self.assertNotIn("l2CategoryId", params)
        self.assertNotIn("query", params)
        self.assertEqual(params["sortBy"], ["SORT_INDEX"])
        with self.assertRaises(ValueError):
            mp.search_url(query, 0, 100)
        self.assertEqual(params["attributesById[]"], [str(v) for v in mp.FACET_QUERIES[query]])
        self.assertEqual(params["attributeRanges[]"], ["PriceCents:null:69999"])
        self.assertEqual(params["offset"], ["30"])
        self.assertNotIn("postcode", params)

    def test_facets_and_missing_fields(self):
        facets = {"facets":[
            {"key":"type","attributeGroup":[
                {"attributeValueId":448180,"attributeValueLabel":"iPhone 17 Air"},
                {"attributeValueId":448185,"attributeValueLabel":"iPhone 18 Pro Max"},
                {"attributeValueId":999,"attributeValueLabel":"iPhone 14"},
                {"attributeValueId":448186,"attributeValueLabel":"iPhone Duo"}]},
            {"key":"storage","attributeGroup":[
                {"attributeValueId":12825,"attributeValueLabel":"256 GB"},
                {"attributeValueId":13829,"attributeValueLabel":"1 TB"},
                {"attributeValueId":888,"attributeValueLabel":"2 TB"}]}]}
        models, storage = mp.discover_facets(facets)
        self.assertEqual(set(models), {448180,448185})
        self.assertEqual(storage, {12825:256,13829:1024,888:2048})
        row = example()
        row["title"] = "iPhone Air"
        row["extendedAttributes"] = [{"key":"type","value":"iPhone 17 Air"}]
        found, reason = mp.candidate(row, 512)
        self.assertIsNone(reason)
        self.assertEqual(found["model"], "iPhone air")
        self.assertEqual(found["gb"], 512)
        self.assertIn("storage_from_search_facet", found["flags"])
        row["title"] = "Apple telefoon"
        row["extendedAttributes"] = []
        found, reason = mp.candidate(row, 512)
        self.assertIsNone(reason)
        self.assertIn("exact_model_unconfirmed", found["flags"])
        self.assertEqual(found["model"], "iPhone (model onbekend)")
        row["title"] = "iPhone 15 256GB"
        found, reason = mp.candidate(row, 512)
        self.assertIn("model_storage_conflict", found["flags"])

    def test_candidate(self):
        r, reason = mp.candidate(example())
        self.assertIsNone(reason)
        self.assertEqual(r["gb"], 256)
        self.assertEqual(r["price_cents"], 45000)
        self.assertEqual(r["status"], "candidate_unverified")

    def test_price_boundary(self):
        for cents in (60000, 69999):
            row = example()
            row["priceInfo"]["priceCents"] = cents
            self.assertEqual(mp.candidate(row)[0]["price_cents"], cents)
        row = example()
        row["priceInfo"]["priceCents"] = 70000
        self.assertIsNone(mp.candidate(row)[0])

    def test_exclusions(self):
        variants = [
            {"reserved": True},
            {"priceInfo": {"priceType":"FIXED","priceCents":70000}},
            {"priceInfo": {"priceType":"MIN_BID","priceCents":30000}},
            {"title":"iPhone 15 Pro 512GB"},
            {"title":"Gezocht iPhone 15 Pro 256GB"},
            {"title":"Defect iPhone 15 Pro 256GB"},
            {"vipUrl":"https://example.com/v/m1234567890"},
        ]
        for change in variants:
            with self.subTest(change=change):
                row = example()
                row.update(change)
                self.assertIsNone(mp.candidate(row)[0])

    def test_normalization(self):
        self.assertEqual(mp.models("iPhone 15ProMax"), {"15 pro max"})
        self.assertEqual(mp.models("iPhone 16e"), {"16e"})
        self.assertEqual(mp.storage("1 TB"), {1024})

    def test_text_pagination_and_shared_request_budget(self):
        def page(query, offset, limit):
            self.assertEqual(limit, 30)
            rows = []
            for i in range(offset, min(offset + limit, 211)):
                row = example()
                row["itemId"] = f"m{1000000000 + i}"
                row["vipUrl"] = f"/v/telecommunicatie/mobiele-telefoons-apple-iphone/{row['itemId']}-test"
                rows.append(row)
            return {"listings": rows, "totalResultCount": 211, "maxAllowedPageNumber": 8}

        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "candidates.json"
            for max_requests, expected_count, expected_incomplete in [(150, 211, False), (6, 180, True)]:
                with self.subTest(max_requests=max_requests):
                    args = ["search", "--pages", "100", "--max-requests", str(max_requests), "--output", str(output)]
                    with patch.object(mp, "QUERIES", ["iphone 15"]), patch.object(mp, "existing", return_value={}), patch.object(mp, "search", side_effect=page) as search, patch.object(mp.time, "sleep"), patch("sys.argv", args):
                        mp.main()
                    saved = json.loads(output.read_text())
                    self.assertEqual(saved["candidate_count"], expected_count)
                    self.assertEqual(saved["requests_used"], min(8, max_requests))
                    self.assertEqual(search.call_count, min(8, max_requests))
                    diagnostic = saved["query_diagnostics"][0]
                    self.assertEqual(diagnostic["incomplete"], expected_incomplete)
                    self.assertEqual(diagnostic["unique_regular"], expected_count)
                    self.assertEqual(diagnostic["expected_regular"], 211)
                    self.assertEqual("request_budget" in diagnostic["incomplete_reasons"], expected_incomplete)

    def test_http_403_preserves_checkpoint_and_stops_every_query(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output, report, history = (root / name for name in ("candidates.json", "report.html", "history.json"))
            first = example()
            first["priceInfo"]["priceCents"] = 65000
            def page(query, offset, limit):
                if offset == 0:
                    return {"listings": [first], "totalResultCount": 60, "maxAllowedPageNumber": 2}
                self.assertEqual(json.loads(output.read_text())["candidate_count"], 1)
                self.assertFalse(json.loads(output.read_text())["finalized"])
                raise HTTPError("https://www.marktplaats.nl/lrp/api/search", 403, "Forbidden", {}, None)
            args = ["search", "--pages", "100", "--max-requests", "150",
                    "--output", str(output), "--report", str(report), "--history", str(history)]
            with patch.object(mp, "QUERIES", ["iphone 512 gb", "iphone 256 gb"]), patch.object(mp, "existing", return_value={}), patch.object(mp, "search", side_effect=page) as search, patch.object(mp.time, "sleep"), patch("sys.argv", args):
                mp.main()
            saved = json.loads(output.read_text())
            self.assertEqual(search.call_count, 2)
            self.assertEqual(saved["requests_used"], 2)
            self.assertEqual(saved["successful_pages"], 1)
            self.assertTrue(saved["finalized"])
            self.assertTrue(saved["network_stopped"])
            self.assertEqual(saved["stop_reason"], "HTTP 403")
            self.assertEqual(saved["candidate_count"], 1)
            self.assertEqual(saved["candidates"][0]["price_cents"], 65000)
            self.assertEqual(saved["incomplete_queries"], ["iphone 512 gb", "iphone 256 gb"])
            self.assertIn("not_attempted_after_stop", saved["query_diagnostics"][1]["incomplete_reasons"])
            self.assertIn("HTTP 403", report.read_text())
            self.assertEqual(json.loads(history.read_text())[first["itemId"]]["price_cents"], 65000)

    def test_discovery_403_stops_before_search(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "candidates.json"
            args = ["search", "--full", "--output", str(output)]
            error = HTTPError("https://www.marktplaats.nl/lrp/api/search", 403, "Forbidden", {}, None)
            with patch.object(mp, "existing", return_value={}), patch.object(mp, "search", side_effect=error) as search, patch("sys.argv", args):
                mp.main()
            saved = json.loads(output.read_text())
            self.assertEqual(search.call_count, 1)
            self.assertEqual(saved["successful_pages"], 0)
            self.assertTrue(saved["network_stopped"])
            self.assertEqual(saved["incomplete_queries"], ["facet_discovery"])

    def test_storage_text_queries(self):
        self.assertIn("iphone 512 gb", mp.TEXT_QUERIES)
        self.assertIn("iphone 512gb", mp.TEXT_QUERIES)
        self.assertLess(mp.TEXT_QUERIES.index("iphone 512 gb"), mp.TEXT_QUERIES.index("iphone 256 gb"))
        self.assertIn("iphone 2 tb", mp.TEXT_QUERIES)
        self.assertNotIn("iphone 15", mp.TEXT_QUERIES)

    def test_report_and_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            args = ["search", "--pages","1","--max-requests","1",
                    "--history",str(root/"history.json"),"--output",str(root/"candidates.json"),
                    "--report",str(root/"overzicht.html")]
            with patch.object(mp, "QUERIES", ["iphone 15 256gb"]), patch.object(mp, "existing",return_value={}), patch.object(mp, "search", return_value={"listings":[example()],"totalResultCount":1,"maxAllowedPageNumber":1}), patch("sys.argv",args):
                mp.main()
            first = json.loads((root/"candidates.json").read_text())
            self.assertEqual(first["candidates"][0]["change"], "new_candidate")
            self.assertIn("Ongeverifieerd", (root/"overzicht.html").read_text())
            second = example()
            second["priceInfo"]["priceCents"] = 42500
            with patch.object(mp, "QUERIES", ["iphone 15 256gb"]), patch.object(mp, "existing",return_value={}), patch.object(mp, "search", return_value={"listings":[second],"totalResultCount":1,"maxAllowedPageNumber":1}), patch("sys.argv",args):
                mp.main()
            saved = json.loads((root/"candidates.json").read_text())
            self.assertEqual(saved["candidates"][0]["change"], "price_drop")
            self.assertEqual(saved["candidates"][0]["previous_price_cents"], 45000)

if __name__ == "__main__":
    unittest.main()
