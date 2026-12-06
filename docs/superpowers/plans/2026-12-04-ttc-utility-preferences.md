# TTC with Utility Preferences Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement two matching mechanisms — budget-weighted Borda scoring feeding a modified generalized Top Trading Cycles for group allocation, and two-pool Deferred Acceptance for 1:1 pairing — as plain library functions in `backend/`.

**Architecture:** Three focused modules with no shared state. `prefs.py` owns the input contract: it validates budget allocations and does all Borda aggregation (the agent→group and group→agent summations). `ttc.py` builds a `networkx` functional digraph per round and executes cycles under the group's-preference rule. `da.py` is standard Gale-Shapley over an admin-supplied pool split. Nothing imports `ttc` from `da` or vice versa; both sit on `prefs`.

**Tech Stack:** Python 3.14, `networkx` (cycle detection), `pytest`. No framework, no CLI, no web layer.

**Spec:** `docs/superpowers/specs/2026-12-04-ttc-utility-preferences-design.md`

## Global Constraints

- Budget `B` is an explicit parameter, default `100`; never inferred from the allocations.
- Allocations are nested dicts, `alloc[i][j] -> int points`. O(1) score lookup; a list-of-tuples scan would add a factor of `n` to every score.
- **Runtime, stated honestly:** the spec names `O(n²)` as an evaluation criterion. The straightforward implementation here is `O(n³)` worst case — scoring every unassigned agent against every open group costs `O(n²)` per round, and there can be `O(n)` rounds. Do **not** optimize this now: the recompute-every-round is load-bearing per the spec, the evaluation pass is explicitly deferred, and legibility of the TTC step is the stated deliverable. Leave a `ponytail:`-style comment on the round loop naming the `O(n³)` ceiling and the upgrade path (maintain scores incrementally as groups gain members, `O(n)` per placement), so the evaluation pass is not surprised.
- Malformed input raises `ValueError`. Never normalize, never warn-and-continue.
- Every random choice — group seeding and all `argmax` tie-breaks — goes through one seeded `random.Random`. No module-level `random` calls in the assignment path.
- `allocate_groups` returns the seed it used alongside the groups.
- Mechanism 1 (DA) does **not** use budgets or Borda scores. It runs on ordinal rankings only.
- Unmatched agents in DA are returned, never placed.
- Library functions only. No CLI, no entry point.

## Review Focus

Inputs the spec implies but which no task's happy-path tests would reach. Each has a test assigned to the task owning the code.

1. **Self-allocation that still sums to `B`** (`alloc[3][3] = 20`) — must raise in Task 1, not silently inflate a group's score for one of its own members.
2. **An agent missing from another's allocation keys** — must raise in Task 1 with the offending pair named, rather than `KeyError` deep inside round-3 scoring.
3. **`n` not divisible by `k`** — Task 2 must produce `ceil(n/k)` groups with the remainder absorbed as undersized groups, and drop nobody.
4. **Universal ties / all-zero scores** — an agent who allocated nothing to anyone currently placed must still point somewhere and the loop must still terminate. Task 2.
5. **Uneven DA pools** — Task 3 must return the surplus side's leftovers as unmatched and never pair them with each other.

---

### Task 1: Preference input contract and Borda scoring

**Files:**
- Create: `requirements.txt`
- Create: `backend/__init__.py` (empty)
- Create: `backend/prefs.py`
- Create: `backend/tests/__init__.py` (empty)
- Create: `backend/tests/test_prefs.py`
- Delete: `backend/mechs.py` — a non-parsing stub (`calc_user_group_prefs` has no body) whose three TODOs are superseded by this task and Tasks 2–3. Its `import graphlib` is a dead end: `graphlib` only does topological sorting and cannot find cycles.

**Interfaces:**
- Consumes: nothing.
- Produces:
  - `Allocations = dict[int, dict[int, int]]` (type alias)
  - `validate_allocations(alloc: Allocations, budget: int = 100) -> None`
  - `agent_score(alloc: Allocations, agent: int, group: list[int]) -> int`
  - `group_score(alloc: Allocations, group: list[int], agent: int) -> int`
  - `ranking_from_allocation(alloc: Allocations, agent: int) -> list[int]`

