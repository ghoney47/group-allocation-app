import random

import pytest

from backend.prefs import validate_allocations
from backend.testing_harness.instances import clustered_instance, random_instance


@pytest.mark.parametrize("budget", [3, 5, 10, 100])
@pytest.mark.parametrize("n", [2, 5, 12])
def test_random_instance_is_valid_at_every_budget(n, budget):
    alloc = random_instance(n, random.Random(1), budget=budget)
    validate_allocations(alloc, budget=budget)  # does not raise
    assert sorted(alloc) == list(range(n))


@pytest.mark.parametrize("budget", [3, 5, 10, 100])
def test_clustered_instance_is_valid_at_every_budget(budget):
    alloc = clustered_instance(12, k=3, rng=random.Random(1), budget=budget)
    validate_allocations(alloc, budget=budget)


def test_tiny_budget_still_sums_exactly():
    # Review Focus 1: B=3 over 11 others means most allocations are 0
    alloc = random_instance(12, random.Random(2), budget=3)
    validate_allocations(alloc, budget=3)
    assert all(sum(points.values()) == 3 for points in alloc.values())
    assert sum(1 for p in alloc.values() for v in p.values() if v == 0) > 0


def test_clustered_with_no_noise_spends_everything_inside_the_clique():
    # cliques are [0,1,2], [3,4,5], ...
    alloc = clustered_instance(9, k=3, rng=random.Random(3), budget=100, noise=0.0)
    assert alloc[0][1] + alloc[0][2] == 100
    assert alloc[0][3] == 0 and alloc[0][8] == 0


def test_clustered_noise_is_the_share_spent_outside():
    alloc = clustered_instance(9, k=3, rng=random.Random(3), budget=100, noise=0.2)
    outside = sum(v for j, v in alloc[0].items() if j not in (1, 2))
    assert 15 <= outside <= 25


def test_clustered_leftover_agent_spends_everything_outside():
    # n=7, k=3 -> cliques [0,1,2], [3,4,5], [6]. Agent 6 has no clique-mates.
    alloc = clustered_instance(7, k=3, rng=random.Random(4), budget=100, noise=0.0)
    assert sum(alloc[6].values()) == 100


def test_generators_are_deterministic_given_the_rng():
    assert random_instance(8, random.Random(9)) == random_instance(8, random.Random(9))
    a = clustered_instance(9, 3, random.Random(9))
    b = clustered_instance(9, 3, random.Random(9))
    assert a == b


def test_single_agent_rejected():
    with pytest.raises(ValueError):
        random_instance(1, random.Random(1))


def test_no_noise_never_leaves_a_clique_mate_at_zero():
    """noise=0.0 must make the latent cliques trivially findable.

    A clique-mate scored at zero is indistinguishable from an outsider, so a
    mechanism cannot recover the clique and the generator's whole purpose at
    noise=0.0 is defeated. Checked across seeds because the lopsided weights
    only produce it sometimes.
    """
    cliques = [[0, 1, 2], [3, 4, 5], [6, 7, 8]]
    for seed in range(200):
        alloc = clustered_instance(9, k=3, rng=random.Random(seed), noise=0.0)
        for clique in cliques:
            for i in clique:
                for j in clique:
                    if i != j:
                        assert alloc[i][j] > 0, f"seed {seed}: {i} scored mate {j} at 0"


def test_clique_mates_are_floored_at_one_even_with_noise():
    # The floor exists so clique-mates are never indistinguishable from
    # outsiders. It applies to the inside-clique spend at any noise level.
    alloc = clustered_instance(12, k=3, rng=random.Random(1), noise=0.2)
    cliques = [[0, 1, 2], [3, 4, 5], [6, 7, 8], [9, 10, 11]]
    for clique in cliques:
        for i in clique:
            assert all(alloc[i][j] > 0 for j in clique if j != i)


def test_a_generous_budget_still_leaves_zeros_outside_the_clique():
    """The floor must NOT reach the outside-clique spend.

    Strictly-Pareto-improving moves require everyone left behind to have
    scored the mover at exactly zero. Flooring every allocation at 1 silences
    that metric entirely at generous budgets, so zeros outside the clique have
    to survive.
    """
    alloc = clustered_instance(13, k=3, rng=random.Random(1), budget=100)
    assert sum(1 for p in alloc.values() for v in p.values() if v == 0) > 0


def test_random_instance_keeps_zeros_at_a_generous_budget():
    alloc = random_instance(13, random.Random(1), budget=100)
    assert sum(1 for p in alloc.values() for v in p.values() if v == 0) > 0


def test_zeros_are_unavoidable_when_the_budget_is_smaller_than_the_roster():
    # 3 over 11 others: at most 3 can be non-zero. Pigeonhole, not a bug.
    alloc = random_instance(12, random.Random(1), budget=3)
    assert sum(1 for p in alloc.values() for v in p.values() if v == 0) > 0
