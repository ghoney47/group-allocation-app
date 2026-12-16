# group-allocation-app
181ag Final Project
## Mechanism for Hedonistic Coalition Allocation (Draft)

**Drew Goldman, Gavin Honey**

From the perspective of the authors, it is a common occurrence that, during large group gatherings, small sub-groups are often created to have more realistic connection, and to keep everyone included and occupied at a higher level. With this reality, the next (and more difficult) problem is clearly how to designate those groups. Maybe one would want to assign groups randomly, but what if we wanted to apply some level of provable optimality within pairings? This is the question that we want to answer with this project through the application of the Deferred Acceptance algorithm in 1:1 matching and a mix of matching algorithms to achieve group matches. Our goal with this project is to design a matching algorithm that is built of other algorithms from our class and evaluate its outputs.

### Problem Description

We are trying to propose a solution to a group-allocation problem (formally *hedonistic coalitions*) where we have some $n$ agents input their preferences over all the other agents in the group, then we will output some group matching. We will judge our algorithm on the following criteria over some datasets (likely to use the datasets as in *Mechanism Design for Team Formation* in their experiments section): Pareto Optimality, Stability, and Runtime (can we get an output in time linear to the input, $O(n^2)$).

### Background

We plan to read both *Mechanism Design for Team Formation* and *The Stability of Hedonic Coalition Structures*. The former is a design of a mechanism, and though we will not necessarily prove any of the conditions of the algorithm, it gives us some background on some datasets we can use to test as well as some methodology on evaluating algorithms. The latter paper gives us a broader understanding of the hedonistic coalition allocation problem space and some potential criteria to aim for (hedonistic stability, etc.). **See proposed algorithm below!**

### Our Proposed Algorithm

As a note, the budget idea is mimicking the A-CEEI-TP algorithm and its predecessors. We want to explore how a budget could be used on a more simplistic mechanism.

**Algorithm: TTC with Utility Preferences**

**Require:** Quantitative preferences over all agents from each agent with a fixed individual budget $B$

1. Compute the number of groups $g = \lceil n/k \rceil$ from the number of agents $n$ and the desired group size $k$ (note the groups may not all be equal in size)
2. Randomly place $g$ of the $n$ agents: one into each group
3. Compute each unassigned agent's score for each open group: the **average** of that agent's submitted allocations over the group's current members (their points on the members, divided by the number of members)
4. Compute each open group's score for each unassigned agent: the **sum** of the group members' own allocations to that agent
5. Point each agent at its top-scoring group and each group at its top-scoring agent, and use those as the edges in the TTC mechanism
6. Run a single iteration of TTC, executing every cycle found
7. Recompute scores for groups of remaining agents, and recompute scores for agents for each group
8. Repeat steps 3–7 until there are no unmatched agents.

The two directions are normalized differently. Step 4 is a plain sum because for a fixed group it is summed over the same members for every candidate agent, so dividing by group size is a constant factor and cannot change which agent the group ranks highest. Step 3 must be an average: summing an agent's points over a group's members makes a group's attractiveness grow with its size, so we had to average to make a group's size not the determining factor in allocation.

Because both sides point, cycles can be longer than two, and we go with the group's preference over the individual preference.

At a high level we have each player compute a weighted Borda Score within their allotted budget (they could value someone very highly) and submit that. Using that score we calculate each group's optimal choice for who to include.

Our testing will try to evaluate how well our algorithm performs and we will also test to see how different budget amounts (essentially weighted Borda Count) will affect matchings to see if there is some approximately optimal initial budget for some $n$ agents.

### Implementation

