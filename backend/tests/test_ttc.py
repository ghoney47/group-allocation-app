import random
from math import ceil

import pytest

from backend.prefs import validate_allocations
from backend.ttc import _run_round, allocate_groups


def uniform_alloc(n: int) -> dict[int, dict[int, int]]:
    """Every agent splits 100 as evenly as integers allow over the other n-1.

    The remainder goes to the lowest ids, so scores are near-identical and
    tie-breaking does most of the work — a deliberately uninformative roster.
    """
    alloc = {}
    for i in range(n):
        others = [j for j in range(n) if j != i]
        base, rem = divmod(100, len(others))
        alloc[i] = {j: base + (1 if pos < rem else 0) for pos, j in enumerate(others)}
    return alloc


# 4 agents in two reciprocal pairs: 0<->1 and 2<->3.
RECIPROCAL = {
    0: {1: 100, 2: 0, 3: 0},
    1: {0: 100, 2: 0, 3: 0},
    2: {3: 100, 0: 0, 1: 0},
    3: {2: 100, 0: 0, 1: 0},
}


def test_group_count_is_ceil_n_over_k():
    # Review Focus 3: 7 agents, k=3 -> ceil(7/3) = 3 groups, remainder absorbed
    groups, _ = allocate_groups(uniform_alloc(7), k=3, seed=1)
    assert len(groups) == 3
    assert sum(len(g) for g in groups) == 7
    assert all(1 <= len(g) <= 3 for g in groups)


def test_every_agent_assigned_exactly_once():
    groups, _ = allocate_groups(uniform_alloc(7), k=3, seed=1)
    placed = [a for g in groups for a in g]
    assert sorted(placed) == list(range(7))


def test_no_group_exceeds_k():
    groups, _ = allocate_groups(uniform_alloc(12), k=4, seed=9)
    assert all(len(g) <= 4 for g in groups)


def test_same_seed_gives_same_groups():
    a, _ = allocate_groups(uniform_alloc(10), k=3, seed=42)
    b, _ = allocate_groups(uniform_alloc(10), k=3, seed=42)
    assert a == b


def test_returned_seed_reproduces_the_run():
    groups, used = allocate_groups(uniform_alloc(10), k=3, seed=None)
    again, _ = allocate_groups(uniform_alloc(10), k=3, seed=used)
    assert groups == again


def test_different_seeds_can_give_different_groups():
    # The random seeding permanently anchors each group and seeded agents never
    # move, so the seed materially changes the outcome. The evaluation pass must
    # average over seeds rather than report single runs.
    runs = {
        tuple(sorted(tuple(sorted(g)) for g in allocate_groups(uniform_alloc(9), k=3, seed=s)[0]))
        for s in range(20)
    }
    assert len(runs) > 1


def test_all_zero_scores_still_terminate():
    # Review Focus 4: every agent dumps its whole budget on agent 0, so most
    # pairwise scores are 0 and ties dominate
    alloc = {i: {j: (100 if j == 0 else 0) for j in range(6) if j != i} for i in range(1, 6)}
    alloc[0] = {j: (100 if j == 1 else 0) for j in range(1, 6)}
    groups, _ = allocate_groups(alloc, k=2, seed=3)
    assert sorted(a for g in groups for a in g) == list(range(6))


def test_mutual_top_choice_pairs_up():
    # Seeded one member of each reciprocal pair, so both pairs can reunite.
    # Round level: with a seeding this decisive there are no ties to break.
    placements = _run_round(RECIPROCAL, [[0], [2]], {1, 3}, k=2, rng=random.Random(0))
    assert sorted(placements) == [(0, 1), (1, 3)]


def test_round_never_places_an_already_assigned_agent():
    # The mechanical content of "seeds never move": a round only ever commits
    # agents drawn from `unassigned`, so 0 and 1 — seeded apart here, and wanting
    # only each other — stay where the seeding put them.
    placements = _run_round(RECIPROCAL, [[0], [1]], {2, 3}, k=2, rng=random.Random(0))
    assert all(a in {2, 3} for _, a in placements)


def test_round_always_commits_at_least_one_placement():
    # Out-degree 1 on both sides makes a cycle unavoidable, which is why the
    # driver loop terminates. Every score here is 0, so ties decide everything.
    placements = _run_round(RECIPROCAL, [[0], [1]], {2, 3}, k=2, rng=random.Random(0))
    assert len(placements) >= 1


def test_longer_cycle_resolves_by_group_preference():
    # Hand-built 4-cycle, exercised at the round level so no seed hunting is needed.
    # Agent 2 points at group [0]; group [0] points at agent 3;
    # agent 3 points at group [1]; group [1] points at agent 2.
    # Group preference wins: [0] takes 3 and [1] takes 2 — NOT what the agents
    # pointed at. If agents won instead, this would be [(0, 2), (1, 3)].
    alloc = {
        0: {1: 0, 2: 0, 3: 100},
        1: {0: 0, 2: 100, 3: 0},
        2: {0: 100, 1: 0, 3: 0},
        3: {0: 0, 1: 100, 2: 0},
    }
    placements = _run_round(alloc, [[0], [1]], {2, 3}, k=2, rng=random.Random(0))
    assert sorted(placements) == [(0, 3), (1, 2)]


