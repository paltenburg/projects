#!/usr/bin/env python3
"""NDW DATEX II -> geographic Routewacht index. No personal data in output."""
import collections
import datetime as dt
import gzip
import json
import math
import os
from pathlib import Path
import tempfile
import urllib.request
import xml.etree.ElementTree as ET

URL = "https://opendata.ndw.nu/planningsfeed_wegwerkzaamheden_en_evenementen.xml.gz"
UTC = dt.timezone.utc
OUT = Path(__file__).parent / "data"

def local(e):
    return e.tag.rsplit("}", 1)[-1]

def values(e, *names):
    return [n.text.strip() for n in e.iter() if local(n) in names and n.text and n.text.strip()]

def first(e, *names):
    return next(iter(values(e, *names)), None)

def type_name(e):
    return e.attrib.get("{http://www.w3.org/2001/XMLSchema-instance}type", "").split(":")[-1]

def coordinate(lat, lon):
    try:
        lat, lon = float(lat), float(lon)
        if 49 <= lat <= 55 and 2 <= lon <= 9:
            return [round(lon, 6), round(lat, 6)]
        if 49 <= lon <= 55 and 2 <= lat <= 9:
            return [round(lat, 6), round(lon, 6)]
    except (ValueError, TypeError):
        pass
    return None

def geometries(record):
    # DATEX NL EPSG:4326 posList is lat/lon. Detect swapped Dutch coordinates
    # defensively; do not connect unrelated point locations or diversion geometry.
    roots = [n for n in record.iter() if local(n) in ("locationReference", "groupOfLocations")]
    if not roots:
        return []
    found = []
    for root in roots:
        lines = []
        for n in root.iter():
            if local(n) != "posList" or not n.text:
                continue
            raw = n.text.split()
            dim = int(n.get("srsDimension") or n.get("dimension") or 2)
            if dim not in (2, 3) or len(raw) % dim:
                continue
            coords = [coordinate(raw[i], raw[i+1]) for i in range(0, len(raw), dim)]
            if len(coords) >= 2 and all(coords):
                lines.append((coords, "line"))
        if lines:
            found.extend(lines)
            continue
        for n in root.iter():
            if local(n) in ("locationForDisplay", "pointCoordinates", "pointByCoordinates", "coordinates", "locationContainedInGroup"):
                p = coordinate(first(n, "latitude"), first(n, "longitude"))
                if p:
                    found.append(([p], "point"))
    return [(json.loads(key), quality) for key, quality in dict((json.dumps(c), q) for c, q in found).items()]

def category(rec):
    typ = type_name(rec)
    kinds = values(rec, "roadOrCarriagewayOrLaneManagementType", "roadOrCarriagewayOrLaneManagementType2", "roadOrCarriagewayOrLaneManagementTypeEnum", "trafficRestrictionType")
    # Keep road closure distinct from carriageway/lane closure: the latter may
    # still allow travel in the opposite direction or on remaining lanes.
    kinds = {k.lower() for k in kinds}
    if kinds & {"roadclosed", "roadclosure", "roadclosedexceptforaccess", "overnightclosures", "closedpermanentlyforthewinter"}:
        return "full"
    if kinds & {"carriagewayclosed", "lanesclosed", "laneclosed", "contraflow", "narrowlanes", "singlealternateworking", "roadblocked", "roadpartiallyobstructed", "carriagewayclosure", "laneclosure", "carriagewayclosures", "laneclosures", "lanesdeviated", "newroadworkslayout", "intermittentshorttermclosures", "singlealternatelinetraffic", "rollingroadblock"}:
        return "partial"
    if typ.lower() in ("roadworks", "maintenanceworks", "constructionworks", "networkmanagement", "roadorcarriagewayorlanemanagement", "generalnetworkmanagement", "speedmanagement", "publicevent", "activity", "disturbanceactivity", "roadmaintenance", "constructionwork"):
        # Diversion and guidance are not the location of a closure.
        if any("diversion" in k or "rerout" in k for k in kinds):
            return None
        return "other"
    return None