- [ ] **Step 1: Set up the environment**

```bash
python3 -m venv .venv
printf 'networkx\npytest\n' > requirements.txt
.venv/bin/pip install -r requirements.txt
printf '.venv/\n__pycache__/\n*.pyc\n' > .gitignore
```

- [ ] **Step 2: Write the failing tests**

In `backend/tests/test_prefs.py`. `VALID` is a 3-agent roster: agent 1 gives `{2: 60, 3: 40}`, agent 2 gives `{1: 50, 3: 50}`, agent 3 gives `{1: 100, 2: 0}`.

```python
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
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `.venv/bin/pytest backend/tests/test_prefs.py -v`
Expected: all FAIL with `ModuleNotFoundError: No module named 'backend.prefs'`

- [ ] **Step 4: Implement `backend/prefs.py`**

Signatures as in the Interfaces block above.

`validate_allocations` checks, in this order, raising `ValueError` naming the offending agent: every agent's inner dict has no self key (message contains "itself"); all values are non-negative `int`; the sum equals `budget`; the inner keys are exactly the other agents' ids.

`ranking_from_allocation` sorts the other agents by `(-points, agent_id)` — deterministic, and ids break ties. This helper exists only so one roster can feed both mechanisms during testing; DA's contract still takes rankings.

- [ ] **Step 5: Run tests to verify they pass**

Run: `.venv/bin/pytest backend/tests/test_prefs.py -v`
Expected: 10 passed

- [ ] **Step 6: Commit**

```bash
git add -A
git commit -m "feat: budget allocation validation and Borda scoring"
```

---

### Task 2: Modified generalized TTC for group allocation

**Files:**
- Create: `backend/ttc.py`
- Create: `backend/tests/test_ttc.py`

**Interfaces:**
- Consumes: `Allocations`, `validate_allocations`, `agent_score`, `group_score` from `backend.prefs` (Task 1).
- Produces:
  - `allocate_groups(alloc: Allocations, k: int, budget: int = 100, seed: int | None = None) -> tuple[list[list[int]], int]` returning `(groups, seed_used)`
  - `_run_round(alloc: Allocations, groups: list[list[int]], unassigned: set[int], k: int, rng: random.Random) -> list[tuple[int, int]]` returning `(group_index, agent)` placements for one round. Module-private, but the tests call it directly — it is the only way to pin the cycle-resolution rule without reverse-engineering a seed that produces a chosen group seeding.

- [ ] **Step 1: Write the failing tests**

In `backend/tests/test_ttc.py`.

```python
def test_group_count_is_ceil_n_over_k():
    # Review Focus 3: 7 agents, k=3 -> 3 groups, sizes 3/2/2 in some order
    groups, _ = allocate_groups(uniform_alloc(7), k=3, seed=1)
    assert len(groups) == 3
    assert sorted(len(g) for g in groups) == [2, 2, 3]

def test_every_agent_assigned_exactly_once():
    groups, _ = allocate_groups(uniform_alloc(7), k=3, seed=1)
    placed = [a for g in groups for a in g]
    assert sorted(placed) == list(range(7))

def test_no_group_exceeds_k():
    groups, _ = allocate_groups(uniform_alloc(12), k=4, seed=9)
    assert all(len(g) <= 4 for g in groups)

def test_same_seed_gives_same_groups():
    a, _ = allocate_groups(uniform_alloc(10), k=3, seed=42)
    b, _ = allocate_groups(uniform_alloc(10), k=3, seed=42)
    assert a == b

def test_returned_seed_reproduces_the_run():
    groups, used = allocate_groups(uniform_alloc(10), k=3, seed=None)
    again, _ = allocate_groups(uniform_alloc(10), k=3, seed=used)
    assert groups == again

def test_all_zero_scores_still_terminate():
    # Review Focus 4: every agent dumps its whole budget on agent 0, so most
    # pairwise scores are 0 and ties dominate
    alloc = {i: {j: (100 if j == 0 else 0) for j in range(6) if j != i} for i in range(1, 6)}
    alloc[0] = {j: (100 if j == 1 else 0) for j in range(1, 6)}
    groups, _ = allocate_groups(alloc, k=2, seed=3)
    assert sorted(a for g in groups for a in g) == list(range(6))

