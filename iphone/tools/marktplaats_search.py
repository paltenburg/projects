"""Personal-use Marktplaats candidate search; no automatic publication.
Python 3 standard library only. Run locally for private JSON output.
"""
import argparse
import collections
import datetime
import html
import json
import os
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://www.marktplaats.nl"
GENERATIONS = ["iphone 15", "iphone 16", "iphone 17", "iphone 18", "iphone air"]
# Snapshot from the 2026-12-09 research; --full refreshes from live facets.
# Duo is not assumed to be USB-C merely because a facet exists.
MODEL_IDS = (14051, 14052, 14053, 14054, 14223, 14224, 14225, 14226, 14227,
             448180, 448181, 448182, 448183, 448184, 448185)
STORAGE_IDS = {12825: 256, 12826: 512, 13829: 1024}
FACET_QUERIES = {f"filters: {gb} GB": (*MODEL_IDS, ident) for ident,gb in STORAGE_IDS.items()}
QUERIES = list(FACET_QUERIES)
PAGE = 30
MODEL = re.compile(r"\biphone\s*(air|(?:1[5-9]|[2-9]\d)(?:\s*(?:pro\s*max|pro|plus|e|air))?)\b", re.I)
STORAGE = re.compile(r"\b(128|256|512|1024|2048)\s*(?:gb|gigabyte(?:s)?)\b|\b([12])\s*(?:tb|terabyte(?:s)?)\b", re.I)

def models(value):
    out = set()
    for m in MODEL.finditer(value or ""):
        model = re.sub(r"^(\d+)(?=pro|plus|air)", r"\1 ", " ".join(m.group(1).lower().split())).replace("promax", "pro max")
        if model == "17 air":
            model = "air"
        out.add(model)
    return out

def storage(value):
    return {int(m.group(1)) if m.group(1) else int(m.group(2))*1024
            for m in STORAGE.finditer(value or "")}

def candidate(row, facet_gb=None):
    if row.get("categoryId") != 1953 or row.get("reserved") is not False:
        return None, "category_or_reserved"
    price = row.get("priceInfo") or {}
    cents = price.get("priceCents")
    if price.get("priceType") != "FIXED" or type(cents) is not int or not 0 < cents < 60000:
        return None, "price"
    attrs = {}
    for a in (row.get("attributes") or []) + (row.get("extendedAttributes") or []):
        attrs.setdefault(str(a.get("key", "")).lower(), []).append(str(a.get("value", "")))
    title = row.get("title") or ""
    desc = row.get("description") or ""
    def vals(key):
        return " ".join(attrs.get(key, []))
    title_models, attr_models = models(title), models(vals("type"))
    title_gb, attr_gb = storage(title), storage(vals("storage"))
    ms = title_models | attr_models
    gs = title_gb | attr_gb
    flags = ["seller_history_unverified", "fees_unverified", "availability_unverified",
             "activation_lock_mdm_and_repairs_unverified"]
    # A single-storage facet identifies the selected capacity even when the response
    # omits it. Seller-entered attributes are not proof that the hardware matches.
    if facet_gb is not None:
        if gs and gs != {facet_gb}:
            flags.append("model_storage_conflict")
        if not gs:
            flags.append("storage_from_search_facet")
        gs = {facet_gb}
        if len(ms) != 1:
            flags.append("exact_model_unconfirmed")
        if re.search(r"\biphone\s*(?:[1-9]|1[0-4])\b", title, re.I):
            flags.append("model_storage_conflict")
    else:
        if not gs:
            gs = storage(desc)
            if gs:
                flags.append("storage_from_description")
        if len(ms) != 1 or len(gs) != 1 or min(gs) < 256:
            return None, "model_storage_missing_or_conflicting"
    if storage(desc) - gs or models(desc) - ms:
        flags.append("description_mentions_other_model_or_storage")
    if len(ms) != 1:
        model = "iPhone (model onbekend)"
    else:
        model = "iPhone " + next(iter(ms))
    if re.search(r"\b(?:defect|onderdelen|mankementen|kapot|werkt niet)\b", title, re.I) or "niet werkend" in vals("condition").lower():
        return None, "apparent_defect"
    if re.search(r"\b(?:hoesje voor|case voor|screenprotector|dummy|doos zonder|gezocht|inkoop|te koop gevraagd|abonnement)\b", title, re.I):
        return None, "apparent_accessory"
    url = urllib.parse.urljoin(BASE, row.get("vipUrl") or "")
    item_id = row.get("itemId") or ""
    parsed = urllib.parse.urlsplit(url)
    if not re.fullmatch(r"[ma]\d+", item_id) or parsed.netloc != "www.marktplaats.nl" or not parsed.path.startswith("/v/") or item_id not in parsed.path:
        return None, "missing_link"
    loc = row.get("location") or {}
    return {"id": item_id, "model": model, "gb": next(iter(gs)),
            "price_cents": cents, "place": loc.get("cityName"), "delivery": vals("delivery"),
            "battery": vals("battery health") or None, "url": BASE + parsed.path,
            "condition": vals("condition"), "color": vals("color"),
            "latitude": loc.get("latitude"), "longitude": loc.get("longitude"),
            "source": "facet" if facet_gb is not None else "text",
            "status": "candidate_unverified", "flags": flags}, None

