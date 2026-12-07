"""mixer.ai API server.

    .venv/bin/python server/app.py     # http://127.0.0.1:8000

Endpoints
    GET  /api/health
    GET  /api/info                      -> {"lan": "http://192.168.x.x"} for share links
    GET  /api/roster?url=<roster page>  -> {"label", "people": [{"name", "photo"}], "source"}
    POST /api/mixers                    -> {"mixer", "hostKey"}       body: {name, mode, groupSize, teams}
    GET  /api/mixers/CODE               -> mixer (what this viewer may see)
    POST /api/mixers/CODE/claim         body: {personId}
    POST /api/mixers/CODE/bids          body: {personId, bids}
    POST /api/mixers/CODE/match         social chair only: runs backend/ (DA or TTC)
    POST /api/mixers/CODE/reveal        social chair only
    POST /api/demo/reset                starts the KXR4 demo over

Headers: X-Device (random id per browser), X-Host-Key (social chair's key).

Development: the Vite dev server proxies /api/* here (see frontend/vite.config.js).
Production: run `npm run build` in frontend/ and this server also serves the
website from frontend/dist. Settings come from the environment:
    HOST (default 127.0.0.1; use 0.0.0.0 on a host), PORT (default 8000),
    MIXER_DATA (where mixers are saved, default server/data).
"""

from __future__ import annotations

import json
import mimetypes
import os
import re
import socket
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mixers  # noqa: E402
from roster import RosterError, scrape  # noqa: E402

CACHE_SECONDS = 600
_cache: dict[str, tuple[float, dict]] = {}

DIST = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "frontend", "dist"))

# Simple per-IP limits so a public server can't be spammed.
LIMITS = {"create": (20, 3600), "roster": (30, 60), "write": (120, 60)}  # (requests, seconds)
_hits: dict[tuple[str, str], list[float]] = {}
_hits_lock = threading.Lock()


def _allowed(ip: str, kind: str) -> bool:
    with _hits_lock:
        return _allowed_locked(ip, kind)


def _allowed_locked(ip: str, kind: str) -> bool:
    count, window = LIMITS[kind]
    now = time.time()
    recent = [t for t in _hits.get((ip, kind), []) if now - t < window]
    if len(recent) >= count:
        _hits[(ip, kind)] = recent
        return False
    recent.append(now)
    _hits[(ip, kind)] = recent
    if len(_hits) > 10000:  # forget idle clients
        for key in [k for k, v in _hits.items() if now - v[-1] > 3600]:
            del _hits[key]
    return True


