import { useEffect } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { Screen, Logo, Me, CodeTag, Loading, NotFound } from '../components/ui.jsx';
import { useMixer, myId, personById, everyone, statusOf, BUDGET } from '../lib/store.js';
import './Done.css';

export default function Done() {
  const { code } = useParams();
  const nav = useNavigate();
  const { loading, mixer: m } = useMixer(code);
  const me = myId(code);

  useEffect(() => {
    if (loading || !m) return;
    if (!me || !personById(m, me)) nav(`/m/${code}`, { replace: true });
    else if (m.status === 'revealed') nav(`/m/${code}/reveal`, { replace: true });
  }, [loading, m, me, code, nav]);

  if (loading) return <Loading />;
  if (!m) return <NotFound code={code} />;
  const person = personById(m, me);
  if (!person) return <Loading />;

  const bids = m.bids[me] || {};
  const sorted = Object.entries(bids)
    .filter(([, c]) => c > 0)
    .sort((a, b) => b[1] - a[1]);
  const max = sorted.length ? sorted[0][1] : 1;
  let rank = 0;
  let prev = null;
  const picks = sorted.map(([id, coins], i) => {
    if (coins !== prev) { rank = i + 1; prev = coins; }
    const p = personById(m, id);
    return { id, coins, rank, first: p?.first || '?', last: p?.last || '' };
  });

  const all = everyone(m);
  const total = all.length;
  const ranked = all.filter((p) => statusOf(m, p.id) === 'ranked').length;
  const open = m.status === 'open';
  const waitText = !open ? 'Groups are being made' : ranked === total ? "Everyone's in" : 'Waiting on the rest of the room';
  const barColor = (r) => (r === 1 ? 'var(--green)' : r <= 3 ? 'var(--yellow)' : 'var(--pink)');

  return (
    <Screen right={<><Me person={person} /><span className="desk-only"><CodeTag code={m.code} /></span></>} left={<Logo />}>
      <div className="split done-split">
        <section className="split-left done-left">
          <div className="done-hero">
            <span className="stamp done-stamp">LOCKED IN</span>
            <p className="lede done-msg">Nice. Hang tight until your social chair reveals the groups.</p>
          </div>
          <div className="desk-only done-actions">
            {open && <Link to={`/m/${code}/rank`} className="btn btn-outline">Change my coins</Link>}
            <p className="note">{open ? 'You can change them until the reveal. This page updates by itself.' : 'Ranking is closed. This page updates by itself.'}</p>
          </div>
        </section>

        <section className="split-right done-right">
          <div className="done-coins">
            <p className="eyebrow">Where your {BUDGET} coins went</p>
            <div className="scroll done-list">
              {picks.map((p, i) => (
                <div key={p.id} className="done-row" style={{ animationDelay: `${0.4 + i * 0.07}s` }}>
                  <span className="display done-rank" style={{ color: p.rank === 1 ? 'var(--green)' : 'var(--muted)' }}>#{p.rank}</span>
                  <span className="done-name">
                    {p.first}
                    <span className="desk-only done-last"> {p.last}</span>
                  </span>
                  <span className="done-track">
                    <span className="done-bar" style={{ width: `${Math.round((p.coins / max) * 100)}%`, background: barColor(p.rank), animationDelay: `${0.5 + i * 0.07}s` }} />
                  </span>
                  <span className="display done-num">{p.coins}</span>
                </div>
              ))}
              {picks.length === 0 && <div className="dashed">No coins saved yet.</div>}
            </div>
          </div>

          <div className="panel done-wait">
            <div className="done-wait-row">
              <div className="done-eq" aria-hidden="true">
                {['var(--pink)', 'var(--yellow)', 'var(--blue)', 'var(--green)'].map((c, i) => (
                  <span key={c} style={{ background: c, animationDelay: `${i * 0.15}s` }} />
                ))}
              </div>
              <div className="done-wait-text">
                <span className="display done-count">{ranked} / {total} IN</span>
                <span className="done-wait-sub">{waitText}</span>
              </div>
            </div>
            <div className="meter desk-only" aria-hidden="true">
              {all.map((p, i) => <span key={p.id} style={{ background: i < ranked ? 'var(--yellow)' : 'var(--well)' }} />)}
            </div>
          </div>

          <div className="phone-only done-actions">
            {open && <Link to={`/m/${code}/rank`} className="btn btn-outline">Change my coins</Link>}
            <p className="note">{open ? 'You can change them until the reveal. This page updates by itself.' : 'Ranking is closed. This page updates by itself.'}</p>
          </div>
        </section>
      </div>
    </Screen>
  );
}
