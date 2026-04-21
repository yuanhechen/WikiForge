import { useState } from 'react';
import { apiClient } from '../api/client';

export default function Search() {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<any[]>([]);
  const [searched, setSearched] = useState(false);

  const handleSearch = async () => {
    if (!query.trim()) return;
    const data = await apiClient.search(query);
    setResults(data.results || []);
    setSearched(true);
  };

  return (
    <div style={{ padding: '2rem', maxWidth: '800px', margin: '0 auto' }}>
      <h1>Search</h1>
      <div style={{ display: 'flex', gap: '0.5rem' }}>
        <input value={query} onChange={(e) => setQuery(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
          style={{ flex: 1, padding: '0.5rem' }} placeholder="Search wiki..." />
        <button onClick={handleSearch}>Search</button>
      </div>
      {searched && results.length === 0 && <p style={{ marginTop: '1rem' }}>No results found.</p>}
      {results.map((r, i) => (
        <div key={i} style={{ marginTop: '1rem', padding: '0.5rem', border: '1px solid #eee', borderRadius: '4px' }}>
          <strong>{r.id}</strong> <span style={{ color: '#999' }}>({r.level})</span>
          <p style={{ margin: '0.5rem 0 0', fontSize: '0.9rem' }}>{r.text?.slice(0, 200)}</p>
        </div>
      ))}
    </div>
  );
}