def existing():
    html = (Path(__file__).resolve().parents[1] / "index.html").read_text(encoding="utf-8")
    start = html.index("const listings=") + len("const listings=")
    rows, _ = json.JSONDecoder().raw_decode(html[start:].lstrip())
    return {r["id"]: r for r in rows}

def search_url(query, offset, limit, sort="SORT_INDEX"):
    if not 1 <= limit <= PAGE:
        raise ValueError("limit must be 1..30")
    attrs = FACET_QUERIES.get(query, ())
    params = [
        ("offset", offset), ("limit", limit),
        ("l1CategoryId", 820), ("l2CategoryIds[]", 1953),
        ("sortBy", sort), ("sortOrder", "DECREASING" if sort == "SORT_INDEX" else "INCREASING"),
        ("attributeRanges[]", "PriceCents:null:59999"),
        ("searchInTitleAndDescription", "true"), ("viewOptions", "list-view"),
    ]
    if not attrs and query:
        params.append(("query", query))
    params.extend(("attributesById[]", attr) for attr in attrs)
    # Nationwide search: no postcode or radius, road distance calculated independently.
    return BASE + "/lrp/api/search?" + urllib.parse.urlencode(params)

def search(query, offset, limit, sort="SORT_INDEX"):
    if os.environ.get("MARKTPLAATS_AUTOMATION_AUTHORIZED") != "true":
        raise RuntimeError("Live access disabled: documented authorization required; see docs/marktplaats/README.md")
    url = search_url(query, offset, limit, sort)
    req = urllib.request.Request(url, headers={"Accept": "application/json",
                               "User-Agent": "Personal-iPhone-search/0.1"})
    with urllib.request.urlopen(req, timeout=25) as response:
        data = json.load(response)
    if data.get("hasErrors") or not isinstance(data.get("listings"), list):
        raise RuntimeError("Search API returned an invalid response")
    original = (data.get("searchRequest") or {}).get("originalRequest") or {}
    categories = (original.get("categories") or {}).get("l2Categories") or []
    if not any(c.get("id") == 1953 for c in categories):
        raise RuntimeError("API did not confirm the requested Apple iPhone subcategory")
    if (original.get("sortOptions") or {}).get("sortBy") != sort:
        raise RuntimeError("API did not confirm the requested sort order")
    expected = FACET_QUERIES.get(query, ())
    if expected and not set(expected).issubset(set(original.get("attributesById") or [])):
        raise RuntimeError("API did not confirm the requested attribute filters")
    return data

