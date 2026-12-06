// PLACEHOLDER matching, so the app works end to end before the Python
// backend (backend/mechs.py) is wired in.
//
//   1-to-1 mode: deferred acceptance (team A proposes), preferences = coins.
//   Groups mode: random balanced groups (stand-in for TTC + budgeted Borda).
//
// People who never ranked get a random preference order.
//
// Output shape (keep this when the backend takes over):
//   { groups: [[personId, ...], ...], unmatched: [personId], stats: {...},
//     rankOf: { [personId]: { [otherId]: rank } }, algorithm: string }

function shuffled(arr, rand = Math.random) {
  const a = arr.slice();
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(rand() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

// Full preference list for one person over their candidates: by coins, ties and zeros random.
function prefList(m, p, candidates) {
  const bids = m.bids[p.id] || {};
  return shuffled(candidates).sort((x, y) => (bids[y.id] || 0) - (bids[x.id] || 0)).map((q) => q.id);
}

function deferredAcceptance(proposers, receivers, prefs) {
  const rank = {};
  for (const r of receivers) rank[r] = Object.fromEntries(prefs[r].map((id, i) => [id, i]));
  const next = Object.fromEntries(proposers.map((p) => [p, 0]));
  const held = {}; // receiver -> proposer
  const free = proposers.slice();
  while (free.length) {
    const p = free.shift();
    if (next[p] >= prefs[p].length) continue; // exhausted list, stays single
    const r = prefs[p][next[p]++];
    const cur = held[r];
    if (cur === undefined) held[r] = p;
    else if (rank[r][p] < rank[r][cur]) { held[r] = p; free.push(cur); }
    else free.push(p);
  }
  return held;
}

function isStablePairs(pairs, prefs) {
  const partner = {};
  for (const [a, b] of pairs) { partner[a] = b; partner[b] = a; }
  const better = (x, y) => { // does x prefer y over current partner?
    const list = prefs[x];
    const cur = partner[x];
    return cur === undefined || list.indexOf(y) < list.indexOf(cur);
  };
  for (const a of Object.keys(prefs)) {
    for (const b of prefs[a]) {
      if (partner[a] === b) break;
      if (better(a, b) && better(b, a)) return false;
    }
  }
  return true;
}

export function runMatching(m) {
  const people = m.teams.flatMap((t) => t.people);
  const prefs = {};
  for (const p of people) {
    const cands = people.filter((q) => q.id !== p.id && (m.mode === 'groups' || q.team !== p.team));
    prefs[p.id] = prefList(m, p, cands);
  }
  const rankOf = {};
  for (const [id, list] of Object.entries(prefs)) rankOf[id] = Object.fromEntries(list.map((x, i) => [x, i + 1]));

  let groups = [];
  let unmatched = [];
  let stable = null;
  let algorithm;

  if (m.mode === 'pairs') {
    const [ta, tb] = m.teams;
    const held = deferredAcceptance(ta.people.map((p) => p.id), tb.people.map((p) => p.id), prefs);
    groups = Object.entries(held).map(([r, p]) => [p, r]);
    // keep team A order for stable numbering
    const order = Object.fromEntries(ta.people.map((p, i) => [p.id, i]));
    groups.sort((x, y) => order[x[0]] - order[y[0]]);
    const inPair = new Set(groups.flat());
    unmatched = people.filter((p) => !inPair.has(p.id)).map((p) => p.id);
    stable = isStablePairs(groups, prefs);
    algorithm = 'Deferred acceptance (placeholder in browser)';
  } else {
    const ids = shuffled(people.map((p) => p.id));
    const n = Math.max(1, Math.round(ids.length / Math.max(2, m.groupSize)));
    groups = Array.from({ length: n }, () => []);
    ids.forEach((id, i) => groups[i % n].push(id));
    algorithm = 'Random groups (placeholder for TTC + budgeted Borda)';
  }

  // stats
  let topPick = 0;
  let mutualFirst = 0;
  let matchedPeople = 0;
  for (const g of groups) {
    for (const id of g) {
      matchedPeople++;
      const best = Math.min(...g.filter((x) => x !== id).map((x) => rankOf[id][x] || 99));
      if (best <= 3) topPick++;
    }
    if (g.length === 2 && rankOf[g[0]][g[1]] === 1 && rankOf[g[1]][g[0]] === 1) mutualFirst++;
  }

  return {
    groups,
    unmatched,
    rankOf,
    algorithm,
    stats: { topPick, matchedPeople, mutualFirst, groupCount: groups.length, stable },
  };
}
