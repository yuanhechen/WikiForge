import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { apiClient } from '../api/client';

export default function Search() {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<any[]>([]);
  const [searched, setSearched] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  const handleSearch = async () => {
    if (!query.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.search(query);
      setResults(data.results || []);
      setSearched(true);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const handleResultClick = (result: any) => {
    const category = result.category || result.id?.split('/')[0] || '';
    const pageId = result.id || '';
    if (category && pageId) {
      navigate(`/wiki?category=${encodeURIComponent(category)}&page=${encodeURIComponent(pageId)}`);
    } else if (pageId) {
      navigate(`/wiki?page=${encodeURIComponent(pageId)}`);
    }
  };

  return (
    <div style={{ padding: '2rem', maxWidth: '800px', margin: '0 auto' }}>
      <h1>Search</h1>
      <div style={{ display: 'flex', gap: '0.5rem' }}>
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
          style={{ flex: 1, padding: '0.5rem' }}
          placeholder="Search wiki..."
          disabled={loading}
        />
        <button onClick={handleSearch} disabled={loading}>
          {loading ? 'Searching...' : 'Search'}
        </button>
      </div>
      {error && <p style={{ marginTop: '1rem', color: 'red' }}>Error: {error}</p>}
      {searched && results.length === 0 && <p style={{ marginTop: '1rem' }}>No results found.</p>}
      {results.map((r, i) => (
        <div
          key={i}
          onClick={() => handleResultClick(r)}
          style={{
            marginTop: '1rem',
            padding: '0.5rem',
            border: '1px solid #eee',
            borderRadius: '4px',
            cursor: 'pointer',
            transition: 'background 0.15s',
          }}
          onMouseEnter={(e) => (e.currentTarget.style.background = '#f5f5f5')}
          onMouseLeave={(e) => (e.currentTarget.style.background = 'transparent')}
        >
          <strong>{r.id}</strong> <span style={{ color: '#999' }}>({r.level})</span>
          <p style={{ margin: '0.5rem 0 0', fontSize: '0.9rem' }}>{r.text?.slice(0, 200)}</p>
        </div>
      ))}
    </div>
  );
}
