"""Synthetic instance generators for the evaluation harness.

Two families, because they answer different questions. `random_instance`
carries no structure, so mechanisms tend to look alike — it is the null case.
`clustered_instance` plants latent cliques the size of a target group, so a
perfect allocation exists and mechanisms actually separate.
"""

import random

from backend.prefs import Allocations


def _spend(
    rng: random.Random,
    targets: list[int],
    amount: int,
    floor_at_one: bool = False,
) -> dict[int, int]:
    """Distribute exactly `amount` over `targets` with lopsided weights.

    Weights are squared uniforms rather than flat ones, so an agent has clear
    favourites instead of near-equal regard for everyone — flat preferences make
    every mechanism look the same.

    The rounding remainder goes to the **largest fractional parts**, with ties
    broken by the rng. Handing it to the first target instead correlated
    preferences with agent id: at a budget of 3 over 11 others, 93% of agents
    ended up spending their entire budget on their lowest-id partner, so the
    low end of a budget sweep measured id ordering rather than preference
    coarseness.

    `floor_at_one` guarantees every target at least 1 point when `amount`
    allows it. Only the inside-clique spend asks for it: without the floor the
    lopsided weights zero out a clique-mate a few percent of the time, and a
    clique-mate scored at zero is indistinguishable from an outsider, which
    defeats `clustered_instance(noise=0.0)`.

    It is deliberately **off** everywhere else. Zeros carry information: a
    strictly-Pareto-improving move requires everyone left behind to have scored
    the mover at exactly zero, so flooring every allocation would silence that
    metric completely at generous budgets. Zeros are also unavoidable when
    `amount` is smaller than the number of targets, which is the tiny-budget
    coarseness the budget sweep exists to measure.
    """
    if not targets:
        return {}
    if amount <= 0:
        return {t: 0 for t in targets}

    floor = 1 if floor_at_one and amount >= len(targets) else 0
    spare = amount - floor * len(targets)

    weights = [rng.random() ** 2 for _ in targets]
    total = sum(weights)
    if total == 0:  # astronomically unlikely, but division would fail
        weights = [1.0] * len(targets)
        total = float(len(targets))

    exact = [spare * w / total for w in weights]
    points = [floor + int(e) for e in exact]

    leftover = amount - sum(points)
    if leftover:
        jitter = [rng.random() for _ in targets]
        by_fraction = sorted(
            range(len(targets)), key=lambda i: (-(exact[i] % 1), jitter[i])
        )
        for i in by_fraction[:leftover]:
            points[i] += 1
    return dict(zip(targets, points))


def random_instance(n: int, rng: random.Random, budget: int = 100) -> Allocations:
    """`n` agents each spending `budget` over the others, with no structure."""
    if n < 2:
        raise ValueError(f"need at least 2 agents, got {n}: one agent has nobody to allocate to")
    return {
        i: _spend(rng, [j for j in range(n) if j != i], budget) for i in range(n)
    }


def clustered_instance(
    n: int,
    k: int,
    rng: random.Random,
    budget: int = 100,
    noise: float = 0.2,
) -> Allocations:
    """`n` agents in consecutive latent cliques of size `k`.

    Each agent spends `(1 - noise)` of its budget inside its own clique and the
    rest outside. `noise` is the dial that makes the problem hard: at 0.0 the
    cliques are trivially findable, which is a useful floor for sanity-checking
    a mechanism.

    An agent whose clique has no other members spends everything outside —
    `noise=0.0` cannot be honoured for a clique of one, and that is correct
    behaviour rather than an error. The mirror case, `k >= n`, puts everyone in
    one clique and spends everything inside.
    """
    if n < 2:
        raise ValueError(f"need at least 2 agents, got {n}: one agent has nobody to allocate to")
    if k < 1:
        raise ValueError(f"clique size k must be at least 1, got {k}")
    if not 0.0 <= noise <= 1.0:
        raise ValueError(f"noise must be a fraction in [0, 1], got {noise}")

    cliques = [list(range(start, min(start + k, n))) for start in range(0, n, k)]
    clique_of = {agent: clique for clique in cliques for agent in clique}

    alloc: Allocations = {}
    for i in range(n):
        mates = [j for j in clique_of[i] if j != i]
        outsiders = [j for j in range(n) if j != i and j not in clique_of[i]]

        inside = round((1 - noise) * budget) if mates else 0
        if not outsiders:
            inside = budget

        points = _spend(rng, mates, inside, floor_at_one=True)
        points.update(_spend(rng, outsiders, budget - inside))
        alloc[i] = points
    return alloc
