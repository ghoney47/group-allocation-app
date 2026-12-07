"""Runs every mechanism over shared seeds and reports the three metrics.

The shared seeds are the point. Any run where one mechanism saw a different
random order from another is not evidence, so `compare` materialises the seed
list once and hands the same one to all four.
"""

import random
from collections import Counter
from statistics import mean
from typing import Callable, Iterable

from backend.prefs import Allocations
from backend.testing_harness.instances import clustered_instance
from backend.testing_harness.metrics import (
    blocking_pairs,
    pareto_improving_moves,
    welfare,
    zero_fraction,
)
from backend.testing_harness.mechanisms import MECHANISMS

METRICS = ("welfare", "blocking_pairs", "pareto_moves")


def evaluate(
    alloc: Allocations, groups: list[list[int]], k: int
) -> dict[str, object]:
    """The three metrics for one allocation, plus its group-size profile.

    The size profile travels with every result because welfare still carries a
    residual size tilt: part of any gap between mechanisms with different size
    profiles is measuring sizes rather than match quality.
    """
    return {
        "welfare": welfare(alloc, groups),
        "blocking_pairs": blocking_pairs(alloc, groups),
        "pareto_moves": pareto_improving_moves(alloc, groups, k),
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
    seeds = list(seeds)
    results = {}
    for name, mechanism in mechanisms.items():
        runs = [
            evaluate(alloc, mechanism(alloc, k=k, seed=s, budget=budget), k)
            for s in seeds
        ]
        results[name] = {
            field: [run[field] for run in runs]
            for field in (*METRICS, "sizes")
        }
    return results


def sweep_budgets(
    n: int,
    k: int,
    budgets: Iterable[int],
    seeds: Iterable[int] = range(50),
    noise: float = 0.2,
) -> dict[int, dict]:
    """Compare every mechanism at each budget, on a fresh instance per budget.

    A uniform budget is scale-invariant — it is a constant factor on every
    score, and every allocation decision is an argmax — so this sweep is not
    measuring budget size. It measures **integer granularity**: at a small
    budget most allocations round to nothing, preferences go coarse, and seeded
    tie-breaking starts doing the allocating. `zero_fraction` is the direct read
    on that, which is why it is reported beside the metrics.

    Each budget gets its own instance built from the same fixed RNG seed, so
    granularity is the only thing varying across budgets.
    """
    out = {}
    for budget in budgets:
        alloc = clustered_instance(
            n, k, rng=random.Random(0), budget=budget, noise=noise
        )
        out[budget] = {
            "zero_fraction": zero_fraction(alloc),
            "mechanisms": compare(alloc, k, seeds=seeds, budget=budget),
        }
    return out


def print_table(results: dict[str, dict[str, list]], title: str = "") -> None:
    """One row per mechanism: mean of each metric, and the modal size profile."""
    if title:
        print(f"\n{title}")
    print(f"{'mechanism':>10} {'welfare':>9} {'blocking':>9} {'pareto':>8}  sizes")
    print("-" * 56)
    for name, fields in results.items():
        modal = Counter(tuple(s) for s in fields["sizes"]).most_common(1)[0][0]
        print(
            f"{name:>10} {mean(fields['welfare']):>9.1f} "
            f"{mean(fields['blocking_pairs']):>9.1f} "
            f"{mean(fields['pareto_moves']):>8.1f}  {list(modal)}"
        )
