# TTC with Utility Preferences — Design

**Date:** 2026-12-04
**Authors of the underlying research:** Drew Goldman, Gavin Honey
**Repo:** `group-allocation-app` (181ag final project)

## Intent and the Why

The research question is whether a **budget-constrained quantitative
preference** layer — the idea borrowed from A-CEEI-TP and its predecessors —
improves outcomes when bolted onto a *simpler* mechanism than A-CEEI-TP. The
simpler mechanism chosen is Top Trading Cycles.

The applied problem is hedonic coalition allocation: `n` people at a gathering
need to be split into small groups, and the authors want provable optimality
properties rather than a random shuffle.

This build delivers the **mechanisms only**. The research payoff — measuring
Pareto optimality, stability, runtime, and sweeping the budget `B` — is a
separate, later pass. Build the mechanisms so that pass is easy, but do not
build it.

## Goals

1. **Mechanism 1 — Deferred Acceptance, 1:1.** Two-pool DA producing stable pairs.
2. **Mechanism 2 — Modified generalized TTC, group allocation.** The algorithm
   from the paper draft, with both sides of the market pointing.
3. **Borda scoring.** The aggregation that turns individual budget allocations
   into agent→group and group→agent scores. The agent→group direction is an
   **average** over group members, not a sum — see "Why the Agent Side Is
   Averaged", which amends the original design.
4. **Reproducibility.** Mechanism 2 seeds groups randomly. Every run must be
   reproducible from an explicit seed, or the later evaluation pass is worthless.

## Non-Goals

- The evaluation harness: Pareto-optimality checks, stability checks, runtime
  timing, budget sweeps. Explicitly deferred by the authors to a second pass.
- Loading the Wright & Vorobeychik (*Mechanism Design for Team Formation*)
  datasets.
- Any web frontend or API. The repo has a `backend/` directory and nothing else;
  keep it that way.
- Proofs of strategyproofness, stability, or Pareto optimality. The paper draft
  says the authors are not proving these.

## Anti-Goals

Things that would make this a failure even if the code runs:

- **A framework.** No abstract `Mechanism` base class, no plugin registry, no
  config layer. Two functions and a scoring helper. The authors are writing a
  paper, not shipping a product.
- **Silently placing leftover agents.** In Mechanism 1, an uneven pool split
  leaves agents unmatched *on purpose* — the admin decides what to do with them.
  Auto-placing them destroys the thing the authors asked for.
- **Irreproducible randomness.** An unseeded `random` call anywhere in the
  assignment path.
- **Hiding malformed input.** A budget allocation that does not sum to `B` is a
  bug in the caller's data, not something to normalize away quietly.

## Constraints

- **Python.** `backend/mechs.py` already exists with stubs, type hints, and TODO
  comments sketching the intended shape. Build on it.
- **A graph package for TTC**, at the authors' explicit request. Use `networkx`.
  (See "Calls the designer made" — there is a cheaper option, and a reason not to
  take it.)
- **Target runtime `O(n²)`**, stated in the paper draft as an evaluation
  criterion. This constrains the data structures: scoring lookups must be O(1).
- The existing `import graphlib` in `mechs.py` is a dead end — `graphlib` only
  does topological sorting and cannot find cycles. Remove it.

## The Shared Input: Budget Allocations

Every agent distributes a fixed budget `B` (default 100) across all other
agents. An agent with three others to rank might submit 60/20/20, or 34/33/33,
or 100/0/0. This expressiveness is the whole point: an agent who *must* be with
one particular person can say so.

This is the authors' "weighted Borda score" — the allocation **is** the Borda
score. There is no separate ordinal-to-points conversion step.

Validation rules, enforced at the boundary:

- Allocations sum to exactly `B`.
- All allocations are non-negative integers.
- No agent allocates to itself.
- Every agent appears in every other agent's allocation (possibly at 0).

Violations raise. Do not normalize, do not warn-and-continue.

### A Note on `B` for the Later Evaluation

