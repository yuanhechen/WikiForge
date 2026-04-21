import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { apiClient } from '../api/client';
import GraphView from '../components/GraphView';

const Graph: React.FC = () => {
  const [graphData, setGraphData] = useState<{ nodes: any[]; links: any[] }>({ nodes: [], links: [] });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  useEffect(() => {
    (async () => {
      try {
        const data = await apiClient.getGraph();
        const nodes = data.nodes.map((n: any) => ({ id: n.id, group: n.category, val: 1 }));
        const links = data.edges.map((e: any) => ({ source: e.source, target: e.target }));
        setGraphData({ nodes, links });
      } catch (e: any) {
        setError(e.message);
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  const handleNodeClick = (node: any) => {
    if (node.id) {
      navigate(`/wiki?node=${encodeURIComponent(node.id)}`);
    }
  };

  if (loading) return <div style={{ padding: '2rem' }}>Loading graph...</div>;
  if (error) return <div style={{ padding: '2rem', color: 'red' }}>Error: {error}</div>;
  if (!graphData.nodes.length) return <div style={{ padding: '2rem' }}>No data to display</div>;

  return (
    <div style={{ padding: '1rem' }}>
      <h2>Knowledge Graph</h2>
      <GraphView data={graphData} onNodeClick={handleNodeClick} />
    </div>
  );
};

export default Graph;
