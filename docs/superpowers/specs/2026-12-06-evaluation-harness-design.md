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
5. **Budget as a swept variable.** `B` is not a fixed constant here — varying it
   and watching what happens to allocations is one of the questions the harness
   exists to answer.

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
any `groups` list regardless of origin. Let `G(i)` be `i`'s group.

### 1. Welfare

**Averaged by group size**, by the authors' decision:

```
u_i = ( Σ_{j ∈ G(i), j≠i} alloc[i][j] ) / |G(i)|
```

Total welfare is `Σ_i u_i`, also reported per agent (`/ n`) so instances of
different sizes are comparable. The per-agent form is what the printed table
shows. Welfare is homogeneous of degree 1 in the budget, so the budget sweep
additionally reports `welfare / budget` — the only cross-budget-comparable
form, and the one that shows whether match quality actually changed rather than
just restating that a larger budget is a larger number. A singleton scores 0 — it captured none of its
budget — which the `|G(i)|` denominator produces naturally without a special
case.

**A tilt the authors should know about.** Dividing by group size reduces, but
does not remove, the advantage larger groups have. An agent's realised points
are bounded by `B` regardless of group size, but the *expected* share captured
grows with the number of groupmates. Under random assignment:

| normalisation | expected `u_i` | effect of group size |
|---|---|---|
| raw sum | `B·(g−1)/(n−1)` | strongly favours large groups |
| `/ |G|` — chosen | `B·(g−1) / ((n−1)·g)` | **weakly favours large groups** |
| `/ (|G|−1)` | `B / (n−1)` | size-neutral |

where `g = |G(i)|`. The chosen factor `(g−1)/g` runs 0.50, 0.67, 0.75, 0.80 for
groups of 2, 3, 4, 5 — so a group of 4 still scores about 12% above a group of 3
on size alone.

Dividing by `|G|−1` — the per-groupmate average — is the only size-neutral
option, at the cost of being undefined for a singleton (`0/0`, which would have
to be defined as 0 by hand). It is a one-character change if the authors want
it. **The design proceeds with `/ |G|` as instructed**, and the size-profile
reporting below is what keeps the residual tilt visible.

### 2. Blocking pairs

Count unordered pairs `(i, j)` in **different** groups where both strictly gain
by trading places:

- `i` would get `Σ_{m ∈ G(j), m≠j} alloc[i][m]` > `u_i`
- `j` would get `Σ_{m ∈ G(i), m≠i} alloc[j][m]` > `u_j`

Compared on the **same size-averaged utility** as welfare, not on raw sums.
An earlier version of this document claimed the denominators cancel because a
swap leaves both group sizes unchanged. They do not: each mover lands in a
group of the *other's* size, so an agent moving from a pair to a trio has its
own denominator change. Scoring welfare one way and deviations another would
put two different utility functions on one scorecard.

This deliberately ignores the effect on the other members of either group. A
blocking pair is a deviation the pair alone can want, which is what makes it a
**stability** measure rather than an efficiency one — and why it reports
something the Pareto count does not.

### 3. Strictly Pareto-improving moves

Count pairs `(i, H)` where `H` is a group with room (`|H| < k`), `H ≠ G(i)`, and
the move is a strict Pareto improvement.

**Correction to an earlier version of this document.** It claimed that because
allocations are non-negative, every member of `H` weakly gains automatically,
so only two checks were needed. That is true under raw sums and **false** under
the size-averaged utility this harness reports: a member of a pair holding
someone worth 100 drops from `100/2 = 50` to `100/3 = 33.3` when a third
arrives, and is strictly hurt. Averaging cuts the other way for those left
behind — a smaller group divides by less, so a departure often helps them.

All three parties are therefore checked, all on the averaged utility:

- the mover gains: `Σ_{m ∈ H} alloc[i][m] / (|H|+1) > u_i`
- every arrival is not hurt: `(S_m^H + alloc[m][i]) / (|H|+1) ≥ S_m^H / |H|`
- everyone left behind is not hurt:
  `(S_m^G − alloc[m][i]) / (|G|−1) ≥ S_m^G / |G|`

O(n²) overall. Count moves, not agents. The raw-sum version suppressed nearly
all the signal and reversed the TTC-vs-SD-team ranking at `n=10, k=3`.

**This metric is `None`, not 0, when every group is full.** With `k` dividing
`n` no destination has room, so a single move is not a feasible deviation and a
zero says nothing about the mechanism. Reporting `0.0` in the column this
document mandates for headline runs would read as "all mechanisms are Pareto
efficient." The two escapes are Pareto-improving *swaps* (a non-goal above) or
accepting slack ≥ 1 (which re-admits the size tilt), so the metric and the
headline configuration are simply incompatible — which the harness now says out
loud rather than hiding behind a zero.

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

