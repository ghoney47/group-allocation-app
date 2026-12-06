import { useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { Screen, BackButton, RoleTag, CodeTag, Avatar, Meter, TEAM_COLOR, useCopy, NotFound, Loading } from '../components/ui.jsx';
import { useMixer, getMixer, statusOf, everyone, closeAndMatch, shareUrl } from '../lib/store.js';
import './Dashboard.css';

const PILL = {
  ranked: { label: 'Ranked', style: { background: 'var(--green)', color: 'var(--bg)', borderColor: 'var(--green)' } },
  ranking: { label: 'Ranking…', style: { color: 'var(--yellow)' }, cls: 'pulse' },
  waiting: { label: 'Not yet', style: { color: 'var(--faint)', borderColor: 'var(--line)' } },
};
const ORDER = { ranking: 0, waiting: 1, ranked: 2 };

export default function Dashboard() {
  const { code } = useParams();
  const nav = useNavigate();
  const { loading, mixer: m } = useMixer(code);
  const [filter, setFilter] = useState('all');
  const [spinning, setSpinning] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const [copied, copy] = useCopy();

  if (loading) return <Loading />;
  if (!m) return <NotFound code={code} />;

  const people = everyone(m).map((p) => ({ ...p, status: statusOf(m, p.id) }));
  const total = people.length;
  const done = people.filter((p) => p.status === 'ranked').length;
  const notDone = people.filter((p) => p.status !== 'ranked');
  const allIn = notDone.length === 0;
  const pct = total ? Math.round((done / total) * 100) : 0;
  const open = m.status === 'open';

  const segments = people
    .slice()
    .sort((x, y) => (x.status === 'ranked' ? 0 : 1) - (y.status === 'ranked' ? 0 : 1))
    .map((p) => (p.status === 'ranked' ? TEAM_COLOR[p.team] : p.status === 'ranking' ? '#4A3A80' : 'var(--well)'));

  const teamBars = m.mode === 'pairs' || m.teams.length > 1
    ? m.teams.map((t) => ({
        key: t.key,
        label: t.label,
        color: TEAM_COLOR[t.key],
        count: `${t.people.filter((p) => statusOf(m, p.id) === 'ranked').length} / ${t.people.length}`,
      }))
    : [];

  const shown = people
    .filter((p) => filter === 'all' || (filter === 'waiting' ? p.status !== 'ranked' : p.status === 'ranked'))
    .sort((x, y) => ORDER[x.status] - ORDER[y.status]);

  const teamShort = (key) => {
    const t = m.teams.find((x) => x.key === key);
    return t ? t.label.replace(/^(Men's|Women's)\s+/i, '') : '';
  };

  const firsts = notDone.map((p) => p.first);
  const nameList = firsts.length <= 1 ? firsts.join('') : `${firsts.slice(0, -1).join(', ')} and ${firsts[firsts.length - 1]}`;

  const refresh = async () => {
    setSpinning(true);
    await getMixer(code).catch(() => {});
    setTimeout(() => setSpinning(false), 600);
  };

  const make = async () => {
    if (busy) return;
    setBusy(true);
    setErr('');
    try {
      await closeAndMatch(code);
      nav(`/m/${code}/results`);
    } catch (e) {
      setErr(e.message);
      setBusy(false);
    }
  };

  const tabs = [
    { key: 'waiting', label: `Waiting ${notDone.length}` },
    { key: 'ranked', label: `Ranked ${done}` },
    { key: 'all', label: `All ${total}` },
  ];

  const actions = (
    <div className="dash-actions">
      {open && !allIn && (
        <button
          type="button"
          className={`btn btn-ghost${copied ? ' done' : ''}`}
          onClick={() => copy(`Still need rankings from ${nameList}! Takes 1 min: ${shareUrl(code)}`)}
        >
          {copied ? 'Reminder copied' : 'Copy reminder for the chat'}
        </button>
      )}
      {open ? (
        <button type="button" className="btn btn-primary" onClick={make} aria-disabled={busy}>
          {busy ? 'Mixing…' : allIn ? 'Make the groups' : 'Make groups now'}
        </button>
      ) : (
        <button type="button" className="btn btn-primary" onClick={() => nav(`/m/${code}/results`)}>See the groups</button>
      )}
      {err && <p className="note" role="alert" style={{ color: 'var(--orange)' }}>{err}</p>}
      <p className="note">
        {!open
          ? 'Ranking is closed.'
          : allIn
            ? 'Everyone ranked. Ranking closes and groups get made.'
            : `${notDone.length} still out. Anyone who hasn't ranked gets matched randomly.`}
      </p>
    </div>
  );

  return (
    <Screen
      left={<BackButton to={`/m/${code}/share`} label="Back to the share link" />}
      right={<><RoleTag /><span className="desk-only"><CodeTag code={code} /></span></>}
    >
      <div className="split">
        <section className="split-left dash-left">
          <div className="dash-head">
            <div className="dash-title-wrap">
              <div className="dash-live">
                <span className="dash-live-dot pulse" />
                <span>Live · {code}</span>
              </div>
              <h1 className="title">WHO HAS<br /><span className="hl">RANKED</span></h1>
            </div>
            <button type="button" className="icon-btn dash-refresh phone-only" aria-label="Refresh" onClick={refresh}>
              <RefreshIcon spinning={spinning} />
            </button>
          </div>

          <div className="panel dash-panel">
            <div className="dash-count">
              <span className="display dash-big" style={{ color: allIn ? 'var(--green)' : 'var(--yellow)' }}>{done}</span>
              <span className="display dash-of">/ {total}</span>
              <span style={{ flex: 1 }} />
              <span className="dash-headline">
                <span>{allIn ? "Everyone's in" : `${pct}% in`}</span>
                <span style={{ color: 'var(--muted)' }}>{allIn ? 'Ready to mix' : `${notDone.length} to go`}</span>
              </span>
            </div>
            <Meter segments={segments} />
            {teamBars.map((t) => (
              <div key={t.key} className="dash-team">
                <span className="dash-team-bar" style={{ background: t.color }} />
                <span className="dash-team-label">{t.label}</span>
                <span className="display" style={{ fontSize: 14, color: t.color }}>{t.count}</span>
              </div>
            ))}
          </div>

          <div className="desk-only dash-desk-actions">{actions}</div>
        </section>

        <section className="split-right">
          <div className="dash-tabs-row">
            <div className="chip-row" style={{ flex: 1 }}>
              {tabs.map((t) => (
                <button key={t.key} type="button" className="chip" aria-pressed={filter === t.key} onClick={() => setFilter(t.key)}>
                  {t.label}
                </button>
              ))}
            </div>
            <button type="button" className="icon-btn dash-refresh desk-only" aria-label="Refresh" onClick={refresh}>
              <RefreshIcon spinning={spinning} />
            </button>
          </div>

          <div className="scroll">
            {shown.length === 0 ? (
              <div className="dashed">{filter === 'waiting' ? 'Everyone has ranked. Time to mix.' : 'No one has finished yet.'}</div>
            ) : (
              <div className="dash-grid">
                {shown.map((p) => {
                  const pill = PILL[p.status];
                  return (
                    <div key={p.id} className="row dash-person" style={{ borderLeft: `4px solid ${TEAM_COLOR[p.team]}` }}>
                      <Avatar person={p} />
                      <span className="row-name">
                        <b>{p.first} {p.last}</b>
                        <span>{teamShort(p.team)}</span>
                      </span>
                      <span className={`pill ${pill.cls || ''}`} style={pill.style}>{pill.label}</span>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </section>
      </div>

      <div className="phone-only">{actions}</div>
    </Screen>
  );
}

function RefreshIcon({ spinning }) {
  return (
    <svg className={spinning ? 'spin' : ''} aria-hidden="true" width="20" height="20" viewBox="0 0 20 20">
      <path d="M16 10 A6 6 0 1 1 13 4.8" fill="none" stroke="var(--blue)" strokeWidth="2.6" />
      <path d="M11 2 L15 4.5 L12 8" fill="none" stroke="var(--blue)" strokeWidth="2.6" />
    </svg>
  );
}
