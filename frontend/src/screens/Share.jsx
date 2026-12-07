import { useParams, Link } from 'react-router-dom';
import { Screen, Logo, BackButton, RoleTag, Loading, NotFound, useCopy } from '../components/ui.jsx';
import { useMixer, shareUrl, everyone } from '../lib/store.js';
import './Share.css';

export default function Share() {
  const { code } = useParams();
  const { loading, mixer: m } = useMixer(code);
  const [copied, copy] = useCopy();
  if (loading) return <Loading />;
  if (!m) return <NotFound code={code} />;

  const url = shareUrl(m.code);
  const shown = url.replace(/^https?:\/\//, '');
  const pairs = m.mode === 'pairs';
  const summary = pairs
    ? `${m.name} · 1-to-1 · ${m.teams[0].people.length} vs ${m.teams[1].people.length}`
    : `${m.name} · Groups of ${m.groupSize} · ${everyone(m).length} people`;
  const message = `${m.name}! Rank who you want to meet so we can make the ${pairs ? 'pairs' : 'groups'}. Takes 1 min: ${url}`;

  return (
    <Screen left={<><BackButton to="/host" label="Back to edit the mixer" /><span className="desk-only"><Logo /></span></>} right={<RoleTag />}>
      <div className="split">
        <section className="split-left sh-left">
          <div className="sh-head">
            <h1 className="title">SEND IT TO<br /><span className="hl">THE CHAT</span></h1>
            <p className="lede">{summary}</p>
          </div>
          <div className="sh-code-wrap">
            <p className="eyebrow">Mixer code</p>
            <div className="sh-slab"><span className="display">{m.code}</span></div>
          </div>
          <div className="desk-only sh-desk-cta">
            <Link to={`/m/${m.code}/dashboard`} className="btn btn-primary">See who has ranked</Link>
          </div>
        </section>

        <section className="split-right sh-right">
          <div className="sh-link">
            <span className="sh-url">{shown}</span>
            <button type="button" className="sh-copy" style={{ background: copied === 'link' ? 'var(--green)' : 'var(--blue)' }} onClick={() => copy(url, 'link')}>
              {copied === 'link' ? 'Copied' : 'Copy link'}
            </button>
          </div>
          <div className="sh-msg">
            <p className="eyebrow">Message for the group chat</p>
            <div className="sh-bubble">{message}</div>
            <button type="button" className={`btn btn-ghost sh-msg-btn${copied === 'msg' ? ' done' : ''}`} onClick={() => copy(message, 'msg')}>
              {copied === 'msg' ? 'Copied' : 'Copy message'}
            </button>
          </div>
          <div className="desk-only sh-room">
            <p className="eyebrow">In the room? Put this screen up</p>
            <span className="display sh-room-url">{shown}</span>
          </div>
          <div className="phone-only" style={{ flex: 1 }} />
          <Link to={`/m/${m.code}/dashboard`} className="btn btn-primary phone-only">See who has ranked</Link>
        </section>
      </div>
    </Screen>
  );
}