**Correction to an earlier version of this document**, which had groups start
empty and score an empty group at 0. That rule is vacuous: allocations are
non-negative, so any occupied open group weakly beats an empty one, agents pile
into the current group until it fills, and the result is literally
`random_allocation`'s chunking of the same shuffle — identical to one decimal
on every metric across 40 seeds. The "all `g` groups end non-empty" claim was
false under it too.

SD-join therefore **seeds one agent per group first, exactly as TTC does**, and
the `g` anchors are drawn with the same first RNG call TTC makes, so for any
given seed both mechanisms anchor the identical agents and the comparison
isolates the allocation rule. Every remaining agent, in seeded random order,
joins the open group maximising `agent_group_utility`, ties broken by the same
RNG.

### SD-team

Agents in a seeded random order. Walking that order, the first still-unassigned
agent takes its top `k-1` from the remaining unassigned pool — ranked by
`alloc[i][j]` descending, ties by agent id — and that group closes. Repeat until
nobody is left. The final group is smaller when fewer than `k` remain.

### Random

Shuffle with the seeded RNG and deal into `ceil(n/k)` groups, filling each to
`k` before starting the next.

## The Size Confound

Welfare still carries a size tilt after averaging — weaker than the raw sum, but
present (see the table above), and the four mechanisms do not produce the same
size profiles:

- TTC spreads leftover capacity unevenly and can strand a singleton.
- SD-team fills groups to exactly `k` and leaves the remainder in the last group.
- Random does the same.
- SD-join's profile is emergent.

So on instances where `k` does not divide `n`, part of any welfare gap is
measuring **size profile rather than match quality**.

Required of the harness:

1. Report the size profile alongside every result, always.
2. Make the headline comparison on instances where `k` divides `n` exactly
   (slack = 0), where all four mechanisms are forced to identical sizes and the
   tilt cancels completely.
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

Both generators must produce allocations that pass `validate_allocations`, at
whatever budget they are given.

**The rounding remainder must not correlate with agent id.** Handing it to the
lowest-id target made 93% of agents spend their entire budget on their
lowest-id partner at `B=3`, so the low end of the budget sweep measured the
generator's id ordering rather than preference coarseness — reintroducing on
the input side exactly the bias `ttc._argmax` avoids by tie-breaking with a
seeded RNG. It goes to the largest fractional parts, ties broken by the RNG.

The inside-clique spend floors every clique-mate at 1 where the budget allows,
so `noise=0.0` genuinely makes cliques findable. The floor is deliberately off
everywhere else: zeros carry information, and flooring them all silences the
Pareto metric at generous budgets. The guarantee lapses when the budget is
smaller than the clique, by pigeonhole.

No recovery-rate metric. The clustered generator exists because it makes
instances that *discriminate* between mechanisms, not because the latent cliques
are themselves reported on. The three metrics above are the whole scorecard.

## Output

`compare(...)` returns plain data — per mechanism, per seed: the three metrics
and the size profile — plus a printed table of means across seeds. No CSV, no
plotting, no files written.

## What Varying the Budget Actually Tests

Recorded here because it determines whether the sweep measures anything.

**A uniform budget is scale-invariant.** If every agent receives the same `B`,
it is a constant factor on every score in both mechanisms, and the argmax
comparisons that drive every allocation decision are unchanged. `B = 100` and
`B = 1000` produce *identical* allocations, agent for agent.

The only channel through which `B` affects an outcome is **integer
granularity**. At `B = 5` spread over 19 other agents, an agent physically
cannot express fine distinctions: most allocations go to zero, preferences
become coarse, and ties multiply until seeded tie-breaking is doing most of the
allocating.

So the sweep should range over values where granularity actually bites — say
`B ∈ {3, 5, 10, 20, 50, 100}` for a roster of 15–25 — and the honest framing of
the result is *"how coarse can preferences get before match quality degrades,"*
not *"what is the best budget."* Testing `B ∈ {100, 500, 1000}` would produce
four identical columns.

A useful companion number, cheap to compute and worth reporting: the **fraction
of an agent's allocation that is zero** at each budget, which is the direct
measure of how much expressiveness the budget is costing.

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
   the same size as the target group, so a perfect allocation exists and the
   mechanisms are being asked a question that has a right answer.
3. **Noise** in the clustered generator is the fraction of budget an agent
   spends outside its own clique, spread over non-clique agents. Default 0.2.
   It is the dial that makes the problem hard; at 0.0 the latent cliques are
   trivially findable, which is a useful floor for sanity-checking a mechanism.
4. **`budget` is an explicit parameter, swept rather than fixed**, threaded
   through generation, validation, and welfare. Never inferred from the data.
   See "What varying the budget actually tests" below.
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
