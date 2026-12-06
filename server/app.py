"""mixer.ai API server (standard library only for now).

    python3 server/app.py            # http://localhost:8000

Endpoints
    GET /api/health
    GET /api/roster?url=<roster page>   -> {"label": str|null, "people": [{"name", "photo"}], "source": str}

In development the Vite dev server proxies /api/* here (see frontend/vite.config.js).
The mixer storage endpoints and the call into backend/mechs.py will be added here later.
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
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

    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(parsed.query)

        if parsed.path == "/api/health":
            return self._send(200, {"ok": True})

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


def main() -> None:
    port = int(os.environ.get("PORT", "8000"))
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"mixer.ai API on http://127.0.0.1:{port}")
    httpd.serve_forever()


if __name__ == "__main__":
    main()
