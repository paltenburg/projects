import datetime
import json
import unittest
from zoneinfo import ZoneInfo
import sync_listings as s
from publish_inventory import transfer

NOW=datetime.datetime(2026,12,8,14,30,tzinfo=ZoneInfo("Europe/Amsterdam"))
BASE='<span id="search-update">old</span><span id="search-coverage">old coverage</span><div id="site-build-version">v1.3.0 old</div>\nconst listings='

def candidate(i, price=47000):
    return {"id":f"m{i}", "model":"iPhone 15 pro max","gb":256,"price_cents":price,
            "place":"Lemmer","delivery":"Ophalen","battery":None,"flags":[],
            "url":f"https://www.marktplaats.nl/v/telecommunicatie/mobiele-telefoons-apple-iphone/m{i}-test"}

class SyncTests(unittest.TestCase):
    def test_all_candidates_and_no_duplicates(self):
        c=[candidate(i) for i in range(1,169)]
        source,added,changed=s.merge(BASE+"[];",c,now=NOW)
        self.assertEqual((added,changed),(168,0))
        rows=s.read_rows(source)[2]
        self.assertEqual(len(rows),168)
        self.assertEqual(rows[0]["model"],"iPhone 15 Pro Max")
        self.assertEqual(rows[0]["status"],"onbevestigd")
        self.assertEqual(s.merge(source,c,now=NOW),(source,0,0))
        self.assertIn("v1.3.1",source)
        self.assertNotIn("inRoadRange",rows[0])

    def test_price_and_history(self):
        old={"id":"m1","status":"zichtbaar","price":480,"total":480,"pickup":True,"age":"12 jaar"}
        historical={"id":"m2","status":"niet_beschikbaar","price":500}
        source=BASE+json.dumps([old,historical])+";"
        updated,added,changed=s.merge(source,[candidate(1),candidate(3),candidate(4,70000)],now=NOW)
        rows=s.read_rows(updated)[2]
        self.assertEqual((added,changed),(1,1))
        self.assertEqual(rows[0]["price"],470)
        self.assertEqual(rows[0]["age"],"12 jaar")
        self.assertEqual(rows[1],historical)

    def test_price_boundary(self):
        updated, added, changed = s.merge(BASE+"[];", [candidate(1,60000),candidate(2,69999),candidate(3,70000)], now=NOW)
        self.assertEqual((added,changed),(2,0))
        self.assertEqual({row["price"] for row in s.read_rows(updated)[2]}, {600,699.99})

    def test_partial_coverage_preserved_even_without_new_rows(self):
        source=BASE+"[];"
        data={"network_stopped":True,"stop_reason":"HTTP 403","successful_pages":0,
              "finalized":True,"incomplete_queries":["facet_discovery"],"query_diagnostics":[]}
        updated,added,changed=s.merge(source,[],now=NOW,coverage=data)
        self.assertEqual((added,changed),(0,0))
        self.assertIn("HTTP 403",updated)
        self.assertIn("geen zoekpagina ontvangen",updated)
        self.assertIn('<span id="search-update">old</span>',updated)
        latest=source.replace("old coverage","old coverage")
        self.assertIn("HTTP 403",transfer(source,updated,latest,now=NOW))
        self.assertEqual(s.read_rows(updated)[2],[])

    def test_partial_results_and_history(self):
        historical={"id":"m1","status":"zichtbaar","price":500}
        source=BASE+json.dumps([historical])+";"
        data={"network_stopped":True,"stop_reason":"HTTP 403","successful_pages":4,
              "finalized":True,"incomplete_queries":["text"],"query_diagnostics":[
                  {"query":"facet","incomplete":False},{"query":"text","incomplete":True}]}
        updated,added,changed=s.merge(source,[candidate(2,65000)],now=NOW,coverage=data)
        self.assertEqual((added,changed),(1,0))
        self.assertIn("Gedeeltelijke zoekronde: HTTP 403",updated)
        self.assertIn("1/2 zoekopdrachten afgerond",updated)
        self.assertEqual(s.read_rows(updated)[2][0],historical)
        self.assertEqual(s.read_rows(updated)[2][1]["price"],650)

    def test_route_and_unknown(self):
        c=candidate(1)
        c.update(latitude=52.84,longitude=5.71)
        updated,_,_=s.merge(BASE+"[];",[c],{(5.71,52.84):(36.0,150.0,True)},now=NOW)
        self.assertTrue(s.read_rows(updated)[2][0]["inRoadRange"])

if __name__=="__main__":
    unittest.main()
