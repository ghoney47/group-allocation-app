# Backend Overview

The `backend/` package implements the two matching mechanisms for this project.
It is a library — plain functions, no CLI, no server, no state. The evaluation
harness is its intended caller and does not exist yet.

```
backend/
  prefs.py   preference input contract + Borda scoring
  ttc.py     group allocation (modified generalized TTC)
  da.py      1:1 matching (two-pool deferred acceptance)
  tests/     44 tests
```

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt   # networkx, pytest
.venv/bin/pytest backend/tests
```

Only `ttc.py` imports `prefs.py`. `da.py` imports nothing from the package — the
caller converts allocations to rankings with `prefs.ranking_from_allocation`
before calling it, so the dependency is in the call site rather than the module.
Nothing imports upward.

---

## One input, used two ways

Agents always submit the same thing: a budget allocation over all other agents.
Both mechanisms run off that one roster. What differs is how much of it each
mechanism chooses to use.

The group mechanism uses the **magnitudes** — the actual points, which is what
makes the weighted-Borda scoring possible. Deferred acceptance uses only the
**order** those points imply, discarding how far apart they are;
`ranking_from_allocation` is how it gets there, sorting each agent's allocation
descending (ties broken by agent id, which keeps it deterministic).

So an agent who writes 60/20/20 and an agent who writes 98/1/1 are
indistinguishable to DA and very different to the group mechanism. That is a
deliberate difference in what each mechanism is willing to assume about the
numbers, not a difference in what gets collected.

DA additionally needs the admin to split the roster into two pools. That is a
modelling requirement, not a convenience: DA needs two sides, each ranking the
other, and a single pool where anyone may pair with anyone is the *stable
roommates* problem, which DA does not solve and where a stable matching is not
even guaranteed to exist.

---

## `prefs.py` — the input contract

```python
Allocations = dict[int, dict[int, int]]   # alloc[i][j] = points i gives j
```

Every agent distributes a fixed budget `B` (default 100) over all other agents.
**That allocation is the agent's weighted Borda score** — there is no separate
ordinal-to-points conversion step anywhere in the codebase.

Nested dicts rather than lists of tuples: scoring needs O(1) lookup, and a list
scan per lookup would add a factor of `n` to every score.

### `validate_allocations(alloc, budget=100) -> None`

Raises `ValueError` unless, for every agent: no self-allocation, all values are
non-negative integers, the inner keys are exactly the other agents' ids, and the
total is exactly `budget`.

Malformed input raises rather than being normalised. A budget that silently
rescales would change the mechanism's input without anyone noticing. The checks
run in that order deliberately: a short total is usually a *symptom* of a
forgotten agent, so reporting the sum first would send you off to fix arithmetic
that is not the defect.

### The four scoring functions

| Function | Returns | Normalised? |
|---|---|---|
| `agent_score(alloc, agent, group)` | `Σ alloc[agent][m]` for `m` in group | no — raw Borda sum |
| `agent_group_utility(alloc, agent, group)` | that sum `/ len(group)` | **yes — average** |
| `group_score(alloc, group, agent)` | `Σ alloc[m][agent]` for `m` in group | no |
| `ranking_from_allocation(alloc, agent)` | others sorted by `(-points, id)` | — |

`agent_group_utility` is what the group mechanism uses. `agent_score` remains
exposed because it is the raw aggregation, and the evaluation harness will want
it for welfare metrics (how many of an agent's points landed on its actual
groupmates). `ranking_from_allocation` is how the same roster reaches `da.py`,
which wants order rather than magnitude.

**Why the two directions normalise differently** — see
[the design doc](superpowers/specs/2026-12-04-ttc-utility-preferences-design.md),
section "Why the Agent Side Is Averaged". In short:

- `group_score` is summed over the same members for every candidate agent, so
  dividing by `|G|` is a constant factor and cannot change which agent the group
  ranks highest. Normalising it would be a no-op.
- `agent_group_utility` **must** be averaged. Summing makes a group's
  attractiveness grow with its size, so three lukewarm members outrank one
  beloved one and every agent prefers whichever group is currently largest.

---

## `ttc.py` — group allocation

```python
allocate_groups(alloc, k, budget=100, seed=None) -> (groups, seed_used)
```

`groups` is a list of member lists. The seed comes back because the random
initial seeding permanently anchors each group, so a surprising allocation is
only reproducible if the seed travels with it. Pass `seed=None` and a seed is
drawn and returned; pass it back to replay the run exactly.

### The algorithm

1. `g = ceil(n / k)` groups. Seed each with one agent chosen uniformly at random.
2. While unassigned agents remain:
   - Each unassigned agent points at the open group with the highest
     `agent_group_utility`.
   - Each open group points at the unassigned agent with the highest
     `group_score`.
   - Find all cycles; execute them; recompute.
3. A group at `k` members closes — it stops pointing and stops receiving.

Out-degree is exactly 1 on both sides, which makes the pointing graph a
**functional graph**: a cycle always exists, so every round places at least one
agent and the loop terminates in at most `n` rounds; and all cycles are
node-disjoint, so no group and no agent can be placed twice in a round.
`test_random_instances_preserve_round_invariants` asserts all of this across 60
random instances.

### The cycle rule — this is the project's actual contribution

In house-allocation TTC a cycle resolves because each agent **owns** a house to
trade away. Here an unassigned agent owns nothing, so a cycle longer than two has
no rotation to execute. Given `A → G1 → B → G2 → A`, everyone-gets-what-they-point-at
would put `A` in `G1` — but `G1` wanted `B`.

**Our rule: the group's preference wins.** Every group in a cycle receives the
agent it points to. So `G1` gets `B` and `G2` gets `A`, and **an agent can be
placed in a group it did not point at**. A two-cycle is a mutual top choice,
where the rule reduces to the obvious answer.

Every agent in a cycle still gets placed: a cycle alternates agent, group, agent,
group, so it holds equal numbers of each, and each group takes exactly one.

`test_longer_cycle_resolves_by_group_preference` is the discriminating test — it
asserts `[(0, 3), (1, 2)]` and would yield `[(0, 2), (1, 3)]` if agents won
instead. Swapping `d.successors` for `d.predecessors` in `_run_round` makes it
fail, and nothing else in the suite notices, so that test is the only thing
guarding the rule. Do not delete it.

### `_run_round` is module-private but tests call it

Pinning the cycle rule through `allocate_groups` would mean reverse-engineering
a seed that produces a chosen group seeding. Calling the round directly is
deterministic. It takes `(alloc, groups, unassigned, k, rng)` and returns
`(group_index, agent)` placements without mutating anything.

### Behaviour worth knowing before running experiments

**Seeded agents never move.** Once assigned, an agent is out of the market, and
the `g` seeds are assigned at round zero. A seed has no say in who joins it and
cannot leave. The same roster under two seeds can therefore produce very
different allocations — **average over many seeds; never report a single run.**

**Slack is not distributed evenly.** With `slack = ceil(n/k)·k − n`:

| n, k | slack | modal profile | freq | one-person groups/run |
|---|---|---|---|---|
| 7, 3 | 2 | `(2, 2, 3)` | 64% | 0.36 |
| 10, 3 | 2 | `(2, 2, 3, 3)` | 70% | 0.30 |
| 21, 4 | 3 | `(2, 3, 4, 4, 4, 4)` | 63% | 0.07 |
| 22, 4 | 2 | `(3, 3, 4, 4, 4, 4)` | 65% | 0.00 |
| 30, 5 | 0 | `(5, 5, 5, 5, 5, 5)` | 100% | 0.00 |

(300 seeds each, lopsided allocations.) When slack is 0 the groups come out
exactly equal. When slack ≥ 2 a one-person group is uncommon but still
**reachable** — averaging removed the systematic bias toward it, not the
possibility. `test_a_group_can_be_starved_to_a_singleton` pins that it can
happen, so you meet it in the test suite rather than in your results.

If that turns out to be unacceptable, the lever is letting only the emptiest
open groups point in a round. That eliminates it entirely and makes sizes
deterministic, but it excludes groups from pointing on the basis of **size
rather than preference**, which forfeits the claim that this is TTC. It would
need its own amendment to the design doc.

**Runtime is `O(n³)`, not the `O(n²)` the project targets.** Rescoring every
unassigned agent against every open group costs `O(n²)` per round over `O(n)`
rounds. The recompute-every-round is load-bearing, so this is not a bug to fix
casually; the upgrade path, recorded in a `ponytail:` comment on the function,
is to maintain the two score tables incrementally as groups gain members
(`O(n)` per placement).

---

## `da.py` — 1:1 matching

```python
deferred_acceptance(rankings, pool_a, pool_b) -> (pairs, unmatched, proposing_pool)
```

Standard Gale-Shapley with pool A proposing. `rankings[i]` is agent `i`'s
ordinal ranking of the **whole roster**, normally obtained by running
`ranking_from_allocation` over the same budget allocations the group mechanism
uses. Each ranking is filtered down to the opposite pool, preserving relative
order, because the pools are not known when preferences are collected.

The function takes rankings rather than allocations because order is all it
needs — it never consults a magnitude, so requiring one would overstate its
input.

- `pairs` — `(a_member, b_member)` tuples, sorted by `a_member`.
- `unmatched` — surplus agents from either pool, sorted. **Returned, never
  paired with each other.** Uneven pools leave the larger side's leftovers for
  the admin to decide about.
- `proposing_pool` — the literal `"A"`. Reported because the result is stable and
  optimal for whichever side proposed. Both pools are symmetric agents, so A was
  an arbitrary choice; it is recorded rather than hidden.

Raises `ValueError` on overlapping pools, duplicate ids within a pool, or a pool
member with no ranking. A duplicate used to produce an agent that was both
matched *and* unmatched, which made `2·len(pairs) + len(unmatched)` double-count
the roster — the kind of corruption the evaluation harness would compute metrics
over without noticing.

An agent omitted from the opposite side's ranking is treated as unacceptable to
them rather than silently acceptable, so truncated rankings stay stable.

Stability is verified by brute-force search for blocking pairs in
`backend/tests/test_da.py`, not merely asserted on a fixture.

---

## Worked example

```python
from backend.prefs import validate_allocations, ranking_from_allocation
from backend.ttc import allocate_groups
from backend.da import deferred_acceptance

