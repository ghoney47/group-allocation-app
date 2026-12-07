import { useState, useCallback } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { initials } from '../lib/store.js';

export const TEAM_COLOR = { a: 'var(--team-a)', b: 'var(--team-b)' };

// Full-height screen with the chevron decoration, a top bar and a body.
export function Screen({ left, right, children, deco = 'default', bodyClass = '' }) {
  return (
    <div className="screen">
      <Deco variant={deco} />
      <header className="topbar">
        <div className="topbar-left">{left ?? <Logo />}</div>
        <div className="topbar-right">{right}</div>
      </header>
      <main className={`body ${bodyClass}`}>{children}</main>
    </div>
  );
}

function Deco({ variant }) {
  return (
    <svg className="screen-deco" aria-hidden="true" preserveAspectRatio="xMaxYMin slice" viewBox="0 0 1440 900">
      <path d="M1010 40 L1300 330 L1010 620" fill="none" stroke="var(--deco)" strokeWidth="110" />
      {variant === 'home' && (
        <>
          <path d="M1150 40 L1440 330 L1150 620" fill="none" stroke="#1C1040" strokeWidth="110" />
          <rect x="-60" y="760" width="420" height="22" fill="var(--pink)" transform="skewX(-30)" />
          <rect x="-40" y="796" width="320" height="22" fill="var(--blue)" transform="skewX(-30)" />
          <rect x="-20" y="832" width="220" height="22" fill="var(--yellow)" transform="skewX(-30)" />
        </>
      )}
    </svg>
  );
}

export function Logo() {
  return (
    <Link to="/" className="logo" aria-label="mixer.ai home">
      <span className="logo-word">MIXER</span>
      <span className="logo-ai">.AI</span>
    </Link>
  );
}

export function BackButton({ to, label = 'Back' }) {
  const nav = useNavigate();
  return (
    <button type="button" className="icon-btn" aria-label={label} onClick={() => (to ? nav(to) : nav(-1))}>
      <svg aria-hidden="true" width="18" height="18" viewBox="0 0 18 18"><path d="M12 2 L5 9 L12 16" fill="none" stroke="currentColor" strokeWidth="3" /></svg>
    </button>
  );
}

export function CodeTag({ code }) {
  return <span className="code-tag">{code}</span>;
}

export function RoleTag({ children = 'Social chair' }) {
  return <span className="role-tag">{children}</span>;
}

export function Avatar({ person, size = 32, filled = false, dim = false }) {
  const [broken, setBroken] = useState(false);
  const c = dim ? 'var(--line)' : TEAM_COLOR[person.team] || 'var(--blue)';
  const style = {
    '--c': c,
    width: size,
    height: size,
    fontSize: Math.round(size * 0.36),
    ...(filled ? { background: c, color: 'var(--bg)' } : null),
    ...(dim ? { color: 'var(--dim)' } : null),
  };
  return (
    <span className="avatar" style={style} aria-hidden="true">
      {person.photo && !broken
        ? <img src={person.photo} alt="" loading="lazy" referrerPolicy="no-referrer" onError={() => setBroken(true)} style={dim ? { opacity: 0.35, filter: 'grayscale(1)' } : undefined} />
        : initials(person)}
    </span>
  );
}

export function Meter({ segments }) {
  return (
    <div className="meter" aria-hidden="true">
      {segments.map((bg, i) => <span key={i} style={{ background: bg }} />)}
    </div>
  );
}

export function Me({ person }) {
  if (!person) return null;
  return (
    <span style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13, fontWeight: 700 }}>
      <Avatar person={person} size={28} />
      {person.first} {person.last}
    </span>
  );
}

// Copy text to the clipboard; `copied` flips true for a couple of seconds.
export function useCopy() {
  const [copied, setCopied] = useState(null);
  const copy = useCallback((text, which = true) => {
    try {
      navigator.clipboard?.writeText(text).catch(() => {});
    } catch { /* ignore */ }
    setCopied(which);
    setTimeout(() => setCopied((c) => (c === which ? null : c)), 2200);
  }, []);
  return [copied, copy];
}

export function NotFound({ code }) {
  return (
    <Screen>
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: 20 }}>
        <h1 className="title">NO MIXER<br /><span className="hl">{code ? code.toUpperCase() : 'HERE'}</span></h1>
        <p className="lede">Check the code with your social chair.</p>
        <Link to="/join" className="btn btn-outline">Try another code</Link>
      </div>
    </Screen>
  );
}

export function Loading() {
  return <div className="screen" style={{ alignItems: 'center', justifyContent: 'center' }}><span className="display pulse" style={{ color: 'var(--yellow)' }}>LOADING</span></div>;
}
