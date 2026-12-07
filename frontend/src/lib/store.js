// Data layer for mixer.ai: talks to the Python server (server/app.py).
//
// Mixers live on the server, so friends can join from their own phones.
// Each browser has a random device id (sent as X-Device) that owns the name it
// claims. The social chair's browser keeps the mixer's host key (X-Host-Key),
// which is needed to make groups and reveal them.
//
// Screens get live updates from useMixer(), which polls every couple of seconds
// while the tab is visible.

import { useEffect, useState, useCallback } from 'react';

export const BUDGET = 100;
export const STEP = 5;

const ME = (code) => `mixer.me.${code}`;
const HOST = (code) => `mixer.host.${code}`;
const EVT = 'mixer:change';
const POLL_MS = 2500;
const DEMO = 'KXR4';

function deviceId() {
  try {
    let id = localStorage.getItem('mixer.device');
    if (!id) {
      id = Math.random().toString(36).slice(2, 10) + Math.random().toString(36).slice(2, 10);
      localStorage.setItem('mixer.device', id);
    }
    return id;
  } catch {
    return 'nostorage';
  }
}

function hostKey(code) {
  try {
    return localStorage.getItem(HOST(code)) || (code === DEMO ? 'demo' : '');
  } catch {
    return code === DEMO ? 'demo' : '';
  }
}

const OFFLINE = 'Can\'t reach the mixer.ai server. Is it running?';

async function api(path, { method = 'GET', body, code } = {}) {
  const headers = { 'X-Device': deviceId() };
  if (code && hostKey(code)) headers['X-Host-Key'] = hostKey(code);
  if (body) headers['Content-Type'] = 'application/json';
  let res;
  try {
    res = await fetch(`/api${path}`, { method, headers, body: body ? JSON.stringify(body) : undefined });
  } catch {
    throw new Error(OFFLINE);
  }
  let data = null;
  try { data = await res.json(); } catch { /* not JSON */ }
  if (!data || res.status === 502 || res.status === 504) throw Object.assign(new Error(OFFLINE), { status: res.status });
  if (!res.ok) throw Object.assign(new Error(data.error || 'Something went wrong'), { status: res.status });
  return data;
}

// Tell every useMixer() on this page about a fresh copy right away.
function announce(m) {
  if (m) {
    if (m.me) { try { localStorage.setItem(ME(m.code), m.me); } catch { /* ignore */ } }
    window.dispatchEvent(new CustomEvent(EVT, { detail: m }));
  }
  return m;
}

export function splitName(full) {
  const parts = full.trim().split(/\s+/);
  return { first: parts[0] || '', last: parts.slice(1).join(' ') };
}

export function initials(p) {
  return ((p.first || '')[0] || '') + ((p.last || '')[0] || '');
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
  if (m.ranked.includes(id)) return 'ranked';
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

// On localhost, share links use this computer's wifi address so phones can open them.
let lanIp = null;
fetch('/api/info').then((r) => r.json()).then((d) => { lanIp = d.lan; }).catch(() => {});

export function shareUrl(code) {
  const { protocol, hostname, port, origin } = window.location;
  const local = hostname === 'localhost' || hostname === '127.0.0.1' || hostname === '[::1]';
  const base = local && lanIp ? `${protocol}//${lanIp}${port ? ':' + port : ''}` : origin;
  return `${base}/m/${code}`;
}

// ---------- API ----------

// The server scrapes the athletics roster page.
export async function importRoster(link) {
  return api(`/roster?url=${encodeURIComponent(link.trim())}`); // { label, people: [{ name, photo }], source }
}

export async function createMixer({ name, mode, groupSize, teams }) {
  const { mixer, hostKey: key } = await api('/mixers', { method: 'POST', body: { name, mode, groupSize, teams } });
  try { localStorage.setItem(HOST(mixer.code), key); } catch { /* ignore */ }
  return announce(mixer);
}

// Returns null if there's no such mixer; throws if the server is unreachable.
export async function getMixer(code) {
  const c = code.toUpperCase();
  try {
    return announce(await api(`/mixers/${c}`, { code: c }));
  } catch (e) {
    if (e.status === 404) return null;
    throw e;
  }
}

export async function claim(code, personId) {
  try { localStorage.setItem(ME(code), personId); } catch { /* ignore */ }
  return announce(await api(`/mixers/${code}/claim`, { method: 'POST', body: { personId }, code }));
}

export async function saveBids(code, personId, bids) {
  return announce(await api(`/mixers/${code}/bids`, { method: 'POST', body: { personId, bids }, code }));
}

export async function closeAndMatch(code) {
  return announce(await api(`/mixers/${code}/match`, { method: 'POST', code }));
}

export async function reveal(code) {
  return announce(await api(`/mixers/${code}/reveal`, { method: 'POST', code }));
}

export function myId(code) {
  try { return localStorage.getItem(ME(code)); } catch { return null; }
}

export function isHost(code) {
  return !!hostKey(code);
}

// ---------- React hook ----------

// Loads a mixer and keeps it fresh: polls while the tab is visible and picks up
// this page's own changes immediately.
export function useMixer(code) {
  const [state, setState] = useState({ loading: true, mixer: null, offline: false });
  const load = useCallback(() => {
    getMixer(code)
      .then((mixer) => setState({ loading: false, mixer, offline: false }))
      .catch(() => setState((s) => ({ ...s, loading: !s.mixer, offline: true }))); // keep retrying
  }, [code]);
  useEffect(() => {
    load();
    const onChange = (e) => {
      if (e.detail?.code === code) setState({ loading: false, mixer: e.detail, offline: false });
    };
    const tick = setInterval(() => { if (document.visibilityState === 'visible') load(); }, POLL_MS);
    const onVisible = () => { if (document.visibilityState === 'visible') load(); };
    window.addEventListener(EVT, onChange);
    document.addEventListener('visibilitychange', onVisible);
    return () => {
      clearInterval(tick);
      window.removeEventListener(EVT, onChange);
      document.removeEventListener('visibilitychange', onVisible);
    };
  }, [code, load]);
  return state;
}

// ---------- demo mixer ----------

// The server always has the KXR4 demo. This starts it over for everyone.
export async function resetDemo() {
  try { localStorage.removeItem(ME(DEMO)); } catch { /* ignore */ }
  await api('/demo/reset', { method: 'POST' }).catch(() => {});
}
