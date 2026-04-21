import { useEffect, useState } from 'react';
import { apiClient } from '../api/client';

interface GraphNode { id: string; category?: string }
interface GraphEdge { source: string; target: string }

export default function Graph() {
  const [graphData, setGraphData] = useState<{ nodes: GraphNode[]; links: GraphEdge[] }>({ nodes: [], links: [] });

  useEffect(() => {
    apiClient.getGraph().then((data) => {
      const nodes = data.nodes.map((n: any) => ({ id: n.id, category: n.category }));
      const links = data.edges.map((e: any) => ({ source: e.source, target: e.target }));
      setGraphData({ nodes, links });
    });
  }, []);

  return (
    <div style={{ height: 'calc(100vh - 50px)' }}>
      {graphData.nodes.length > 0 ? (
        <div style={{ padding: '2rem' }}>
          <h2>Knowledge Graph</h2>
          <p>Nodes: {graphData.nodes.length} | Links: {graphData.links.length}</p>
          <div style={{ marginTop: '1rem' }}>
            {graphData.nodes.map((n) => (
              <span key={n.id} style={{
                display: 'inline-block', margin: '0.25rem', padding: '0.5rem 1rem',
                background: '#e3f2fd', borderRadius: '16px', fontSize: '0.9rem'
              }}>{n.id}</span>
            ))}
          </div>
          <div style={{ marginTop: '1rem' }}>
            <h3>Connections</h3>
            {graphData.links.map((l, i) => (
              <div key={i} style={{ fontSize: '0.85rem', color: '#666' }}>{l.source} → {l.target}</div>
            ))}
          </div>
        </div>
      ) : (
        <div style={{ padding: '2rem' }}><p>No wiki data yet. Upload documents first.</p></div>
      )}
    </div>
  );
}