Worth recording because it shapes the experiment that comes next: **if every
agent has the same budget `B`, then `B` is a uniform scalar on all scores and
the resulting matching is identical.** `B=100` and `B=1000` produce the same
groups. The *only* channel through which `B` affects outcomes is integer
granularity — at `B=5` across 19 other agents, an agent physically cannot
express fine distinctions, so preferences become coarse and lumpy, and ties
multiply.

So the eventual question "is there an optimal budget for `n` agents" is really
"how coarse can the budget get before forced-coarse preferences degrade the
matching." That is a sharper and more defensible claim than budget-size-matters.
This design does not implement that sweep, but it does make tie-breaking
explicit and seeded, because coarse budgets make ties the dominant case and
unseeded tie-breaking would silently become the mechanism.

## Mechanism 2: Modified Generalized TTC (the main event)

### Setup

1. `g = ceil(n / k)` groups, where `k` is the target group size. Groups may be
   uneven; with `n=22, k=4` you get 6 groups and two of them end at 3 — that is
   the modal outcome (65% of 300 measured seeds), not a guarantee. Nothing in
   the mechanism distributes the leftover seats evenly, so other profiles
   summing to `n` are reachable.
2. Pick `g` agents uniformly at random from the `n` and seed one into each group.

> **Correction to the paper draft:** step 2 of the pseudocode says "randomly
> place `k` of the `n` agents: one into each group." It should be `g` — one
> seed per group, and there are `g` groups. With `n=20, k=4` you seed 5 agents,
> not 4. Treat the pseudocode as having a typo here; the "one into each group"
> clause is the authoritative part.

### Each Round

While unassigned agents remain:

**Score.** For every unassigned agent `a` and every open group `G`:

- `score_agent(a, G) = (Σ_{m ∈ G} alloc[a][m]) / |G|` — `a`'s **average**
  affinity for the people already in `G`.
- `score_group(G, a) = Σ_{m ∈ G} alloc[m][a]` — how much of `G`'s members'
  budgets sit on `a`. A plain sum.

The two directions are deliberately asymmetric; see "Why the agent side is
averaged" below. A group's score for an agent is the sum of its members' own
allocations to that agent — this is the Borda aggregation.

**Point.** Each unassigned agent points to its single highest-scoring open
group. Each open group points to its single highest-scoring unassigned agent.
Both sides have out-degree exactly 1.

**Find cycles.** Build the directed bipartite graph and find all cycles. Because
every node has out-degree 1, the graph is a functional graph: at least one cycle
always exists, and all cycles are node-disjoint. Progress every round is
guaranteed, so the loop terminates in at most `n` rounds.

**Execute — this is the part that differs from textbook TTC.** In house-allocation
TTC a cycle resolves because each agent *owns* a house to trade away. Here an
unassigned agent owns nothing, so a cycle of length > 2 has no rotation to
execute. Consider `A → G1 → B → G2 → A`: if everyone got what they pointed at,
`A` would land in `G1` while `G1` wanted `B`.

**The authors' rule: the group's preference wins.** On any cycle, each group in
it receives the agent it points to. In the example, `G1` gets `B` and `G2` gets
`A`. A 2-cycle is a mutual top choice, so this rule reduces to the obvious
answer there. Execute all cycles found in the round, not just one.

**Close and recompute.** A group that reaches `k` members closes: it stops
pointing and stops receiving. Recompute all scores against the now-larger groups
and loop. The recompute is load-bearing — a group that scored poorly for an
agent in round one can become that agent's top choice by round three, as the
group fills with people it turns out they like.

### Capacity Sanity

`g = ceil(n / k)` guarantees total capacity `g·k ≥ n`, so the market can never
run out of seats with agents still unassigned. If an implementation finds
otherwise, that is a bug in the group-count arithmetic, not a case to handle.

### Properties Worth Knowing Before Implementing

Consequences of the rules above. None of these need a decision; they are stated
so the builder recognizes them as intended rather than as bugs.

