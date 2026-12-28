"""Transfer generated inventory changes onto the latest HTML without overwriting UI edits."""
import argparse
import datetime
import json
import re
from pathlib import Path
from zoneinfo import ZoneInfo
from sync_listings import read_rows, stamp

def transfer(base, generated, latest, now=None):
    _, _, original = read_rows(base)
    _, _, result = read_rows(generated)
    start, consumed, current = read_rows(latest)
    updated = latest
    if original != result:
        if current != original:
            # A search may finish while direct link results are being published.
            # Only reconcile changes confined to link metadata. Fail on other conflicts.
            link_fields = {"lastAttempt", "status", "availabilityCheck", "searchHitAgain"}
            def without_links(rows):
                return [{k:v for k,v in row.items() if k not in link_fields} for row in rows]
            if without_links(current) != without_links(original):
                raise RuntimeError("Inventory data changed concurrently; refusing to overwrite newer records")
            by_id = {row["id"]:row for row in result}
            for old, live in zip(original, current):
                if old == live:
                    continue
                row = by_id[old["id"]]
                if any(row.get(k) != old.get(k) for k in link_fields - {"searchHitAgain"}):
                    raise RuntimeError("Conflicting link updates")
                for k in link_fields:
                    if k in live:
                        row[k] = live[k]
                    else:
                        row.pop(k, None)
                if (live.get("status") in {"niet_beschikbaar", "gereserveerd"}
                        and row.get("lastSeen", 0) > live.get("availabilityCheck", {}).get("epoch", 0)):
                    row["searchHitAgain"] = True
        serialized = json.dumps(result, ensure_ascii=False, separators=(",",":")).replace("<","\\u003c")
        updated = latest[:start] + serialized + latest[start+consumed:]
    for ident in ("search-update", "search-coverage", "availability-update", "link-attempt", "search-coverage-filters", "search-coverage-256", "search-coverage-compact", "search-coverage-larger"):
        pattern = rf'(<span id="{ident}">)([^<]*)(</span>)'
        previous = re.search(pattern, base)
        new = re.search(pattern, generated)
        if previous and new and previous[2] != new[2]:
            updated,n = re.subn(pattern,lambda m:m[1]+new[2]+m[3],updated)
            if n != 1:
                raise ValueError(f"Missing or duplicate {ident}")
    if updated == latest:
        return latest
    now = now or datetime.datetime.now(ZoneInfo("Europe/Amsterdam"))
    updated,n = re.subn(r'(<div id="site-build-version"[^>]*>)v(\d+)\.(\d+)\.(\d+)[^<]*(</div>)',
        lambda m:f"{m[1]}v{m[2]}.{m[3]}.{int(m[4])+1} · {stamp(now)} (NL) · Marktplaats-synchronisatie{m[5]}",updated)
    if n != 1:
        raise ValueError("Missing or duplicate build version")
    return updated

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("base",type=Path)
    p.add_argument("generated",type=Path)
    p.add_argument("latest",type=Path)
    args=p.parse_args()
    base,generated,latest=(p.read_text(encoding="utf-8") for p in (args.base,args.generated,args.latest))
    merged=transfer(base,generated,latest)
    args.latest.write_text(merged,encoding="utf-8")
