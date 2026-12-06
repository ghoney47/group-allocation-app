# Evaluation Harness — Design

**Date:** 2026-12-06
**Repo:** `group-allocation-app` (181ag final project)
**Builds on:** [TTC with Utility Preferences](2026-12-04-ttc-utility-preferences-design.md)

## Intent and the Why

The project's mechanism is deliberately simple: one TTC pass per round, no
price-finding, no theoretical guarantees. The question the authors want answered
is **descriptive, not competitive** — *how does our simple algorithm compare to
proven ones?* Not "do we win."

That framing is the most important constraint in this document. The metrics are
chosen because they are the ones the literature uses, so the numbers sit next to
published work. They are explicitly **not** chosen to be the axes where this
mechanism looks best. A harness tuned to produce a flattering result would
answer a question nobody asked.

## Goals

1. **Three metrics**, computed on any allocation regardless of which mechanism
   produced it: total welfare, blocking-pair count, strictly-Pareto-improving-move
   count.
2. **Four mechanisms** behind one calling convention: the project's TTC, two
   flavours of serial dictatorship, and random allocation.
3. **Shared random orders.** Every mechanism runs on the same set of seeds,
   reused across all four. This is Wright & Vorobeychik's control and it matters
   more here than it does for them, because this project's TTC seeds agents at
   round zero and they never move.
4. **Instance generation**, since no real dataset is loaded.

## Non-Goals

Deliberately excluded. Each was considered and set aside by the authors:

- **Manipulability / incentive compatibility.** The third of Wright &
  Vorobeychik's axes, and plausibly where a simple mechanism does well. Out of
  scope for this pass.
- **Fairness distribution** — `min u_i`, percentiles, Gini, zero-utility counts.
- **Runtime and operation counts.**
- **Loading the Wright & Vorobeychik datasets** (Newcomb's fraternity data,
  Freeman). Synthetic instances only.
- **Plotting, CSV export, notebooks, a CLI.** Results come back as plain data
  and a printed table.
- **Pareto-improving *swaps*.** Only single moves are counted, by decision.

## Anti-Goals

- **Metrics that flatter the mechanism.** If TTC loses on all three, the harness
  is working.
- **A mechanism framework.** No registry, no base class, no plugin system. Four
  functions with the same signature, in one module.
- **Comparing mechanisms whose group sizes differ, without saying so.** See
  "The size confound" below — this is the easiest way to produce a wrong result.
- **Unseeded comparison.** Any run where mechanism A and mechanism B saw
  different random orders is not evidence.

## Constraints

- Python, in `backend/testing_harness/`, as the authors specified.
- Builds on `backend/prefs.py` (`Allocations`, `agent_score`,
  `validate_allocations`) and calls `backend.ttc.allocate_groups` unchanged.
- Same house style as the rest of `backend/`: plain functions, no classes, no
  config, stdlib plus what is already installed.
- **No changes to `backend/ttc.py`, `backend/prefs.py`, or `backend/da.py`.**
  The harness measures the mechanism; it does not get to adjust it.

## Approaches

### Which serial dictatorship — both

Two formulations were put to the authors. They took both, as separate
mechanisms, to widen the comparison.

- **SD-join.** Groups start empty; each agent in random order joins whichever
  open group it values most. Structurally parallel to TTC — same market, same
  "join a growing group" shape — so the head-to-head isolates the allocation
  *rule*. Weakness: "values most" has to be defined, and a group's value depends
  on who is in it so far, which is the size-bias question again.
- **SD-team.** Each agent in random order, if still unassigned, assembles its
  own full group of `k` from whoever remains. The standard serial dictatorship
  for team formation: strategyproof, and Pareto efficient under strict
  preferences. Different market shape, so this is mechanism-vs-mechanism rather
  than rule-vs-rule.

Keeping both means the comparison brackets the project's mechanism on both
sides: one competitor sharing its market shape, one sharing only its goal.

