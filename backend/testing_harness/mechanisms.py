"""The four mechanisms under comparison, behind one calling convention.

Each takes `(alloc, k, seed, budget)` and returns `list[list[int]]` with
exactly `ceil(n/k)` groups. Every one shuffles with the same seeded idiom, so
re-running a mechanism on a seed reproduces its result exactly and all four can
be given the same seeds.

- `ttc` — the project's mechanism, called unchanged.
- `sd_join` — a **constructed control**, not a mechanism from the literature:
  same market shape as TTC, greedy-in-order instead of cycles, so the
  head-to-head isolates the allocation rule.
- `sd_team` — the standard serial dictatorship for team formation.
  Strategyproof, and Pareto efficient under strict preferences.
- `random_allocation` — the "why not just shuffle" baseline.
"""

import random
from math import ceil
from typing import Callable

from backend.prefs import Allocations, agent_group_utility
from backend.ttc import allocate_groups


def _shuffled(alloc: Allocations, seed: int) -> tuple[list[int], random.Random]:
    """A seeded agent order, independent of dict insertion order."""
    rng = random.Random(seed)
    agents = sorted(alloc)
    return rng.sample(agents, len(agents)), rng


def ttc(
    alloc: Allocations, k: int, seed: int, budget: int = 100
) -> list[list[int]]:
    """The project's modified generalized TTC, unchanged."""
    groups, _ = allocate_groups(alloc, k, budget, seed)
    return groups


def sd_join(
    alloc: Allocations, k: int, seed: int, budget: int = 100
) -> list[list[int]]:
    """Each agent in random order joins the open group it values most."""
    order, rng = _shuffled(alloc, seed)
    groups: list[list[int]] = [[] for _ in range(ceil(len(order) / k))]

    for agent in order:
        open_groups = [i for i, g in enumerate(groups) if len(g) < k]
        # An empty group scores 0: agent_group_utility divides by len(group)
        # and must not be called on one.
        scores = {
            i: agent_group_utility(alloc, agent, groups[i]) if groups[i] else 0.0
            for i in open_groups
        }
        best = max(scores.values())
        groups[rng.choice([i for i in open_groups if scores[i] == best])].append(agent)
    return groups


def sd_team(
    alloc: Allocations, k: int, seed: int, budget: int = 100
) -> list[list[int]]:
    """Each dictator in turn assembles its own full team from whoever remains."""
    order, _ = _shuffled(alloc, seed)
    unassigned = set(order)
    groups = []

    for agent in order:
        if agent not in unassigned:
            continue
        unassigned.discard(agent)
        pool = sorted(unassigned, key=lambda j: (-alloc[agent][j], j))
        team = [agent, *pool[: k - 1]]
        unassigned.difference_update(team)
        groups.append(team)
    return groups


def random_allocation(
    alloc: Allocations, k: int, seed: int, budget: int = 100
) -> list[list[int]]:
    """Shuffle and deal, filling each group to `k` before starting the next."""
    order, _ = _shuffled(alloc, seed)
    return [order[i : i + k] for i in range(0, len(order), k)]


MECHANISMS: dict[str, Callable[..., list[list[int]]]] = {
    "ttc": ttc,
    "sd_join": sd_join,
    "sd_team": sd_team,
    "random": random_allocation,
}
