"""Mixer storage and the rules for changing a mixer.

Each mixer is one JSON file in server/data/ (git-ignored). A single lock
guards every read-modify-write, which is plenty for one small server.

Who is who:
  - The social chair gets a secret host key when they create the mixer.
    Making groups and revealing need it.
  - Each browser makes up a random device id. Claiming a name ties it to that
    device, and only that device can save bids for the name.

What people can see (see `view`): everyone sees the roster, who has claimed a
name, and who has finished ranking. Only you see your own coins and your own
ranking. Nobody, the social chair included, sees how anyone else ranked them;
the only exception is a mutual #1 in 1-to-1 mode, which both people learn.
"""

from __future__ import annotations

import json
import os
import random
import re
import secrets
import threading
import time

import matching

BUDGET = matching.BUDGET
STEP = matching.STEP
DATA_DIR = os.environ.get("MIXER_DATA", os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
CODE_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
DEMO_CODE = "KXR4"
DEMO_HOST_KEY = "demo"  # anyone can run the demo mixer

_lock = threading.Lock()


class MixerError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


# ---------- storage ----------

def _path(code: str) -> str:
    if not re.fullmatch(r"[A-Z0-9]{4}", code):
        raise MixerError("No mixer with that code", 404)
    return os.path.join(DATA_DIR, f"{code}.json")


def _read(code: str) -> dict | None:
    try:
        with open(_path(code)) as f:
            return json.load(f)
    except FileNotFoundError:
        return None


def _write(m: dict) -> dict:
    os.makedirs(DATA_DIR, exist_ok=True)
    m["version"] = m.get("version", 0) + 1
    path = _path(m["code"])
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(m, f)
    os.replace(tmp, path)
    return m


def _load(code: str) -> dict:
    m = _read(code.upper())
    if m is None:
        raise MixerError("No mixer with that code", 404)
    return m


def _require_host(m: dict, host_key: str | None) -> None:
    if not host_key or not secrets.compare_digest(host_key, m["hostKey"]):
        raise MixerError("Only the social chair can do that", 403)


def _is_host(m: dict, host_key: str | None) -> bool:
    return bool(host_key) and secrets.compare_digest(host_key, m["hostKey"])


# ---------- people ----------

def _person(team: str, name: str, i: int, photo: str | None) -> dict:
    parts = name.split()
    first = parts[0] if parts else ""
    return {
        "id": f"{team}{i}-{re.sub(r'[^a-z0-9]', '', first.lower())}",
        "team": team,
        "first": first,
        "last": " ".join(parts[1:]),
        "photo": photo if isinstance(photo, str) and photo.startswith("https://") else None,
    }


def _clean_text(value, limit: int) -> str:
    return str(value or "").strip()[:limit]


# ---------- what a viewer gets ----------

def view(m: dict, device: str | None, host_key: str | None) -> dict:
    host = _is_host(m, host_key)
    mine = next((pid for pid, d in m["claims"].items() if device and d == device), None)
    out = {k: v for k, v in m.items() if k not in ("hostKey", "claims", "bids", "result")}
    out["claims"] = {pid: True for pid in m["claims"]}
    out["ranked"] = sorted(m["bids"])
    out["bids"] = {mine: m["bids"][mine]} if mine in m["bids"] else {}
    out["me"] = mine
    out["isHost"] = host

    r = m.get("result")
    if r and (host or m["status"] == "revealed"):
        rank_of = {}
        if mine:
            mine_ranks = r["rankOf"].get(mine, {})
            rank_of[mine] = mine_ranks
            group = next((g for g in r["groups"] if mine in g), [])
            for mate in group:
                if mate != mine and mine_ranks.get(mate) == 1 and r["rankOf"].get(mate, {}).get(mine) == 1:
                    rank_of[mate] = {mine: 1}  # mutual #1 is the only thing shared
        out["result"] = {**r, "rankOf": rank_of}
    else:
        out["result"] = None
    return out


# ---------- operations ----------

def create(body: dict) -> tuple[dict, str]:
    mode = body.get("mode")
    if mode not in ("pairs", "groups"):
        raise MixerError("Pick 1-to-1 or groups")
    teams_in = body.get("teams") or []
    if not isinstance(teams_in, list) or not 1 <= len(teams_in) <= 2:
        raise MixerError("A mixer needs one or two teams")

    teams = []
    for t in teams_in:
        key = t.get("key")
        if key not in ("a", "b"):
            raise MixerError("Bad team")
        people_in = t.get("people") or []
        if len(people_in) > 300:
            raise MixerError("That's too many people for one team")
        people, seen = [], set()
        for i, x in enumerate(people_in):
            name = _clean_text(x.get("name") if isinstance(x, dict) else x, 80)
            if not name:
                continue
            p = _person(key, name, i, x.get("photo") if isinstance(x, dict) else None)
            if p["id"] in seen:
                continue
            seen.add(p["id"])
            people.append(p)
        teams.append({
            "key": key,
            "label": _clean_text(t.get("label"), 60) or ("Team A" if key == "a" else "Team B"),
            "link": _clean_text(t.get("link"), 500),
            "people": people,
        })

    if mode == "pairs" and (len(teams) != 2 or not all(t["people"] for t in teams)):
        raise MixerError("1-to-1 needs people on both teams")
    if sum(len(t["people"]) for t in teams) < 2:
        raise MixerError("Add at least 2 people")

    size = body.get("groupSize") or 4
    if not isinstance(size, int) or not 2 <= size <= 20:
        raise MixerError("Group size must be between 2 and 20")

    host_key = secrets.token_urlsafe(16)
    with _lock:
        for _ in range(1000):
            code = "".join(random.choice(CODE_CHARS) for _ in range(4))
            if code != DEMO_CODE and _read(code) is None:
                break
        m = {
            "code": code,
            "name": _clean_text(body.get("name"), 80) or "Mixer",
            "mode": mode,
            "groupSize": size,
            "teams": teams,
            "claims": {},
            "bids": {},
            "status": "open",
            "result": None,
            "createdAt": int(time.time() * 1000),
            "hostKey": host_key,
        }
        _write(m)
    return m, host_key


def get(code: str) -> dict:
    return _load(code)


def claim(code: str, person_id: str, device: str | None) -> dict:
    if not device:
        raise MixerError("Missing device id")
    with _lock:
        m = _load(code)
        if person_id not in {p["id"] for p in matching.everyone(m)}:
            raise MixerError("That name isn't on this mixer")
        owner = m["claims"].get(person_id)
        if owner and owner != device:
            raise MixerError("Someone already claimed that name", 409)
        # one name per device
        for pid in [pid for pid, d in m["claims"].items() if d == device and pid != person_id]:
            if pid not in m["bids"]:
                del m["claims"][pid]
            else:
                raise MixerError("You already locked in as someone else on this device", 409)
        m["claims"][person_id] = device
        return _write(m)


def save_bids(code: str, person_id: str, bids: dict, device: str | None) -> dict:
    with _lock:
        m = _load(code)
        if m["status"] != "open":
            raise MixerError("Ranking is closed", 409)
        if not device or m["claims"].get(person_id) != device:
            raise MixerError("Claim your name first", 403)
        if not isinstance(bids, dict):
            raise MixerError("Bad bids")
        allowed = set(matching.candidates(m, person_id))
        clean = {}
        for pid, coins in bids.items():
            if pid not in allowed:
                raise MixerError("You can't spend coins on that person")
            if not isinstance(coins, int) or isinstance(coins, bool) or coins < 0 or coins % STEP:
                raise MixerError(f"Coins go in steps of {STEP}")
            if coins:
                clean[pid] = coins
        if sum(clean.values()) != BUDGET:
            raise MixerError(f"Spend exactly {BUDGET} coins")
        m["bids"][person_id] = clean
        return _write(m)


def close_and_match(code: str, host_key: str | None) -> dict:
    with _lock:
        m = _load(code)
        _require_host(m, host_key)
        if m["status"] == "revealed":
            raise MixerError("The groups are already out", 409)
        m["result"] = matching.run(m)
        m["status"] = "closed"
        return _write(m)


def reveal(code: str, host_key: str | None) -> dict:
    with _lock:
        m = _load(code)
        _require_host(m, host_key)
        if not m.get("result"):
            raise MixerError("Make the groups first", 409)
        m["status"] = "revealed"
        return _write(m)


# ---------- demo mixer ----------

DEMO_TEAMS = {
    "a": ("Men's Swim & Dive", "athletics.school.edu/sports/mens-swimming/roster",
          ["Alex Chen", "Ben Ortiz", "Chris Park", "Danny Reyes", "Eli Brooks", "Finn Walsh", "Gabe Kim",
           "Henry Moss", "Isaac Lee", "Jack Turner", "Kai Nguyen", "Leo Grant", "Marco Diaz", "Noah Patel"]),
    "b": ("Women's Water Polo", "athletics.school.edu/sports/womens-water-polo/roster",
          ["Maya Ross", "Priya Shah", "Jules Martin", "Sam Rivera", "Tess Cole", "Nina Lopez", "Ava Kim",
           "Bella Hart", "Cara Diaz", "Dani Fox", "Emma Wu", "Gia Russo"]),
}
DEMO_RANKED = {"Chris", "Eli", "Gabe", "Henry", "Jack", "Kai", "Leo", "Noah",
               "Maya", "Priya", "Sam", "Tess", "Ava", "Emma", "Gia", "Bella"}
DEMO_RANKING = {"Ben", "Isaac", "Jules", "Cara"}


def ensure_demo(reset: bool = False) -> None:
    """KXR4 always exists: 16 of 26 have ranked, Alex Chen is left for you."""
    with _lock:
        if not reset and _read(DEMO_CODE) is not None:
            return
        teams = [
            {"key": k, "label": label, "link": link,
             "people": [_person(k, n, i, None) for i, n in enumerate(names)]}
            for k, (label, link, names) in DEMO_TEAMS.items()
        ]
        m = {
            "code": DEMO_CODE, "name": "Swim × Water Polo, Saturday", "mode": "pairs", "groupSize": 4,
            "teams": teams, "claims": {}, "bids": {}, "status": "open", "result": None,
            "createdAt": int(time.time() * 1000), "hostKey": DEMO_HOST_KEY,
        }
        rng = random.Random(7)
        people = matching.everyone(m)
        alex = next(p for p in people if p["first"] == "Alex")
        for p in people:
            if p["first"] in DEMO_RANKING | DEMO_RANKED:
                m["claims"][p["id"]] = "demo"
            if p["first"] not in DEMO_RANKED:
                continue
            others = [q for q in people if q["team"] != p["team"]]
            rng.shuffle(others)
            if p["first"] == "Maya":  # Maya's #1 is Alex, so the demo player gets a good reveal
                others = [alex] + [q for q in others if q is not alex]
            m["bids"][p["id"]] = {q["id"]: c for q, c in zip(others[:5], [35, 25, 20, 10, 10])}
        _write(m)
