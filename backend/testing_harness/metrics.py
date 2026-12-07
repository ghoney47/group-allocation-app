"""The three evaluation metrics, plus one instance diagnostic.

Every metric takes an allocation and a grouping and never learns which
mechanism produced the grouping — that is what makes the comparison fair.
"""

from itertools import combinations

from backend.prefs import Allocations


def _realised(alloc: Allocations, agent: int, group: list[int]) -> int:
    """Raw points `agent` has landed on the other members of `group`."""
    return sum(alloc[agent][m] for m in group if m != agent)


def _index(groups: list[list[int]]) -> dict[int, int]:
    return {agent: i for i, group in enumerate(groups) for agent in group}


def welfare(alloc: Allocations, groups: list[list[int]]) -> float:
    """Total utility, with each agent's share **averaged by its group size**.

    `u_i = (Σ_{j ∈ G(i), j≠i} alloc[i][j]) / |G(i)|`. A singleton scores 0 and
    the `|G(i)|` denominator produces that without a special case.

    Averaging reduces but does not remove the advantage larger groups have: an
    agent's realised points cap at the budget regardless of size, but the
    expected share captured scales with the number of groupmates, leaving a
    residual factor of `(|G|-1)/|G|`. Report size profiles alongside this
    number, and make headline comparisons where `k` divides `n`.
    """
    return sum(
        _realised(alloc, agent, group) / len(group)
        for group in groups
        for agent in group
    )


def blocking_pairs(alloc: Allocations, groups: list[list[int]]) -> int:
    """Unordered pairs in different groups who would both gain by swapping.

    Deliberately ignores what the swap does to the other members of either
    group: a blocking pair is a deviation the pair alone can want, which is what
    makes this a stability measure rather than an efficiency one.

    Compared on raw sums, not on `welfare`'s size-averaged utility — a swap
    leaves both group sizes unchanged, so the denominator would cancel anyway.
    """
    where = _index(groups)
    current = {
        agent: _realised(alloc, agent, groups[where[agent]]) for agent in alloc
    }

    count = 0
    for i, j in combinations(sorted(alloc), 2):
        if where[i] == where[j]:
            continue
        i_swapped = sum(alloc[i][m] for m in groups[where[j]] if m != j)
        j_swapped = sum(alloc[j][m] for m in groups[where[i]] if m != i)
        if i_swapped > current[i] and j_swapped > current[j]:
            count += 1
    return count


def pareto_improving_moves(
    alloc: Allocations, groups: list[list[int]], k: int
) -> int:
    """Moves of one agent into a group with room that leave nobody worse off.

    Because allocations are non-negative, every member of the destination
    weakly gains automatically, so only two conditions remain: the mover
    strictly gains, and everyone left behind gave the mover zero.

    Counts moves, not agents — one agent with three legal destinations
    contributes three.
    """
    where = _index(groups)
    count = 0
    for agent in sorted(alloc):
        mine = groups[where[agent]]
        if any(alloc[m][agent] != 0 for m in mine if m != agent):
            continue  # someone left behind would be hurt
        current = _realised(alloc, agent, mine)
        for i, destination in enumerate(groups):
            if i == where[agent] or len(destination) >= k:
                continue
            if sum(alloc[agent][m] for m in destination) > current:
                count += 1
    return count


def zero_fraction(alloc: Allocations) -> float:
    """Share of ordered agent pairs scored at zero.

    A direct read on what the budget is costing in expressiveness: at a small
    budget most allocations round to nothing and ties start doing the
    allocating.
    """
    values = [v for points in alloc.values() for v in points.values()]
    return sum(1 for v in values if v == 0) / len(values)