- **Every agent in a cycle gets placed.** A cycle alternates agent, group, agent,
  group, so it contains equal numbers of each, and every group in it takes one
  agent. No agent is left dangling mid-cycle.
- **A group gains at most one agent per round.** Cycles in a functional graph are
  node-disjoint, so a group appears in at most one cycle and points at exactly
  one agent.
- **An agent may be placed in a group it did not point to.** This is the direct
  consequence of the group's-preference rule, and it is the intended behavior.
- **Seeded agents never move.** Once assigned, an agent is out of the market, and
  the `g` seeds are assigned at round zero. A seed has no say in who joins it and
  cannot leave. The random seeding therefore permanently anchors each group, and
  the same roster under different seeds can produce very different allocations.
  This is what step 2 of the pseudocode specifies; it also means the later
  evaluation pass should average over many seeds rather than report single runs.

### Why the Agent Side Is Averaged

This is a correction to the original design, made after measuring the first
implementation. It changes the mechanism, so it is recorded as a decision rather
than a detail.

**The original rule summed both directions.** That made a group's attractiveness
grow monotonically with its size: three lukewarm members outranked one beloved
one. Every agent therefore preferred whichever open group was currently largest,
so the largest group kept winning cycles while the smaller groups sat on the
*tails* of the pointing graph, never on a cycle, gaining nothing. Groups filled
**one at a time, in sequence** instead of in parallel.

The outcome had a closed form: `g-1` groups reached `k` and the last group
contended absorbed all the slack, ending with exactly `((n-1) mod k) + 1`
members — a **single person** whenever `n ≡ 1 (mod k)`. Measured over 200 seeds
with lopsided allocations, that was the modal result: `(1, 3, 3)` for `n=7, k=3`
in 66% of runs, `(1, 3, 3, 3)` for `n=10, k=3` in 67%, `(1, 4, 4, 4, 4, 4)` for
`n=21, k=4` in 57%. The `n=22, k=4` illustration above did not happen.

**Averaging the agent side fixes it**, and is the better hedonic model anyway:
an agent's utility for joining a group is how much it likes the members, not how
many of them there are. After the change, the modal profile for `n=7, k=3` is
`(2, 2, 3)` and one-person groups drop from 0.69 per run to 0.36.

Three properties of this decision are worth recording:

- **Only the agent direction carries the size bias.** `score_group(G, a)` is
  summed over the same members for every candidate `a`, so dividing by `|G|` is
  a constant factor and cannot change which agent `G` ranks highest. Normalising
  it would be a no-op. It stays a sum.
- **The mechanism is still TTC.** Averaging changes the utility representation,
  not the market rules — both sides still point at a single most-preferred
  counterparty and cycles still execute. The rejected alternative (letting only
  the emptiest open groups point) eliminates uneven slack entirely and gives
  deterministic sizes, but excludes groups from pointing on the basis of *size
  rather than preference*, which forfeits the claim that this is TTC.
- **Total welfare was never the issue.** Mean points-landed-on-groupmates is
  near-identical under summing and averaging (35.6% vs 35.0% of budget at
  `n=7, k=3`). The summing rule was not buying efficiency; it was redistributing
  it, and the agent left alone bore the whole cost — the worst-off agent's
  utility rose from 1.9 to 4.6 under averaging.

**Slack is still not distributed evenly.** `slack = ceil(n/k)·k − n`; when it is
0 the groups come out exactly equal, and when it is 2 or more a one-person group
remains reachable, just no longer typical. If the evaluation pass finds that
unacceptable, the emptiest-groups-point constraint is the lever — but that is a
further mechanism change and needs its own amendment.

## Mechanism 1: Deferred Acceptance, 1:1

Same submissions as the group mechanism — agents always allocate a budget — but
this mechanism uses only the **ordinal ranking those allocations imply**,
discarding the magnitudes. Budgets and Borda scores are collected; DA just
declines to read the numbers.

