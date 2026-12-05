"""Preference input contract and Borda scoring.

Every agent distributes a fixed budget `B` over all other agents. That
allocation *is* the agent's weighted Borda score — there is no separate
ordinal-to-points conversion step. The two scoring functions here are the
Borda aggregation: summing those per-agent allocations in each direction.
"""

Allocations = dict[int, dict[int, int]]


def validate_allocations(alloc: Allocations, budget: int = 100) -> None:
    """Raise ValueError unless every agent spends exactly `budget` on others.

    Malformed input is a bug in the caller's data, so it raises rather than
    being normalised away: a budget that silently rescales would change the
    mechanism's input without anyone noticing.
    """
    agents = set(alloc)
    for agent in sorted(agents):
        points = alloc[agent]

        if agent in points:
            raise ValueError(
                f"agent {agent} allocated {points[agent]} to itself; "
                "agents may not spend budget on themselves"
            )

        for other, value in sorted(points.items()):
            if not isinstance(value, int) or value < 0:
                raise ValueError(
                    f"agent {agent} allocated {value!r} to agent {other}; "
                    "allocations must be non-negative integers"
                )

        expected = agents - {agent}
        if set(points) != expected:
            missing = sorted(expected - set(points))
            unknown = sorted(set(points) - expected)
            detail = []
            if missing:
                detail.append(f"missing {missing}")
            if unknown:
                detail.append(f"unknown {unknown}")
            raise ValueError(
                f"agent {agent} must allocate to every other agent "
                f"(possibly 0): {', '.join(detail)}"
            )

        total = sum(points.values())
        if total != budget:
            raise ValueError(
                f"agent {agent} allocated {total}, but the budget is {budget}"
            )


def agent_score(alloc: Allocations, agent: int, group: list[int]) -> int:
    """How much of `agent`'s budget sits on the current members of `group`."""
    return sum(alloc[agent][member] for member in group)


def group_score(alloc: Allocations, group: list[int], agent: int) -> int:
    """How much of `group`'s members' budgets sits on `agent`.

    The Borda aggregation: a group's score for an outsider is the sum of its
    members' own allocations to that outsider.
    """
    return sum(alloc[member][agent] for member in group)


def ranking_from_allocation(alloc: Allocations, agent: int) -> list[int]:
    """`agent`'s ordinal ranking of the others, best first.

    Agents only ever submit budget allocations; this is how that one roster
    reaches the 1:1 deferred-acceptance mechanism, which uses the order the
    points imply and discards how far apart they are. Ties break by agent id,
    which keeps it deterministic. DA's own contract takes rankings because
    order is all it consults — requiring allocations would overstate its input.
    """
    return sorted(alloc[agent], key=lambda other: (-alloc[agent][other], other))


def agent_group_utility(alloc: Allocations, agent: int, group: list[int]) -> float:
    """`agent`'s utility for joining `group`: its *average* affinity for members.

    The averaging is the whole point. Summing over members makes a group's
    attractiveness grow with its size, so three lukewarm members outrank one
    beloved one, every agent prefers whichever group is currently largest, and
    groups fill one at a time instead of in parallel — which concentrated every
    unused seat into a single group. See `ttc.allocate_groups`.

    `group_score` is deliberately left as a plain sum: for a fixed group it is
    summed over the same members for every candidate agent, so dividing by the
    group's size is a constant factor and cannot change which agent it ranks
    highest. Only this direction carries the size bias.
    """
    return agent_score(alloc, agent, group) / len(group)
