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
In development the Vite dev server proxies /api/* here (see frontend/vite.config.js).
"""

from __future__ import annotations

import json
import os
import re
import socket
import sys
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mixers  # noqa: E402
from roster import RosterError, scrape  # noqa: E402

CACHE_SECONDS = 600
_cache: dict[str, tuple[float, dict]] = {}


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
            try:
                result = scrape(url)
            except RosterError as e:
                return self._send(400, {"error": str(e)})
            except Exception:  # noqa: BLE001
                self.log_exception()
                return self._send(502, {"error": "Something went wrong reading that page. Try again or add names by hand."})
            _cache[url] = (time.time(), result)
            return self._send(200, result)

        self._send(404, {"error": "Not found"})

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
    port = int(os.environ.get("PORT", "8000"))
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"mixer.ai API on http://127.0.0.1:{port}")
    httpd.serve_forever()


if __name__ == "__main__":
    main()
