"""The loaders turn files into Allocations, so the tests assert on meaning.

Validating is cheap and says little: an allocation can satisfy the budget
contract while encoding the preferences backwards. These check direction and
magnitude, not just well-formedness.
"""

import pytest

from backend.prefs import validate_allocations
from backend.testing_harness.datasets import (
    PAPER,
    _apportion,
    load_eies,
    load_newfrat,
)

# NEWC0 row 0 straight from newfrat.dat; rank 1 is agent 12's entry.
NEWC0_ROW0 = [0, 7, 12, 11, 10, 4, 13, 14, 15, 16, 3, 9, 1, 5, 8, 6, 2]


@pytest.mark.parametrize("budget", [1, 5, 17, 100, 1000])
def test_both_datasets_satisfy_the_budget_contract(budget):
    validate_allocations(load_newfrat(budget=budget), budget)
    validate_allocations(load_eies(budget=budget), budget)


def test_agent_counts_match_the_paper():
    assert len(load_newfrat()) == PAPER["newfrat"]["agents"] == 17
    assert len(load_eies()) == PAPER["eies"]["agents"] == 32


def test_ids_are_zero_based_like_instances():
    assert sorted(load_newfrat()) == list(range(17))
    assert sorted(load_eies()) == list(range(32))


def test_newfrat_rank_one_receives_the_most():
    """Ranks are inverted preferences, so a loader that forgets to flip them
    would hand the most budget to the *least* liked agent and still validate."""
    alloc = load_newfrat(week="NEWC0")
    best = min((r, j) for j, r in enumerate(NEWC0_ROW0) if j != 0)[1]
    assert max(alloc[0], key=alloc[0].get) == best


def test_newfrat_points_are_monotone_in_rank():
    alloc = load_newfrat(week="NEWC0")
    by_rank = [alloc[0][j] for _, j in sorted((NEWC0_ROW0[j], j) for j in range(1, 17))]
    assert all(a >= b for a, b in zip(by_rank, by_rank[1:]))


def test_newfrat_week_nine_is_absent_and_unknown_weeks_raise():
    with pytest.raises(ValueError, match="NEWC9"):
        load_newfrat(week="NEWC9")
    with pytest.raises(ValueError, match="no week"):
        load_newfrat(week="nonsense")


def test_newfrat_weeks_differ():
    """Guards against the matrix slicing collapsing to one week."""
    assert load_newfrat(week="NEWC0") != load_newfrat(week="NEWC15")


def test_eies_drops_self_loops():
    """The file has 20 self-loops; an agent valuing itself is not a preference
    and validate_allocations rejects it outright."""
    alloc = load_eies()
    assert all(i not in points for i, points in alloc.items())


def test_eies_keeps_the_sparsity():
    """Agent 19 (file id 20) sent 8 messages to exactly 2 targets. Smoothing
    that into 31 small allocations would be inventing preferences."""
    nonzero = {j: v for j, v in load_eies()[19].items() if v}
    assert nonzero == {20: 50, 28: 50}


def test_apportion_sums_exactly():
    for budget in (1, 3, 7, 100, 999):
        assert sum(_apportion({0: 5, 1: 3, 2: 1}, budget).values()) == budget


def test_apportion_gives_the_remainder_to_the_largest_fraction_not_the_lowest_id():
    """The trap `_spend` documents: handing leftovers to the first target
    correlates preferences with agent id."""
    # exact shares 3.33 / 3.33 / 3.33 tie, but weights break it toward id 2
    points = _apportion({0: 1, 1: 1, 2: 8}, 10)
    assert points[2] > points[0]
    # one leftover point, largest fraction is id 1 (0.6) not id 0 (0.4)
    points = _apportion({0: 2, 1: 3}, 1)
    assert points == {0: 0, 1: 1}


def test_apportion_refuses_to_invent_preferences_from_zero_weight():
    with pytest.raises(ValueError, match="zero total weight"):
        _apportion({0: 0, 1: 0}, 100)