### Rejected: scoring SD-join by summed affinity

SD-join needs a rule for what an agent values. **Designer's call: use
`agent_group_utility` — the same average affinity TTC points by.**

Scoring by sum was rejected. It would re-create exactly the size snowball the
parent design removed (see "Why the Agent Side Is Averaged" in that document),
so SD-join would be losing to TTC for a reason that has nothing to do with being
greedy-in-order. Holding the utility notion constant across both is what makes
SD-join an experiment about the *rule* rather than about scoring.

Consequence to be aware of: SD-join is therefore not a mechanism from the
literature. It is a deliberately-constructed control. The document should say so
and the paper should too.

## The Metrics

All three take an allocation and the allocations that produced it, and work on
any `groups` list regardless of origin. Let `G(i)` be `i`'s group and
`u_i = Σ_{j ∈ G(i), j≠i} alloc[i][j]` — the **sum** of `i`'s points that landed
on actual groupmates.

The sum, not the average, by the authors' decision. The averaging in TTC's
pointing rule is a mechanism-design choice, not a claim about preferences;
scoring welfare by average would make a happy group of one rate as well as a
happy group of four, which flatters this mechanism precisely where it is
weakest.

### 1. Welfare

`Σ_i u_i`, also reported as a fraction of `budget × n` — "what share of all
budget landed on people you actually got." Note the maximum is not generally
attainable; the fraction is for comparing mechanisms, not for grading one.

### 2. Blocking pairs

Count unordered pairs `(i, j)` in **different** groups where both strictly gain
by trading places:

- `i` would get `Σ_{m ∈ G(j), m≠j} alloc[i][m]` > `u_i`
- `j` would get `Σ_{m ∈ G(i), m≠i} alloc[j][m]` > `u_j`

This deliberately ignores the effect on the other members of either group. A
blocking pair is a deviation the pair alone can want, which is what makes it a
**stability** measure rather than an efficiency one — and why it reports
something the Pareto count does not.

### 3. Strictly Pareto-improving moves

Count pairs `(i, H)` where `H` is a group with room (`|H| < k`), `H ≠ G(i)`, and
the move is a strict Pareto improvement.

Because allocations are non-negative, **every member of `H` weakly gains
automatically**. So the condition reduces to two checks:

- `i` strictly gains: `Σ_{m ∈ H} alloc[i][m] > u_i`
- nobody left behind is hurt: `alloc[m][i] == 0` for every `m ∈ G(i)`, `m ≠ i`

O(n²) overall. Count moves, not agents.

Consequence worth anticipating: a stranded singleton has nobody left behind to
hurt, so it contributes an improving move for every group with room that
contains anyone it valued. This metric will therefore surface the parent
design's slack-concentration behaviour without measuring group sizes at all.

## The Mechanisms

One calling convention. Every mechanism takes `(alloc, k, seed)` and returns
`list[list[int]]`. `allocate_groups` already returns `(groups, seed)`, so the
harness wraps it rather than changing it.

### TTC — existing

`backend.ttc.allocate_groups(alloc, k, seed=seed)`, used as-is.

### SD-join

`g = ceil(n/k)` groups, all empty. Agents in a seeded random order; each joins
the open group maximising `agent_group_utility`. **An empty group scores 0**, so
an agent joins an existing group when it has positive average affinity for it
and starts a fresh one otherwise. Ties broken by the same seeded RNG, matching
`ttc._argmax`.

All `g` groups end non-empty: `g-1` groups hold at most `(g-1)k < n` agents, so
at least `g` are needed.

### SD-team

Agents in a seeded random order. Walking that order, the first still-unassigned
agent takes its top `k-1` from the remaining unassigned pool — ranked by
`alloc[i][j]` descending, ties by agent id — and that group closes. Repeat until
nobody is left. The final group is smaller when fewer than `k` remain.

### Random