def test_mutual_top_choice_pairs_up():
    # 4 agents, k=2. 0 and 1 spend everything on each other, 2 and 3 likewise.
    # Whatever the seeding, the two reciprocal pairs must end up together.
    alloc = {
        0: {1: 100, 2: 0, 3: 0}, 1: {0: 100, 2: 0, 3: 0},
        2: {3: 100, 0: 0, 1: 0}, 3: {2: 100, 0: 0, 1: 0},
    }
    groups, _ = allocate_groups(alloc, k=2, seed=7)
    assert sorted(sorted(g) for g in groups) == [[0, 1], [2, 3]]

def test_longer_cycle_resolves_by_group_preference():
    # Hand-built 4-cycle, exercised at the round level so no seed hunting is needed.
    # Agent 2 points at group [0]; group [0] points at agent 3;
    # agent 3 points at group [1]; group [1] points at agent 2.
    # Group preference wins: [0] takes 3 and [1] takes 2 — NOT what the agents
    # pointed at. If agents won instead, this would be [(0, 2), (1, 3)].
    alloc = {
        0: {1: 0, 2: 0, 3: 100},
        1: {0: 0, 2: 100, 3: 0},
        2: {0: 100, 1: 0, 3: 0},
        3: {0: 0, 1: 100, 2: 0},
    }
    placements = _run_round(alloc, [[0], [1]], {2, 3}, k=2, rng=random.Random(0))
    assert sorted(placements) == [(0, 3), (1, 2)]

def test_two_cycle_is_the_same_rule():
    # Mutual top choice: group [0] and agent 1 point at each other.
    alloc = {0: {1: 100, 2: 0}, 1: {0: 100, 2: 0}, 2: {0: 50, 1: 50}}
    placements = _run_round(alloc, [[0]], {1, 2}, k=3, rng=random.Random(0))
    assert (0, 1) in placements

def test_k_of_one_makes_every_agent_a_singleton():
    groups, _ = allocate_groups(uniform_alloc(5), k=1, seed=1)
    assert sorted(groups) == [[0], [1], [2], [3], [4]]

def test_invalid_allocations_rejected_before_any_work():
    with pytest.raises(ValueError):
        allocate_groups({0: {1: 50}, 1: {0: 100}}, k=2, seed=1)
```

`uniform_alloc(n)` is a test helper: every agent splits 100 as evenly as integers allow over the other `n-1`, remainder to the lowest ids.

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/bin/pytest backend/tests/test_ttc.py -v`
Expected: all FAIL with `ModuleNotFoundError: No module named 'backend.ttc'`

- [ ] **Step 3: Implement `_run_round` in `backend/ttc.py`**

One round: build the pointing graph, find cycles, return placements. This is the algorithm the signature and tests do not determine:

```python
open_groups = [i for i, grp in enumerate(groups) if len(grp) < k]
pending = sorted(unassigned)          # sorted so rng.choice is reproducible
d = nx.DiGraph()
for a in pending:
    d.add_edge(("a", a), ("g", _argmax(rng, open_groups,
                                       lambda i: agent_score(alloc, a, groups[i]))))
for i in open_groups:
    d.add_edge(("g", i), ("a", _argmax(rng, pending,
                                       lambda a: group_score(alloc, groups[i], a))))
# Out-degree is exactly 1 on both sides, so this is a functional graph: a cycle
# always exists and all cycles are node-disjoint. Progress every round is
# guaranteed, so the caller's loop runs at most n times.
placements = []
for cycle in nx.simple_cycles(d):
    for kind, i in cycle:
        if kind == "g":
            # the group's preference wins: it takes the agent it points to
            _, a = next(iter(d.successors(("g", i))))
            placements.append((i, a))
return placements
```

`_argmax(rng, candidates, key)` takes the max key value, then `rng.choice` among all candidates holding it — seeded tie-breaking, not lowest-index, so the later evaluation pass is not biased toward low agent ids.

Read the group's chosen agent from `d.successors`, not from the cycle list's ordering.

