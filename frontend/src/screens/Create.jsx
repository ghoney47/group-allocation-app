import { useState, useRef, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Screen, Logo, BackButton, RoleTag, Avatar, TEAM_COLOR } from '../components/ui.jsx';
import { createMixer, splitName, importRoster } from '../lib/store.js';
import './Create.css';

const blankTeam = (key) => ({ key, label: key === 'a' ? 'Team A' : 'Team B', link: '', people: [], loading: false, imported: false, error: '', draft: '' });

// People are { name, photo } objects (photo is null for hand-added names).
const asPerson = (x) => (typeof x === 'string' ? { name: x, photo: null } : x);

function groupSizes(n, size) {
  if (n === 0) return [];
  const groups = Math.max(1, Math.round(n / size));
  const base = Math.floor(n / groups);
  const extra = n % groups;
  return Array.from({ length: groups }, (_, i) => base + (i < extra ? 1 : 0));
}

export default function Create() {
  const nav = useNavigate();
  const [name, setName] = useState('');
  const [mode, setMode] = useState('pairs');
  const [size, setSize] = useState(4);
  const [sizeText, setSizeText] = useState('4');
  const [teams, setTeams] = useState({
    a: blankTeam('a'),
    b: blankTeam('b'),
  });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const live = useRef(true);
  useEffect(() => { live.current = true; return () => { live.current = false; }; }, []);

  const patch = (key, p) => setTeams((t) => ({ ...t, [key]: { ...t[key], ...p } }));

  const doImport = async (key) => {
    const t = teams[key];
    if (t.loading) return;
    if (!t.link.trim()) { patch(key, { error: 'Paste the team\'s roster page link first' }); return; }
    patch(key, { loading: true, error: '' });
    try {
      const r = await importRoster(t.link);
      if (!live.current) return;
      patch(key, { loading: false, imported: true, label: r.label || t.label, people: r.people });
    } catch (e) {
      if (!live.current) return;
      patch(key, { loading: false, error: e.message });
    }
  };

  const addName = (key) => {
    const n = teams[key].draft.trim();
    if (!n) return;
    patch(key, { people: [...teams[key].people, { name: n, photo: null }], draft: '' });
  };
  const removeAt = (key, i) => patch(key, { people: teams[key].people.filter((_, j) => j !== i) });

  const setSizeClamped = (v) => {
    const n = Math.min(20, Math.max(2, v));
    setSize(n);
    setSizeText(String(n));
  };
  const onSizeText = (e) => {
    const raw = e.target.value.replace(/[^0-9]/g, '').slice(0, 2);
    setSizeText(raw);
    const n = parseInt(raw, 10);
    if (n >= 2 && n <= 20) setSize(n);
  };

  const na = teams.a.people.length;
  const nb = teams.b.people.length;
  const total = na + nb;
  const diff = Math.abs(na - nb);
  const pairSummary = na === 0 || nb === 0
    ? 'add both teams to make pairs'
    : diff === 0 ? `${Math.min(na, nb)} pairs, nobody left out` : `${Math.min(na, nb)} pairs · ${diff} sitting out`;
  const sizes = groupSizes(total, size);
  const groupSummary = total === 0 ? 'import a roster first' : `${sizes.length} groups · ${sizes.join(', ')}`;
  const ready = mode === 'pairs' ? na > 0 && nb > 0 : total >= 2;

  const submit = async () => {
    if (!ready || busy) return;
    setBusy(true);
    setErr('');
    let m;
    try {
      m = await createMixer({
      name: name.trim() || 'Mixer',
      mode,
      groupSize: size,
      teams: ['a', 'b']
        .map((k) => teams[k])
        .filter((t) => mode === 'pairs' || t.people.length > 0)
        .map((t) => ({ key: t.key, label: t.label, link: t.link, people: t.people.map(asPerson) })),
      });
    } catch (e) {
      setErr(e.message);
      setBusy(false);
      return;
    }
    nav(`/m/${m.code}/share`);
  };

  const summary = mode === 'pairs' ? (
    <div className="cr-summary">
      <span className="eyebrow">Pairs</span>
      <span style={{ color: diff > 0 && na > 0 && nb > 0 ? 'var(--orange)' : 'var(--soft)' }}>{pairSummary}</span>
    </div>
  ) : (
    <div className="cr-summary cr-size">
      <div className="cr-size-text">
        <label htmlFor="cr-size" className="eyebrow">People per group</label>
        <span>{groupSummary}</span>
      </div>
      <div className="cr-stepper">
        <button type="button" className="cr-step" aria-label="Smaller groups" onClick={() => setSizeClamped(size - 1)}>−</button>
        <input id="cr-size" inputMode="numeric" value={sizeText} onChange={onSizeText} onBlur={() => setSizeClamped(size)} className="cr-size-input" />
        <button type="button" className="cr-step" aria-label="Bigger groups" onClick={() => setSizeClamped(size + 1)}>+</button>
      </div>
    </div>
  );

  const cta = (
    <>
      <button type="button" className="btn btn-primary" aria-disabled={!ready || busy} onClick={submit}>
        {busy ? 'Creating…' : 'Create + get link'}
      </button>
      {err && <p className="note" role="alert" style={{ color: 'var(--orange)' }}>{err}</p>}
    </>
  );

  return (
    <Screen left={<><BackButton to="/" label="Back home" /><Logo /></>} right={<RoleTag />}>
      <div className="split">
        <section className="split-left cr-left">
          <h1 className="title cr-title">NEW <span className="hl">MIXER</span></h1>
          <input className="input" aria-label="Event name" placeholder="Event name, e.g. Swim × Water Polo, Sat" value={name} onChange={(e) => setName(e.target.value)} />
          <div className="cr-modes">
            {[['pairs', '1-to-1', 'pairs across 2 teams'], ['groups', 'Groups', 'mixed small groups']].map(([k, t, s]) => (
              <button key={k} type="button" className="cr-mode" aria-pressed={mode === k} onClick={() => setMode(k)}>
                <span className="display">{t}</span>
                <span className="cr-mode-sub">{s}</span>
              </button>
            ))}
          </div>
          <p className="eyebrow">Roster links</p>
          <div className="cr-links">
            {['a', 'b'].map((k) => {
              const t = teams[k];
              return (
                <div key={k} className="cr-link-row">
                  <span className="cr-bar" style={{ background: TEAM_COLOR[k] }} />
                  <input
                    className="input cr-link" type="url" aria-label={`Team ${k.toUpperCase()} roster link`}
                    placeholder={`Team ${k.toUpperCase()} roster link`} value={t.link}
                    onChange={(e) => patch(k, { link: e.target.value, error: '' })}
                    onKeyDown={(e) => { if (e.key === 'Enter') doImport(k); }}
                  />
                  <button type="button" className="cr-import" style={{ background: t.imported ? 'var(--green)' : TEAM_COLOR[k] }} onClick={() => doImport(k)}>
                    {t.loading && (
                      <svg className="spin" aria-hidden="true" width="16" height="16" viewBox="0 0 16 16"><path d="M8 2 A6 6 0 1 1 2 8" fill="none" stroke="currentColor" strokeWidth="2.5" /></svg>
                    )}
                    {t.loading ? '' : t.imported ? 'Redo' : 'Import'}
                  </button>
                  {t.error && <p className="cr-error" role="alert">{t.error}</p>}
                </div>
              );
            })}
          </div>
          <div className="desk-only cr-desk-bottom">
            {summary}
            <div style={{ flex: 1 }} />
            {cta}
          </div>
        </section>

        <section className="split-right cr-right">
          {mode === 'pairs' ? (
            <div className="cr-teams">
              {['a', 'b'].map((k) => {
                const t = teams[k];
                return (
                  <div key={k} className="cr-team" style={{ borderTopColor: TEAM_COLOR[k] }}>
                    <div className="cr-team-head">
                      <span className="display cr-team-label" style={{ color: TEAM_COLOR[k] }}>{t.label}</span>
                      <span className="cr-count">{t.people.length}</span>
                    </div>
                    <div className="scroll stack">
                      {t.people.length === 0 && (
                        <div className="dashed cr-empty"><span>Paste their roster link <span className="phone-only">above</span><span className="desk-only">on the left</span>, or add names below</span></div>
                      )}
                      {t.people.map((x, i) => {
                        const { name: full, photo } = asPerson(x);
                        const p = { ...splitName(full), team: k, photo };
                        return (
                          <div key={`${full}-${i}`} className="row cr-person">
                            <Avatar person={p} filled />
                            <span className="row-name"><b>{p.first}</b><span>{p.last}</span></span>
                            <button type="button" className="cr-x" aria-label={`Remove ${full}`} onClick={() => removeAt(k, i)}>×</button>
                          </div>
                        );
                      })}
                    </div>
                    <form className="cr-add" onSubmit={(e) => { e.preventDefault(); addName(k); }}>
                      <input className="input" aria-label={`Add a name to ${t.label}`} placeholder="Add name" value={t.draft} onChange={(e) => patch(k, { draft: e.target.value })} />
                      <button type="submit" className="cr-plus" style={{ background: TEAM_COLOR[k] }} aria-label={`Add to ${t.label}`}>+</button>
                    </form>
                  </div>
                );
              })}
            </div>
          ) : (
            <div className="cr-team cr-everyone" style={{ borderTopColor: 'var(--yellow)' }}>
              <div className="cr-team-head">
                <span className="display cr-team-label" style={{ color: 'var(--yellow)' }}>Everyone</span>
                <span className="cr-count">{total} people</span>
              </div>
              <div className="scroll">
                {total === 0 && <div className="dashed">Import a roster or add names</div>}
                <div className="cr-grid">
                  {['a', 'b'].flatMap((k) => teams[k].people.map((x, i) => {
                    const { name: full, photo } = asPerson(x);
                    const p = { ...splitName(full), team: k, photo };
                    return (
                      <div key={`${k}-${full}-${i}`} className="row cr-person">
                        <Avatar person={p} filled />
                        <span className="row-name"><b>{p.first}</b><span>{p.last}</span></span>
                        <button type="button" className="cr-x" aria-label={`Remove ${full}`} onClick={() => removeAt(k, i)}>×</button>
                      </div>
                    );
                  }))}
                </div>
              </div>
              <form className="cr-add" onSubmit={(e) => { e.preventDefault(); addName('a'); }}>
                <input className="input" aria-label="Add a name" placeholder="Add name" value={teams.a.draft} onChange={(e) => patch('a', { draft: e.target.value })} />
                <button type="submit" className="cr-plus" style={{ background: 'var(--yellow)' }} aria-label="Add name">+</button>
              </form>
            </div>
          )}
        </section>

        <div className="phone-only cr-phone-bottom">
          {summary}
          {cta}
        </div>
      </div>
    </Screen>
  );
}
