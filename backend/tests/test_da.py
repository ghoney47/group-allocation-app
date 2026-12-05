import pytest

from backend.da import deferred_acceptance

# Full-roster rankings (every agent ranks every other agent), so the mechanism
# has same-pool entries to filter out. With pools A={0,1} and B={2,3}, the
# mutual first choices are 0<->2 and 1<->3.
RANKINGS = {
    0: [2, 1, 3],
    1: [3, 0, 2],
    2: [0, 3, 1],
    3: [1, 2, 0],
}

# Same, extended to a fifth agent so pools can be made uneven either way.
RANKINGS5 = {
    0: [2, 1, 3, 4],
    1: [3, 0, 2, 4],
    2: [0, 3, 1, 4],
    3: [1, 2, 0, 4],
    4: [2, 3, 0, 1],
}


def assert_stable(pairs, rankings, pool_a, pool_b):
    """No (a, b) strictly prefers each other over their assigned partners."""
    partner = {a: b for a, b in pairs}
    partner.update({b: a for a, b in pairs})

    def prefers(agent, candidate, pool):
        """Does `agent` rank `candidate` above its current partner?"""
        order = [x for x in rankings[agent] if x in pool]
        held = partner.get(agent)
        if held is None:
            return candidate in order  # unmatched beats nothing
        return order.index(candidate) < order.index(held)

    for a in pool_a:
        for b in pool_b:
            if partner.get(a) == b:
                continue
            blocking = prefers(a, b, set(pool_b)) and prefers(b, a, set(pool_a))
            assert not blocking, f"({a}, {b}) is a blocking pair"


def test_all_matched_when_pools_are_even():
    pairs, unmatched, _ = deferred_acceptance(RANKINGS, [0, 1], [2, 3])
    assert len(pairs) == 2
    assert unmatched == []


def test_result_is_stable():
    pairs, _, _ = deferred_acceptance(RANKINGS, [0, 1], [2, 3])
    assert_stable(pairs, RANKINGS, [0, 1], [2, 3])


def test_mutual_first_choices_are_matched():
    # 0 and 2 rank each other first; 1 and 3 rank each other first
    pairs, _, _ = deferred_acceptance(RANKINGS, [0, 1], [2, 3])
    assert (0, 2) in pairs and (1, 3) in pairs


def test_surplus_on_proposing_side_left_unmatched():
    # Review Focus 5: 3 in pool A, 2 in pool B
    pairs, unmatched, _ = deferred_acceptance(RANKINGS5, [0, 1, 4], [2, 3])
    assert len(pairs) == 2
    assert len(unmatched) == 1
    assert unmatched[0] in (0, 1, 4)


def test_surplus_on_receiving_side_left_unmatched():
    pairs, unmatched, _ = deferred_acceptance(RANKINGS5, [0, 1], [2, 3, 4])
    assert len(pairs) == 2
    assert len(unmatched) == 1
    assert unmatched[0] in (2, 3, 4)


def test_leftovers_are_never_paired_with_each_other():
    # Review Focus 5: two surplus A-members must not be matched together
    pairs, unmatched, _ = deferred_acceptance(RANKINGS5, [0, 1, 4], [2])
    assert len(pairs) == 1
    assert all(a in [0, 1, 4] and b == 2 for a, b in pairs)
    assert len(unmatched) == 2


def test_uneven_pools_still_stable():
    pairs, _, _ = deferred_acceptance(RANKINGS5, [0, 1, 4], [2, 3])
    assert_stable(pairs, RANKINGS5, [0, 1, 4], [2, 3])


def test_rankings_are_filtered_to_the_opposite_pool():
    # Rankings cover the whole roster; same-pool entries must be ignored,
    # not treated as proposable partners.
    pairs, _, _ = deferred_acceptance(RANKINGS, [0, 1], [2, 3])
    assert all(a in [0, 1] and b in [2, 3] for a, b in pairs)


def test_pairs_are_sorted_by_proposing_member():
    pairs, _, _ = deferred_acceptance(RANKINGS5, [0, 1, 4], [2, 3])
    assert pairs == sorted(pairs)


def test_proposing_pool_is_reported():
    _, _, proposing = deferred_acceptance(RANKINGS, [0, 1], [2, 3])
    assert proposing == "A"


def test_overlapping_pools_raise():
    with pytest.raises(ValueError):
        deferred_acceptance(RANKINGS, [0, 1], [1, 2])


def test_missing_ranking_raises():
    with pytest.raises(ValueError):
        deferred_acceptance({0: [2, 3]}, [0, 1], [2, 3])


def test_duplicate_in_proposing_pool_raises():
    # A repeated id used to produce an agent that was both matched and
    # unmatched, so `2 * len(pairs) + len(unmatched)` double-counted the roster.
    with pytest.raises(ValueError, match="0"):
        deferred_acceptance(RANKINGS, [0, 0, 1], [2, 3])


def test_duplicate_in_receiving_pool_raises():
    with pytest.raises(ValueError, match="2"):
        deferred_acceptance(RANKINGS, [0, 1], [2, 2, 3])
