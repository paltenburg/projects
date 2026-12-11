#!/usr/bin/env python3
"""Optional background alerts. Route configuration is supplied privately via env."""
import datetime as dt
import hashlib
import hmac
import json
import os
from pathlib import Path
import urllib.request
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo
from shapely.geometry import LineString, Point
from shapely.ops import transform
from pyproj import Transformer
from update import tile_keys, OUT

ZONE=ZoneInfo("Europe/Amsterdam")
PROJECT=Transformer.from_crs("EPSG:4326","EPSG:28992",always_xy=True).transform
STATE=Path(os.environ.get("ROUTEWACHT_STATE","/tmp/routewacht-state.json"))

def date(s):
    if not s:
        return None
    d=dt.datetime.fromisoformat(s.replace("Z","+00:00"))
    return d.replace(tzinfo=dt.timezone.utc) if d.tzinfo is None else d

def overlaps(r,e,now):
    start,end=date(e.get("start")),date(e.get("end"))
    horizon=now+dt.timedelta(days=r["horizon"])
    if end and end<now or start and start>horizon:
        return False
    for i in range(-1,r["horizon"]+1):
        day=now.date()+dt.timedelta(days=i)
        if (day.weekday()+1)%7 not in r["days"]:
            continue
        for t in (r["out"],r.get("back")):
            if not t:
                continue
            begin=dt.datetime.combine(day,dt.time.fromisoformat(t),tzinfo=ZONE)
            finish=begin+dt.timedelta(minutes=r["duration"])
            if finish>=now and begin<=horizon and (not end or begin<=end) and (not start or finish>=start):
                return True
    return False

def matches(r,manifest,now):
    radius=float(r["radius"])
    geom=transform(PROJECT,LineString(r["line"]))
    seen=set()
    for key in tile_keys(r["line"],radius/60000)&set(manifest["tiles"]):
        for e in json.loads((OUT/(key+".json")).read_text()):
            ident=(e["id"],json.dumps(e["coords"]))
            if ident in seen:
                continue
            seen.add(ident)
            if r["kind"]=="full" and e["kind"]!="full" or r["kind"]=="partial" and e["kind"]=="other":
                continue
            if not overlaps(r,e,now):
                continue
            g=LineString(e["coords"]) if len(e["coords"])>1 else Point(e["coords"][0])
            if geom.distance(transform(PROJECT,g))<=radius:
                yield e

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def send(endpoint, token, email, body):
    u=urlsplit(endpoint)
    if u.scheme != "https" or not u.hostname or u.username or u.password or u.query or u.fragment:
        raise ValueError("Invalid HTTPS notification endpoint")
    if email and not token:
        raise ValueError("Email notifications require an authenticated ntfy account")
    headers={"Title":"Routewacht","Click":"https://paltenburg.github.io/projects/routewacht/","Content-Type":"text/plain; charset=utf-8"}
    if token:
        headers["Authorization"]="Bearer "+token
    if email:
        headers["X-Email"]="yes" if email is True else email
    try:
        opener=urllib.request.build_opener(NoRedirect())
        with opener.open(urllib.request.Request(endpoint,data=body.encode()[:3500].decode("utf-8","ignore").encode(),headers=headers),timeout=30) as resp:
            if resp.status>=300:
                raise RuntimeError("Notification delivery failed")
    except Exception:
        raise RuntimeError("Notification delivery failed (details suppressed)") from None

def main():
    raw=os.environ.get("ROUTEWACHT_CONFIG","")
    endpoint=os.environ.get("ROUTEWACHT_NTFY_URL","")
    token=os.environ.get("ROUTEWACHT_NTFY_TOKEN","")
    if not raw:
        print("Background alerts not configured.")
        return
    config=json.loads(raw)
    notify=config.get("notify", {})
    endpoint=notify.get("url") or endpoint
    token=notify.get("token") or token
    email=notify.get("email", False)
    details=notify.get("private_details", False)
    if not endpoint:
        print("Background alerts not configured.")
        return
    if os.environ.get("ROUTEWACHT_TEST") == "true":
        send(endpoint,token,email,"Testmelding: Routewacht kan meldingen versturen terwijl de website gesloten is.")
        print("Test notification accepted by ntfy.")
        return
    now=dt.datetime.now(ZONE)
    manifest=json.loads((OUT/"manifest.json").read_text())
    if now-date(manifest["generated"])>dt.timedelta(hours=3):
        raise RuntimeError("NDW index is stale")
    previous=set(json.loads(STATE.read_text())) if STATE.exists() else set()
    current=set()
    notifications=[]
    for r in config["routes"]:
        for e in matches(r,manifest,now):
            key=hmac.new(raw.encode(),json.dumps([r["id"],e["id"],e["start"],e["end"],e["kind"],e["coords"]],sort_keys=True).encode(),hashlib.sha256).hexdigest()
            current.add(key)
            if key not in previous:
                label={"full":"Afsluiting","partial":"Gedeeltelijke hinder","other":"Overige hinder"}[e["kind"]]
                notifications.append(f"{r['name']}: {label} — {e['title'] or e['id']}\n{e['start'] or '?'} – {e['end'] or '?'}")
    if notifications:
        # Never log private route information or the notification URL.
        body="\n\n".join(notifications[:8])
        if len(notifications)>8:
            body+=f"\n\n+ {len(notifications)-8} meer; zie Routewacht."
        if not details:
            body=f"{len(notifications)} nieuwe of gewijzigde mogelijke stremming(en) op je opgeslagen routes. Open Routewacht voor details."
        send(endpoint,token,email,body)
    STATE.parent.mkdir(parents=True,exist_ok=True)
    STATE.write_text(json.dumps(sorted(current)))
    print("Background check completed.")

if __name__=="__main__":
    main()