- The admin splits the full roster into **two pools**. This split is what makes
  DA legal: DA requires two sides where each side ranks the other. (A single pool
  where anyone may pair with anyone is the *stable roommates* problem, which DA
  does not solve and where a stable matching is not even guaranteed to exist.
  The two-pool structure is a deliberate modeling choice, not an incidental one.)
- Uneven pools (`|A| ≠ |B|`): the surplus agents on the larger side finish
  unmatched and are returned to the caller as an explicit list. The admin decides
  what happens to them. Do not place them.
- **Ranking source:** each agent submits an ordinal ranking of *all* other
  agents, as the authors specified. DA filters each agent's ranking down to the
  members of the opposite pool, preserving relative order. Agents do not submit
  pool-specific rankings, because the pools are not known when preferences are
  collected.
- **The pool split is an input**, provided by the admin who has the roster
  preloaded. The code does not choose the split. It may be arbitrary or random on
  the admin's side; that is outside the mechanism.
- One side proposes; DA produces the stable matching optimal for the proposing
  side.
- Output: the matched pairs, plus the unmatched list.

## Interfaces

Library functions only — no CLI, no entry-point script. The later evaluation
pass is the caller.

- **Budget `B`** is an explicit parameter, default 100, and allocations are
  validated against it rather than having it inferred from them. An inferred `B`
  would make a malformed submission look like a different budget.
- **Mechanism 2 returns** the groups as a list of member lists, together with the
  seed that produced them. Without the seed in the output, a surprising result
  cannot be reproduced.
- **Mechanism 1 returns** the matched pairs, the unmatched agents, and which pool
  proposed.

## Calls the Designer Made

Decisions made here without the authors, flagged so they can be checked:

1. **`networkx`, not hand-rolled cycle detection.** In a functional graph,
   finding cycles is about eight lines of pointer-following, and that would be
   the leaner choice. Going with `networkx` anyway: the authors asked for a graph
   package by name, and for a paper whose readers will check the TTC
   implementation, `nx.simple_cycles` on an explicit digraph is far more legible
   as *this is Top Trading Cycles* than a hand-written loop. Legibility is the
   deliverable here.
2. **All cycles execute per round.** The pseudocode says "run single iteration of
   TTC," which is ambiguous between one cycle and one full round. Standard TTC
   clears every cycle per round, and it is faster. Chose that.
3. **Seeded random tie-breaking.** Ties on `argmax` are broken by a seeded RNG
   rather than lowest-index. Lowest-index is simpler but introduces a systematic
   bias toward low-numbered agents, which would quietly contaminate the later
   evaluation — especially at small `B`, where ties are everywhere.
4. **Allocations stored as nested dicts** (`alloc[i][j] -> points`) rather than
   the list-of-tuples in the current stub signatures. O(1) lookup is required to
   hit the `O(n²)` target; scanning a preference list per lookup makes scoring
   `O(n³)`. The stub signatures should change to match.
5. **Pool A proposes** in DA. Both pools are symmetric agents, so there is no
   principled side to prefer; it is a documented arbitrary choice. Note in the
   output which side proposed, since the result is optimal for that side.
6. **A ranking-from-allocation helper.** Sorting an agent's allocation
   descending yields the ordinal ranking DA consumes. Agents only ever submit
   budget allocations, so this is the production path into Mechanism 1, not a
   testing shim. DA's own signature still takes rankings, because order is all
   it consults and demanding allocations would overstate its input.

## Left to the Builder

- Module and function layout within `backend/`, and how far to keep the existing
  stub signatures.
- How the seed is threaded (parameter vs. injected RNG).
- Exception types and messages for validation failures.
- Test shape. One runnable check per non-trivial piece is the bar: validation
  rejects bad budgets, scoring sums correctly, a hand-worked small TTC instance
  produces the expected groups, a 2-cycle and a 4-cycle each resolve by the
  group's-preference rule, DA returns a verifiably stable matching, and uneven
  pools leave the right agents unmatched. No framework needed.
