import random

from backend.testing_harness.compare import (
    compare,
    evaluate,
    print_table,
    sweep_budgets,
)
from backend.testing_harness.instances import clustered_instance
from backend.testing_harness.mechanisms import MECHANISMS


def test_evaluate_reports_all_three_metrics_and_the_size_profile():
    alloc = clustered_instance(9, k=3, rng=random.Random(1))
    result = evaluate(alloc, [[0, 1, 2], [3, 4, 5], [6, 7, 8]], k=3)
    assert set(result) == {
        "welfare",
        "welfare_per_agent",
        "blocking_pairs",
        "pareto_moves",
        "sizes",
    }
    assert result["sizes"] == [3, 3, 3]


def test_compare_runs_every_mechanism_over_every_seed():
    alloc = clustered_instance(12, k=3, rng=random.Random(1))
    results = compare(alloc, k=3, seeds=range(5))
    assert set(results) == {"ttc", "sd_join", "sd_team", "random"}
    assert all(len(r["welfare"]) == 5 for r in results.values())


def test_compare_gives_every_mechanism_the_same_seeds():
    # The control: re-running one mechanism alone on the same seeds must give
    # the identical sequence it got inside the full comparison.
    alloc = clustered_instance(12, k=3, rng=random.Random(1))
    full = compare(alloc, k=3, seeds=range(5))
    alone = compare(alloc, k=3, seeds=range(5), mechanisms={"ttc": MECHANISMS["ttc"]})
    assert full["ttc"]["welfare"] == alone["ttc"]["welfare"]


def test_compare_is_deterministic():
    alloc = clustered_instance(12, k=3, rng=random.Random(1))
    assert compare(alloc, k=3, seeds=range(4)) == compare(alloc, k=3, seeds=range(4))


def test_sweep_reports_one_entry_per_budget_with_its_zero_fraction():
    out = sweep_budgets(n=12, k=3, budgets=[3, 10, 100], seeds=range(3))
    assert sorted(out) == [3, 10, 100]
    assert all("zero_fraction" in v for v in out.values())


def test_small_budgets_cost_expressiveness():
    # The point of the sweep: a tiny budget forces most allocations to zero.
    out = sweep_budgets(n=12, k=3, budgets=[3, 100], seeds=range(3))
    assert out[3]["zero_fraction"] > out[100]["zero_fraction"]


def test_large_budgets_are_scale_invariant():
    # B=100 and B=1000 are the same allocation problem; only granularity bites.
    a = clustered_instance(12, k=3, rng=random.Random(1), budget=100)
    b = {i: {j: v * 10 for j, v in p.items()} for i, p in a.items()}
    assert MECHANISMS["ttc"](a, k=3, seed=1) == MECHANISMS["ttc"](
        b, k=3, seed=1, budget=1000
    )


def test_print_table_runs(capsys):
    alloc = clustered_instance(9, k=3, rng=random.Random(1))
    print_table(compare(alloc, k=3, seeds=range(2)), title="smoke")
    assert "ttc" in capsys.readouterr().out


def test_welfare_is_also_reported_per_agent():
    # The spec requires it so instances of different sizes are comparable.
    alloc = clustered_instance(9, k=3, rng=random.Random(1))
    r = evaluate(alloc, [[0, 1, 2], [3, 4, 5], [6, 7, 8]], k=3)
    assert r["welfare_per_agent"] == r["welfare"] / 9


def test_pareto_is_not_reportable_when_every_group_is_full():
    """With k dividing n no destination has room, so 0 is a fact about the
    instance shape, not about the mechanisms. Printing 0.0 in the column the
    spec mandates for headline runs would read as "all mechanisms are Pareto
    efficient" — a false published claim. The metric reports None instead."""
    alloc = clustered_instance(12, k=3, rng=random.Random(1))
    full = evaluate(alloc, [[0, 1, 2], [3, 4, 5], [6, 7, 8], [9, 10, 11]], k=3)
    assert full["pareto_moves"] is None

    slack = evaluate(alloc, [[0, 1, 2], [3, 4, 5], [6, 7, 8], [9, 10], [11]], k=3)
    assert isinstance(slack["pareto_moves"], int)


def test_table_marks_the_pareto_column_not_applicable(capsys):
    alloc = clustered_instance(12, k=3, rng=random.Random(1))
    print_table(compare(alloc, k=3, seeds=range(3)))
    assert "n/a" in capsys.readouterr().out


def test_table_shows_the_seed_spread_not_just_means(capsys):
    """The 50-seed default exists so the spread is visible; means alone hide
    that one mechanism's apparent 18% lead can rest on winning 29 of 50 runs
    with almost entirely overlapping ranges."""
    alloc = clustered_instance(12, k=3, rng=random.Random(1))
    print_table(compare(alloc, k=3, seeds=range(10)))
    out = capsys.readouterr().out
    assert "sd" in out and "win" in out


def test_sweep_reports_budget_normalised_welfare():
    """Raw welfare is homogeneous of degree 1 in the budget, so an unnormalised
    sweep column just reads "bigger budget, more welfare" — the framing the
    spec explicitly warns against."""
    out = sweep_budgets(n=12, k=3, budgets=[10, 100], seeds=range(3))
    for budget, row in out.items():
        for name, fields in row["mechanisms"].items():
            assert "welfare_per_budget" in fields
