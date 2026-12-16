"""Runs every mechanism over shared seeds and reports the three metrics.

The shared seeds are the point. Any run where one mechanism saw a different
random order from another is not evidence, so `compare` materialises the seed
list once and hands the same one to all four.
"""

import random
from collections import Counter
from statistics import mean, pstdev
from typing import Callable, Iterable

from backend.prefs import Allocations, validate_allocations
from backend.testing_harness.instances import clustered_instance
from backend.testing_harness.mechanisms import MECHANISMS
from backend.testing_harness.metrics import (
    blocking_pairs,
    pareto_improving_moves,
    welfare,
    zero_fraction,
)

FIELDS = ("welfare", "welfare_per_agent", "blocking_pairs", "pareto_moves", "sizes")


def evaluate(
    alloc: Allocations, groups: list[list[int]], k: int
) -> dict[str, object]:
    """The three metrics for one allocation, plus its group-size profile.

    `welfare_per_agent` is reported alongside the total so instances of
    different sizes are comparable.

    `pareto_moves` is **None, not 0**, when every group is already full. With
    `k` dividing `n` no destination has room, so a single move is not a
    feasible deviation at all and zero is a fact about the instance shape
    rather than about the mechanism. Printing 0 in that case would read as
    "this mechanism is Pareto efficient", which the number does not support.

    The size profile travels with every result because welfare still carries a
    residual size tilt: part of any gap between mechanisms with different size
    profiles is measuring sizes rather than match quality.
    """
    total = welfare(alloc, groups)
    has_room = any(len(g) < k for g in groups)
    return {
        "welfare": total,
        "welfare_per_agent": total / sum(len(g) for g in groups),
        "blocking_pairs": blocking_pairs(alloc, groups),
        "pareto_moves": pareto_improving_moves(alloc, groups, k) if has_room else None,
        "sizes": sorted(len(g) for g in groups),
    }


def compare(
    alloc: Allocations,
    k: int,
    seeds: Iterable[int] = range(50),
    budget: int = 100,
    mechanisms: dict[str, Callable[..., list[list[int]]]] = MECHANISMS,
) -> dict[str, dict[str, list]]:
    """Run every mechanism on one instance across the same seeds.

    One instance per call, by design: sweeping over instances is the caller's
    loop. Mixing the two here would blend instance variance into seed variance
    and make the seed-sensitivity spread meaningless.
    """
    validate_allocations(alloc, budget)
    seeds = list(seeds)
    results = {}
    for name, mechanism in mechanisms.items():
        runs = [
            evaluate(alloc, mechanism(alloc, k=k, seed=s, budget=budget), k)
            for s in seeds
        ]
        results[name] = {f: [run[f] for run in runs] for f in FIELDS}
    return results


def sweep_budgets(
    n: int,
    k: int,
    budgets: Iterable[int],
    seeds: Iterable[int] = range(50),
    noise: float = 0.2,
    build: Callable[[int], Allocations] | None = None,
) -> dict[int, dict]:
    """Compare every mechanism at each budget, on a fresh instance per budget.

    A uniform budget is scale-invariant — it is a constant factor on every
    score, and every allocation decision is an argmax — so this sweep is not
    measuring budget size. It measures **integer granularity**: at a small
    budget most allocations round to nothing, preferences go coarse, and seeded
    tie-breaking starts doing the allocating. `zero_fraction` is the direct read
    on that, which is why it is reported beside the metrics.

    Welfare is homogeneous of degree 1 in the budget, so raw welfare rises with
    the budget for arithmetic reasons alone. `welfare_per_budget` is added to
    every mechanism's fields: it is the only cross-budget-comparable form, and
    the one that shows whether match *quality* actually changed.

    `build` overrides how each budget's instance is made, which is what lets a
    real dataset be swept: the loaders take a budget, so re-loading the same
    file at each one isolates integer granularity exactly as the synthetic path
    does. Default keeps the clustered generator, so `n` and `noise` are unused
    when `build` is supplied.

    Each budget gets its own instance built from the same fixed RNG seed, so
    granularity is the only thing varying across budgets. Note this means one
    instance draw per budget — averaging over instances is the caller's loop.
    """
    if build is None:

        def build(budget: int) -> Allocations:
            return clustered_instance(
                n, k, rng=random.Random(0), budget=budget, noise=noise
            )

    out = {}
    for budget in budgets:
        alloc = build(budget)
        results = compare(alloc, k, seeds=seeds, budget=budget)
        for fields in results.values():
            fields["welfare_per_budget"] = [w / budget for w in fields["welfare"]]
        out[budget] = {"zero_fraction": zero_fraction(alloc), "mechanisms": results}
    return out


def _cell(values: list) -> str:
    """Mean ± population sd, or `n/a` when the metric does not apply."""
    present = [v for v in values if v is not None]
    if not present:
        return "      n/a"
    spread = pstdev(present) if len(present) > 1 else 0.0
    return f"{mean(present):>6.1f}±{spread:<4.1f}"


def print_table(
    results: dict[str, dict[str, list]], title: str = "", baseline: str = "ttc"
) -> None:
    """One row per mechanism: mean ± sd of each metric, win rate, modal sizes.

    The spread is printed, not just the mean, because the 50-seed default
    exists to make it visible — a mechanism can show an 18% higher mean while
    winning only 29 of 50 individual runs with almost entirely overlapping
    ranges, and a table of means alone gives a reader no way to tell.
    """
    if title:
        print(f"\n{title}")
    ref = results.get(baseline, {}).get("welfare_per_agent")
    print(
        f"{'mechanism':>10} {'welfare/agent':>14} {'blocking':>12} "
        f"{'pareto':>12} {'win':>5}  sizes"
    )
    print("-" * 78)
    for name, fields in results.items():
        if ref and name != baseline:
            wins = sum(a > b for a, b in zip(fields["welfare_per_agent"], ref))
            win = f"{wins / len(ref):>4.0%}"
        else:
            win = "    -"
        modal = Counter(tuple(s) for s in fields["sizes"]).most_common(1)[0][0]
        print(
            f"{name:>10} {_cell(fields['welfare_per_agent']):>14} "
            f"{_cell(fields['blocking_pairs']):>12} "
            f"{_cell(fields['pareto_moves']):>12} {win}  {list(modal)}"
        )