alloc = {
    0: {1: 50, 2: 30, 3: 10, 4: 10},
    1: {0: 60, 2: 20, 3: 10, 4: 10},
    2: {0: 10, 1: 10, 3: 40, 4: 40},
    3: {0: 10, 1: 10, 2: 50, 4: 30},
    4: {0:  5, 1:  5, 2: 35, 3: 55},
}
validate_allocations(alloc)

allocate_groups(alloc, k=3, seed=7)
# -> ([[2, 3, 4], [1, 0]], 7)
```

Agents 0 and 1 spent most of their budget on each other, as did 2, 3 and 4 — and
the allocation reflects that.

The averaging is visible here. For agent 4 against the group `[2, 3]`:

```
agent_score(alloc, 4, [2, 3])          = 90    # 35 + 55, the raw Borda sum
agent_group_utility(alloc, 4, [2, 3])  = 45.0  # what the mechanism uses
group_score(alloc, [2, 3], 4)          = 70    # 40 + 30, deliberately not averaged
```

The same roster through the 1:1 mechanism — same submissions, order only:

```python
rankings = {a: ranking_from_allocation(alloc, a) for a in alloc}
# {0: [1, 2, 3, 4], 1: [0, 2, 3, 4], 2: [3, 4, 0, 1], 3: [2, 4, 0, 1], 4: [3, 2, 0, 1]}