class Handler(BaseHTTPRequestHandler):
    server_version = "mixer.ai"
    protocol_version = "HTTP/1.1"

    def _send(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _client_ip(self) -> str:
        # Hosts like Render/Railway put the real client first in X-Forwarded-For.
        fwd = self.headers.get("X-Forwarded-For")
        return fwd.split(",")[0].strip() if fwd else self.client_address[0]

    def _static(self, path: str) -> None:
        """Serve the built website; unknown paths get index.html (client-side routes)."""
        if not os.path.isdir(DIST):
            return self._send(404, {"error": "Website not built. Run npm run build in frontend/."})
        target = os.path.realpath(os.path.join(DIST, urllib.parse.unquote(path).lstrip("/")))
        if not target.startswith(DIST + os.sep) or not os.path.isfile(target):
            target = os.path.join(DIST, "index.html")
        with open(target, "rb") as f:
            body = f.read()
        ctype = mimetypes.guess_type(target)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "image/svg+xml"):
            ctype += "; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        hashed = os.sep + "assets" + os.sep in target
        self.send_header("Cache-Control", "public, max-age=31536000, immutable" if hashed else "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json_body(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if length > 2_000_000:
            raise mixers.MixerError("Request too large", 413)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            body = json.loads(raw or b"{}")
        except ValueError:
            raise mixers.MixerError("Bad JSON") from None
        if not isinstance(body, dict):
            raise mixers.MixerError("Bad JSON")
        return body

    def _view(self, m: dict) -> dict:
        return mixers.view(m, self.headers.get("X-Device"), self.headers.get("X-Host-Key"))

    def do_POST(self) -> None:  # noqa: N802
        path = urllib.parse.urlparse(self.path).path
        try:
            kind = "create" if path == "/api/mixers" else "write"
            if not _allowed(self._client_ip(), kind):
                return self._send(429, {"error": "Too many requests. Wait a minute and try again."})
            body = self._json_body()
            if path == "/api/mixers":
                m, key = mixers.create(body)
                return self._send(200, {"mixer": mixers.view(m, None, key), "hostKey": key})
            if path == "/api/demo/reset":
                mixers.ensure_demo(reset=True)
                return self._send(200, {"ok": True})
            hit = re.fullmatch(r"/api/mixers/([A-Za-z0-9]{4})/(claim|bids|match|reveal)", path)
            if not hit:
                return self._send(404, {"error": "Not found"})
            code, action = hit.group(1).upper(), hit.group(2)
            device, host_key = self.headers.get("X-Device"), self.headers.get("X-Host-Key")
            if action == "claim":
                m = mixers.claim(code, str(body.get("personId") or ""), device)
            elif action == "bids":
                m = mixers.save_bids(code, str(body.get("personId") or ""), body.get("bids"), device)
            elif action == "match":
                m = mixers.close_and_match(code, host_key)
            else:
                m = mixers.reveal(code, host_key)
            return self._send(200, self._view(m))
        except mixers.MixerError as e:
            return self._send(e.status, {"error": str(e)})
        except Exception:  # noqa: BLE001
            self.log_exception()
            return self._send(500, {"error": "Something went wrong on the server. Try again."})

    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(parsed.query)

        if parsed.path == "/api/health":
            return self._send(200, {"ok": True})

        if parsed.path == "/api/info":
            return self._send(200, {"lan": _lan_ip()})

        hit = re.fullmatch(r"/api/mixers/([A-Za-z0-9]{4})", parsed.path)
        if hit:
            try:
                return self._send(200, self._view(mixers.get(hit.group(1).upper())))
            except mixers.MixerError as e:
                return self._send(e.status, {"error": str(e)})

        if parsed.path == "/api/roster":
            url = (query.get("url") or [""])[0]
            hit = _cache.get(url)
            if hit and time.time() - hit[0] < CACHE_SECONDS:
                return self._send(200, hit[1])
            if not _allowed(self._client_ip(), "roster"):
                return self._send(429, {"error": "Too many imports. Wait a minute and try again."})
            try:
                result = scrape(url)
            except RosterError as e:
                return self._send(400, {"error": str(e)})
            except Exception:  # noqa: BLE001
                self.log_exception()
                return self._send(502, {"error": "Something went wrong reading that page. Try again or add names by hand."})
            if len(_cache) > 500:
                _cache.clear()
            _cache[url] = (time.time(), result)
            return self._send(200, result)

        if parsed.path.startswith("/api/"):
            return self._send(404, {"error": "Not found"})
        self._static(parsed.path)

    def do_HEAD(self) -> None:  # noqa: N802
        self.do_GET()  # same headers, no body (see _send/_static)

    def log_exception(self) -> None:
        import traceback
        traceback.print_exc()


def _lan_ip() -> str | None:
    """This computer's address on the local network, so phones on the same wifi can open links."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))  # UDP connect sends nothing; it just picks a route
            ip = s.getsockname()[0]
        return None if ip.startswith("127.") else ip
    except OSError:
        return None


def main() -> None:
    mixers.ensure_demo()
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8000"))
    httpd = ThreadingHTTPServer((host, port), Handler)
    print(f"mixer.ai on http://{host}:{port}" + ("" if os.path.isdir(DIST) else " (API only: frontend/dist not built)"), flush=True)
    httpd.serve_forever()


if __name__ == "__main__":
    main()
