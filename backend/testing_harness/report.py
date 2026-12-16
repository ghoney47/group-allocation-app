"""Entry point: prints the harness tables.

    .venv/bin/python -m backend.testing_harness.report
    .venv/bin/python -m backend.testing_harness.report --n 22 --sweep

The design document lists a CLI as a non-goal, and this is not one: no
subcommands, no config, no export. It is the four or five lines everyone was
retyping to see a table, with the instance knobs exposed as flags.

# ponytail: argparse and print only. No plotting, no CSV, no notebook -- the
# design doc ruled those out and `compare` already returns plain data for any
# caller that wants them.
"""

import argparse
import os
import random
import sys

# Running this by path (`python backend/testing_harness/report.py`) puts this
# file's own directory on sys.path, not the repo root, so `backend` would not
# resolve. Same bootstrap server/matching.py uses, for the same reason: an
# entry point should work however it is invoked.
sys.path.insert(
    0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
)

from backend.testing_harness.compare import (  # noqa: E402
    compare,
    print_table,
    sweep_budgets,
)
from backend.testing_harness.datasets import LOADERS, PAPER  # noqa: E402
from backend.testing_harness.instances import (  # noqa: E402
    clustered_instance,
    random_instance,
)

SWEEP_BUDGETS = (10, 25, 50, 100, 1000)


def print_sweep(sweep: dict) -> None:
    """The budget sweep as one row per budget.

    `compare` has `print_table`; the sweep had no printer and every caller was
    writing the same dict comprehension. Only `welfare_per_budget` is shown
    because raw welfare scales with the budget for arithmetic reasons, so it is
    the one column comparable across rows.
    """
    names = list(next(iter(sweep.values()))["mechanisms"])
    print(f"\n{'budget':>7} {'zeros':>7} " + " ".join(f"{n:>9}" for n in names))
    print("-" * (16 + 10 * len(names)))
    for budget, data in sweep.items():
        cells = []
        for name in names:
            per = data["mechanisms"][name]["welfare_per_budget"]
            cells.append(f"{sum(per) / len(per):>9.3f}")
        print(f"{budget:>7} {data['zero_fraction']:>6.1%} " + " ".join(cells))
    print("\nwelfare per budget; `zeros` is the share of allocation entries that")
    print("rounded to nothing, which is what a small budget actually changes.")


def _section(
    title: str,
    alloc,
    k: int,
    args: argparse.Namespace,
    seeds: range,
    build=None,
) -> None:
    """One table, plus the n/a explanation and the optional sweep beneath it."""
    print_table(compare(alloc, k=k, seeds=seeds, budget=args.budget), title=title)

    if len(alloc) % k == 0:
        print(
            f"\nnote: k divides n, so every group is full and `pareto` reads n/a "
            f"-- a single move is not a feasible deviation."
        )

    if args.sweep:
        print_sweep(
            sweep_budgets(
                len(alloc), k, budgets=SWEEP_BUDGETS, seeds=seeds, build=build
            )
        )


def _sections(args: argparse.Namespace, seeds: range) -> list[tuple]:
    """What the report covers: synthetic instances first, then real data.

    Both are included by default. The real datasets are the point of the
    exercise, so hiding them behind a flag made the plain report quietly
    incomplete -- it showed two generated instances and nothing measured.

    `--n` and `--k` apply to the synthetic pair only. A dataset's roster is
    whatever its file holds, and its `k` defaults to the team size the paper
    pairs with it, so honouring an `--n` the data cannot supply would report a
    number for an instance that does not exist.
    """
    out = []

    if not args.dataset:
        k = args.k if args.k is not None else 5
        shape = f"n={args.n} k={k} B={args.budget}, {len(seeds)} seeds"
        out += [
            (
                f"clustered {shape} (Random-similar analogue)",
                clustered_instance(
                    args.n, k, rng=random.Random(0), budget=args.budget, noise=0.2
                ),
                k,
                None,
            ),
            (
                f"random {shape} (Random-scattered analogue)",
                random_instance(args.n, rng=random.Random(0), budget=args.budget),
                k,
                None,
            ),
        ]

    if not args.synthetic:
        # LOADERS insertion order, not sorted: the paper presents Newfrat first
        for name in [args.dataset] if args.dataset else list(LOADERS):
            load = LOADERS[name]
            meta = PAPER[name]
            k = args.k if args.k is not None else meta["k"]
            alloc = load(budget=args.budget)
            low, high = meta["paper_k"]
            out.append(
                (
                    f"{name}: {len(alloc)} agents, k={k}, B={args.budget}, "
                    f"{len(seeds)} seeds  (paper allows k in [{low}, {high}])",
                    alloc,
                    k,
                    (lambda load=load: lambda budget: load(budget=budget))(),
                )
            )

    return out


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--n", type=int, default=20, help="agents, synthetic only (default 20)")
    p.add_argument("--k", type=int, default=None,
                   help="group size (default 5, or the paper's k for a dataset)")
    p.add_argument("--budget", type=int, default=100, help="budget B (default 100)")
    p.add_argument("--seeds", type=int, default=50, help="seeds per mechanism (default 50)")
    p.add_argument("--sweep", action="store_true", help="also print the budget sweep")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--dataset", choices=sorted(LOADERS),
                       help="only this real dataset")
    group.add_argument("--synthetic", action="store_true",
                       help="only the generated instances")
    args = p.parse_args(argv)

    seeds = range(args.seeds)
    for title, alloc, k, build in _sections(args, seeds):
        _section(title, alloc, k, args, seeds, build=build)


if __name__ == "__main__":
    main()
