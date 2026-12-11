#!/usr/bin/env python3
"""Private subscription scan, run only on a trusted GitHub-hosted runner."""
import datetime as dt
import hashlib
import json
import os
import urllib.request
from urllib.parse import urlsplit
from pathlib import Path
from monitor import matches, date, ZONE
from update import OUT

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def request(endpoint, key, path, body):
    req=urllib.request.Request(endpoint+path,data=json.dumps(body).encode(),headers={"Content-Type":"application/json","Authorization":"Bearer "+key})
    try:
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=60) as resp:
            return json.load(resp)
    except Exception:
        raise RuntimeError("Private scan API request failed; details suppressed") from None

def scan_subscription(sub, manifest, now):
    hits={}
    labels={"full":"Afsluiting","partial":"Gedeeltelijke hinder","other":"Overige hinder"}
    for r in sub["routes"]:
        for e in matches(r,manifest,now):
            identity=[r["id"],e["id"],e["start"],e["end"],e["kind"],e["coords"]]
            key=hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()
            def local(s):
                return date(s).astimezone(ZONE).strftime("%d-%m-%Y %H:%M") if s else "Onbekend"
            description=f"{r['name']} — {labels[e['kind']]}\n{e['title'] or e['id']}\n{local(e['start'])} tot {local(e['end'])} (Nederlandse tijd)"
            if e.get("recurring"):
                description+="\nLet op: herhalende tijdvensters niet volledig verwerkt."
            hits[key]={"key":key,"text":description[:800]}
    if len(hits)>500:
        raise RuntimeError("Too many matches to process safely")
    return list(hits.values())

def main():
    service=json.loads((Path(__file__).parent/"service.json").read_text())
    if not service.get("enabled"):
        print("Public subscriptions not enabled.")
        return
    endpoint=service.get("api","").rstrip("/")
    key=os.environ.get("ROUTEWACHT_SCAN_KEY","")
    if not endpoint or not key:
        print("Public subscriptions not configured.")
        return
    u=urlsplit(endpoint)
    if u.scheme!="https" or not u.hostname or u.username or u.password or u.query or u.fragment or u.path:
        raise RuntimeError("Invalid API origin")
    now=dt.datetime.now(ZONE)
    manifest=json.loads((OUT/"manifest.json").read_text())
    age=(now-date(manifest["generated"])).total_seconds()
    if not -300<=age<=10800:
        raise RuntimeError("Stale NDW data; no emails sent")
    after=""
    checked=sent=failed=0
    while True:
        batch=request(endpoint,key,"/scan/list",{"after":after})["items"]
        if not batch:
            break
        for s in batch:
            try:
                hits=scan_subscription(s,manifest,now)
                result=request(endpoint,key,"/scan/result",{"id":s["id"],"revision":s["revision"],"hits":hits})
                checked+=1
                sent+=int(result.get("sent",False))
            except Exception:
                failed+=1
        after=batch[-1]["id"]
    print(f"Public subscription scan: {checked} checked, {sent} messages accepted, {failed} failed.")
    if failed:
        raise RuntimeError("Some subscriptions failed; retry on next run.")

if __name__=="__main__":
    main()
