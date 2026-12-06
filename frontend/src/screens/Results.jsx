import { useState } from 'react';
import { Link, Navigate, useParams } from 'react-router-dom';
import { Screen, BackButton, RoleTag, CodeTag, Avatar, TEAM_COLOR, useCopy, NotFound, Loading } from '../components/ui.jsx';
import { useMixer, personById, reveal, shareUrl } from '../lib/store.js';
import './Results.css';

const TAGS = ['var(--yellow)', 'var(--blue)', 'var(--pink)', 'var(--green)', 'var(--orange)'];

function pickColor(n) {
  if (n === 1) return 'var(--green)';
  if (n <= 3) return 'var(--yellow)';
  return 'var(--muted)';
}

export default function Results() {
  const { code } = useParams();
  const { loading, mixer: m } = useMixer(code);
  const [copied, copy] = useCopy();
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');

  if (loading) return <Loading />;
  if (!m) return <NotFound code={code} />;
  if (!m.result) return <Navigate to={`/m/${code}/dashboard`} replace />;

  const { groups, unmatched, rankOf, stats, algorithm } = m.result;
  const pairs = m.mode === 'pairs';
  const revealed = m.status === 'revealed';

  const cards = groups.map((g, i) => ({
    num: i + 1,
    tag: TAGS[i % TAGS.length],
    members: g.map((id) => {
      const p = personById(m, id);
      const others = g.filter((x) => x !== id);
      const ranks = others.map((x) => (rankOf[id] && rankOf[id][x]) || 99);
      const best = ranks.length ? Math.min(...ranks) : 99;
      return {
        p,
        rank: best,
        label: best >= 99 ? '' : pairs ? `their #${best}` : `best: #${best}`,
      };
    }),
  }));

  const sittingOut = (unmatched || []).map((id) => personById(m, id)).filter(Boolean);

  const copyGroups = () => {
    const lines = cards.map((c) => `${c.num}. ${c.members.map((x) => x.p.first).join(' + ')}`);
    copy(`MIXER GROUPS 🎉\n${lines.join('\n')}\n${shareUrl(code)}`);
  };

  const doReveal = async () => {
    if (busy) return;
    setBusy(true);
    setErr('');
    try { await reveal(code); } catch (e) { setErr(e.message); }
    setBusy(false);
  };

  const statsRow = (
    <div className="res-stats">
      <div className="stat">
        <span className="stat-num" style={{ color: 'var(--green)' }}>{stats.topPick}/{stats.matchedPeople}</span>
        <span className="stat-label">got a top-3 pick</span>
      </div>
      {pairs ? (
        <div className="stat">
          <span className="stat-num" style={{ color: 'var(--yellow)' }}>{stats.mutualFirst}</span>
          <span className="stat-label">mutual #1s</span>
        </div>
      ) : (
        <div className="stat">
          <span className="stat-num" style={{ color: 'var(--yellow)' }}>{stats.matchedPeople}</span>
          <span className="stat-label">people placed</span>
        </div>
      )}
      <div className="stat">
        <span className="stat-num" style={{ color: 'var(--blue)' }}>{stats.groupCount}</span>
        <span className="stat-label">groups made</span>
      </div>
    </div>
  );

  const actions = (
    <div className="res-actions">
      <button type="button" className={`btn btn-ghost${copied ? ' done' : ''}`} onClick={copyGroups}>
        {copied ? 'Copied' : 'Copy groups for the chat'}
      </button>
      {revealed ? (
        <Link to={`/m/${code}/reveal`} className="btn btn-go">Revealed · see it</Link>
      ) : (
        <button type="button" className="btn btn-primary" onClick={doReveal} aria-disabled={busy}>Reveal to everyone</button>
      )}
      {err && <p className="note" role="alert" style={{ color: 'var(--orange)' }}>{err}</p>}
      <p className="note">
        {revealed ? 'Everyone with the link can now see their group.' : "Only you can see this. Reveal when you're ready."}
      </p>
    </div>
  );

  return (
    <Screen
      left={<BackButton to={`/m/${code}/dashboard`} label="Back to who has ranked" />}
      right={<><RoleTag /><span className="desk-only"><CodeTag code={code} /></span></>}
    >
      <div className="split">
        <section className="split-left res-left">
          <div className="res-head">
            <div className="res-title-wrap">
              <p className="eyebrow">{m.name} · {code}</p>
              <h1 className="title">THE GROUPS<br /><span className="hl">ARE IN</span></h1>
            </div>
            {stats.stable === true && <span className="stamp res-stamp">STABLE</span>}
          </div>
          {stats.stable === true && <p className="lede desk-only">No two people would both rather swap partners.</p>}
          {statsRow}
          <div className="desk-only res-desk-actions">
            {actions}
            {algorithm && <p className="res-algo">{algorithm}</p>}
          </div>
        </section>

        <section className="split-right">
          <div className="res-list-head desk-only">
            <span className="eyebrow">All groups · {pairs ? '1-to-1' : 'Groups'}</span>
            <span style={{ flex: 1 }} />
            {m.teams.map((t) => (
              <span key={t.key} className="res-key">
                <span style={{ background: TEAM_COLOR[t.key] }} />
                {t.label}
              </span>
            ))}
          </div>
          <div className="scroll">
            <div className="res-grid">
              {cards.map((c, i) => (
                <div key={c.num} className="res-card slide-in" style={{ animationDelay: `${Math.min(i, 12) * 0.06}s` }}>
                  <span className="display res-num" style={{ background: c.tag }}>{c.num}</span>
                  <div className="res-members">
                    {c.members.map(({ p, rank, label }) => (
                      <div key={p.id} className="res-member">
                        <Avatar person={p} size={26} />
                        <span className="res-name">{p.first} {p.last}</span>
                        <span className="res-pick" style={{ color: pickColor(rank) }}>{label}</span>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
            {sittingOut.length > 0 && (
              <div className="res-out">
                <span className="eyebrow">Sitting out{pairs ? ' · uneven teams' : ''}</span>
                <span>{sittingOut.map((p) => p.first).join(', ')}</span>
              </div>
            )}
          </div>
        </section>
      </div>

      <div className="phone-only">{actions}</div>
    </Screen>
  );
}