Shuffle with the seeded RNG and deal into `ceil(n/k)` groups, filling each to
`k` before starting the next.

## The Size Confound

**The single most important methodological point in this document.**

Welfare under the sum definition grows with group size — a group of 4 has 12
ordered pairs contributing points, a group of 2 has 2. The four mechanisms do
not produce the same size profiles:

- TTC spreads leftover capacity unevenly and can strand a singleton.
- SD-team fills groups to exactly `k` and leaves the remainder in the last group.
- Random does the same.
- SD-join's profile is emergent.

So on instances where `k` does not divide `n`, a welfare difference between
mechanisms may be measuring **size profile rather than match quality**.

Required of the harness:

1. Report the size profile alongside every result, always.
2. Make the headline comparison on instances where `k` divides `n` exactly
   (slack = 0), where all four mechanisms are forced to identical sizes and the
   confound disappears.
3. Treat uneven-`n` runs as a separate, clearly-labelled question.

## Instance Generation

No real dataset is loaded, so the harness generates its own. Two families,
because they answer different questions:

- **Random.** Lopsided weights normalised to the budget. Preferences carry no
  structure, so mechanisms tend to look similar — this is the null case.
- **Clustered.** Agents are assigned to latent cliques and spend most of their
  budget inside their clique, the rest outside, with a tunable noise level. This
  is where mechanisms actually separate: a good one should recover the latent
  cliques and a bad one should not.

The clustered generator carries a free extra metric the authors did not ask for
but get anyway: **recovery rate** — what fraction of each latent clique ends up
in the same group. It is the most interpretable number this harness can produce,
and it costs nothing, so it is included as a reported field.

Both generators must produce allocations that pass `validate_allocations`.

## Output

`compare(...)` returns plain data — per mechanism, per seed: the three metrics,
the size profile, and the recovery rate when the instance is clustered — plus a
printed table of means across seeds. No CSV, no plotting, no files written.

## Calls the Designer Made

Settled here rather than left open, flagged so the authors can check them:

1. **One instance per `compare` call; seeds vary mechanism randomness only.**
   `compare(alloc, k, seeds)` runs all four mechanisms on *the same instance*
   across a list of seeds, which is Wright & Vorobeychik's design — they ran 8
   versions of each dataset with different random player orders. Sweeping over
   many *instances* is the caller's loop, not this function's job. Mixing the
   two inside one call would blend instance variance into seed variance and make
   the seed-sensitivity number meaningless.
2. **Latent cliques are of size `k`.** The clustered generator builds cliques
   the same size as the target group, so a perfect allocation exists and
   recovery rate has a reachable ceiling of 1.0. A clique size unrelated to `k`
   would make the metric uninterpretable.
3. **Recovery rate** = for each latent clique, the size of its largest
   intersection with any single group, divided by the clique size; averaged over
   cliques. 1.0 means every clique landed intact in one group.
4. **Noise** in the clustered generator is the fraction of budget an agent
   spends outside its own clique, spread over non-clique agents. Default 0.2.
   It is the dial that makes the problem hard; at 0.0 every mechanism should
   score near-perfect recovery, which is itself a useful sanity check.
5. **`budget` is an explicit parameter defaulting to 100**, threaded through
   generation, validation, and the welfare normalisation. Never inferred.
6. **Default seed count is 50** where a caller does not supply one. Enough for
   the seed-sensitivity spread to be visible without making a sweep slow.

## Left to the Builder

- Module layout inside `backend/testing_harness/` and exact function signatures.
- How the RNG is threaded, following `ttc.allocate_groups`'s existing pattern.
- The printed table's exact formatting.
- Tests: hand-worked instances where each metric's answer is known by
  inspection; a mechanism-agnostic check that every mechanism returns a valid
  partition with no group over `k`; and the SD-team reference check — the first
  dictator provably receives the best group available to anyone, so if the
  harness reports an improving move for that agent, the metric is wrong before
  the mechanism is.
