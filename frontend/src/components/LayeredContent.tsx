import { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

interface LayeredContentProps {
  l0: string | null;
  l1: string | null;
  l2: string | null;
  pageId: string;
}

export default function LayeredContent({ l0, l1, l2, pageId }: LayeredContentProps) {
  const [expandedLevel, setExpandedLevel] = useState<number>(0);
  const [collapsed, setCollapsed] = useState(false);

  return (
    <div style={{ border: '1px solid #e0e0e0', borderRadius: '8px', padding: '1rem', marginBottom: '1rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h3 style={{ margin: '0 0 0.5rem 0' }}>{pageId}</h3>
        <button
          onClick={() => setCollapsed(!collapsed)}
          style={{ fontSize: '0.8rem', cursor: 'pointer', border: '1px solid #ccc', borderRadius: '4px', padding: '2px 8px' }}
        >
          {collapsed ? 'Expand ▼' : 'Collapse ▲'}
        </button>
      </div>

      {!collapsed && (
        <>
          {l0 && (
            <div style={{ background: '#f5f5f5', padding: '0.5rem', borderRadius: '4px', marginBottom: '0.5rem' }}>
              <div style={{ fontSize: '0.8rem', color: '#666' }}>L0 Abstract</div>
              <ReactMarkdown remarkPlugins={[remarkGfm]}>{l0}</ReactMarkdown>
              {expandedLevel < 1 && l1 && (
                <button onClick={() => setExpandedLevel(1)} style={{ fontSize: '0.8rem' }}>
                  Expand Overview ▼
                </button>
              )}
            </div>
          )}

          {expandedLevel >= 1 && l1 && (
            <div style={{ background: '#e8f4e8', padding: '0.5rem', borderRadius: '4px', marginBottom: '0.5rem' }}>
              <div style={{ fontSize: '0.8rem', color: '#666' }}>L1 Overview</div>
              <ReactMarkdown remarkPlugins={[remarkGfm]}>{l1}</ReactMarkdown>
              {expandedLevel < 2 && l2 && (
                <button onClick={() => setExpandedLevel(2)} style={{ fontSize: '0.8rem' }}>
                  View Full Content ▼
                </button>
              )}
            </div>
          )}

          {expandedLevel >= 2 && l2 && (
            <div style={{ padding: '0.5rem', borderRadius: '4px', border: '1px solid #d0d0d0' }}>
              <div style={{ fontSize: '0.8rem', color: '#666' }}>L2 Detail</div>
              <ReactMarkdown remarkPlugins={[remarkGfm]}>{l2}</ReactMarkdown>
            </div>
          )}
        </>
      )}
    </div>
  );
}
