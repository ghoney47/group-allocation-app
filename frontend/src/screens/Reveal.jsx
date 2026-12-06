import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { Screen, Logo, CodeTag, Avatar, Loading, NotFound, useCopy } from '../components/ui.jsx';
import { useMixer, myId, personById, myGroup, teamOf, shareUrl } from '../lib/store.js';
import './Reveal.css';

const CONFETTI = ['var(--pink)', 'var(--blue)', 'var(--green)', 'var(--orange)', 'var(--text)', 'var(--yellow)'];
const BITS = Array.from({ length: 16 }, (_, i) => {
  const ang = (i / 16) * Math.PI * 2;
  const dist = 140 + (i % 3) * 45;
  return {
    w: i % 2 ? 10 : 16,
    h: i % 2 ? 16 : 8,
    c: CONFETTI[i % CONFETTI.length],
    dx: `${Math.round(Math.cos(ang) * dist)}px`,
    dy: `${Math.round(Math.sin(ang) * dist * 0.7)}px`,
    r: `${(i * 67) % 360}deg`,
    d: `${(0.15 + (i % 4) * 0.03).toFixed(2)}s`,
  };
});

function seenKey(code) { return `mixer.seen.${code}`; }
function wasSeen(code) {
  try { return sessionStorage.getItem(seenKey(code)) === '1'; } catch { return false; }
}

function listNames(names) {
  if (names.length <= 1) return names.join('');
  return `${names.slice(0, -1).join(', ')} and ${names[names.length - 1]}`;
}

