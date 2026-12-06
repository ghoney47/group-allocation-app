"""Pull player names and headshots from a college athletics roster page.

Supports the two site platforms most schools use:
  * SIDEARM Sports  (e.g. sagehens.com, cmsathletics.org): schema.org JSON-LD,
    with an HTML fallback for older templates.
  * WMT Digital     (e.g. gostanford.com): the Nuxt payload in __NUXT_DATA__.

Standard library only. Usage:
    python3 roster.py https://sagehens.com/sports/womens-water-polo/roster
"""

from __future__ import annotations

import html
import ipaddress
import json
import re
import socket
import sys
import urllib.error
import urllib.parse
import urllib.request

MAX_BYTES = 6_000_000
TIMEOUT = 12
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"


class RosterError(Exception):
    """A problem the user can fix (bad link, unsupported site, no players)."""


# ---------------------------------------------------------------- fetching

def _check_public_host(host: str) -> None:
    """Refuse links that point at this machine or a private network."""
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as e:
        raise RosterError(f"Couldn't find the site {host}") from e
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if not ip.is_global:
            raise RosterError("That link doesn't point to a public website")


class _SafeRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = urllib.parse.urlparse(newurl)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise RosterError("The site redirected somewhere unexpected")
        _check_public_host(parsed.hostname)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def normalize_url(raw: str) -> str:
    raw = (raw or "").strip()
    if not raw:
        raise RosterError("Paste a roster link first")
    if not re.match(r"^https?://", raw, re.I):
        raw = "https://" + raw
    parsed = urllib.parse.urlparse(raw)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise RosterError("That doesn't look like a web link")
    return raw


def fetch(url: str) -> tuple[str, str]:
    """Return (final_url, html)."""
    url = normalize_url(url)
    _check_public_host(urllib.parse.urlparse(url).hostname)
    opener = urllib.request.build_opener(_SafeRedirects)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html"})
    try:
        with opener.open(req, timeout=TIMEOUT) as resp:
            body = resp.read(MAX_BYTES + 1)
            final = resp.geturl()
            charset = resp.headers.get_content_charset() or "utf-8"
    except urllib.error.HTTPError as e:
        raise RosterError(f"The site answered with error {e.code}. Check the link.") from e
    except (urllib.error.URLError, TimeoutError, socket.timeout) as e:
        raise RosterError("Couldn't reach that site. Check the link.") from e
    if len(body) > MAX_BYTES:
        raise RosterError("That page is too big to be a roster")
    return final, body.decode(charset, errors="replace")


# ---------------------------------------------------------------- parsing

def _clean(s) -> str:
    return re.sub(r"\s+", " ", html.unescape(str(s or ""))).strip()


def _abs(base: str, src: str | None) -> str | None:
    if not src:
        return None
    return urllib.parse.urljoin(base, html.unescape(src))


def _parse_jsonld(page: str, base: str) -> list[dict]:
    """SIDEARM: <script type="application/ld+json"> ListItem -> item[Person]."""
    people = []
    for block in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', page, re.S | re.I):
        try:
            data = json.loads(block)
        except ValueError:
            continue
        for node in data if isinstance(data, list) else [data]:
            if not isinstance(node, dict):
                continue
            items = node.get("item")
            if not isinstance(items, list):
                continue
            for p in items:
                if isinstance(p, dict) and p.get("@type") == "Person" and p.get("name"):
                    img = p.get("image")
                    url = img.get("url") if isinstance(img, dict) else img if isinstance(img, str) else None
                    people.append({"name": _clean(p["name"]), "photo": _abs(base, url)})
    return people


def _parse_sidearm_html(page: str, base: str) -> list[dict]:
    """Older SIDEARM templates: the headshot link is labelled "<Name> - View Profile"."""
    people = []
    for block in re.findall(r'sidearm-roster-player-image(.*?)</a>', page, re.S):
        m = re.search(r'aria-label="([^"]+?) - View Profile"', block)
        if not m:
            continue
        img = re.search(r'(?:data-src|src)="([^"]+)"', block)
        src = img.group(1) if img and not img.group(1).startswith("data:") else None
        people.append({"name": _clean(m.group(1)), "photo": _abs(base, src)})
    return people


def _parse_nuxt(page: str, base: str) -> list[dict]:
    """WMT Digital: devalue-encoded array in <script id="__NUXT_DATA__">.

    Roster entries are objects with both `player` and `jersey_number`; `player`
    points at the person (first_name/last_name) and `photo` at an image with `url`.
    Coaches live under a different key, so they're skipped automatically.
    """
    m = re.search(r'<script[^>]*id="__NUXT_DATA__"[^>]*>(.*?)</script>', page, re.S)
    if not m:
        return []
    try:
        a = json.loads(m.group(1))
    except ValueError:
        return []

    def at(i):
        return a[i] if isinstance(i, int) and 0 <= i < len(a) else None

    people = []
    for v in a:
        if not (isinstance(v, dict) and "player" in v and "jersey_number" in v):
            continue
        player = at(v["player"])
        if not isinstance(player, dict):
            continue
        first, last = at(player.get("first_name")), at(player.get("last_name"))
        if not isinstance(first, str) or not first.strip():
            continue
        photo = at(v.get("photo"))
        if not isinstance(photo, dict):
            photo = at(player.get("master_photo"))
        url = at(photo.get("url")) if isinstance(photo, dict) else None
        people.append({
            "name": _clean(f"{first} {last if isinstance(last, str) else ''}"),
            "photo": _abs(base, url) if isinstance(url, str) else None,
        })
    return people


def _team_label(page: str) -> str | None:
    m = re.search(r"<title>(.*?)</title>", page, re.S | re.I)
    if not m:
        return None
    title = _clean(m.group(1))
    # "Women's Water Polo 2027 - Stanford Cardinal - Official ..." -> "Women's Water Polo"
    first = re.split(r"\s+[-|–]\s+", title)[0]
    first = re.sub(r"\b(19|20)\d{2}(-\d{2,4})?\b", "", first)
    first = re.sub(r"\broster\b", "", first, flags=re.I)
    first = _clean(first).strip(" -|–")
    return first or None


def _label_from_url(url: str) -> str | None:
    """/sports/mens-swimming-and-diving/roster -> "Men's Swimming and Diving"."""
    m = re.search(r"/sports/([a-z0-9-]+)", urllib.parse.urlparse(url).path, re.I)
    if not m:
        return None
    words = m.group(1).lower().split("-")
    fixes = {"mens": "Men's", "womens": "Women's", "and": "and", "xc": "XC"}
    return " ".join(fixes.get(w, w.capitalize()) for w in words if w)


def parse(page: str, base: str) -> dict:
    people = _parse_jsonld(page, base) or _parse_sidearm_html(page, base) or _parse_nuxt(page, base)
    seen, unique = set(), []
    for p in people:
        key = p["name"].lower()
        if p["name"] and key not in seen:
            seen.add(key)
            unique.append(p)
    return {"label": _label_from_url(base) or _team_label(page), "people": unique}


def scrape(url: str) -> dict:
    final, page = fetch(url)
    result = parse(page, final)
    if not result["people"]:
        raise RosterError("Couldn't find any players on that page. Make sure it's the team's roster page.")
    result["source"] = final
    return result


if __name__ == "__main__":
    out = scrape(sys.argv[1])
    print(json.dumps(out, indent=2))
