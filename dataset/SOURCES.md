# Datasets

The two real-preference datasets from Wright & Vorobeychik, *Mechanism Design
for Team Formation* (AAAI 2015), which the README names as our evaluation
target. Both are agent-over-agent preference data, which is the only shape our
mechanism can consume.

Source links below are the ones cited in the paper's own bibliography, so these
are the same files the paper used. Its citations for the data are thin, though -
both point at download pages rather than publications, and the Newcomb entry
reads "Newcomb, N. 1958" against a now-dead repository, with the wrong initial.
The originating studies are cited properly below.

## `newfrat.dat` — Newcomb's fraternity (13.7 kB)

- **Pulled from:** <http://web.archive.org/web/20241004180913id_/http://vlado.fmf.uni-lj.si/pub/networks/data/UciNet/newfrat.dat>
  (Pajek's UCINET mirror; the live site <http://vlado.fmf.uni-lj.si> times out
  as of 2026-12-06, hence the Wayback copy)
- **Cite:** Newcomb, T. M. 1961. *The Acquaintance Process.* New York: Holt,
  Rinehart & Winston. — reports the study (the Michigan Group Study Project:
  17 incoming transfer students, none previously acquainted, housed together in
  autumn 1956).
- **Also cite:** Nordlie, P. G. 1958. A longitudinal study of interpersonal
  attraction in a natural group setting. Unpublished doctoral dissertation,
  University of Michigan. — the weekly rank data itself, hence the set's other
  name, *Newcomb/Nordlie*.
- **Best-known re-analysis:** White, H. C.; Boorman, S. A.; and Breiger, R. L.
  1977. Social structure from multiple networks, I. Blockmodels of roles and
  positions. *American Journal of Sociology* 81:730-780.
- **Format:** UCINET DL, `FULLMATRIX DIAGONAL PRESENT`, `N=17 NM=15`.
  15 stacked 17x17 matrices, one per week, labelled `NEWC0`..`NEWC15`.
  Week 9 is absent (school vacation), so the labels skip `NEWC9`.
- **Values:** `m[i][j]` is i's **rank** of j, 1 = most favoured .. 16 = least.
  Diagonal is 0. Verified: every row of every week is a complete 1..16
  permutation.
- **The paper uses the final week only, `NEWC15`,** with team sizes
  k in [4, 5]. Mean pairwise cosine similarity 0.877 (high agreement).

Ranks are inverted preferences — rank 1 is best. Converting to our budget
allocations means flipping the scale before normalising to `B`.

**Watch for reversed copies.** Pajek/UCINET documents this file as: "A \"1\"
indicates first preference, and no ties were allowed." But other distributions
of the same study ship it *reversed*, where the highest number means the
greatest liking — the Leiden three-mode copy says so explicitly, and
`ergm.rank` carries both directions as separate `rank` and `descrank`
attributes. **The diagonal is the fingerprint:** this edition writes `0` on the
diagonal, the reversed edition writes `17`. Verified: ours is `0`, so `1` is
most preferred.

## `freemans_eies-3_n32.txt` — Freeman's EIES, messages (3.7 kB)

- **Pulled from:** <http://opsahl.co.uk/tnet/datasets/Freemans_EIES-3_n32.txt>
  (listed at <https://toreopsahl.com/datasets/#FreemansEIES>, the exact URL in
  the paper's bibliography)
- **Cite:** Freeman, S. C., and Freeman, L. C. 1979. *The networkers network: A
  study of the impact of a new communications medium on sociometric structure.*
  Social Science Research Reports 46. Irvine, CA: University of California.
  (Opsahl's page asks for exactly this reference.)
- **Format:** directed weighted edge list, `sender receiver count`, whitespace
  separated, no header. 460 edges over exactly nodes 1..32.
- **Values:** number of messages sent from i to j over the study (1978), used
  by the paper as a proxy for directed tie strength. **Higher is better** here,
  the opposite of newfrat.
- **The paper uses this third matrix,** with team sizes k in [5, 6].
  Mean pairwise cosine similarity 0.551 (low agreement).
- **Two gotchas:** it contains **20 self-loops** (e.g. `1 1 24`), which must be
  dropped since an agent's value for itself is meaningless to us; and it is
  **sparse**, so most ordered pairs have no edge and imply a zero.

Node labels, disciplines, and citation counts are separate files on the same
page (`Freeman_n32-Name.txt`, `-Discipline.txt`, `-Citations.txt`) — not pulled,
since the mechanism works on indices.

## Licensing

Both are long-published academic sociometric datasets redistributed by public
research mirrors. Opsahl's page asks only that the reference be cited. The
citations above cover that.

## Why not the Kaggle "Dynamic Student-Project Matching" dataset

Considered and rejected on 2026-12-06. It is bipartite student-to-project
assignment (200 students, ~47 projects, retrospective outcome scores) with **no**
agent-over-agent preferences, so it cannot feed a hedonic coalition mechanism.
<https://www.kaggle.com/datasets/ziya07/dynamic-student-project-matching-dataset>
