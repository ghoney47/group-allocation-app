import { useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Screen, Logo, BackButton } from '../components/ui.jsx';
import { getMixer } from '../lib/store.js';

export default function Join() {
  const nav = useNavigate();
  const [code, setCode] = useState('');
  const [error, setError] = useState('');
  const input = useRef(null);
  const chars = code.padEnd(4, ' ').slice(0, 4).split('');

  const submit = async (e) => {
    e?.preventDefault();
    if (code.length !== 4) return;
    let m;
    try { m = await getMixer(code); } catch (e) { setError(e.message); return; }
    if (!m) { setError(`No mixer called ${code}. Check with your social chair.`); return; }
    nav(`/m/${code}`);
  };

  return (
    <Screen left={<><BackButton to="/" label="Back home" /><span className="desk-only"><Logo /></span></>}>
      <form className="split" onSubmit={submit} style={{ alignItems: 'stretch' }}>
        <section className="split-left" style={{ justifyContent: 'center' }}>
          <p className="eyebrow">Got a link or a code?</p>
          <h1 className="title">GET IN<br /><span className="hl">HERE</span></h1>
          <p className="lede">Type the 4-letter code from the group chat.</p>
        </section>
        <section className="split-right" style={{ justifyContent: 'center', gap: 20 }}>
          <label htmlFor="join-code" className="eyebrow">Mixer code</label>
          <div style={{ position: 'relative' }} onClick={() => input.current?.focus()}>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, minmax(0, 1fr))', gap: 12, maxWidth: 520 }} aria-hidden="true">
              {chars.map((c, i) => (
                <div key={i} className="display" style={{
                  height: 'clamp(72px, 9vw, 110px)', display: 'flex', alignItems: 'center', justifyContent: 'center',
                  transform: 'skewX(-8deg)', fontSize: 'clamp(40px, 5vw, 60px)',
                  ...(c.trim() ? { background: 'var(--orange)', color: 'var(--bg)' } : { border: '3px solid var(--orange)', color: 'var(--orange)' }),
                }}>{c.trim() || (i === code.length ? '_' : '')}</div>
              ))}
            </div>
            <input
              id="join-code" ref={input} autoFocus autoComplete="off" autoCapitalize="characters" spellCheck="false"
              value={code} maxLength={4}
              onChange={(e) => { setError(''); setCode(e.target.value.toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 4)); }}
              style={{ position: 'absolute', inset: 0, opacity: 0, fontSize: 16 }}
            />
          </div>
          {error && <p className="lede" role="alert" style={{ color: 'var(--orange)' }}>{error}</p>}
          <div style={{ flex: 1, maxHeight: 40 }} />
          <button type="submit" className="btn btn-primary" aria-disabled={code.length !== 4} style={{ maxWidth: 520, height: 64, fontSize: 22 }}>Let's go</button>
          <p className="note" style={{ maxWidth: 520 }}>Demo code: KXR4</p>
        </section>
      </form>
    </Screen>
  );
}