def records(stream, stats):
    for event, elem in ET.iterparse(stream, events=("end",)):
        if local(elem) != "situation":
            continue
        sid = elem.get("id", "")
        for rec in elem:
            if local(rec) != "situationRecord":
                continue
            stats["records"] += 1
            kind = category(rec)
            if not kind:
                stats["unclassified"] += 1
                stats["unclassified_"+(type_name(rec) or "unknown")] += 1
                continue
            status = first(rec, "validityStatus")
            if status and status.lower() in {"suspended", "cancelled", "canceled", "withdrawn"}:
                continue
            geom = geometries(rec)
            if not geom:
                stats["skipped"] += 1
                continue
            start = first(rec, "overallStartTime")
            end = first(rec, "overallEndTime")
            if end:
                try:
                    if dt.datetime.fromisoformat(end.replace("Z", "+00:00")).astimezone(UTC) < dt.datetime.now(UTC):
                        continue
                except ValueError:
                    pass
            comments = [t for n in rec.iter() if local(n) in ("generalPublicComment", "comment", "situationRecordDescription") for t in values(n, "value")]
            parent_comments = [t for n in elem if local(n) == "situationRecord" for child in n.iter() if local(child) == "generalPublicComment" for t in values(child, "value")]
            road = first(rec, "roadName", "roadNumber")
            title = next((t for t in comments + parent_comments if len(t) > 3), road or type_name(rec))[:350]
            recurring = any(local(n) in {"validPeriod", "recurringTimePeriodOfDay", "recurringDayWeekMonthPeriod", "exceptionPeriod"} for n in rec.iter())
            for i, (coords, quality) in enumerate(geom):
                yield dict(id=(rec.get("id") or sid)+"#"+str(i), situationId=sid, type=type_name(rec),
                           kind=kind, title=title, start=start, end=end, coords=coords,
                           geometryQuality=quality, recurring=recurring, status=status)
        elem.clear()

def tile_keys(coords, pad=0):
    pairs = zip(coords, coords[1:]) if len(coords) > 1 else [(coords[0], coords[0])]
    keys = set()
    for a,b in pairs:
        for x in range(math.floor((min(a[0],b[0])-pad)*4), math.floor((max(a[0],b[0])+pad)*4)+1):
            for y in range(math.floor((min(a[1],b[1])-pad)*4), math.floor((max(a[1],b[1])+pad)*4)+1):
                keys.add(f"{x}_{y}")
    return keys

def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",",":")), encoding="utf-8")

def build(stream, out=OUT):
    stats = collections.Counter()
    tiles = collections.defaultdict(list)
    for rec in records(stream, stats):
        stats["indexed"] += 1
        for key in tile_keys(rec["coords"]):
            tiles[key].append(rec)
    # Fail closed when the data format changes; do not replace a working index
    # with a seemingly valid empty dataset.
    if not stats["records"] or not stats["indexed"]:
        raise RuntimeError(f"No usable DATEX records: {dict(stats)}")
    out.mkdir(parents=True, exist_ok=True)
    for key, items in tiles.items():
        save(out / (key+".json"), items)
    for path in out.glob("*.json"):
        if path.stem not in tiles and path.name != "manifest.json":
            path.unlink()
    manifest = dict(generated=dt.datetime.now(UTC).isoformat(), tiles=sorted(tiles), source=URL, **stats)
    save(out/"manifest.json", manifest)
    print("Index:", dict(stats), len(tiles), "tiles")
    return manifest

def main():
    with tempfile.TemporaryFile() as f:
        req=urllib.request.Request(URL, headers={"User-Agent":"Routewacht/1.0 (NDW open data consumer)"})
        with urllib.request.urlopen(req, timeout=90) as response:
            while chunk := response.read(1024*1024):
                f.write(chunk)
        f.seek(0)
        with gzip.GzipFile(fileobj=f) as stream:
            build(stream)

if __name__ == "__main__":
    main()
