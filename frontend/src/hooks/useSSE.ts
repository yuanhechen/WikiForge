import { useState, useCallback } from 'react';

export interface ToolCallEvent {
  type: 'tool_call';
  tool: string;
  arguments: Record<string, unknown>;
}

export interface ToolResultEvent {
  type: 'tool_result';
  tool: string;
  content: string;
  is_error: boolean;
}

export interface ThinkingEvent {
  type: 'thinking';
  content: string;
}

export interface RetrievalEvent {
  type: 'retrieval';
  pages: string[];
  count: number;
}

export interface TextEvent {
  type: 'text';
  content: string;
}

export interface ErrorEvent {
  type: 'error';
  error: string;
}

export type SSEEvent = ToolCallEvent | ToolResultEvent | ThinkingEvent | RetrievalEvent | TextEvent | ErrorEvent;

export function useSSE() {
  const [data, setData] = useState<string>('');
  const [events, setEvents] = useState<SSEEvent[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const start = useCallback(async (url: string, body: object) => {
    setLoading(true);
    setError(null);
    setData('');
    setEvents([]);

    try {
      const BASE_URL = import.meta.env.VITE_API_URL || '';
      const res = await fetch(`${BASE_URL}${url}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });

      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      if (!res.body) throw new Error('No response body');

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';

        for (const line of lines) {
          if (!line.startsWith('data: ')) continue;
          const dataStr = line.slice(6).trim();
          if (dataStr === '[DONE]') continue;

          try {
            const parsed = JSON.parse(dataStr);

            if (parsed.type === 'tool_call' || parsed.type === 'tool_result' ||
                parsed.type === 'thinking' || parsed.type === 'retrieval') {
              setEvents(prev => [...prev, parsed]);
            } else if (parsed.type === 'text' && parsed.content) {
              setData(prev => prev + parsed.content);
            } else if (parsed.type === 'error') {
              setError(parsed.error);
            } else if (parsed.error) {
              setError(parsed.error);
            }
          } catch {
            // Non-JSON data line — ignore
          }
        }
      }
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, []);

  return { data, events, loading, error, start, setData, setEvents };
}
