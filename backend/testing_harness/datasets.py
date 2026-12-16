"""Loads the two real preference datasets into `Allocations`.

Both are agent-over-agent preference data from Wright & Vorobeychik's
experiments; `dataset/SOURCES.md` records where they came from and how they
are encoded. This module's whole job is the conversion into the one input the
mechanisms accept: every agent spending exactly `budget` over every other.

The conversion is lossy in one direction that matters. A budget is a *share*,
so normalising each agent's row to the same total discards how much that
agent expressed overall — in EIES, someone who sent 3171 messages and someone
who sent 8 both end up with 100 points to spend. That is inherent to the
budget model rather than a defect here, but it means these instances measure
*relative* regard only.

Agent ids are 0-based to match `instances.py`, so they are the file's ids
minus one for EIES, and matrix position for Newfrat.
"""

import os

from backend.prefs import Allocations

DATA_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "dataset",
)
NEWFRAT = os.path.join(DATA_DIR, "newfrat.dat")
EIES = os.path.join(DATA_DIR, "freemans_eies-3_n32.txt")

#: Team sizes Wright & Vorobeychik pair with each dataset. They allowed a
#: range because their mechanisms took one; this harness takes a single `k`,
#: so `k` below is the lower bound and `paper_k` records what they permitted.
PAPER = {
    "newfrat": {"k": 5, "paper_k": (4, 5), "agents": 17},
    "eies": {"k": 5, "paper_k": (5, 6), "agents": 32},
}


def _apportion(weights: dict[int, int], budget: int) -> dict[int, int]:
    """Largest-remainder apportionment of exactly `budget` across `weights`.

    `validate_allocations` demands integers summing to exactly the budget, so
    the rounding remainder has to land somewhere. It goes to the largest
    fractional parts, ties broken by the larger underlying weight and then the
    lower id — deterministic, and no rng, since these instances must be
    reproducible from the files alone.

    Handing the remainder to the first target instead is a known trap: the
    `_spend` docstring in instances.py records it correlating preferences with
    agent id badly enough to wreck the low end of a budget sweep. Weight order
    is the honest tiebreak here: the extra point goes to whoever the data
    actually ranks higher.
    """
    total = sum(weights.values())
    if total <= 0:
        raise ValueError(
            "cannot apportion a budget over zero total weight: this agent "
            "expressed no preferences at all, so any allocation would be "
            "invented rather than measured"
        )

    exact = {i: budget * w / total for i, w in weights.items()}
    points = {i: int(e) for i, e in exact.items()}

    leftover = budget - sum(points.values())
    if leftover > 0:
        order = sorted(
            weights, key=lambda i: (-(exact[i] % 1), -weights[i], i)
        )
        for i in order[:leftover]:
            points[i] += 1
    return points


def _read_newfrat_matrices(path: str) -> dict[str, list[list[int]]]:
    """Parse the UCINET DL file into {week label: 17x17 rank matrix}."""
    lines = [l.rstrip("\n") for l in open(path)]
    labels = [l.strip() for l in lines[lines.index("LEVEL LABELS:") + 1 : lines.index("DATA:")]]
    rows = [[int(x) for x in l.split()] for l in lines[lines.index("DATA:") + 1 :] if l.strip()]

    size = len(labels and rows) and len(rows[0])
    if len(rows) != len(labels) * size:
        raise ValueError(
            f"{path}: expected {len(labels)} matrices of {size} rows, got {len(rows)} rows"
        )
    return {
        label: rows[w * size : (w + 1) * size] for w, label in enumerate(labels)
    }


def load_newfrat(
    week: str = "NEWC15", budget: int = 100, path: str = NEWFRAT
) -> Allocations:
    """Newcomb's fraternity: 17 men ranking each other, one week.

    `NEWC15` is the default because it is the week the paper uses. Ranks run
    1..16 with **1 most preferred** in this edition of the file (the diagonal
    is 0; a copy with 17 on the diagonal is the reversed edition — see
    `dataset/SOURCES.md`). Preference therefore has to be *inverted* before it
    becomes budget: weight `n - rank`, so first choice carries the most.

    That inversion is linear, which is a choice, not a fact about the data.
    Ranks carry no magnitudes at all, so any conversion invents the spacing
    between first and second choice; linear Borda is the least opinionated
    option and matches the weighted-Borda framing in the README.
    """
    matrices = _read_newfrat_matrices(path)
    if week not in matrices:
        raise ValueError(
            f"no week {week!r} in {path}; available: {sorted(matrices)}"
        )
    matrix = matrices[week]
    n = len(matrix)
    return {
        i: _apportion(
            {j: n - matrix[i][j] for j in range(n) if j != i}, budget
        )
        for i in range(n)
    }


def load_eies(budget: int = 100, path: str = EIES) -> Allocations:
    """Freeman's EIES: 32 researchers, counts of messages sent.

    Higher is better here, the opposite of Newfrat, so counts become weights
    directly with no inversion. Two properties of the file need handling and
    neither is noise: the 20 **self-loops** are dropped, since an agent's
    regard for itself is not a preference the mechanisms can use; and the
    graph is **sparse**, so any ordered pair with no edge is a genuine zero
    rather than missing data.

    The sparsity is severe and survives into the instance: agent 19 (file id
    20) sent 8 messages to just 2 of its 31 possible targets, so it spends 50
    on each and nothing on anyone else. That is what the data says.
    """
    weights: dict[int, dict[int, int]] = {}
    ids = set()
    with open(path) as handle:
        for line in handle:
            if not line.strip():
                continue
            sender, receiver, count = (int(x) for x in line.split())
            ids.update((sender - 1, receiver - 1))
            if sender != receiver:
                weights.setdefault(sender - 1, {})[receiver - 1] = count

    agents = sorted(ids)
    return {
        i: _apportion(
            {j: weights.get(i, {}).get(j, 0) for j in agents if j != i}, budget
        )
        for i in agents
    }


LOADERS = {"newfrat": load_newfrat, "eies": load_eies}
