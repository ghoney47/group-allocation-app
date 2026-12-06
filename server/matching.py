"""Bridge between a mixer and Gavin's mechanisms in backend/.

    1-to-1 mode -> backend.da.deferred_acceptance (team A proposes)
    groups mode -> backend.ttc.allocate_groups (TTC + budgeted Borda)

The frontend stores people by string id and bids as {other_id: coins}. The
mechanisms want integer agent ids, so this module maps between the two and
returns the shape the frontend renders:

    {groups, unmatched, rankOf, algorithm, seed, stats}

People who never ranked get random coins (spread over a few random people),
so they still take part.
"""

from __future__ import annotations

import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend.da import deferred_acceptance  # noqa: E402
from backend.ttc import allocate_groups  # noqa: E402

BUDGET = 100
STEP = 5


def everyone(m: dict) -> list[dict]:
    return [p for t in m["teams"] for p in t["people"]]


def candidates(m: dict, pid: str) -> list[str]:
    """Who `pid` may spend coins on: the other team in 1-to-1, everyone else in groups."""
    me = next(p for p in everyone(m) if p["id"] == pid)
    return [
        p["id"] for p in everyone(m)
        if p["id"] != pid and (m["mode"] == "groups" or p["team"] != me["team"])
    ]


def random_bids(cands: list[str], rng: random.Random) -> dict[str, int]:
    """100 coins in 5-coin chunks over up to 5 random people."""
    if not cands:
        return {}
    picks = rng.sample(cands, min(5, len(cands)))
    units = [1] * len(picks)
    for _ in range(BUDGET // STEP - len(picks)):
        units[rng.randrange(len(picks))] += 1
    return {pid: u * STEP for pid, u in zip(picks, units)}


def _is_stable(pairs: list[list[str]], prefs: dict[str, list[str]]) -> bool:
    partner = {}
    for a, b in pairs:
        partner[a], partner[b] = b, a

    def prefers(x: str, y: str) -> bool:
        cur = partner.get(x)
        return cur is None or prefs[x].index(y) < prefs[x].index(cur)

    for a, plist in prefs.items():
        for b in plist:
            if partner.get(a) == b:
                break
            if prefers(a, b) and prefers(b, a):
                return False
    return True


def run(m: dict, seed: int | None = None) -> dict:
    if seed is None:
        seed = random.randrange(2**32)
    rng = random.Random(seed)

    people = [p["id"] for p in everyone(m)]
    if len(people) < 2:
        raise ValueError("A mixer needs at least 2 people")

    bids: dict[str, dict[str, int]] = {}
    for pid in people:
        b = m["bids"].get(pid)
        bids[pid] = dict(b) if b else random_bids(candidates(m, pid), rng)

    # Each person's full preference list over their candidates: by coins,
    # ties (including all the zeros) broken randomly.
    prefs: dict[str, list[str]] = {}
    for pid in people:
        cands = candidates(m, pid)
        noise = {c: rng.random() for c in cands}
        prefs[pid] = sorted(cands, key=lambda c: (-bids[pid].get(c, 0), noise[c]))
    rank_of = {pid: {c: i + 1 for i, c in enumerate(plist)} for pid, plist in prefs.items()}

    to_int = {pid: i for i, pid in enumerate(people)}
    to_id = {i: pid for pid, i in to_int.items()}

    stable = None
    if m["mode"] == "pairs":
        team_a, team_b = m["teams"][0]["people"], m["teams"][1]["people"]
        rankings = {to_int[pid]: [to_int[c] for c in plist] for pid, plist in prefs.items()}
        pairs, unmatched_ints, _ = deferred_acceptance(
            rankings,
            [to_int[p["id"]] for p in team_a],
            [to_int[p["id"]] for p in team_b],
        )
        groups = [[to_id[a], to_id[b]] for a, b in pairs]
        unmatched = [to_id[i] for i in unmatched_ints]
        stable = _is_stable(groups, prefs)
        algorithm = "Deferred acceptance (team A proposes)"
    else:
        alloc = {
            to_int[pid]: {to_int[c]: int(bids[pid].get(c, 0)) for c in people if c != pid}
            for pid in people
        }
        k = max(2, int(m.get("groupSize") or 4))
        int_groups, seed = allocate_groups(alloc, k, budget=BUDGET, seed=seed)
        groups = [[to_id[i] for i in g] for g in int_groups]
        unmatched = []
        algorithm = "Top trading cycles + budgeted Borda"

    top_pick = mutual_first = matched = 0
    for g in groups:
        for pid in g:
            matched += 1
            best = min((rank_of[pid].get(x, 99) for x in g if x != pid), default=99)
            if best <= 3:
                top_pick += 1
        if len(g) == 2 and rank_of[g[0]].get(g[1]) == 1 and rank_of[g[1]].get(g[0]) == 1:
            mutual_first += 1

    return {
        "groups": groups,
        "unmatched": unmatched,
        "rankOf": rank_of,
        "algorithm": algorithm,
        "seed": seed,
        "stats": {
            "topPick": top_pick,
            "matchedPeople": matched,
            "mutualFirst": mutual_first,
            "groupCount": len(groups),
            "stable": stable,
        },
    }