def discover_facets(data):
    model_ids, storage_ids = {}, {}
    for facet in data.get("facets") or []:
        for v in facet.get("attributeGroup") or []:
            ident, label = v.get("attributeValueId"), str(v.get("attributeValueLabel") or "").strip()
            if type(ident) is not int:
                continue
            if facet.get("key") == "type":
                if models(label):
                    model_ids[ident] = label
            elif facet.get("key") == "storage":
                match = re.fullmatch(r"(\d+)\s*(GB|TB)", label, re.I)
                if match:
                    gb = int(match[1]) * (1024 if match[2].lower() == "tb" else 1)
                    if gb >= 256:
                        storage_ids[ident] = gb
    if not model_ids or not storage_ids:
        raise RuntimeError("Model or storage facets not found; no silent fallback to broad search")
    return model_ids, storage_ids

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pages", type=int, default=2, choices=range(1, 201))
    parser.add_argument("--max-requests", type=int, default=100, choices=range(1, 201))
    parser.add_argument("--history", type=Path, help="Private JSON price history")
    parser.add_argument("--report", type=Path, help="Private HTML report")
    parser.add_argument("--broad-pages", type=int, default=None, choices=range(1, 201),
                        help="Optional explicit cap for text searches; default follows --pages")
    parser.add_argument("--full", action="store_true", help="Discover facets and follow pagination for facet and text searches within the shared request budget")
    parser.add_argument("--output", type=Path, help="Local private candidate JSON; omit for aggregate diagnostics only")
    args = parser.parse_args()
    known = existing()
    history = {}
    if args.history and args.history.exists():
        history = json.loads(args.history.read_text(encoding="utf-8"))
    seen, matches = set(), {}
    requests = 0
    model_labels = []
    if args.full:
        models_found, storage_found = discover_facets(search("", 0, 1))
        requests += 1
        FACET_QUERIES.clear()
        STORAGE_IDS.clear()
        STORAGE_IDS.update(storage_found)
        FACET_QUERIES.update({f"filters: {gb} GB": (*models_found, ident) for ident,gb in storage_found.items()})
        model_labels = list(models_found.values())
    incomplete = []
    rejected = collections.Counter()
    limit = PAGE
    queries = list(FACET_QUERIES) if args.full else QUERIES
    if args.full:
        generations = set(GENERATIONS)
        for label in model_labels:
            match = re.match(r"iphone\s+(\d+)", label, re.I)
            if match:
                generations.add("iphone " + match[1])
        queries += sorted(generations)
    diagnostics = []
    for query in queries:
        regular, all_rows = set(), {}
        expected = None
        facet_gb = STORAGE_IDS.get(FACET_QUERIES[query][-1]) if query in FACET_QUERIES else None
        # All searches follow the reported pagination, unless the caller explicitly
        # requests a smaller text cap. The shared request budget still applies.
        budget = args.pages if facet_gb is not None or args.broad_pages is None else min(args.pages, args.broad_pages)
        query_start_requests = requests
        incomplete_reasons = set()
        truncated = False
        for sort in ("SORT_INDEX", "PRICE"):
            if sort == "PRICE" and (facet_gb is None or expected is None or len(regular) >= expected):
                break
            for page in range(budget):
                if requests >= args.max_requests:
                    truncated = True
                    incomplete_reasons.add("request_budget")
                    break
                if requests:
                    time.sleep(2)
                data = search(query, page * limit, limit) if sort == "SORT_INDEX" else search(query, page * limit, limit, sort)
                requests += 1
                rows = data["listings"]
                total = data.get("totalResultCount")
                if expected is None and type(total) is int:
                    expected = total
                for row in rows:
                    ident = row.get("itemId")
                    if isinstance(ident,str) and ident.startswith("m"):
                        regular.add(ident)
                    if ident:
                        all_rows.setdefault(ident, row)
                for row in data.get("topBlock") or []:
                    ident = row.get("itemId")
                    if ident:
                        all_rows.setdefault(ident, row)
                print(f"{query}: {sort} offset={page*limit} regular_unique={len(regular)} total={total}", flush=True)
                if not rows or (type(total) is int and (page+1)*limit >= total):
                    break
                max_pages = data.get("maxAllowedPageNumber")
                if type(max_pages) is int and page + 1 >= max_pages:
                    if type(total) is int and (page+1)*limit < total:
                        truncated = True
                        incomplete_reasons.add("api_page_limit")
                    break
            else:
                truncated = True
                incomplete_reasons.add("query_page_limit")
        if expected is None:
            incomplete_reasons.add("missing_total")
        elif len(regular) < expected:
            incomplete_reasons.add("unique_count_below_total")
        if truncated or expected is None or len(regular) < expected:
            incomplete.append(query)
        diagnostics.append({"query":query,"expected_regular":expected,"unique_regular":len(regular),"unique_all":len(all_rows),"requests":requests-query_start_requests,"incomplete":query in incomplete,"incomplete_reasons":sorted(incomplete_reasons)})
        for ident,row in all_rows.items():
            seen.add(ident)
            result, reason = candidate(row, facet_gb if ident.startswith('m') else None)
            if reason:
                rejected[reason] += 1
                continue
            if ident in matches:
                old_result = matches[ident]
                # Don't overwrite a facet-derived record with a less precise text match.
                if old_result["source"] == "facet":
                    if result["source"] == "facet" and result["gb"] != old_result["gb"]:
                        if "model_storage_conflict" not in old_result["flags"]:
                            old_result["flags"].append("model_storage_conflict")
                    continue
            old = known.get(ident)
            previous_price = history.get(ident, {}).get("price_cents")
            if previous_price is None and old:
                previous_price = round(float(old["price"])*100)
            if previous_price is not None:
                result["previous_price_cents"] = previous_price
                result["change"] = "price_drop" if result["price_cents"] < previous_price else "existing"
            else:
                result["change"] = "new_candidate"
            matches[ident] = result
    print("Requests:", requests, "of", args.max_requests, "Incomplete queries:", len(incomplete))
    for diagnostic in diagnostics:
        print("Query coverage:", json.dumps(diagnostic, ensure_ascii=False), flush=True)
    print("Unique scanned:", len(seen))
    print("Rejection counts:", dict(rejected))
    print("Candidate counts:", dict(collections.Counter(r["change"] for r in matches.values())))
    print("Candidates by model:", dict(collections.Counter(r["model"] for r in matches.values())))
    print("Coverage not guaranteed; search candidates are not verified offers.")
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    ordered = sorted(matches.values(), key=lambda r: (r["change"] == "existing", r["price_cents"]))
    # Keep only candidate records, never raw listings or personal contact details.
    # History retains last observed price, not inferred availability.
    for row in ordered:
        history[row["id"]] = {"price_cents": row["price_cents"], "last_seen": now}
    if args.output:
        atomic_write(args.output, json.dumps({"checked_at": now, "incomplete_queries": incomplete,
                     "candidates": ordered, "candidate_count": len(ordered), "requests_used": requests, "request_budget": args.max_requests, "query_diagnostics": diagnostics}, indent=2, ensure_ascii=False))
    if args.report:
        render_report(args.report, ordered, now, incomplete)
    if args.history:
        history = dict(sorted(history.items(), key=lambda item: item[1]["last_seen"], reverse=True))
        atomic_write(args.history, json.dumps(history, indent=2, ensure_ascii=False))

