import pytest

from backend.testing_harness.metrics import (
    blocking_pairs,
    pareto_improving_moves,
    welfare,
    zero_fraction,
)

PAIR = {0: {1: 60, 2: 40}, 1: {0: 40, 2: 60}, 2: {0: 50, 1: 50}}

# Exactly one blocking pair, (0, 2): 0 would rather be with 3, 2 would rather
# be with 1, and no other cross-group pair gains on both sides.
ONE_BLOCK = {
    0: {1: 10, 2: 0, 3: 90}, 1: {0: 80, 2: 10, 3: 10},
    2: {0: 0, 1: 70, 3: 30},  3: {0: 20, 1: 20, 2: 60},
}
# Same shape, but 2 now prefers staying with 3, so nothing blocks.
NO_BLOCK = {
    0: {1: 10, 2: 0, 3: 90}, 1: {0: 80, 2: 10, 3: 10},
    2: {0: 0, 1: 10, 3: 90},  3: {0: 20, 1: 20, 2: 60},
}
# Everyone is already with their favourite: no Pareto-improving move.
STABLE = {
    0: {1: 60, 2: 40, 3: 0}, 1: {0: 60, 2: 40, 3: 0},
    2: {3: 60, 0: 40, 1: 0}, 3: {2: 60, 0: 40, 1: 0},
}
# 0 and 1 each gain by joining [2, 3] and each gave the other nothing, so both
# moves count. 2 would also gain, but 3 values 2 at 50 and would be hurt.
MOVES = {
    0: {1: 0, 2: 100, 3: 0}, 1: {0: 0, 2: 50, 3: 50},
    2: {0: 50, 1: 25, 3: 25}, 3: {0: 25, 1: 25, 2: 50},
}
# MOVES with one value changed: 3 no longer values 2, which frees 2's move.
FREED = {**MOVES, 3: {0: 50, 1: 50, 2: 0}}


def test_welfare_divides_by_group_size():
    # group [0, 1]: u_0 = 60/2 = 30, u_1 = 40/2 = 20. group [2]: u_2 = 0/1 = 0.
    assert welfare(PAIR, [[0, 1], [2]]) == 50.0


def test_singleton_scores_zero_without_dividing_by_zero():
    # Review Focus 3
    assert welfare(PAIR, [[0], [1], [2]]) == 0.0


def test_welfare_counts_both_directions_of_every_pair():
    # Each agent's whole 100 lands on groupmates, divided by the group size 3.
    assert welfare(PAIR, [[0, 1, 2]]) == pytest.approx(100.0)


def test_blocking_pair_requires_both_to_gain():
    assert blocking_pairs(ONE_BLOCK, [[0, 1], [2, 3]]) == 1


def test_one_sided_gain_is_not_a_blocking_pair():
    assert blocking_pairs(NO_BLOCK, [[0, 1], [2, 3]]) == 0


def test_agents_in_the_same_group_are_never_a_blocking_pair():
    assert blocking_pairs(PAIR, [[0, 1, 2]]) == 0


def test_no_pareto_moves_when_everyone_has_their_favourite():
    assert pareto_improving_moves(STABLE, [[0, 1], [2, 3]], k=3) == 0


def test_pareto_moves_counted_when_those_left_behind_valued_the_mover_at_zero():
    assert pareto_improving_moves(MOVES, [[0, 1], [2, 3]], k=3) == 2


def test_a_move_is_blocked_by_anyone_left_behind_who_valued_the_mover():
    # Identical to MOVES except alloc[3][2] drops from 50 to 0, which is the
    # single condition standing between agent 2 and a legal move.
    assert pareto_improving_moves(FREED, [[0, 1], [2, 3]], k=3) == 3


def test_singleton_has_a_move_when_it_values_anyone_with_room():
    # Nobody is left behind, so the only condition is that the mover gains.
    assert pareto_improving_moves(PAIR, [[0, 1], [2]], k=3) == 1


def test_no_move_into_a_full_group():
    assert pareto_improving_moves(MOVES, [[0, 1], [2, 3]], k=2) == 0


def test_zero_fraction_counts_unspent_relationships():
    alloc = {0: {1: 100, 2: 0}, 1: {0: 100, 2: 0}, 2: {0: 50, 1: 50}}
    assert zero_fraction(alloc) == pytest.approx(2 / 6)


# Agent 1 gains by joining [2, 3] on raw sums, and nobody it leaves behind
# valued it — but 2 and 3 each go from 100/2 = 50 to 100/3 = 33.3, so under the
# size-averaged utility that `welfare` reports they are strictly hurt.
AVG_BLOCKS_MOVE = {
    0: {1: 0, 2: 50, 3: 50}, 1: {0: 0, 2: 100, 3: 0},
    2: {3: 100, 0: 0, 1: 0},  3: {2: 100, 0: 0, 1: 0},
}
# Groups of different sizes, so a swap changes each mover's denominator.
# Agent 0 gains 30 -> 40 on raw sums but 15.0 -> 13.3 once averaged.
UNEVEN = {
    0: {1: 30, 2: 30, 3: 20, 4: 20}, 1: {0: 70, 2: 10, 3: 10, 4: 10},
    2: {0: 10, 1: 60, 3: 15, 4: 15},
    3: {2: 40, 4: 40, 0: 10, 1: 10}, 4: {2: 40, 3: 40, 0: 10, 1: 10},
}


def test_pareto_uses_the_same_averaged_utility_as_welfare():
    """A move that helps on raw sums but hurts the destination once averaged.

    The spec claimed every member of the destination weakly gains
    automatically, so no third check was needed. That holds for raw sums and is
    false for the size-averaged utility `welfare` reports: raw counts 2 moves
    here, averaged counts 0.
    """
    assert pareto_improving_moves(AVG_BLOCKS_MOVE, [[0, 1], [2, 3]], k=3) == 0


def test_blocking_pairs_account_for_differing_group_sizes():
    """A swap between a pair and a trio changes each mover's denominator.

    Agent 0 goes from 30 to 40 raw points, but from 30/2 = 15.0 to 40/3 = 13.3
    once averaged — so it does not actually gain and the pair does not block.
    Raw comparison counts 1 here.
    """
    assert blocking_pairs(UNEVEN, [[0, 1], [2, 3, 4]]) == 0
