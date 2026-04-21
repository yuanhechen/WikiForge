import { apiClient } from '../api/client';
import { useEffect, useState, useCallback } from 'react';

interface WikiSidebarProps {
  onSelect: (category: string, pageId: string) => void;
}

export default function WikiSidebar({ onSelect }: WikiSidebarProps) {
  const [categories, setCategories] = useState<string[]>([]);
  const [pages, setPages] = useState<Record<string, string[]>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.getCategories();
      const cats = data.categories;
      setCategories(cats);

      // Fetch pages for all categories in parallel (no N+1)
      const pagesResults = await Promise.all(cats.map((cat) => apiClient.getPages(cat)));
      const pagesMap: Record<string, string[]> = {};
      cats.forEach((cat, i) => {
        pagesMap[cat] = pagesResults[i].pages;
      });
      setPages(pagesMap);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  return (
    <div style={{ width: '250px', borderRight: '1px solid #ddd', padding: '1rem', overflowY: 'auto' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
        <h3 style={{ margin: 0 }}>Wiki</h3>
        <button
          onClick={loadData}
          disabled={loading}
          style={{ fontSize: '0.8rem', cursor: 'pointer', border: '1px solid #ccc', borderRadius: '4px', padding: '2px 8px' }}
        >
          {loading ? '...' : 'Refresh'}
        </button>
      </div>
      {error && <div style={{ color: 'red', fontSize: '0.85rem', marginBottom: '0.5rem' }}>Error: {error}</div>}
      {loading && categories.length === 0 && <div style={{ color: '#666', fontSize: '0.85rem' }}>Loading...</div>}
      {categories.map((cat) => (
        <div key={cat}>
          <h4 style={{ margin: '0.5rem 0' }}>{cat}</h4>
          {loading && !pages[cat] && <div style={{ paddingLeft: '1rem', fontSize: '0.8rem', color: '#999' }}>Loading...</div>}
          {(pages[cat] || []).map((pageId) => (
            <div
              key={pageId}
              style={{ paddingLeft: '1rem', cursor: 'pointer', color: '#0066cc' }}
              onClick={() => onSelect(cat, pageId)}
            >
              {pageId}
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}
