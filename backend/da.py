"""Two-pool Deferred Acceptance for 1:1 matching.

Agents submit budget allocations as they do everywhere else in this project;
this mechanism uses only the ordinal ranking those allocations imply, discarding
the magnitudes (`prefs.ranking_from_allocation` does the conversion). It takes
rankings rather than allocations because order is all it consults.

The two-pool split is what makes DA legal: DA needs two sides, each
ranking the other. A single pool where anyone may pair with anyone is the
*stable roommates* problem, which DA does not solve and where a stable matching
is not even guaranteed to exist. The admin supplies the split; this module does
not choose it.
"""

from collections import deque

Rankings = dict[int, list[int]]


def deferred_acceptance(
    rankings: Rankings,
    pool_a: list[int],
    pool_b: list[int],
) -> tuple[list[tuple[int, int]], list[int], str]:
    """Match pool A against pool B, with A proposing.

    Agents submit ordinal rankings of the whole roster; each ranking is filtered
    down to the opposite pool, preserving relative order, because the pools are
    not known when preferences are collected.

    Returns `(pairs, unmatched, proposing_pool)`. Pairs are `(a_member,
    b_member)` sorted by `a_member`. Uneven pools leave the surplus side's
    agents in `unmatched` — they are returned for the admin to decide about,
    never paired with each other. `proposing_pool` is reported because the
    result is stable and optimal for whichever side proposed.
    """
    a_set, b_set = set(pool_a), set(pool_b)

    for name, pool, seen in (("A", pool_a, a_set), ("B", pool_b, b_set)):
        if len(pool) != len(seen):
            repeats = sorted({x for x in pool if pool.count(x) > 1})
            raise ValueError(
                f"pool {name} lists {repeats} more than once; a duplicate would "
                "report the same agent as both matched and unmatched"
            )

    overlap = a_set & b_set
    if overlap:
        raise ValueError(
            f"pools must be disjoint; {sorted(overlap)} appear in both"
        )
    for agent in sorted(a_set | b_set):
        if agent not in rankings:
            raise ValueError(f"agent {agent} is in a pool but submitted no ranking")

    # Filter each side's full-roster ranking down to the opposite pool.
    proposals = {a: deque(x for x in rankings[a] if x in b_set) for a in pool_a}
    # O(1) held-vs-proposer comparison for the receiving side.
    rank_of = {
        b: {a: i for i, a in enumerate(x for x in rankings[b] if x in a_set)}
        for b in pool_b
    }

    held: dict[int, int] = {}  # b -> the a it currently holds
    free = deque(pool_a)
    unmatched: list[int] = []

    while free:
        a = free.popleft()
        while proposals[a]:
            b = proposals[a].popleft()
            if a not in rank_of[b]:
                continue  # b never ranked a, so b will not hold a
            incumbent = held.get(b)
            if incumbent is None:
                held[b] = a
                break
            if rank_of[b][a] < rank_of[b][incumbent]:
                held[b] = a
                free.append(incumbent)
                break
        else:
            unmatched.append(a)  # exhausted its list without being held

    unmatched.extend(b for b in pool_b if b not in held)

    pairs = sorted((a, b) for b, a in held.items())
    return pairs, sorted(unmatched), "A"
