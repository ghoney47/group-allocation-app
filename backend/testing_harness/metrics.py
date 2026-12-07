"""The three evaluation metrics, plus one instance diagnostic.

Every metric takes an allocation and a grouping and never learns which
mechanism produced the grouping — that is what makes the comparison fair.
"""

from itertools import combinations

from backend.prefs import Allocations


def _realised(alloc: Allocations, agent: int, group: list[int]) -> int:
    """Raw points `agent` has landed on the other members of `group`."""
    return sum(alloc[agent][m] for m in group if m != agent)


def _utility(alloc: Allocations, agent: int, group: list[int]) -> float:
    """`agent`'s utility for sitting in `group` — realised points over size.

    The single utility notion this module uses. `welfare` averages by group
    size, so the stability and efficiency metrics must average too: scoring
    welfare one way and deviations another would put two different utility
    functions on one scorecard.
    """
    return _realised(alloc, agent, group) / len(group)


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

    Compared on the same size-averaged utility as `welfare`. The denominators
    do not cancel: a swap leaves both group *sizes* unchanged, but each mover
    lands in a group of the other's size, so an agent moving from a pair to a
    trio has its own denominator change.
    """
    where = _index(groups)
    count = 0
    for i, j in combinations(sorted(alloc), 2):
        if where[i] == where[j]:
            continue
        mine, theirs = groups[where[i]], groups[where[j]]
        i_swapped = sum(alloc[i][m] for m in theirs if m != j) / len(theirs)
        j_swapped = sum(alloc[j][m] for m in mine if m != i) / len(mine)
        if i_swapped > _utility(alloc, i, mine) and j_swapped > _utility(alloc, j, theirs):
            count += 1
    return count


def pareto_improving_moves(
    alloc: Allocations, groups: list[list[int]], k: int
) -> int:
    """Moves of one agent into a group with room that leave nobody worse off.

    All three parties are checked, on the size-averaged utility `welfare` uses.
    Under raw sums the destination's members would gain automatically because
    allocations are non-negative, and only two checks would be needed — but
    averaging changes every denominator, so a member of a pair holding someone
    worth 100 drops from 50 to 33.3 when a third arrives and is strictly hurt.
    Averaging cuts the other way for those left behind: a smaller group divides
    by less, so departure often helps them.

    Counts moves, not agents — one agent with three legal destinations
    contributes three.
    """
    where = _index(groups)
    count = 0
    for agent in sorted(alloc):
        mine = groups[where[agent]]
        for i, destination in enumerate(groups):
            if i == where[agent] or len(destination) >= k:
                continue
            bigger = len(destination) + 1
            mover_gains = (
                sum(alloc[agent][m] for m in destination) / bigger
                > _utility(alloc, agent, mine)
            )
            if not mover_gains:
                continue
            arrivals_ok = all(
                (_realised(alloc, m, destination) + alloc[m][agent]) / bigger
                >= _utility(alloc, m, destination)
                for m in destination
            )
            if not arrivals_ok:
                continue
            smaller = len(mine) - 1
            leavers_ok = smaller == 0 or all(
                (_realised(alloc, m, mine) - alloc[m][agent]) / smaller
                >= _utility(alloc, m, mine)
                for m in mine
                if m != agent
            )
            if leavers_ok:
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
