# Datasets

The two real-preference datasets from Wright & Vorobeychik, *Mechanism Design
for Team Formation* (AAAI 2015), which the README names as our evaluation
target. Both are agent-over-agent preference data, which is the only shape our
mechanism can consume.

Source links below are the ones cited in the paper's own bibliography, so these
are the same files the paper used.

## `newfrat.dat` — Newcomb's fraternity (13.7 kB)

- **Pulled from:** <http://web.archive.org/web/20241004180913id_/http://vlado.fmf.uni-lj.si/pub/networks/data/UciNet/newfrat.dat>
  (Pajek's UCINET mirror; the live site <http://vlado.fmf.uni-lj.si> times out
  as of 2026-12-06, hence the Wayback copy)
- **Cite:** Newcomb, T. M. 1961. *The Acquaintance Process.* New York: Holt,
  Rinehart & Winston.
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

## `freemans_eies-3_n32.txt` — Freeman's EIES, messages (3.7 kB)

- **Pulled from:** <http://opsahl.co.uk/tnet/datasets/Freemans_EIES-3_n32.txt>
  (listed at <https://toreopsahl.com/datasets/#FreemansEIES>, the exact URL in
  the paper's bibliography)
- **Cite:** Freeman, S. C., and Freeman, L. C. 1979. *The networkers network: A
  study of the impact of a new communications medium on sociometric structure.*
  Social Science Research Reports 46. Irvine, CA: University of California.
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
