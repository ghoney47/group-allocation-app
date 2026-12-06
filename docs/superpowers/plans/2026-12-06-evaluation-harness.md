# Evaluation Harness Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Measure the project's TTC mechanism against two serial dictatorships and random allocation on welfare, blocking pairs, and strictly Pareto-improving moves.

**Architecture:** Four modules in `backend/testing_harness/`, each one responsibility: instance generation, the three metrics, the four mechanisms behind one signature, and a runner that drives them over shared seeds. Metrics take an allocation and never learn which mechanism produced it. Nothing in `backend/` outside the new package changes.

**Tech Stack:** Python 3.14, stdlib only (`random`, `math`, `statistics`). Reuses `backend.prefs` and calls `backend.ttc.allocate_groups` unchanged.

**Spec:** `docs/superpowers/specs/2026-12-06-evaluation-harness-design.md`

## Global Constraints

- **No changes to `backend/ttc.py`, `backend/prefs.py`, or `backend/da.py`.** The harness measures the mechanism; it does not adjust it.
- Welfare is **averaged by group size**: `u_i = (Σ_{j ∈ G(i), j≠i} alloc[i][j]) / |G(i)|`. A singleton scores 0 with no special case.
- `budget` is an explicit parameter, **swept rather than fixed**, threaded through generation, validation and welfare. Never inferred from the data.
- Every mechanism takes `(alloc, k, seed, budget)` and returns `list[list[int]]`. All four return exactly `ceil(n/k)` groups.
- All four mechanisms run on **the same seeds**, reused across mechanisms.
- House style: plain functions, no classes, no registry, no config. stdlib only.
- Tests live in `backend/tests/`, named `test_harness_*.py`, matching the existing layout.
- No CSV, no plotting, no files written, no CLI.

## Review Focus

Input classes the spec implies but which no happy-path test reaches. Each is assigned to the task owning the code.

1. **Tiny budget (`B=3`) over many agents** — generators must still sum to exactly `B` with most allocations at zero. The entire budget sweep rests on this. Task 1.
2. **`k` does not divide `n`** — all four mechanisms must return `ceil(n/k)` groups and drop nobody. Task 3.
3. **`k = 1`** — every agent alone. Welfare must be `0` and nothing may divide by zero in `/|G|`. Tasks 2 and 3.
4. **`k > n`** — one group holding everyone; no mechanism may crash or emit an empty group. Task 3.
5. **An agent with zero affinity for everyone already placed** — `sd_join`'s argmax over all-zero scores must still place them. Task 3.

---

### Task 1: Instance generation

**Files:**
- Create: `backend/testing_harness/__init__.py` (empty)
- Create: `backend/testing_harness/instances.py`
- Create: `backend/tests/test_harness_instances.py`

**Interfaces:**
- Consumes: `Allocations`, `validate_allocations` from `backend.prefs`.
- Produces:
  - `random_instance(n: int, rng: random.Random, budget: int = 100) -> Allocations`
  - `clustered_instance(n: int, k: int, rng: random.Random, budget: int = 100, noise: float = 0.2) -> Allocations`

- [ ] **Step 1: Write the failing tests**

In `backend/tests/test_harness_instances.py`.

```python
@pytest.mark.parametrize("budget", [3, 5, 10, 100])
@pytest.mark.parametrize("n", [2, 5, 12])
def test_random_instance_is_valid_at_every_budget(n, budget):
    alloc = random_instance(n, random.Random(1), budget=budget)
    validate_allocations(alloc, budget=budget)   # does not raise
    assert sorted(alloc) == list(range(n))

@pytest.mark.parametrize("budget", [3, 5, 10, 100])
def test_clustered_instance_is_valid_at_every_budget(budget):
    alloc = clustered_instance(12, k=3, rng=random.Random(1), budget=budget)
    validate_allocations(alloc, budget=budget)

def test_tiny_budget_still_sums_exactly():
    # Review Focus 1: B=3 over 11 others means most allocations are 0
    alloc = random_instance(12, random.Random(2), budget=3)
    validate_allocations(alloc, budget=3)
    assert all(sum(points.values()) == 3 for points in alloc.values())
    assert sum(1 for p in alloc.values() for v in p.values() if v == 0) > 0

def test_clustered_with_no_noise_spends_everything_inside_the_clique():
    # cliques are [0,1,2], [3,4,5], ...
    alloc = clustered_instance(9, k=3, rng=random.Random(3), budget=100, noise=0.0)
    assert alloc[0][1] + alloc[0][2] == 100
    assert alloc[0][3] == 0 and alloc[0][8] == 0

def test_clustered_noise_is_the_share_spent_outside():
    alloc = clustered_instance(9, k=3, rng=random.Random(3), budget=100, noise=0.2)
    outside = sum(v for j, v in alloc[0].items() if j not in (1, 2))
    assert 15 <= outside <= 25

def test_clustered_leftover_agent_spends_everything_outside():
    # n=7, k=3 -> cliques [0,1,2], [3,4,5], [6]. Agent 6 has no clique-mates.
    alloc = clustered_instance(7, k=3, rng=random.Random(4), budget=100, noise=0.0)
    assert sum(alloc[6].values()) == 100

def test_generators_are_deterministic_given_the_rng():
    assert random_instance(8, random.Random(9)) == random_instance(8, random.Random(9))
    a = clustered_instance(9, 3, random.Random(9))
    b = clustered_instance(9, 3, random.Random(9))
    assert a == b

def test_single_agent_rejected():
    with pytest.raises(ValueError):
        random_instance(1, random.Random(1))
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/bin/pytest backend/tests/test_harness_instances.py -v`
Expected: all FAIL with `ModuleNotFoundError: No module named 'backend.testing_harness'`

