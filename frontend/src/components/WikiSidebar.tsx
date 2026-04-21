import { apiClient } from '../api/client';
import { useEffect, useState } from 'react';

interface WikiSidebarProps {
  onSelect: (category: string, pageId: string) => void;
}

export default function WikiSidebar({ onSelect }: WikiSidebarProps) {
  const [categories, setCategories] = useState<string[]>([]);
  const [pages, setPages] = useState<Record<string, string[]>>({});

  useEffect(() => {
    apiClient.getCategories().then((data) => {
      setCategories(data.categories);
      data.categories.forEach((cat) => {
        apiClient.getPages(cat).then((p) => setPages((prev) => ({ ...prev, [cat]: p.pages })));
      });
    });
  }, []);

  return (
    <div style={{ width: '250px', borderRight: '1px solid #ddd', padding: '1rem', overflowY: 'auto' }}>
      {categories.map((cat) => (
        <div key={cat}>
          <h4 style={{ margin: '0.5rem 0' }}>{cat}</h4>
          {(pages[cat] || []).map((pageId) => (
            <div key={pageId} style={{ paddingLeft: '1rem', cursor: 'pointer', color: '#0066cc' }}
              onClick={() => onSelect(cat, pageId)}>
              {pageId}
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}
