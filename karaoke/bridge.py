"""Private Karaoke Maker audio bridge. Use only with authorized media."""
import argparse
import hmac
import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

ORIGIN = "https://paltenburg.github.io"
ROOT = Path(__file__).resolve().parent
LIMIT = 25 * 1024 * 1024
LOCK = threading.BoundedSemaphore(1)
TOKEN = os.environ.get("KARAOKE_TOKEN") or secrets.token_urlsafe(24)

def canonical(raw):
    u = urlsplit(raw)
    if u.scheme != "https" or u.username or u.password or u.port is not None:
        raise ValueError("Gebruik een normale HTTPS YouTube-link.")
    host = u.hostname or ""
    if host == "youtu.be":
        ident = u.path.strip("/")
    elif host in {"youtube.com","www.youtube.com","m.youtube.com","music.youtube.com"}:
        if u.path == "/watch":
            ident = parse_qs(u.query).get("v", [""])[0]
        elif u.path.startswith(("/shorts/","/live/")):
            ident = u.path.split("/")[2]
        else:
            ident = ""
    else:
        ident = ""
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", ident):
        raise ValueError("Ongeldige YouTube-video-ID.")
    return "https://www.youtube.com/watch?v=" + ident

class Handler(BaseHTTPRequestHandler):
    def cors(self):
        if self.headers.get("Origin") == ORIGIN:
            self.send_header("Access-Control-Allow-Origin", ORIGIN)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
            self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
            if self.headers.get("Access-Control-Request-Private-Network") == "true":
                self.send_header("Access-Control-Allow-Private-Network", "true")
    def reply(self, status, data, mime="application/json"):
        if isinstance(data, dict):
            data = json.dumps(data).encode()
        self.send_response(status)
        self.cors()
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)
    def do_OPTIONS(self):
        if self.path != "/api/audio":
            self.reply(404, {"error":"Niet gevonden"})
            return
        self.reply(204, b"")
    def do_GET(self):
        if self.path in ("/", "/index.html", "/karaoke/"):
            self.reply(200, (ROOT / "index.html").read_bytes(), "text/html; charset=utf-8")
        else:
            self.reply(404, {"error":"Niet gevonden"})
    def do_POST(self):
        if self.path != "/api/audio":
            self.reply(404, {"error":"Niet gevonden"})
            return
        if not hmac.compare_digest(self.headers.get("Authorization", "").encode(), ("Bearer " + TOKEN).encode()):
            self.reply(401, {"error":"Onjuiste of ontbrekende bridge-sleutel."})
            return
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 < n <= 8192:
                raise ValueError("Ongeldige request.")
            req = json.loads(self.rfile.read(n))
            if not isinstance(req, dict) or req.get("authorized") is not True:
                raise ValueError("Bevestig dat je de audio mag verwerken.")
            url = canonical(req["url"])
        except (ValueError, KeyError, TypeError):
            self.reply(400, {"error":"Ongeldige link of ontbrekende toestemming."})
            return
        if not LOCK.acquire(blocking=False):
            self.reply(429, {"error":"Er loopt al een import."})
            return
        try:
            with tempfile.TemporaryDirectory(prefix="karaoke-") as tmp:
                out = str(Path(tmp) / "source.%(ext)s")
                cmd = [sys.executable,"-m","yt_dlp","--ignore-config","--no-playlist",
                       "--no-cache-dir","--max-filesize","25M","--socket-timeout","20",
                       "--retries","1","--match-filters","duration <= 1200 & !is_live",
                       "-f","bestaudio[ext=m4a]/bestaudio[ext=webm]/bestaudio",
                       "-x","--audio-format","mp3","--audio-quality","192K","-o",out,"--",url]
                p = subprocess.run(cmd, capture_output=True, timeout=180, text=True, errors="replace")
                f = Path(tmp) / "source.mp3"
                if p.returncode != 0 or not f.is_file():
                    msg = (p.stderr or p.stdout or "Geen audiobestand ontvangen.").strip()[-1000:]
                    self.reply(502, {"error":msg})
                elif f.stat().st_size > LIMIT:
                    self.reply(413, {"error":"Audiobestand te groot."})
                else:
                    self.reply(200, f.read_bytes(), "audio/mpeg")
        except subprocess.TimeoutExpired:
            self.reply(504, {"error":"YouTube-import duurde te lang."})
        except (OSError, ValueError):
            self.reply(500, {"error":"Audio-import mislukt op de bridge."})
        finally:
            LOCK.release()

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--bind", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8765)
    args = p.parse_args()
    print("Karaoke bridge:", f"http://{args.bind}:{args.port}/", flush=True)
    print("Bridge-sleutel:", TOKEN, flush=True)
    print("Gebruik bij voorkeur localhost of een private HTTPS Tailscale-verbinding.", flush=True)
    ThreadingHTTPServer((args.bind, args.port), Handler).serve_forever()
