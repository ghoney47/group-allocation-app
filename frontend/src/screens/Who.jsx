import { useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { Screen, Logo, CodeTag, Avatar, TEAM_COLOR, Loading, NotFound } from '../components/ui.jsx';
import { useMixer, myId, statusOf, claim } from '../lib/store.js';
import './Who.css';

function shortTeam(label) {
  const s = label.replace(/^(men's|women's|mens|womens|men|women)\s+/i, '').trim();
  return s.length > 14 ? s.split(/\s+/)[0] : s;
}

export default function Who() {
  const { code } = useParams();
  const nav = useNavigate();
  const { loading, mixer: m } = useMixer(code);
  const mine = myId(code);
  const [query, setQuery] = useState('');
  const [team, setTeam] = useState('all');
  const [picked, setPicked] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!m || !mine) return;
    if (m.status === 'revealed') nav(`/m/${code}/reveal`, { replace: true });
    else if (statusOf(m, mine) === 'ranked') nav(`/m/${code}/done`, { replace: true });
  }, [m, mine, code, nav]);

  const people = useMemo(() => {
    if (!m) return [];
    const q = query.trim().toLowerCase();
    return m.teams
      .flatMap((t) => t.people)
      .filter((p) => (team === 'all' || p.team === team) && (!q || `${p.first} ${p.last}`.toLowerCase().includes(q)));
  }, [m, query, team]);

  if (loading) return <Loading />;
  if (!m) return <NotFound code={code} />;

  const selected = picked ?? mine;
  const selPerson = selected ? m.teams.flatMap((t) => t.people).find((p) => p.id === selected) : null;

  if (m.status !== 'open' && m.status !== 'revealed' && !mine) {
    return (
      <Screen right={<CodeTag code={m.code} />}>
        <div className="who-closed">
          <p className="eyebrow">{m.name}</p>
          <h1 className="title">RANKING<br /><span className="hl">IS CLOSED</span></h1>
          <p className="lede">Your social chair already made the groups. Hang tight for the reveal.</p>
        </div>
      </Screen>
    );
  }

  const go = async () => {
    if (!selected || busy) return;
    setBusy(true);
    setError('');
    try {
      await claim(code, selected);
      nav(`/m/${code}/rank`);
    } catch (e) {
      setError(e.message || 'Could not claim that name');
      setBusy(false);
    }
  };

  const tabs = [{ key: 'all', label: 'All', color: 'var(--yellow)' }].concat(
    m.teams.map((t) => ({ key: t.key, label: shortTeam(t.label), color: TEAM_COLOR[t.key] })),
  );
  const total = m.teams.reduce((n, t) => n + t.people.length, 0);
  const open = total - Object.keys(m.claims).filter((id) => id !== mine).length;

  return (
    <Screen left={<Logo />} right={<CodeTag code={m.code} />}>
      <div className="split">
        <section className="split-left who-left">
          <div className="who-head">
            <p className="eyebrow">{m.name}</p>
            <h1 className="title">WHO ARE<br /><span className="hl">YOU?</span></h1>
            <p className="lede">Tap your name.</p>
          </div>
          <input
            className="input" type="search" placeholder="Search your name" aria-label="Search your name"
            value={query} onChange={(e) => setQuery(e.target.value)}
          />
          <div className="chip-row" role="group" aria-label="Filter by team">
            {tabs.map((t) => (
              <button key={t.key} type="button" className="chip" style={{ '--chip': t.color }} aria-pressed={team === t.key} onClick={() => setTeam(t.key)}>
                {t.label}
              </button>
            ))}
          </div>
          <div className="who-cta desk-only">
            <Cta person={selPerson} go={go} busy={busy} error={error} />
          </div>
        </section>

        <section className="split-right">
          <p className="eyebrow desk-only">{total} people · {open} unclaimed</p>
          <div className="scroll">
            {people.length === 0 ? (
              <div className="dashed">No one by that name. Ask your social chair to add you.</div>
            ) : (
              <div className="who-grid">
                {people.map((p) => {
                  const taken = !!m.claims[p.id] && p.id !== mine;
                  const on = selected === p.id;
                  return (
                    <button
                      key={p.id} type="button" className={`who-name${on ? ' on' : ''}${taken ? ' taken' : ''}`}
                      aria-pressed={on} disabled={taken}
                      onClick={() => setPicked(on ? null : p.id)}
                      style={{ '--c': TEAM_COLOR[p.team] }}
                    >
                      <Avatar person={p} size={36} filled={on} dim={taken} />
                      <span className="who-name-text">
                        <b>{p.first} {p.last}</b>
                        <span>{shortTeam(m.teams.find((t) => t.key === p.team).label)}</span>
                      </span>
                      <span className="who-tag">{taken ? 'Taken' : on ? 'You' : ''}</span>
                    </button>
                  );
                })}
              </div>
            )}
          </div>
        </section>
      </div>
      <div className="phone-only who-cta">
        <Cta person={selPerson} go={go} busy={busy} error={error} />
      </div>
    </Screen>
  );
}

function Cta({ person, go, busy, error }) {
  return (
    <>
      {error && <p className="lede" role="alert" style={{ color: 'var(--orange)', fontSize: 13 }}>{error}</p>}
      {person ? (
        <button type="button" className="btn btn-primary rise" onClick={go} aria-disabled={busy}>
          I'm {person.first}, let's go
        </button>
      ) : (
        <p className="dashed who-help">Not on the list or someone took your name?<br />Text your social chair.</p>
      )}
    </>
  );
}
