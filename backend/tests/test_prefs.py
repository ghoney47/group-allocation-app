import pytest

from backend.prefs import (
    agent_group_utility,
    agent_score,
    group_score,
    ranking_from_allocation,
    validate_allocations,
)

# 3-agent roster, every agent spending exactly 100 on the other two.
VALID = {
    1: {2: 60, 3: 40},
    2: {1: 50, 3: 50},
    3: {1: 100, 2: 0},
}


def test_valid_allocations_pass():
    validate_allocations(VALID, budget=100)  # does not raise


def test_wrong_sum_raises():
    bad = {1: {2: 60, 3: 30}, 2: {1: 50, 3: 50}, 3: {1: 100, 2: 0}}
    with pytest.raises(ValueError, match="1"):
        validate_allocations(bad, budget=100)


def test_self_allocation_raises():
    # sums to 100, but agent 3 spends on itself — Review Focus 1
    bad = {1: {2: 60, 3: 40}, 2: {1: 50, 3: 50}, 3: {1: 80, 2: 0, 3: 20}}
    with pytest.raises(ValueError, match="itself"):
        validate_allocations(bad, budget=100)


def test_missing_agent_raises():
    # agent 3 never scored by agent 1 — Review Focus 2
    bad = {1: {2: 100}, 2: {1: 50, 3: 50}, 3: {1: 100, 2: 0}}
    with pytest.raises(ValueError, match="3"):
        validate_allocations(bad, budget=100)


def test_negative_allocation_raises():
    bad = {1: {2: 110, 3: -10}, 2: {1: 50, 3: 50}, 3: {1: 100, 2: 0}}
    with pytest.raises(ValueError):
        validate_allocations(bad, budget=100)


def test_agent_score_sums_own_points_over_members():
    assert agent_score(VALID, 1, [2, 3]) == 100
    assert agent_score(VALID, 1, [3]) == 40


def test_group_score_sums_members_points_for_agent():
    # group [1, 2] scoring agent 3: alloc[1][3] + alloc[2][3]
    assert group_score(VALID, [1, 2], 3) == 90
    assert group_score(VALID, [3], 2) == 0


def test_scores_are_asymmetric():
    # the two directions are different numbers; this is the point of the mechanism
    assert agent_score(VALID, 3, [2]) != group_score(VALID, [2], 3)


def test_ranking_from_allocation_descends_by_points():
    assert ranking_from_allocation(VALID, 1) == [2, 3]
    assert ranking_from_allocation(VALID, 3) == [1, 2]


def test_ranking_breaks_ties_by_agent_id():
    assert ranking_from_allocation(VALID, 2) == [1, 3]


def test_missing_agent_reported_as_missing_not_as_a_budget_error():
    # The realistic shape of a forgotten agent: the total is short *because*
    # someone is missing. The diagnostic must name the missing agent rather
    # than sending the caller off to fix arithmetic that is not the defect.
    bad = {1: {2: 60}, 2: {1: 50, 3: 50}, 3: {1: 100, 2: 0}}
    with pytest.raises(ValueError, match="missing"):
        validate_allocations(bad, budget=100)


def test_agent_group_utility_is_the_average_not_the_total():
    # Agent 1 gave 60 to agent 2 and 40 to agent 3. A group holding both has a
    # total of 100 but an average of 50, which is less than the 60 that a group
    # holding only agent 2 is worth.
    assert agent_group_utility(VALID, 1, [2, 3]) == 50
    assert agent_group_utility(VALID, 1, [2]) == 60


def test_three_lukewarm_members_lose_to_one_beloved_member():
    # The modelling choice: "how much do I want to join this group" is average
    # affinity, not accumulated affinity. Summing would rank the trio 45 > 40.
    alloc = {5: {0: 15, 1: 15, 2: 15, 3: 40, 4: 15}}
    assert agent_score(alloc, 5, [0, 1, 2]) > agent_score(alloc, 5, [3])
    assert agent_group_utility(alloc, 5, [0, 1, 2]) < agent_group_utility(alloc, 5, [3])