- [ ] **Step 3: Implement `backend/testing_harness/instances.py`**

Signatures as in the Interfaces block. Both raise `ValueError` for `n < 2` — one agent has nobody to allocate to, so no valid allocation exists.

`random_instance` draws a weight per other agent, squares it so the distribution is lopsided rather than flat, scales to `budget`, floors to integers, and gives the rounding remainder to the lowest id so the total is exactly `budget`.

`clustered_instance` partitions `sorted(range(n))` into consecutive cliques of size `k` (the last may be short). Each agent spends `round((1 - noise) * budget)` inside its clique and the rest outside, each part distributed by the same lopsided draw. An agent whose clique has no other members spends everything outside — `noise=0.0` cannot be honoured for a clique of one, and that is the correct behaviour, not an error.

Both must produce allocations passing `validate_allocations` at any `budget >= 0`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/pytest backend/tests/test_harness_instances.py -v`
Expected: 22 passed

- [ ] **Step 5: Commit**

```bash
git add backend/testing_harness/ backend/tests/test_harness_instances.py
git commit -m "feat: instance generators for the evaluation harness"
```

---

### Task 2: The three metrics

**Files:**
- Create: `backend/testing_harness/metrics.py`
- Create: `backend/tests/test_harness_metrics.py`

**Interfaces:**
- Consumes: `Allocations` from `backend.prefs`.
- Produces:
  - `welfare(alloc: Allocations, groups: list[list[int]]) -> float`
  - `blocking_pairs(alloc: Allocations, groups: list[list[int]]) -> int`
  - `pareto_improving_moves(alloc: Allocations, groups: list[list[int]], k: int) -> int`
  - `zero_fraction(alloc: Allocations) -> float`

- [ ] **Step 1: Write the failing tests**

In `backend/tests/test_harness_metrics.py`.

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/bin/pytest backend/tests/test_harness_metrics.py -v`
Expected: all FAIL with `ModuleNotFoundError: No module named 'backend.testing_harness.metrics'`

- [ ] **Step 3: Implement `backend/testing_harness/metrics.py`**

Signatures as in the Interfaces block. The two counting metrics need their conditions stated exactly; the rest the tests determine.

`blocking_pairs` — for each unordered pair `(i, j)` in **different** groups, count it when **both** strictly gain by trading places:
`Σ_{m ∈ G(j), m≠j} alloc[i][m] > u_i` and `Σ_{m ∈ G(i), m≠i} alloc[j][m] > u_j`, where `u` here is the **raw sum**, not the size-averaged welfare — a swap leaves both group sizes unchanged, so the denominator would cancel.

`pareto_improving_moves` — for each agent `i` and each group `H` with `|H| < k` and `H` not `i`'s group, count it when both hold:
- `Σ_{m ∈ H} alloc[i][m] > Σ_{m ∈ G(i), m≠i} alloc[i][m]` (`i` strictly gains)
- `alloc[m][i] == 0` for every `m ∈ G(i)`, `m ≠ i` (nobody left behind is hurt)

Every member of `H` weakly gains automatically because allocations are non-negative, so no third check is needed. Count moves, not agents.

`zero_fraction` is the share of all ordered `(i, j)` pairs where `alloc[i][j] == 0` — how much expressiveness the budget is costing.

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/pytest backend/tests/test_harness_metrics.py -v`
Expected: 11 passed

- [ ] **Step 5: Commit**

```bash
git add backend/testing_harness/metrics.py backend/tests/test_harness_metrics.py
git commit -m "feat: welfare, blocking pairs, and Pareto-improving-move metrics"
```

---

### Task 3: The four mechanisms

**Files:**
- Create: `backend/testing_harness/mechanisms.py`
- Create: `backend/tests/test_harness_mechanisms.py`

**Interfaces:**
- Consumes: `Allocations`, `agent_group_utility` from `backend.prefs`; `allocate_groups` from `backend.ttc`; `random_instance`, `clustered_instance` from Task 1.
- Produces, each `(alloc, k, seed, budget=100) -> list[list[int]]`:
  - `ttc`, `sd_join`, `sd_team`, `random_allocation`
  - `MECHANISMS: dict[str, Callable]` keyed `"ttc"`, `"sd_join"`, `"sd_team"`, `"random"`

- [ ] **Step 1: Write the failing tests**

In `backend/tests/test_harness_mechanisms.py`. Most are shared properties, parametrised over every mechanism.

```python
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
    runs = {tuple(sorted(tuple(sorted(g)) for g in
                         MECHANISMS[name](alloc, k=3, seed=s))) for s in range(15)}
    assert len(runs) > 1

