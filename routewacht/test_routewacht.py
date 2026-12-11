import datetime as dt
import io
import json
from pathlib import Path
import tempfile
import unittest
from zoneinfo import ZoneInfo
from update import build, records, tile_keys
from monitor import overlaps, send
from unittest.mock import patch, MagicMock
from collections import Counter

class RoutewachtTests(unittest.TestCase):
    def test_index(self):
        xml=b'''<root xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xmlns:sit="urn:s" xmlns:loc="urn:l"><sit:situation id="S1"><sit:situationRecord id="R1" xsi:type="sit:RoadOrCarriagewayOrLaneManagement"><sit:roadOrCarriagewayOrLaneManagementType>roadClosed</sit:roadOrCarriagewayOrLaneManagementType><sit:validity><sit:overallStartTime>2099-01-01T00:00:00Z</sit:overallStartTime></sit:validity><sit:locationReference><loc:posList>53.0 5.5 53.1 5.6</loc:posList></sit:locationReference></sit:situationRecord></sit:situation></root>'''
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            m=build(io.BytesIO(xml),out)
            self.assertEqual(m["indexed"],1)
            e=json.loads((out/"22_212.json").read_text())[0]
            self.assertEqual(e["kind"],"full")
            self.assertEqual(e["coords"],[[5.5,53.0],[5.6,53.1]])
    def test_empty_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(RuntimeError):
                build(io.BytesIO(b"<root/>"),Path(tmp))
    def test_time(self):
        now=dt.datetime(2026,12,11,6,tzinfo=ZoneInfo("Europe/Amsterdam"))
        r=dict(days=[5],out="07:00",back="",duration=60,horizon=1)
        self.assertTrue(overlaps(r,dict(start="2026-12-11T06:30:00Z",end="2026-12-11T07:00:00Z"),now))
        self.assertFalse(overlaps(r,dict(start="2026-12-11T12:00:00Z",end="2026-12-11T13:00:00Z"),now))
    def test_tile_padding(self):
        self.assertIn("21_211",tile_keys([[5.5,53],[5.51,53.01]],.001))

    def test_push_and_email_headers(self):
        with patch("monitor.urllib.request.build_opener") as build_opener:
            response=MagicMock()
            response.__enter__.return_value.status=200
            build_opener.return_value.open.return_value=response
            send("https://ntfy.sh/test-topic","test-token",True,"Test")
            req=build_opener.return_value.open.call_args.args[0]
            self.assertEqual(req.get_header("Authorization"),"Bearer test-token")
            self.assertEqual(req.get_header("X-email"),"yes")
            self.assertEqual(req.data,b"Test")
    def test_email_without_token_rejected(self):
        with self.assertRaises(ValueError):
            send("https://ntfy.sh/test-topic","",True,"Test")
    def test_insecure_endpoint_rejected(self):
        with self.assertRaises(ValueError):
            send("http://ntfy.sh/test-topic","token",True,"Test")

if __name__=="__main__":
    unittest.main()
