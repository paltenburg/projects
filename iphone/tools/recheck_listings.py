"""Recheck existing public listing links only; no new listings or scraped personal data."""
import argparse
from datetime import datetime
from zoneinfo import ZoneInfo
import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "index.html"
HOST = "www.marktplaats.nl"
UNAVAILABLE = re.compile(r"(?:advertentie (?:is )?(?:niet meer beschikbaar|niet gevonden|verwijderd|verlopen|niet meer actief)|deze advertentie bestaat niet meer|pagina niet gevonden)", re.I)
RESERVED = re.compile(r"^(?:deze advertentie is )?gereserveerd[.!]?$", re.I)
BLOCKED = re.compile(r"access denied|just a moment|captcha|verifieer dat je een mens bent|toegang geweigerd", re.I)

class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.headings = []
        self.meta = {}
        self.canonical = ""
        self.capture = None
        self.buf = []
        self.json_scripts = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta":
            key = a.get("property") or a.get("name")
            if key:
                self.meta[key] = a.get("content", "")
        if tag == "link" and a.get("rel") == "canonical":
            self.canonical = a.get("href", "")
        if tag in ("title", "h1", "h2") or (tag == "script" and a.get("type") == "application/ld+json"):
            self.capture = tag
            self.buf = []
    def handle_data(self, data):
        if self.capture:
            self.buf.append(data)
    def handle_endtag(self, tag):
        if tag != self.capture:
            return
        value = " ".join("".join(self.buf).split())
        if tag == "title":
            self.title = value
        elif tag in ("h1", "h2"):
            self.headings.append(value)
        else:
            try:
                self.json_scripts.append(json.loads(value))
            except ValueError:
                pass
        self.capture = None

def matching_url(url, ident):
    parsed = urllib.parse.urlsplit(url)
    return (parsed.scheme == "https" and parsed.netloc == HOST
            and parsed.path.startswith("/v/")
            and bool(re.search(r"/" + re.escape(ident) + r"(?:-|/|$)", parsed.path)))

def products(obj):
    if isinstance(obj, dict):
        t = obj.get("@type", [])
        if t == "Product" or isinstance(t, list) and "Product" in t:
            yield obj
        for key in ("@graph", "mainEntity"):
            if key in obj:
                yield from products(obj[key])
    elif isinstance(obj, list):
        for v in obj:
            yield from products(v)

def classify(ident, status, final_url, source):
    if status in (404, 410):
        return "niet_beschikbaar", f"HTTP {status} (niet gevonden, niet noodzakelijk verkocht)"
    if status != 200:
        return "onzeker", f"HTTP {status}"
    p = Page()
    p.feed(source)
    heading = " | ".join([p.title, p.meta.get("og:title", ""), *p.headings[:3]])
    if BLOCKED.search(heading):
        return "onzeker", "Toegangscontrole"
    if UNAVAILABLE.search(heading):
        return "niet_beschikbaar", "Expliciete melding op advertentiepagina"
    if not matching_url(final_url, ident):
        return "onzeker", "Omleiding naar andere pagina"
    if any(RESERVED.fullmatch(x.strip()) for x in p.headings):
        return "gereserveerd", "Expliciete reserveringsmelding"
    if p.canonical and not matching_url(urllib.parse.urljoin(final_url, p.canonical), ident):
        return "onzeker", "Canonical URL wijkt af"
    for script in p.json_scripts:
        for product in products(script):
            offers = product.get("offers", [])
            if isinstance(offers, dict):
                offers = [offers]
            if not isinstance(offers, list):
                continue
            states = {str(o.get("availability", "")).rsplit("/", 1)[-1] for o in offers if isinstance(o, dict)}
            if states and states <= {"OutOfStock", "SoldOut", "Discontinued"}:
                return "niet_beschikbaar", "Gestructureerde productstatus: niet beschikbaar"
            if states == {"InStock"} and "iphone" in str(product.get("name", "")).lower():
                return "zichtbaar", "Zelfde advertentie-ID en Product/InStock (momentopname)"
    # A specific title alone indicates the page exists, not that it is still offered.
    return "bereikbaar", "HTTP 200; zelfde advertentie-URL, verkoopstatus niet bevestigd."

class SameHostRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).netloc != HOST or not newurl.startswith("https://"):
            raise urllib.error.HTTPError(req.full_url, code, "External redirect", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def check(row, opener):
    ident, url = row["id"], row.get("url") or ""
    if not re.fullmatch(r"[ma]\d+", ident) or not matching_url(url, ident):
        return "overgeslagen", "Geen geldige individuele Marktplaats-link", False
    req = urllib.request.Request(url, headers={"Accept":"text/html", "User-Agent":"Personal-listing-recheck/1.0", "Cache-Control":"no-cache"})
    try:
        with opener.open(req, timeout=20) as res:
            content = res.read(4_000_000).decode("utf-8", errors="replace")
            state, reason = classify(ident, res.status, res.geturl(), content)
            return state, reason, reason == "Toegangscontrole"
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            return "onzeker", f"HTTP {e.code}; verdere requests gestopt", True
        state, reason = classify(ident, e.code, url, "")
        return state, reason, False
    except (OSError, ValueError) as e:
        return "onzeker", type(e).__name__, False

def apply_results(source, results, now=None):
    """Update existing records only, retaining historical records and source notes."""
    start = re.search(r"const listings\s*=\s*", source).end()
    rows, consumed = json.JSONDecoder().raw_decode(source[start:])
    now = now or datetime.now(ZoneInfo("Europe/Amsterdam"))
    months = ("januari", "februari", "maart", "april", "mei", "juni",
              "juli", "augustus", "september", "oktober", "november", "december")
    stamp = f"{now.day} {months[now.month-1]} {now.year}, {now:%H:%M}"
    changed = 0
    for row in rows:
        result = results.get(row["id"])
        if not result:
            continue
        status, evidence = result
        # A failed request is not evidence that an ad has disappeared.
        if status not in {"zichtbaar", "niet_beschikbaar", "gereserveerd", "bereikbaar"}:
            continue
        # Do not revive a previously removed or reserved ad on HTTP 200 alone.
        if status == "bereikbaar" and row.get("status") in {"niet_beschikbaar", "historisch", "gereserveerd"} and not row.get("searchHitAgain"):
            continue
        hit_again = row.pop("searchHitAgain", None)
        if row.get("status") == status and row.get("availabilityCheck", {}).get("epoch") == int(now.timestamp()) and not hit_again:
            continue
        row["status"] = status
        row["availabilityCheck"] = {"at": stamp, "epoch": int(now.timestamp()), "evidence": evidence}
        changed += 1
    if not changed:
        return source, 0
    serialized = json.dumps(rows, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    source = source[:start] + serialized + source[start+consumed:]
    source, n = re.subn(r'(<span id="availability-update">)[^<]*(</span>)',
                        lambda m: m[1]+f"Statuscontrole bijgewerkt: {stamp} (NL)"+m[2], source)
    if n != 1:
        raise ValueError("Missing or duplicate availability-update label")
    def version(m):
        major, minor, patch = (int(m[i]) for i in (2, 3, 4))
        return f"{m[1]}v{major}.{minor}.{patch+1} · {stamp} (NL) · directe advertentiecontrole{m[5]}"
    source, n = re.subn(r'(<div id="site-build-version"[^>]*>)v(\d+)\.(\d+)\.(\d+)[^<]*(</div>)', version, source)
    if n != 1:
        raise ValueError("Missing or duplicate build version")
    return source, changed

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=250, choices=range(1, 501))
    parser.add_argument("--apply", action="store_true", help="Update statuses of existing website records only")
    args = parser.parse_args()
    source = SITE.read_text(encoding="utf-8")
    start = re.search(r"const listings\s*=\s*", source).end()
    rows, _ = json.JSONDecoder().raw_decode(source[start:])
    eligible = [r for r in rows if re.fullmatch(r"[ma]\d+", r["id"]) and matching_url(r.get("url") or "", r["id"])]
    # Old unavailable entries remain in history; revisit them only after a new search hit.
    eligible = [r for r in eligible if r.get("status") not in {"niet_beschikbaar","historisch"} or r.get("searchHitAgain")]
    # Revisit fresh search hits first, oldest attempt first within each group.
    now = datetime.now(ZoneInfo("Europe/Amsterdam"))
    eligible.sort(key=lambda r: (r.get("lastSeen", 0) < now.timestamp()-48*3600,
                                 r.get("lastAttempt", 0), -r.get("lastSeen", 0), r["id"]))
    opener = urllib.request.build_opener(SameHostRedirect())
    counts = {}
    results = {}
    stopped = None
    for i, row in enumerate(eligible[:args.limit]):
        if i:
            time.sleep(2)
        status, evidence, stop = check(row, opener)
        counts[status] = counts.get(status, 0) + 1
        results[row["id"]] = (status, evidence)
        print(json.dumps({"id": row["id"], "previous": row.get("status"), "result":status, "evidence":evidence}, ensure_ascii=False), flush=True)
        if stop:
            stopped = evidence
            break
    print("Recheck summary:", counts, "of", len(eligible), "existing links", flush=True)
    if args.apply:
        updated, changed = apply_results(source, results, now=now)
        if results:
            start = re.search(r"const listings\s*=\s*", updated).end()
            current, size = json.JSONDecoder().raw_decode(updated[start:])
            for r in current:
                if r["id"] in results:
                    r["lastAttempt"] = int(now.timestamp())
            serialized = json.dumps(current, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
            updated = updated[:start] + serialized + updated[start+size:]
            outcome = f"{changed}/{len(results)} met status · {len(eligible)} links in roulatie"
            if stopped:
                outcome += " · gestopt wegens " + stopped
            label = f"Linkcontrole {now:%d-%m-%Y %H:%M} (NL) · {outcome}"
            updated, n = re.subn(r'(<span id="link-attempt">)[^<]*(</span>)',
                                 lambda m: m[1]+html.escape(label)+m[2], updated)
            if n != 1:
                raise ValueError("Missing or duplicate link-attempt label")
            if SITE.read_text(encoding="utf-8") != source:
                raise RuntimeError("Website changed during recheck; refusing to overwrite")
            tmp = SITE.with_suffix(".html.tmp")
            tmp.write_text(updated, encoding="utf-8")
            tmp.replace(SITE)
        print("Updated website records:", changed, flush=True)

if __name__ == "__main__":
    main()
