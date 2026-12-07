import random
from math import ceil

import pytest

from backend.testing_harness.instances import clustered_instance, random_instance
from backend.testing_harness.mechanisms import (
    MECHANISMS,
    random_allocation,
    sd_join,
    sd_team,
)


def _first_in_order_n(alloc, seed, count):
    """The first `count` agents of the seeded shuffle the mechanisms use."""
    return random.Random(seed).sample(sorted(alloc), len(alloc))[:count]


def _first_in_order(alloc, seed):
    """The agent `sd_team`'s seeded shuffle puts first.

    Mirrors the mechanism's own shuffle so the test does not depend on which
    agent happens to be chosen.
    """
    return random.Random(seed).sample(sorted(alloc), len(alloc))[0]


@pytest.mark.parametrize("name", ["ttc", "sd_join", "sd_team", "random"])
@pytest.mark.parametrize("n,k", [(12, 3), (12, 4), (7, 3), (10, 3), (5, 1), (3, 10)])
def test_every_mechanism_returns_a_valid_partition(name, n, k):
    # Review Focus 2 (7,3 and 10,3), 3 (5,1), 4 (3,10)
    alloc = random_instance(n, random.Random(n * k))
    groups = MECHANISMS[name](alloc, k=k, seed=1)
    assert sorted(a for g in groups for a in g) == list(range(n))
    assert all(1 <= len(g) <= k for g in groups)
    assert len(groups) == ceil(n / k)


@pytest.mark.parametrize("name", ["ttc", "sd_join", "sd_team", "random"])
def test_every_mechanism_is_deterministic_given_the_seed(name):
    alloc = clustered_instance(12, k=3, rng=random.Random(1))
    assert MECHANISMS[name](alloc, k=3, seed=5) == MECHANISMS[name](alloc, k=3, seed=5)


@pytest.mark.parametrize("name", ["ttc", "sd_join", "sd_team", "random"])
def test_every_mechanism_responds_to_the_seed(name):
    alloc = clustered_instance(12, k=3, rng=random.Random(1))
    runs = {
        tuple(sorted(tuple(sorted(g)) for g in MECHANISMS[name](alloc, k=3, seed=s)))
        for s in range(15)
    }
    assert len(runs) > 1


def test_sd_team_first_dictator_takes_its_top_k_minus_one():
    # Whoever the seeded order puts first must hold its two highest-valued agents.
    alloc = clustered_instance(9, k=3, rng=random.Random(2))
    groups = sd_team(alloc, k=3, seed=4)
    first = _first_in_order(alloc, seed=4)
    mine = next(g for g in groups if first in g)
    best = sorted(
        (a for a in alloc if a != first), key=lambda j: (-alloc[first][j], j)
    )[:2]
    assert sorted(m for m in mine if m != first) == sorted(best)


def test_sd_join_places_an_agent_with_zero_affinity_for_everyone_placed():
    # Review Focus 5: agent 0 spent its whole budget on agent 5 and nothing on
    # anyone else, so once 5 is taken every open group scores 0 and the argmax
    # is a pure tie. It must still be placed.
    alloc = {0: {j: (100 if j == 5 else 0) for j in range(1, 6)}}
    for i in range(1, 6):
        alloc[i] = {j: (100 if j == (i + 1) % 6 else 0) for j in range(6) if j != i}
    groups = sd_join(alloc, k=2, seed=1)
    assert sorted(a for g in groups for a in g) == list(range(6))


def test_random_allocation_fills_groups_before_starting_the_next():
    groups = random_allocation(random_instance(7, random.Random(1)), k=3, seed=1)
    assert sorted(len(g) for g in groups) == [1, 3, 3]


def test_clustered_instance_with_no_noise_is_solved_by_sd_team():
    # The latent cliques are exactly the best teams, so the first dictator of
    # each group takes its own clique. A mechanism that cannot do this is broken.
    alloc = clustered_instance(9, k=3, rng=random.Random(5), noise=0.0)
    groups = sd_team(alloc, k=3, seed=1)
    assert sorted(sorted(g) for g in groups) == [[0, 1, 2], [3, 4, 5], [6, 7, 8]]


def test_sd_join_seeds_one_agent_per_group_before_anyone_chooses():
    """Without seeding, sd_join collapses into random allocation.

    Every allocation to a clique-mate is positive, so any non-empty group beats
    an empty one (scored 0) and agents simply pile into the current group until
    it fills — which is exactly random_allocation's chunking of the same
    shuffle. Seeding one agent per group, as TTC does, means every agent
    compares real group averages and the mechanism is a genuine greedy
    counterpart rather than a reshuffle.
    """
    alloc = clustered_instance(12, k=3, rng=random.Random(1))
    groups = sd_join(alloc, k=3, seed=4)
    seeded = _first_in_order_n(alloc, seed=4, count=4)  # ceil(12/3) = 4 groups
    homes = {next(i for i, g in enumerate(groups) if a in g) for a in seeded}
    assert len(homes) == 4, "the first four agents must seed four distinct groups"


def test_sd_join_is_not_just_random_allocation():
    alloc = clustered_instance(12, k=3, rng=random.Random(7))
    differ = sum(
        sd_join(alloc, k=3, seed=s) != random_allocation(alloc, k=3, seed=s)
        for s in range(30)
    )
    assert differ == 30
