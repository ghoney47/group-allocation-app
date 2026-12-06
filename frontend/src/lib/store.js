// Data layer for mixer.ai.
//
// For now everything lives in the browser's localStorage, so the whole app
// works with no server. Every function is async and returns plain objects,
// so swapping this file for real fetch() calls to the Python backend later
// won't change any screen code.
//
// Open the social chair view and a friend view in two tabs of the same
// browser and they stay in sync (the `storage` event fires across tabs).

import { useEffect, useState, useCallback } from 'react';
import { SAMPLE_ROSTERS } from './samples.js';
import { runMatching } from './match.js';

export const BUDGET = 100;
export const STEP = 5;

const KEY = (code) => `mixer.m.${code}`;
const ME = (code) => `mixer.me.${code}`;
const HOST = (code) => `mixer.host.${code}`;
const EVT = 'mixer:change';

// ---------- low-level storage ----------

function read(code) {
  try {
    const raw = localStorage.getItem(KEY(code));
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

function write(m) {
  try {
    localStorage.setItem(KEY(m.code), JSON.stringify(m));
  } catch {
    /* storage full or blocked; the in-memory copy still renders */
  }
  window.dispatchEvent(new CustomEvent(EVT, { detail: m.code }));
  return m;
}

function deviceId() {
  try {
    let id = localStorage.getItem('mixer.device');
    if (!id) {
      id = Math.random().toString(36).slice(2, 10);
      localStorage.setItem('mixer.device', id);
    }
    return id;
  } catch {
    return 'nostorage';
  }
}

const CODE_CHARS = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
function newCode() {
  for (;;) {
    let c = '';
    for (let i = 0; i < 4; i++) c += CODE_CHARS[Math.floor(Math.random() * CODE_CHARS.length)];
    if (!read(c)) return c;
  }
}

export function splitName(full) {
  const parts = full.trim().split(/\s+/);
  return { first: parts[0] || '', last: parts.slice(1).join(' ') };
}

export function initials(p) {
  return ((p.first || '')[0] || '') + ((p.last || '')[0] || '');
}

function makePerson(team, full, i, photo) {
  const { first, last } = splitName(full);
  return { id: `${team}${i}-${first.toLowerCase()}`, team, first, last, photo: photo || null };
}

// ---------- derived helpers (pure) ----------

export function everyone(m) {
  return m.teams.flatMap((t) => t.people);
}

export function personById(m, id) {
  return everyone(m).find((p) => p.id === id) || null;
}

export function teamOf(m, key) {
  return m.teams.find((t) => t.key === key);
}

export function spent(bids) {
  return Object.values(bids || {}).reduce((a, b) => a + b, 0);
}

export function statusOf(m, id) {
  const b = m.bids[id];
  if (b && spent(b) === BUDGET) return 'ranked';
  if (m.claims[id]) return 'ranking';
  return 'waiting';
}

// Who a person can rank: the other team in 1-to-1 mode, everyone else in groups mode.
export function candidatesFor(m, id) {
  const me = personById(m, id);
  return everyone(m).filter((p) => p.id !== id && (m.mode === 'groups' || p.team !== me.team));
}

export function myGroup(m, id) {
  if (!m.result) return null;
  const idx = m.result.groups.findIndex((g) => g.includes(id));
  return idx === -1 ? null : { index: idx, members: m.result.groups[idx] };
}

export function shareUrl(code) {
  return `${window.location.origin}/m/${code}`;
}

// ---------- API (async, swap for fetch later) ----------

// Real network call: the Python server scrapes the athletics roster page.
export async function importRoster(link) {
  let res;
  try {
    res = await fetch(`/api/roster?url=${encodeURIComponent(link.trim())}`);
  } catch {
    throw new Error('Can\'t reach the mixer.ai server. Is it running?');
  }
  let body = null;
  try { body = await res.json(); } catch { /* not JSON */ }
  if (!res.ok || !body) {
    if (res.status === 502 || res.status === 504 || !body) throw new Error('Can\'t reach the mixer.ai server. Is it running?');
    throw new Error(body.error || 'Import failed');
  }
  return body; // { label, people: [{ name, photo }], source }
}

export async function createMixer({ name, mode, groupSize, teams }) {
  const code = newCode();
  const m = {
    code,
    name: name || 'Mixer',
    mode,
    groupSize: groupSize || 4,
    teams: teams.map((t) => ({
      key: t.key,
      label: t.label,
      link: t.link || '',
      people: t.people.map((x, i) => (typeof x === 'string' ? makePerson(t.key, x, i) : makePerson(t.key, x.name, i, x.photo))),
    })),
    claims: {},
    bids: {},
    status: 'open',
    result: null,
    createdAt: Date.now(),
  };
  try { localStorage.setItem(HOST(code), '1'); } catch { /* ignore */ }
  return write(m);
}

export async function getMixer(code) {
  return read(code.toUpperCase());
}

export async function claim(code, personId) {
  const m = read(code);
  if (!m) throw new Error('No mixer with that code');
  const dev = deviceId();
  const owner = m.claims[personId];
  if (owner && owner !== dev) throw new Error('Someone already claimed that name');
  // one name per device
  for (const [pid, d] of Object.entries(m.claims)) if (d === dev && pid !== personId) delete m.claims[pid];
  m.claims[personId] = dev;
  try { localStorage.setItem(ME(code), personId); } catch { /* ignore */ }
  return write(m);
}

export async function saveBids(code, personId, bids) {
  const m = read(code);
  if (!m) throw new Error('No mixer with that code');
  if (m.status !== 'open') throw new Error('Ranking is closed');
  if (spent(bids) !== BUDGET) throw new Error(`Spend exactly ${BUDGET} coins`);
  m.bids[personId] = bids;
  return write(m);
}

export async function closeAndMatch(code) {
  const m = read(code);
  m.result = runMatching(m);
  m.status = 'closed';
  return write(m);
}

export async function reveal(code) {
  const m = read(code);
  m.status = 'revealed';
  return write(m);
}

export function myId(code) {
  try { return localStorage.getItem(ME(code)); } catch { return null; }
}

export function isHost(code) {
  try { return localStorage.getItem(HOST(code)) === '1'; } catch { return false; }
}

// ---------- React hook ----------

// Loads a mixer and re-renders whenever it changes (this tab or another tab).
export function useMixer(code) {
  const [state, setState] = useState({ loading: true, mixer: null });
  const load = useCallback(() => {
    getMixer(code).then((mixer) => setState({ loading: false, mixer }));
  }, [code]);
  useEffect(() => {
    load();
    const onLocal = (e) => { if (e.detail === code) load(); };
    const onOther = (e) => { if (e.key === KEY(code)) load(); };
    window.addEventListener(EVT, onLocal);
    window.addEventListener('storage', onOther);
    return () => {
      window.removeEventListener(EVT, onLocal);
      window.removeEventListener('storage', onOther);
    };
  }, [code, load]);
  return state;
}

// ---------- demo mixer ----------

// KXR4 always exists so "Join with a code" has something to join.
// 16 of the 26 people have already ranked; Alex Chen is left unclaimed for you.
export function ensureDemo() {
  if (read('KXR4')) return;
  const teams = ['a', 'b'].map((key) => ({
    key,
    label: SAMPLE_ROSTERS[key].label,
    link: SAMPLE_ROSTERS[key].link,
    people: SAMPLE_ROSTERS[key].names.map((n, i) => makePerson(key, n, i)),
  }));
  const m = {
    code: 'KXR4', name: 'Swim × Water Polo, Saturday', mode: 'pairs', groupSize: 4,
    teams, claims: {}, bids: {}, status: 'open', result: null, createdAt: Date.now(),
  };
  const all = everyone(m);
  const ranked = ['Chris', 'Eli', 'Gabe', 'Henry', 'Jack', 'Kai', 'Leo', 'Noah', 'Maya', 'Priya', 'Sam', 'Tess', 'Ava', 'Emma', 'Gia', 'Bella'];
  const ranking = ['Ben', 'Isaac', 'Jules', 'Cara'];
  let seed = 7;
  const rand = () => ((seed = (seed * 9301 + 49297) % 233280) / 233280);
  for (const p of all) {
    if (ranking.includes(p.first)) m.claims[p.id] = 'demo';
    if (!ranked.includes(p.first)) continue;
    m.claims[p.id] = 'demo';
    let others = all.filter((q) => q.team !== p.team).sort(() => rand() - 0.5).slice(0, 5);
    // Maya's #1 is Alex, so the demo player gets a good reveal.
    if (p.first === 'Maya') others = [all.find((q) => q.first === 'Alex'), ...others.filter((q) => q.first !== 'Alex')].slice(0, 5);
    const split = [35, 25, 20, 10, 10];
    m.bids[p.id] = Object.fromEntries(others.map((q, i) => [q.id, split[i]]));
  }
  write(m);
  // claim/host flags for the demo: you are the social chair of KXR4 too
  try { localStorage.setItem(HOST('KXR4'), '1'); } catch { /* ignore */ }
}

export function resetDemo() {
  try {
    localStorage.removeItem(KEY('KXR4'));
    localStorage.removeItem(ME('KXR4'));
  } catch { /* ignore */ }
  ensureDemo();
}