| File | Contents |
|------|----------|
| `backend/prefs.py` | Budget-allocation validation and the Borda scoring in both directions |
| `backend/ttc.py` | The group-allocation mechanism above |
| `backend/da.py` | Two-pool Deferred Acceptance for 1:1 matching |
| `backend/testing_harness/` | Evaluation harness: four mechanisms, three metrics, instance generation, budget sweep |
| `backend/testing_harness/datasets.py` | Loads `dataset/` into the budget-allocation form the mechanisms take |
| `backend/tests/` | 183 tests |
| `docs/superpowers/specs/` | Full design document, including the amendment that changed step 3 to an average |
| `dataset/` | The two real preference datasets Wright & Vorobeychik evaluate on, with provenance in `dataset/SOURCES.md` |

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/pytest backend/tests
.venv/bin/python -m backend.testing_harness.report      # all four: 2 synthetic + 2 real
.venv/bin/python -m backend.testing_harness.report --dataset newfrat   # just one
.venv/bin/python -m backend.testing_harness.report --synthetic --n 22  # generated only
.venv/bin/python -m backend.testing_harness.report --sweep             # + budget sweeps
```

Agents always submit the same thing, a budget allocation over everyone else, and both mechanisms run off that one roster. The group mechanism uses the magnitudes; the 1:1 mechanism uses only the ordinal ranking those magnitudes imply, so 60/20/20 and 98/1/1 are indistinguishable to it. The 1:1 mechanism additionally needs an admin-supplied split of the roster into two pools, because Deferred Acceptance needs two sides each ranking the other.

### Datasets

Our mechanism can only consume preferences agents hold over *other agents*, so
the two datasets below are the real data available to us. Both are in
`dataset/`; `dataset/SOURCES.md` records the download URLs, formats, and
pitfalls. `backend/testing_harness/datasets.py` loads them, and
the report covers them by default, alongside the generated instances. Wright & Vorobeychik use
both, which is why we can place our numbers beside theirs.

| | Agents | Values | Team size in [1] |
|---|---|---|---|
| **Newfrat** — Newcomb's fraternity, weekly friendship rankings | 17 | ranks, `1` = first preference | $k \in [4, 5]$ |
| **Freeman** — EIES, count of emails sent between researchers | 32 | message counts, higher = stronger tie | $k \in [5, 6]$ |

The two point in opposite directions, so the loader flips Newfrat's ranks and
takes EIES's counts as-is. Ranks carry no magnitudes, so turning them into a
budget has to invent the spacing between first and second choice; we use linear
Borda (`weight = n - rank`), the least opinionated option. Each agent's row is
then normalised to the budget by largest-remainder apportionment, which means
these instances capture *relative* regard only: in EIES someone who sent 3171
messages and someone who sent 8 both get 100 points to spend.

Newfrat is the Michigan Group Study Project: 17 incoming transfer students, none
previously acquainted, housed together in autumn 1956 and ranking each other
weekly for 15 weeks (week 9 is missing — school vacation). Newcomb [4] reports
the study; the rank data itself is Nordlie's dissertation [5], which is why the
set is often labelled *Newcomb/Nordlie*. White, Boorman and Breiger [6] are the
best-known re-analysis. Wright & Vorobeychik use the final week only, `NEWC15`.

Freeman is Freeman and Freeman's EIES study [7]: 32 researchers on an early
electronic messaging system in 1978. Wright & Vorobeychik take the third matrix,
the message counts, as a proxy for directed tie strength.

Beware of circulating copies of Newfrat that are **reversed in direction** from
the original, with `17` written on the diagonal. Ours is the UCINET/Pajek
edition, where `1` is the *most* preferred and the diagonal is `0` — which makes
the diagonal a quick way to tell the two apart. Note also that [1] cites the
Newcomb data as "Newcomb, N. 1958" via a now-dead data repository; the initial
and the venue are both wrong, and we cite [4] and [5] instead.

### References

1. Wright, M., and Vorobeychik, Y. 2015. Mechanism Design for Team Formation.
   *Proceedings of the Twenty-Ninth AAAI Conference on Artificial Intelligence*
   (AAAI-15). [arXiv:1501.00715](https://arxiv.org/abs/1501.00715)
2. Bogomolnaia, A., and Jackson, M. O. 2002. The stability of hedonic coalition
   structures. *Games and Economic Behavior* 38(2):201–230.
3. Budish, E. 2011. The combinatorial assignment problem: Approximate
   competitive equilibrium from equal incomes. *Journal of Political Economy*
   119(6):1061–1103. — the A-CEEI our budget idea borrows from.
4. Newcomb, T. M. 1961. *The Acquaintance Process*. New York: Holt, Rinehart &
   Winston.
5. Nordlie, P. G. 1958. A longitudinal study of interpersonal attraction in a
   natural group setting. Unpublished doctoral dissertation, University of
   Michigan.
6. White, H. C.; Boorman, S. A.; and Breiger, R. L. 1977. Social structure from
   multiple networks, I. Blockmodels of roles and positions. *American Journal
   of Sociology* 81:730–780.
7. Freeman, S. C., and Freeman, L. C. 1979. *The networkers network: A study of
   the impact of a new communications medium on sociometric structure.* Social
   Science Research Reports 46. Irvine, CA: University of California.
