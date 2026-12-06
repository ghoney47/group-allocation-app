import { BrowserRouter, Routes, Route, Navigate, useParams } from 'react-router-dom';
import { ensureDemo, resetDemo } from './lib/store.js';
import Home from './screens/Home.jsx';
import Join from './screens/Join.jsx';
import Create from './screens/Create.jsx';
import Share from './screens/Share.jsx';
import Dashboard from './screens/Dashboard.jsx';
import Results from './screens/Results.jsx';
import Who from './screens/Who.jsx';
import Rank from './screens/Rank.jsx';
import Done from './screens/Done.jsx';
import Reveal from './screens/Reveal.jsx';

// Visit any page with ?reset-demo to start the KXR4 demo mixer over.
if (new URLSearchParams(window.location.search).has('reset-demo')) {
  resetDemo();
  try { sessionStorage.clear(); } catch { /* ignore */ }
} else {
  ensureDemo();
}

function Upper({ children }) {
  // Codes are case-insensitive in links: /m/kxr4 -> /m/KXR4
  const { code } = useParams();
  if (code && code !== code.toUpperCase()) {
    const rest = window.location.pathname.split('/').slice(3).join('/');
    return <Navigate to={`/m/${code.toUpperCase()}${rest ? '/' + rest : ''}`} replace />;
  }
  return children;
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/join" element={<Join />} />
        <Route path="/host" element={<Create />} />
        {/* social chair */}
        <Route path="/m/:code/share" element={<Upper><Share /></Upper>} />
        <Route path="/m/:code/dashboard" element={<Upper><Dashboard /></Upper>} />
        <Route path="/m/:code/results" element={<Upper><Results /></Upper>} />
        {/* friends: the shared link is /m/CODE */}
        <Route path="/m/:code" element={<Upper><Who /></Upper>} />
        <Route path="/m/:code/rank" element={<Upper><Rank /></Upper>} />
        <Route path="/m/:code/done" element={<Upper><Done /></Upper>} />
        <Route path="/m/:code/reveal" element={<Upper><Reveal /></Upper>} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
