"""Merge search candidates into the existing link index, preserving history.
Only basic factual fields and source links are published; no descriptions or seller profiles.
"""
import argparse
import datetime
import html
import json
import math
import re
import time
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo
from pathlib import Path
from recheck_listings import matching_url

SITE = Path(__file__).resolve().parents[1] / "index.html"
ORIGIN = (5.633, 53.083)
UTRECHT = (5.12167, 52.09083)
ROUTER = "https://routing.openstreetmap.de/routed-car/table/v1/driving/"
MONTHS = ("januari","februari","maart","april","mei","juni","juli","augustus","september","oktober","november","december")

def read_rows(source):
    start = re.search(r"const listings\s*=\s*", source).end()
    rows, consumed = json.JSONDecoder().raw_decode(source[start:])
    return start, consumed, rows

def stamp(now):
    return f"{now.day} {MONTHS[now.month-1]} {now.year}, {now:%H:%M}"

def coord(row):
    lat, lon = row.get("latitude"), row.get("longitude")
    if type(lat) not in (int,float) or type(lon) not in (int,float) or not (50 < lat < 54 and 3 < lon < 8):
        return None
    # Town-level approximation, not an exact seller address.
    return (round(lon,2), round(lat,2))

def straight_km(point, origin=ORIGIN):
    lon1, lat1, lon2, lat2 = map(math.radians, (*origin, *point))
    a = math.sin((lat2-lat1)/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin((lon2-lon1)/2)**2
    return round(6371.0088 * 2 * math.asin(min(1, math.sqrt(a))), 1)

def town_coordinates(rows):
    """Only unambiguous exact town-name matches from public PDOK data."""
    names = sorted({r.get("place") for r in rows if r.get("place") and
                    r.get("roadKm") is None and r.get("straightKm") is None and coord(r) is None})
    result = {}
    for name in names[:30]:
        params = dict(q=name, fq="type:woonplaats", fl="woonplaatsnaam,centroide_ll", rows=10)
        url = "https://api.pdok.nl/bzk/locatieserver/search/v3_1/free?" + urllib.parse.urlencode(params)
        try:
            req = urllib.request.Request(url,headers={"User-Agent":"Personal-iPhone-distance/1.0","Accept":"application/json"})
            with urllib.request.urlopen(req,timeout=10) as res:
                docs = json.load(res)["response"]["docs"]
            points = set()
            for doc in docs:
                if doc.get("woonplaatsnaam","").casefold() != name.casefold():
                    continue
                m = re.fullmatch(r"POINT\s*\(\s*([-\d.]+)\s+([-\d.]+)\s*\)",doc.get("centroide_ll",""))
                if m:
                    point = tuple(map(float,m.groups()))
                    if 3 < point[0] < 8 and 50 < point[1] < 54:
                        points.add(point)
            if len(points)==1:
                result[name] = next(iter(points))
        except (OSError,ValueError,TypeError,KeyError):
            print("PDOK lookup unavailable; remaining town distances unknown.")
            break
        time.sleep(0.3)
    return result

def road_distances(rows):
    points = sorted({c for r in rows if (c := coord(r)) is not None})
    distances = {}
    # Modest batches, at most 5 requests per daily run; unknown is never treated as out of range.
    for i in range(0,min(len(points),200),40):
        chunk = points[i:i+40]
        coords = [ORIGIN, UTRECHT, *chunk]
        url = ROUTER + ";".join(f"{x},{y}" for x,y in coords) + "?sources=0&annotations=distance"
        req = urllib.request.Request(url,headers={"User-Agent":"Personal-iPhone-route-comparison/1.0 (github.com/paltenburg/projects)","Accept":"application/json"})
        try:
            with urllib.request.urlopen(req,timeout=20) as res:
                data = json.load(res)
            values = data["distances"][0]
            reference = values[1]
            if not isinstance(reference,(int,float)) or len(values)!=len(coords):
                break
            for point,distance in zip(chunk,values[2:]):
                if isinstance(distance,(float,int)) and math.isfinite(distance):
                    distances[point] = (round(distance/1000,1),round(reference/1000,1),distance<=reference)
        except (OSError,ValueError,KeyError,IndexError,TypeError):
            print("Route service unavailable; retaining candidates with unconfirmed route.")
            break
        time.sleep(2)
    return distances

GROUPS = {"filters": "Opslagfilters", "256": "Zoektekst 256 GB", "compact": "Zoektekst 256GB", "larger": "Zoektekst 512 GB en hoger"}


def coverage_label(data, checked):
    incomplete = data.get("incomplete_queries") or []
    diagnostics = data.get("query_diagnostics") or []
    done = sum(not d.get("incomplete") for d in diagnostics)
    total = max(len(diagnostics), len(incomplete))
    pages = data.get("successful_pages", 0)
    if data.get("network_stopped"):
        reason = data.get("stop_reason") or "verbindingsfout"
        label = f"Gedeeltelijke zoekronde: {reason}" if pages else f"Zoekronde afgebroken: {reason}; geen zoekpagina ontvangen"
    elif not data.get("finalized", True):
        label = "Gedeeltelijke zoekronde: verwerking niet afgerond"
    elif incomplete or done < total:
        reasons = {r for d in diagnostics for r in d.get("incomplete_reasons", [])}
        if reasons & {"request_budget", "query_page_limit", "api_page_limit"}:
            reason = "zoekbudget of paginagrens bereikt"
        elif "unique_count_below_total" in reasons:
            reason = "minder unieke advertenties dan aanvankelijk gemeld"
        elif "missing_total" in reasons:
            reason = "totaalaantal onbekend"
        else:
            reason = "onvolledige zoekresultaten"
        label = f"Gedeeltelijke zoekronde: {reason}"
    else:
        label = "Geplande zoekopdrachten afgerond; volledigheid niet gegarandeerd"
    return f"{label} · {done}/{total} zoekopdrachten afgerond · {pages} pagina's · {checked} (NL)"

def merge(source, candidates, distances=None, now=None, towns=None, coverage=None):
    start, consumed, rows = read_rows(source)
    known = {r["id"]:r for r in rows}
    distances = distances or {}
    towns = towns or {}
    now = now or datetime.datetime.now(ZoneInfo("Europe/Amsterdam"))
    checked = stamp(now)
    added = changed = 0
    for c in candidates:
        # Ambiguous facet hits stay in the private report until checked.
        if set(c.get("flags", [])) & {"model_storage_conflict", "exact_model_unconfirmed"}:
            continue
        ident = c.get("id","")
        cents = c.get("price_cents")
        gb = c.get("gb")
        model = c.get("model","")
        if not re.fullmatch(r"[ma]\d+",ident) or not matching_url(c.get("url",""),ident):
            continue
        if type(cents) is not int or not 0<cents<70000 or type(gb) is not int or gb<256:
            continue
        if not re.fullmatch(r"iPhone (?:air|(?:1[5-9]|[2-9]\d)(?:\s*(?:pro max|pro|plus|e|air))?)",model,re.I):
            continue
        model = "iPhone " + re.sub(r"\b(pro|max|plus|air)\b",lambda m:m[0].capitalize(),model[7:],flags=re.I)
        model = re.sub(r"(\d+)\s+e$",r"\1e",model,flags=re.I)
        price = cents/100
        delivery = c.get("delivery") or ""
        pickup = "ophalen" in delivery.lower()
        point = coord(c) or towns.get(c.get('place'))
        route = distances.get(coord(c))
        old = known.get(ident)
        if old is None:
            row = {
                "id":ident,"model":model,"gb":gb,"color":c.get("color") or "",
                "price":price,"shipping":None,"total":price,"pickup":pickup,
                "place":c.get("place") or "Onbekend","battery":c.get("battery") or "Onbekend",
                "seller":"Zie advertentie","age":"Niet gecontroleerd","status":"onbevestigd",
                "condition":c.get("condition") or "Niet gecontroleerd",
                "note":"Kandidaat uit Marktplaats-zoekfunctie. Verkopershistorie, verzendkosten, reparaties en iCloud/MDM nog niet bevestigd.",
                "url":c["url"],"searchCandidate":True,"delivery":delivery,"checked":checked,"lastSeen":int(now.timestamp())
            }
            if "description_mentions_other_model_or_storage" in c.get("flags",[]):
                row["note"] += " Omschrijving bevat mogelijk afwijkend model of opslag; controleren."
            if route:
                row.update(roadKm=route[0],referenceKm=route[1],inRoadRange=route[2])
            if point:
                row['straightKm'] = straight_km(point)
                row['straightReferenceKm'] = straight_km(UTRECHT)
            rows.append(row)
            known[ident]=row
            added+=1
            continue
        before = json.dumps(old,sort_keys=True,ensure_ascii=False)
        # Keep manually verified fields, unless the search provides concrete changed values.
        # If a removed ad appears again in search, require individual recheck before reviving it.
        old["lastSeen"]=int(now.timestamp())
        old["price"]=price
        if delivery:
            old["delivery"]=delivery
            old["pickup"]=pickup
        if old.get("pickup"):
            old["total"]=price
        else:
            old["total"]=round(price+(old.get("shipping") or 0),2)
        if old.get("status") in {"niet_beschikbaar","gereserveerd"}:
            old["searchHitAgain"]=True
        if c.get("battery"):
            old["battery"]=c["battery"]
        if route:
            old.update(roadKm=route[0],referenceKm=route[1],inRoadRange=route[2])
        if point:
            old['straightKm'] = straight_km(point)
            old['straightReferenceKm'] = straight_km(UTRECHT)
        if json.dumps(old,sort_keys=True,ensure_ascii=False)!=before:
            old["checked"]=checked
            changed+=1
    for row in rows:
        if row.get("roadKm") is None and row.get("straightKm") is None and row.get("place") in towns:
            row["straightKm"] = straight_km(towns[row["place"]])
            row["straightReferenceKm"] = straight_km(UTRECHT)
            changed += 1
    original_source = source
    if added or changed:
        serialized=json.dumps(rows,ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
        source=source[:start]+serialized+source[start+consumed:]
    if added or changed or (coverage is not None and coverage.get("successful_pages", 0) > 0):
        source,n=re.subn(r'(<span id="search-update">)[^<]*(</span>)',lambda m:m[1]+f"Zoekgegevens bijgewerkt: {checked} (NL) · dekking niet gegarandeerd"+m[2],source)
        if n!=1:
            raise ValueError("Missing or duplicate search-update label")
    if coverage is not None:
        label = html.escape(coverage_label(coverage, checked))
        group = coverage.get("group")
        ident = "search-coverage"
        if group:
            ident += "-" + group
            label = GROUPS[group] + " · " + label
        source,n=re.subn(rf'(<span id="{ident}">)[^<]*(</span>)',lambda m:m[1]+label+m[2],source)
        if n!=1:
            raise ValueError("Missing or duplicate search-coverage label")
    if source == original_source:
        return source,0,0
    source,n=re.subn(r'(<div id="site-build-version"[^>]*>)v(\d+)\.(\d+)\.(\d+)[^<]*(</div>)',lambda m:f"{m[1]}v{m[2]}.{m[3]}.{int(m[4])+1} · {checked} (NL) · Marktplaats-synchronisatie{m[5]}",source)
    if n!=1:
        raise ValueError("Missing or duplicate build version")
    return source,added,changed

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidates",type=Path)
    parser.add_argument("--no-routing",action="store_true")
    args=parser.parse_args()
    data=json.loads(args.candidates.read_text(encoding="utf-8"))
    candidates=data["candidates"]
    if len(candidates)!=data["candidate_count"]:
        raise ValueError("Candidate output is truncated")
    source=SITE.read_text(encoding="utf-8")
    distances={} if args.no_routing else road_distances(candidates)
    _,_,existing_rows = read_rows(source)
    towns = town_coordinates(existing_rows + candidates)
    updated,added,changed=merge(source,candidates,distances,towns=towns,coverage=data)
    if updated!=source:
        if SITE.read_text(encoding="utf-8")!=source:
            raise RuntimeError("Concurrent website change")
        temp=SITE.with_suffix(".html.tmp")
        temp.write_text(updated,encoding="utf-8")
        temp.replace(SITE)
    print(f"Website: {added} candidates added, {changed} changed; {len(distances)} route estimates.")

if __name__=="__main__":
    main()