deferred_acceptance(rankings, [0, 1], [2, 3])
# -> ([(0, 2), (1, 3)], [], 'A')

deferred_acceptance(rankings, [0, 1, 4], [2, 3])
# -> ([(0, 2), (4, 3)], [1], 'A')
```

In the second call pool A has three members and pool B has two, so agent 1 ends
unmatched and is handed back rather than placed. Note it is *agent 1* that is
left out, not simply the last one listed: agent 4 ranks 3 above anyone 1 can
offer, and 3 prefers 4, so 1 loses its hold.

---

## Not built, on purpose

The evaluation harness: Pareto-optimality checks, stability checks, runtime
timing, the budget sweep, and loaders for the Wright & Vorobeychik
*Mechanism Design for Team Formation* datasets. Deferred to a second pass.

One note for that pass. **A uniform budget `B` is scale-invariant**: if every
agent gets the same `B`, it is a constant factor on all scores and the matching
comes out identical. `B=100` and `B=1000` give the same groups. The only channel
through which `B` affects anything is **integer granularity** — at `B=5` across
19 other agents an agent physically cannot express fine distinctions, so
preferences go coarse and ties multiply. So "is there an optimal budget for `n`
agents" is really "how coarse can the budget get before forced-coarse
preferences degrade the matching," which is a sharper and more defensible claim.
Tie-breaking is seeded rather than lowest-index precisely because coarse budgets
make ties the dominant case, and lowest-index would quietly bias every result
toward low agent ids.

---

## Reference

- [Design document](superpowers/specs/2026-12-04-ttc-utility-preferences-design.md)
  — intent, goals, non-goals, every decision and its rationale, plus the
  amendment that changed agent-side scoring to an average.
- [Implementation plan](superpowers/plans/2026-12-04-ttc-utility-preferences.md)
  — the task breakdown the code was built from.
- [README](../README.md) — the algorithm in its paper form.