def test_two_cycle_is_the_same_rule():
    # Mutual top choice: group [0] and agent 1 point at each other.
    alloc = {0: {1: 100, 2: 0}, 1: {0: 100, 2: 0}, 2: {0: 50, 1: 50}}
    placements = _run_round(alloc, [[0]], {1, 2}, k=3, rng=random.Random(0))
    assert (0, 1) in placements


def test_k_of_one_makes_every_agent_a_singleton():
    groups, _ = allocate_groups(uniform_alloc(5), k=1, seed=1)
    assert sorted(groups) == [[0], [1], [2], [3], [4]]


def test_invalid_allocations_rejected_before_any_work():
    with pytest.raises(ValueError):
        allocate_groups({0: {1: 50}, 1: {0: 100}}, k=2, seed=1)


def informative_alloc(n: int, rng: random.Random) -> dict[int, dict[int, int]]:
    """A valid roster with lopsided, non-uniform allocations summing to 100."""
    alloc = {}
    for i in range(n):
        others = [j for j in range(n) if j != i]
        weights = [rng.random() for _ in others]
        total = sum(weights)
        points = [int(100 * w / total) for w in weights]
        points[0] += 100 - sum(points)
        alloc[i] = dict(zip(others, points))
    return alloc


def test_random_instances_preserve_round_invariants():
    """The properties the whole TTC claim rests on, over many random instances.

    Out-degree is exactly 1 on both sides, which makes the pointing graph a
    functional graph: a cycle always exists (so every round makes progress) and
    all cycles are node-disjoint (so no group and no agent appears twice in a
    round). The other tests pin these on hand-built rounds; this one asserts
    them across whole runs, which is what makes the termination argument in the
    module docstring more than a comment.
    """
    for s in range(60):
        data = random.Random(s)
        n = data.randint(2, 16)
        k = data.randint(1, 5)
        alloc = informative_alloc(n, data)
        validate_allocations(alloc)

        g = ceil(n / k)
        rng = random.Random(s)
        groups = [[a] for a in rng.sample(sorted(alloc), g)]
        unassigned = set(alloc) - {a for grp in groups for a in grp}

        rounds = 0
        while unassigned:
            placements = _run_round(alloc, groups, unassigned, k, rng)
            rounds += 1
            where = f"n={n} k={k} seed={s} round={rounds}"
            assert placements, f"{where}: a round made no progress"
            indices = [i for i, _ in placements]
            agents = [a for _, a in placements]
            assert len(set(indices)) == len(indices), f"{where}: group placed twice"
            assert len(set(agents)) == len(agents), f"{where}: agent placed twice"
            assert set(agents) <= unassigned, f"{where}: touched a seated agent"
            for i, a in placements:
                assert len(groups[i]) < k, f"{where}: overfilled group {i}"
                groups[i].append(a)
                unassigned.remove(a)
            assert rounds <= n, f"{where}: more rounds than agents"

        assert len(groups) == g
        assert sorted(a for grp in groups for a in grp) == sorted(alloc)
        assert all(1 <= len(grp) <= k for grp in groups)


def test_a_group_can_be_starved_to_a_singleton():
    """A one-person group is still reachable — documented, not an accident.

    Averaging removed the systematic size bias that used to make this the modal
    outcome, but nothing in the mechanism distributes slack evenly, so ties and
    genuine preference can still leave one group holding only its seed. Pinned
    here so the evaluation pass meets it in the test suite rather than in its
    results. See the `allocate_groups` docstring.
    """
    smallest = [
        min(len(g) for g in allocate_groups(uniform_alloc(7), k=3, seed=s)[0])
        for s in range(30)
    ]
    assert 1 in smallest, "a singleton should still be reachable when slack >= 2"


# Agents 0,1,2 seed one group and agent 3 seeds another. Agent 5 spread 15 each
# over 0,1,2 (total 45, average 15) and 40 on agent 3 (average 40). Summing
# would send agent 5 to the trio; averaging sends it to agent 3.
LUKEWARM_VS_BELOVED = {
    0: {1: 20, 2: 20, 3: 20, 4: 30, 5: 10},
    1: {0: 20, 2: 20, 3: 20, 4: 30, 5: 10},
    2: {0: 20, 1: 20, 3: 20, 4: 30, 5: 10},
    3: {0: 10, 1: 10, 2: 10, 4: 20, 5: 50},
    4: {0: 30, 1: 30, 2: 30, 3: 5, 5: 5},
    5: {0: 15, 1: 15, 2: 15, 3: 40, 4: 15},
}


def test_agent_prefers_the_group_with_higher_average_affinity():
    # The trio scores 45 by total and 15 by average; the solo group scores 40
    # and 40. Under averaging agent 5 joins agent 3, so (1, 5) is committed.
    # Under summing agent 5 would point at the trio, lose to agent 4, and the
    # round would commit only (0, 4).
    validate_allocations(LUKEWARM_VS_BELOVED)
    placements = _run_round(
        LUKEWARM_VS_BELOVED, [[0, 1, 2], [3]], {4, 5}, k=4, rng=random.Random(0)
    )
    assert sorted(placements) == [(0, 4), (1, 5)]