export default function Reveal() {
  const { code } = useParams();
  const nav = useNavigate();
  const { loading, mixer: m } = useMixer(code);
  const me = myId(code);
  const [shown, setShown] = useState(() => wasSeen(code));
  const [burst, setBurst] = useState(false);
  const [alt, setAlt] = useState(false);
  const [copied, copy] = useCopy();

  useEffect(() => {
    if (loading || !m) return;
    if (!me || !personById(m, me)) nav(`/m/${code}`, { replace: true });
    else if (m.status !== 'revealed') nav(`/m/${code}/done`, { replace: true });
  }, [loading, m, me, code, nav]);

  if (loading) return <Loading />;
  if (!m) return <NotFound code={code} />;
  const person = personById(m, me);
  if (!person || m.status !== 'revealed' || !m.result) return <Loading />;

  const { result } = m;
  const pairs = m.mode === 'pairs';
  const group = myGroup(m, me);
  const sittingOut = !group;
  const mates = group ? group.members.filter((id) => id !== me).map((id) => personById(m, id)).filter(Boolean) : [];
  const rankOf = result.rankOf || {};
  const myBids = m.bids[me] || {};
  const teamLabel = (p) => {
    const t = teamOf(m, p.team);
    return t ? t.label.replace(/^(Men's|Women's)\s+/, '') : '';
  };

  const doReveal = () => {
    setShown(true);
    setBurst(true);
    try { sessionStorage.setItem(seenKey(code), '1'); } catch { /* ignore */ }
  };

  // ---- banner + stats ----
  let banner = null;
  let stat1 = null;
  if (!sittingOut && mates.length) {
    if (pairs) {
      const them = mates[0];
      const mine = rankOf[me]?.[them.id];
      const theirs = rankOf[them.id]?.[me];
      banner = mine === 1 && theirs === 1
        ? { mutual: true, text: 'MUTUAL #1 · YOU PICKED EACH OTHER FIRST' }
        : { mutual: false, text: `YOUR #${mine ?? '?'} · THEY HAD YOU AT #${theirs ?? '?'}` };
      const coins = myBids[them.id] || 0;
      stat1 = { num: `#${mine ?? '?'}`, label: coins ? `your pick, with ${coins} of your coins` : 'your pick' };
    } else {
      const best = Math.min(...mates.map((p) => rankOf[me]?.[p.id] ?? 99));
      const coins = mates.reduce((a, p) => a + (myBids[p.id] || 0), 0);
      banner = { mutual: best === 1, text: best === 1 ? 'YOUR #1 PICK IS IN YOUR GROUP' : `YOUR BEST PICK HERE IS YOUR #${best}` };
      stat1 = { num: String(coins), label: 'of your coins landed in this group' };
    }
  }
  const { topPick = 0, matchedPeople = 0 } = result.stats || {};

  // ---- all groups ----
  const nameFor = (id) => (id === me ? 'You' : personById(m, id)?.first || '?');
  const allGroups = result.groups.map((g, i) => ({ num: i + 1, mine: group?.index === i, names: g.map(nameFor) }));
  const outNames = (result.unmatched || []).map(nameFor);

  // ---- my picks with who they ended up with ----
  const picks = Object.entries(myBids)
    .filter(([, c]) => c > 0)
    .sort((a, b) => b[1] - a[1])
    .map(([id, coins]) => {
      const p = personById(m, id);
      const g = result.groups.find((gr) => gr.includes(id));
      let fate = 'Sitting out';
      if (g && g.includes(me)) fate = pairs ? 'Paired' : 'In your group';
      else if (g) fate = `w/ ${listNames(g.filter((x) => x !== id).map(nameFor))}`;
      return { id, coins, first: p?.first || '?', last: p?.last || '', fate, mine: !!(g && g.includes(me)) };
    });

  const shareText = sittingOut
    ? `The groups are out for the ${m.name} mixer 👀 ${shareUrl(m.code)}`
    : pairs
      ? `I got paired with ${mates[0]?.first} at the ${m.name} mixer 👀 ${shareUrl(m.code)}`
      : `I'm in a group with ${listNames(mates.map((p) => p.first))} at the ${m.name} mixer 👀 ${shareUrl(m.code)}`;

  const right = (
    <>
      <span className="role-tag" style={{ color: 'var(--green)' }}>Groups are out</span>
      <span className="desk-only"><CodeTag code={m.code} /></span>
    </>
  );

  if (!shown) {
    return (
      <Screen left={<Logo />} right={right}>
        <div className="rv-hidden">
          <div className="rv-hidden-text">
            <p className="eyebrow desk-only">{m.name}</p>
            <h1 className="title rv-hidden-title">YOUR GROUP<br /><span className="hl">IS IN</span></h1>
            <span className="display rv-blink desk-only">TAP THE CARD TO REVEAL</span>
          </div>
          <button type="button" className="rv-mystery" onClick={doReveal} aria-label="Reveal your group">?</button>
          <span className="display rv-blink phone-only">TAP TO REVEAL</span>
        </div>
      </Screen>
    );
  }

  const groupsList = (
    <div className="rv-groups">
      {allGroups.map((g) => (
        <div key={g.num} className={`rv-g ${g.mine ? 'mine' : ''}`}>
          <span className="display rv-g-num">{g.num}</span>
          <span className="rv-g-names">
            {g.names.map((n, i) => (
              <span key={i}>
                {i > 0 && <span className="rv-amp">{pairs ? ' + ' : ', '}</span>}
                {n}
              </span>
            ))}
          </span>
        </div>
      ))}
      {outNames.length > 0 && <div className="dashed rv-out">Sitting out: {listNames(outNames)}</div>}
    </div>
  );

  const picksList = (
    <div className="rv-picks">
      {picks.map((p, i) => (
        <div key={p.id} className={`rv-pick ${p.mine ? 'mine' : ''}`}>
          <span className="display rv-pick-rank">#{i + 1}</span>
          <span className="rv-pick-name">{p.first} <span className="rv-pick-last">{p.last}</span></span>
          <span className="rv-pick-fate">{p.fate}</span>
          <span className="display rv-pick-coins">{p.coins}</span>
        </div>
      ))}
      {picks.length === 0 && <div className="dashed">You didn't spend any coins.</div>}
    </div>
  );

  return (
    <Screen left={<Logo />} right={right}>
      <div className="split rv-split">
        <section className="split-left rv-left">
          <p className="eyebrow rv-label">
            {sittingOut ? 'This round' : `Group ${group.index + 1} · ${pairs ? "you're paired with" : 'your group'}`}
          </p>

          <div className="rv-card-wrap">
            {burst && (
              <div className="rv-bits" aria-hidden="true">
                {BITS.map((b, i) => (
                  <span key={i} className="rv-bit" style={{ width: b.w, height: b.h, background: b.c, '--dx': b.dx, '--dy': b.dy, '--r': b.r, animationDelay: b.d }} />
                ))}
              </div>
            )}
            {sittingOut ? (
              <div className="rv-card rv-flip rv-card-out">
                <span className="display rv-card-first">SITTING OUT</span>
                <span className="rv-card-sub">The teams were uneven, so a couple of people sit this one out. Go say hi anyway.</span>
              </div>
            ) : pairs ? (
              <div className="rv-card rv-flip">
                <Avatar person={mates[0]} size={84} />
                <div className="rv-card-text">
                  <span className="display rv-card-first">{mates[0].first.toUpperCase()}</span>
                  <span className="rv-card-sub">{mates[0].first} {mates[0].last} · {teamLabel(mates[0])}</span>
                </div>
              </div>
            ) : (
              <div className="rv-card rv-flip rv-card-group">
                {mates.map((p) => (
                  <div key={p.id} className="rv-mate">
                    <Avatar person={p} size={40} />
                    <span className="display rv-mate-first">{p.first.toUpperCase()}</span>
                    <span className="rv-mate-sub">{p.last}</span>
                  </div>
                ))}
              </div>
            )}
          </div>

          {banner && (
            <div className={`rise rv-banner ${banner.mutual ? 'mutual' : ''}`} style={{ animationDelay: '.5s' }}>
              <span className="display rv-heart">{banner.mutual ? '♥' : '★'}</span>
              <span className="display rv-banner-text">{banner.text}</span>
            </div>
          )}

          {/* phone: stats or full list in place */}
          <div className="phone-only rv-phone-mid">
            {alt ? (
              <div className="scroll">{groupsList}</div>
            ) : (
              <Stats stat1={stat1} topPick={topPick} matchedPeople={matchedPeople} />
            )}
          </div>
          <div className="desk-only">
            <Stats stat1={stat1} topPick={topPick} matchedPeople={matchedPeople} />
          </div>

          <div className="rise rv-actions" style={{ animationDelay: '.8s' }}>
            <button type="button" className={`btn ${copied ? 'btn-go' : 'btn-primary'}`} onClick={() => copy(shareText)}>
              {copied ? 'Copied' : 'Share my group'}
            </button>
            <button type="button" className="btn btn-outline phone-only" onClick={() => setAlt((a) => !a)}>
              {alt ? 'Back to my group' : 'See all groups'}
            </button>
            <button type="button" className="btn btn-outline desk-only" onClick={() => setAlt((a) => !a)}>
              {alt ? 'See all groups' : 'See my picks'}
            </button>
          </div>
        </section>

        <section className="split-right desk-only rise rv-panel" style={{ animationDelay: '.6s' }}>
          <div className="rv-panel-head">
            <p className="display rv-panel-title">{alt ? 'WHERE YOUR COINS WENT' : 'ALL GROUPS'}</p>
            <span className="rv-panel-sub">
              {alt ? 'and who each pick ended up with' : `${result.groups.length} ${pairs ? 'pairs' : 'groups'}${outNames.length ? ` · ${outNames.length} sitting out` : ''}`}
            </span>
          </div>
          <div className="scroll">{alt ? picksList : groupsList}</div>
        </section>
      </div>
    </Screen>
  );
}

function Stats({ stat1, topPick, matchedPeople }) {
  return (
    <div className="rise rv-stats" style={{ animationDelay: '.7s' }}>
      {stat1 && (
        <div className="stat">
          <span className="stat-num" style={{ color: 'var(--yellow)' }}>{stat1.num}</span>
          <span className="stat-label">{stat1.label}</span>
        </div>
      )}
      <div className="stat">
        <span className="stat-num" style={{ color: 'var(--blue)' }}>{topPick}/{matchedPeople}</span>
        <span className="stat-label">people got a top-3 pick tonight</span>
      </div>
    </div>
  );
}