def test_sd_team_first_dictator_takes_its_top_k_minus_one():
    # Whoever the seeded order puts first must hold its two highest-valued agents.
    alloc = clustered_instance(9, k=3, rng=random.Random(2))
    groups = sd_team(alloc, k=3, seed=4)
    first = _first_in_order(alloc, seed=4)          # test helper, see below
    mine = next(g for g in groups if first in g)
    best = sorted((a for a in alloc if a != first),
                  key=lambda j: (-alloc[first][j], j))[:2]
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
```

`_first_in_order(alloc, seed)` is a test helper mirroring the shuffle `sd_team` uses, so the test does not depend on which agent happens to be chosen. Define it once in the test file next to the import.

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/bin/pytest backend/tests/test_harness_mechanisms.py -v`
Expected: all FAIL with `ModuleNotFoundError: No module named 'backend.testing_harness.mechanisms'`

- [ ] **Step 3: Implement `backend/testing_harness/mechanisms.py`**

All four build `rng = random.Random(seed)` and shuffle with `rng.sample(sorted(alloc), n)` so the order is reproducible and independent of dict ordering.

- `ttc` wraps `allocate_groups(alloc, k, budget, seed)` and discards the returned seed.
- `sd_join` opens `ceil(n/k)` empty groups. Each agent in shuffled order joins the open group maximising `agent_group_utility`, **scoring an empty group as 0.0** — `agent_group_utility` divides by `len(group)` and must not be called on an empty one. Ties break with the same `rng`, matching `ttc._argmax`.
- `sd_team` walks the shuffled order; the first still-unassigned agent takes its top `k-1` from the remaining unassigned pool, ranked by `(-alloc[i][j], j)`, and that group closes. Repeat until nobody is unassigned; the final group is short when fewer than `k` remain.
- `random_allocation` chunks the shuffled order into consecutive slices of `k`.

`MECHANISMS` maps the four names to the four functions, in the order `ttc`, `sd_join`, `sd_team`, `random`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/pytest backend/tests/test_harness_mechanisms.py -v`
Expected: 36 passed

- [ ] **Step 5: Commit**

```bash
git add backend/testing_harness/mechanisms.py backend/tests/test_harness_mechanisms.py
git commit -m "feat: SD-join, SD-team, and random allocation mechanisms"
```

---

### Task 4: Runner and budget sweep

**Files:**
- Create: `backend/testing_harness/compare.py`
- Create: `backend/tests/test_harness_compare.py`

**Interfaces:**
- Consumes: everything from Tasks 1–3.
- Produces:
  - `evaluate(alloc, groups, k) -> dict` with keys `welfare`, `blocking_pairs`, `pareto_moves`, `sizes`
  - `compare(alloc, k, seeds=range(50), budget=100, mechanisms=MECHANISMS) -> dict[str, dict[str, list]]`
  - `sweep_budgets(n, k, budgets, seeds=range(50), noise=0.2) -> dict[int, dict]`
  - `print_table(results, title="") -> None`

- [ ] **Step 1: Write the failing tests**

In `backend/tests/test_harness_compare.py`.

```python
def test_evaluate_reports_all_three_metrics_and_the_size_profile():
    alloc = clustered_instance(9, k=3, rng=random.Random(1))
    result = evaluate(alloc, [[0, 1, 2], [3, 4, 5], [6, 7, 8]], k=3)
    assert set(result) == {"welfare", "blocking_pairs", "pareto_moves", "sizes"}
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
    assert MECHANISMS["ttc"](a, k=3, seed=1) == MECHANISMS["ttc"](b, k=3, seed=1, budget=1000)

def test_print_table_runs(capsys):
    alloc = clustered_instance(9, k=3, rng=random.Random(1))
    print_table(compare(alloc, k=3, seeds=range(2)), title="smoke")
    assert "ttc" in capsys.readouterr().out
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/bin/pytest backend/tests/test_harness_compare.py -v`
Expected: all FAIL with `ModuleNotFoundError: No module named 'backend.testing_harness.compare'`

- [ ] **Step 3: Implement `backend/testing_harness/compare.py`**

Signatures as in the Interfaces block.

`compare` runs each mechanism over **the same list of seeds**, collecting `evaluate`'s fields into per-mechanism lists. The seed list is materialised once and reused, which is what `test_compare_gives_every_mechanism_the_same_seeds` pins.

`sweep_budgets` builds a fresh `clustered_instance` at each budget using a fixed instance RNG so the only thing varying across budgets is granularity, runs `compare` on it, and returns the per-budget results plus that instance's `zero_fraction`.

`print_table` prints one row per mechanism with the mean of each metric across seeds and the modal size profile. Formatting is the builder's call.

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/pytest backend/tests/test_harness_compare.py -v`
Expected: 8 passed

- [ ] **Step 5: Run the full suite**

Run: `.venv/bin/pytest backend/tests -v`
Expected: 121 passed

- [ ] **Step 6: Commit**

```bash
git add backend/testing_harness/compare.py backend/tests/test_harness_compare.py
git commit -m "feat: comparison runner and budget sweep"
```
