import { useState } from 'react';
import WikiSidebar from '../components/WikiSidebar';
import LayeredContent from '../components/LayeredContent';
import { apiClient } from '../api/client';

export default function Wiki() {
  const [selected, setSelected] = useState<{ category: string; pageId: string } | null>(null);
  const [layers, setLayers] = useState<{ l0: string | null; l1: string | null; l2: string | null }>({ l0: null, l1: null, l2: null });

  const handleSelect = async (category: string, pageId: string) => {
    setSelected({ category, pageId });
    const [l0Res, l1Res, l2Res] = await Promise.all([
      apiClient.getPage(category, pageId, 0).catch(() => null),
      apiClient.getPage(category, pageId, 1).catch(() => null),
      apiClient.getPage(category, pageId, 2).catch(() => null),
    ]);
    setLayers({
      l0: l0Res?.content || null,
      l1: l1Res?.content || null,
      l2: l2Res?.content || null,
    });
  };

  return (
    <div style={{ display: 'flex', height: 'calc(100vh - 50px)' }}>
      <WikiSidebar onSelect={handleSelect} />
      <div style={{ flex: 1, padding: '2rem', overflowY: 'auto' }}>
        {selected ? (
          <LayeredContent l0={layers.l0} l1={layers.l1} l2={layers.l2} pageId={selected.pageId} />
        ) : (
          <h2>Select a page from the sidebar</h2>
        )}
      </div>
    </div>
  );
}