- [ ] **Step 4: Implement `allocate_groups` in `backend/ttc.py`**

Validate, then `agents = sorted(alloc)`, `g = ceil(n / k)`. When `seed is None`, draw one with `random.randrange(2**32)` and use it, so the returned seed always reproduces the run. Build `rng = random.Random(seed)`, seed the groups with `rng.sample(agents, g)` one per group, then loop `_run_round` until `unassigned` is empty, applying each round's placements to `groups` and removing those agents.

Assert `open_groups` is non-empty inside the loop — `g = ceil(n/k)` guarantees capacity `>= n`, so an empty one means the group-count arithmetic is wrong, not an input case to handle.

- [ ] **Step 5: Run tests to verify they pass**

Run: `.venv/bin/pytest backend/tests/test_ttc.py -v`
Expected: 11 passed

- [ ] **Step 6: Commit**

```bash
git add backend/ttc.py backend/tests/test_ttc.py
git commit -m "feat: modified generalized TTC for group allocation"
```

---

### Task 3: Two-pool Deferred Acceptance

**Files:**
- Create: `backend/da.py`
- Create: `backend/tests/test_da.py`

**Interfaces:**
- Consumes: nothing from Tasks 1–2 at runtime. Tests may use `ranking_from_allocation` from `backend.prefs` to build rankings.
- Produces: `deferred_acceptance(rankings: dict[int, list[int]], pool_a: list[int], pool_b: list[int]) -> tuple[list[tuple[int, int]], list[int], str]` returning `(pairs, unmatched, proposing_pool)`. Pairs are `(a_member, b_member)` sorted by `a_member`. `proposing_pool` is the literal `"A"`.

- [ ] **Step 1: Write the failing tests**

In `backend/tests/test_da.py`. Include a local stability checker and assert against it rather than hardcoding expected pairings:

```python
def assert_stable(pairs, rankings, pool_a, pool_b):
    """No (a, b) strictly prefers each other over their assigned partners."""
```

```python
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

def test_rankings_are_filtered_to_the_opposite_pool():
    # Rankings cover the whole roster; same-pool entries must be ignored,
    # not treated as proposable partners.
    pairs, _, _ = deferred_acceptance(RANKINGS, [0, 1], [2, 3])
    assert all(a in [0, 1] and b in [2, 3] for a, b in pairs)

def test_proposing_pool_is_reported():
    _, _, proposing = deferred_acceptance(RANKINGS, [0, 1], [2, 3])
    assert proposing == "A"

def test_overlapping_pools_raise():
    with pytest.raises(ValueError):
        deferred_acceptance(RANKINGS, [0, 1], [1, 2])

def test_missing_ranking_raises():
    with pytest.raises(ValueError):
        deferred_acceptance({0: [2, 3]}, [0, 1], [2, 3])
```

`RANKINGS` ranks all four agents from each of agents 0–3; `RANKINGS5` extends it to five. Both include same-pool agents in each ranking so `test_rankings_are_filtered_to_the_opposite_pool` has something to filter out.

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/bin/pytest backend/tests/test_da.py -v`
Expected: all FAIL with `ModuleNotFoundError: No module named 'backend.da'`

- [ ] **Step 3: Implement `deferred_acceptance` in `backend/da.py`**

Standard Gale-Shapley, pool A proposing. Validate first: pools disjoint, every pool member present in `rankings`, raising `ValueError`.

Filter each agent's full-roster ranking to the opposite pool, preserving relative order. Build pool B's preferences as `{a: index}` lookup dicts so a held-vs-proposer comparison is O(1). Proposers that exhaust their list, and B-members never held, both land in `unmatched`.

Return `unmatched` sorted, and `"A"` as the proposing pool — the result is stable and A-optimal, and the spec records the side choice as arbitrary.

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/pytest backend/tests/test_da.py -v`
Expected: 10 passed

- [ ] **Step 5: Run the full suite**

Run: `.venv/bin/pytest backend/tests -v`
Expected: 31 passed

- [ ] **Step 6: Commit**

```bash
git add backend/da.py backend/tests/test_da.py
git commit -m "feat: two-pool deferred acceptance for 1:1 matching"
```
