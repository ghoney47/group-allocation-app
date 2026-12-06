import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { Screen, BackButton, Me, Avatar, Meter, Loading, NotFound } from '../components/ui.jsx';
import { useMixer, myId, personById, candidatesFor, saveBids, BUDGET, STEP } from '../lib/store.js';
import './Rank.css';

export default function Rank() {
  const { code } = useParams();
  const nav = useNavigate();
  const { loading, mixer: m } = useMixer(code);
  const me = myId(code);
  const [coins, setCoins] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!me) nav(`/m/${code}`, { replace: true });
  }, [me, code, nav]);

  useEffect(() => {
    if (m && me && coins === null) setCoins({ ...(m.bids[me] || {}) });
  }, [m, me, coins]);

  if (loading || !me) return <Loading />;
  if (!m) return <NotFound code={code} />;
  const person = personById(m, me);
  if (!person) return <NotFound code={code} />;

  const bids = coins || {};
  const cands = candidatesFor(m, me);
  const spent = cands.reduce((a, p) => a + (bids[p.id] || 0), 0);
  const left = BUDGET - spent;
  const rankOf = (id) => {
    const c = bids[id] || 0;
    return c ? cands.filter((p) => (bids[p.id] || 0) > c).length + 1 : 0;
  };
  const top = cands.filter((p) => bids[p.id]).sort((x, y) => bids[y.id] - bids[x.id]).slice(0, 5);
  const maxBid = top.length ? bids[top[0].id] : 1;
  const teamLabel = (p) => m.teams.find((t) => t.key === p.team).label;

  const add = (id, d) => {
    const cur = bids[id] || 0;
    if (d > 0 && left < d) return;
    if (d < 0 && cur + d < 0) return;
    const next = { ...bids, [id]: cur + d };
    if (!next[id]) delete next[id];
    setCoins(next);
  };

  const lock = async () => {
    if (left !== 0 || busy) return;
    setBusy(true);
    setError('');
    try {
      await saveBids(code, me, bids);
      nav(`/m/${code}/done`);
    } catch (e) {
      setError(e.message || 'Could not save');
      setBusy(false);
    }
  };

  const closed = m.status !== 'open';
  const meter = Array.from({ length: BUDGET / STEP }, (_, i) => (i < (BUDGET - spent) / STEP ? 'var(--yellow)' : 'var(--well)'));

  const cta = closed ? (
    <div className="rank-cta">
      <p className="dashed">Ranking is closed. Your social chair already made the groups.</p>
      <Link to={`/m/${code}/done`} className="btn btn-outline">See where you stand</Link>
    </div>
  ) : (
    <div className="rank-cta">
      {error && <p className="lede" role="alert" style={{ color: 'var(--orange)', fontSize: 13 }}>{error}</p>}
      {left === 0 ? (
        <button type="button" className="btn btn-primary" onClick={lock} aria-disabled={busy}>Lock it in</button>
      ) : (
        <div className="btn btn-wait">Spend {left} more</div>
      )}
    </div>
  );

  return (
    <Screen left={<BackButton to={`/m/${code}`} label="Back to pick your name" />} right={<Me person={person} />}>
      <div className="split">
        <section className="split-left rank-left">
          <div className="rank-head">
            <h1 className="title">WHO DO YOU<br /><span className="hl">WANT TO MEET?</span></h1>
            <p className="lede">More coins = you want them more.</p>
          </div>
          <div className="panel rank-bank">
            <div className="rank-bank-top">
              <span className="display rank-left-num" style={{ color: left === 0 ? 'var(--green)' : 'var(--yellow)' }}>{left}</span>
              <span className="rank-left-label">{left === 0 ? 'all spent' : 'coins left'}</span>
              <span style={{ flex: 1 }} />
              <button type="button" className="rank-reset" onClick={() => setCoins({})} disabled={closed}>Reset</button>
            </div>
            <Meter segments={meter} />
          </div>
          <div className="panel rank-top desk-only">
            <p className="eyebrow">Your top picks</p>
            {top.length === 0 ? (
              <p className="lede" style={{ fontSize: 13, color: 'var(--faint)' }}>Tap + on someone to start.</p>
            ) : (
              top.map((p) => {
                const r = rankOf(p.id);
                return (
                  <div key={p.id} className="rank-top-row">
                    <span className="display" style={{ width: 28, fontSize: 13, color: r === 1 ? 'var(--green)' : 'var(--muted)' }}>#{r}</span>
                    <span className="rank-top-name">{p.first}</span>
                    <span className="rank-top-bar"><span style={{ width: `${(bids[p.id] / maxBid) * 100}%`, background: r === 1 ? 'var(--green)' : 'var(--yellow)' }} /></span>
                    <span className="display" style={{ width: 28, textAlign: 'right', fontSize: 13, color: 'var(--yellow)' }}>{bids[p.id]}</span>
                  </div>
                );
              })
            )}
          </div>
          <div className="desk-only rank-desk-cta">{cta}</div>
        </section>

        <section className="split-right">
          <div className="scroll">
            <div className="rank-grid">
              {cands.map((p) => {
                const c = bids[p.id] || 0;
                const r = rankOf(p.id);
                return (
                  <div key={p.id} className={`rank-row${c ? ' has' : ''}${r === 1 ? ' first' : ''}`}>
                    <Avatar person={p} size={34} />
                    <span className="row-name">
                      <b style={{ fontSize: 15 }}>{p.first} {p.last}</b>
                      <span style={{ fontWeight: 700, color: r === 1 ? 'var(--green)' : r ? 'var(--yellow)' : 'var(--muted)' }}>
                        {r ? `Your #${r}` : teamLabel(p)}
                      </span>
                    </span>
                    <button type="button" className="rank-btn minus" aria-label={`Fewer coins for ${p.first}`} onClick={() => add(p.id, -STEP)} style={{ opacity: c === 0 || closed ? 0.3 : 1 }} disabled={closed}>−</button>
                    <span className="display rank-coins" style={{ color: c ? 'var(--yellow)' : 'var(--dim)' }}>{c}</span>
                    <button type="button" className="rank-btn plus" aria-label={`More coins for ${p.first}`} onClick={() => add(p.id, STEP)} style={{ opacity: left === 0 || closed ? 0.3 : 1 }} disabled={closed}>+</button>
                  </div>
                );
              })}
            </div>
          </div>
        </section>
      </div>
      <div className="phone-only">{cta}</div>
    </Screen>
  );
}
