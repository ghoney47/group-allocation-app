import { Link } from 'react-router-dom';
import { Screen } from '../components/ui.jsx';
import './Home.css';

export default function Home() {
  return (
    <Screen deco="home" right={<Link to="/join" className="desk-only home-have-code">Have a code?</Link>}>
      <div className="split home-split">
        <section className="split-left home-left">
          <div className="home-hero">
            <h1 className="home-title">
              <span>LET'S</span>
              <span>GET</span>
              <span className="home-mixing">MIXING</span>
            </h1>
            <p className="home-tag">Hedonistic coalition allocation has never been this easy.</p>
          </div>
          <div className="home-actions">
            <Link to="/host" className="btn btn-primary home-btn">Host a mixer</Link>
            <Link to="/join" className="btn btn-outline home-btn">Join with a code</Link>
          </div>
          <p className="note home-note">No sign-up. Works on any phone.</p>
        </section>

        <section className="split-right desk-only home-cards" aria-hidden="true">
          <div className="home-card home-card-pair">
            <span className="home-av" style={{ '--c': 'var(--blue)' }}>AC</span>
            <span className="home-plus">+</span>
            <span className="home-av" style={{ '--c': 'var(--pink)' }}>MR</span>
            <span className="home-card-label">MUTUAL #1</span>
          </div>
          <div className="home-card home-card-coins">
            <span className="display" style={{ fontSize: 44, color: 'var(--yellow)' }}>35</span>
            <span style={{ fontWeight: 700, color: 'var(--soft)' }}>coins left</span>
            <div className="meter" style={{ width: '100%' }}>
              {Array.from({ length: 20 }, (_, i) => <span key={i} style={{ background: i < 7 ? 'var(--yellow)' : 'var(--well)' }} />)}
            </div>
          </div>
          <div className="home-card home-card-code">
            <span className="display home-code">KXR4</span>
            <span className="home-stable">STABLE</span>
          </div>
        </section>
      </div>
    </Screen>
  );
}