def atomic_write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    tmp.replace(path)

def render_report(path, rows, now, incomplete):
    def esc(value):
        return html.escape(str(value if value is not None else "Onbekend"), quote=True)
    body = []
    for r in rows:
        price = f'{r["price_cents"]/100:.2f}'
        change = {"new_candidate":"Nieuw", "price_drop":"Prijsdaling", "existing":"Bekend"}[r["change"]]
        body.append(f'<tr><td>{esc(change)}</td><td>{esc(r["model"])} · {r["gb"]} GB'
                    + ('<br><small>Controle vereist: ' + esc(", ".join(f for f in r["flags"] if f in {"exact_model_unconfirmed","model_storage_conflict","storage_from_search_facet","storage_from_description","description_mentions_other_model_or_storage"})) + '</small>' if any(f in {"exact_model_unconfirmed","model_storage_conflict","storage_from_search_facet","storage_from_description","description_mentions_other_model_or_storage"} for f in r["flags"]) else '') + '</td>'
                    +
                    f'<td>€ {price}</td><td>{esc(r["place"])}</td><td>{esc(r["battery"])}</td>'
                    f'<td>{esc(r["delivery"])}</td><td><a href="{esc(r["url"])}" target="_blank" rel="noopener noreferrer">Advertentie controleren</a></td></tr>')
    atomic_write(path, '<!doctype html><html lang="nl"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
                 '<title>Privé iPhone-zoekrapport</title><style>body{font:16px system-ui;max-width:1100px;margin:2rem auto;padding:0 1rem}table{border-collapse:collapse;width:100%}td,th{padding:.6rem;text-align:left;border-bottom:1px solid #ccc}th{position:sticky;top:0;background:#eee}a{color:#2463a0}</style>'
                 '<h1>Privé iPhone-zoekrapport</h1>'
                 f'<p>Controle: {esc(now)} · {len(rows)} kandidaten.</p>'
                 '<p>Ongeverifieerd: ontbrekende of tegenstrijdige modelkenmerken blijven te controleren. Vraagprijs is exclusief eventuele verplichte kosten. Beschikbaarheid, verkopershistorie, rijafstand, reparaties en iCloud/MDM moeten nog gecontroleerd worden. Niet gevonden betekent niet verkocht.</p>'
                 f'<p>Onvolledige zoekopdrachten: {esc(", ".join(incomplete) or "geen afgebroken op basis van paginabudget (volledigheid niet gegarandeerd)")}</p>'
                 '<table><thead><tr><th>Wijziging</th><th>Model</th><th>Vraagprijs</th><th>Plaats</th><th>Accu</th><th>Levering</th><th>Link</th></tr></thead><tbody>'
                 + "".join(body) + '</tbody></table></html>')

if __name__ == "__main__":
    main()
