import { BrowserRouter, Routes, Route, Link } from 'react-router-dom';
import Upload from './pages/Upload';
import Wiki from './pages/Wiki';
import Chat from './pages/Chat';
import Graph from './pages/Graph';
import Search from './pages/Search';
import Settings from './pages/Settings';

export default function App() {
  return (
    <BrowserRouter>
      <nav style={{ padding: '1rem', borderBottom: '1px solid #ddd', display: 'flex', gap: '1rem' }}>
        <Link to="/">Upload</Link>
        <Link to="/wiki">Wiki</Link>
        <Link to="/chat">Chat</Link>
        <Link to="/graph">Graph</Link>
        <Link to="/search">Search</Link>
        <Link to="/settings">Settings</Link>
      </nav>
      <Routes>
        <Route path="/" element={<Upload />} />
        <Route path="/wiki/*" element={<Wiki />} />
        <Route path="/chat" element={<Chat />} />
        <Route path="/graph" element={<Graph />} />
        <Route path="/search" element={<Search />} />
        <Route path="/settings" element={<Settings />} />
      </Routes>
    </BrowserRouter>
  );
}
