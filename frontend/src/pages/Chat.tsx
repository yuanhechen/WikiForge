import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { useSSE } from '../hooks/useSSE';
import ChatMessage from '../components/ChatMessage';
import type { SSEEvent } from '../hooks/useSSE';

interface Message {
  role: 'user' | 'assistant';
  content: string;
  events?: SSEEvent[];
}

const Chat: React.FC = () => {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const { data, events, loading, error, start, setData, setEvents } = useSSE();
  const navigate = useNavigate();
  const messagesEndRef = useRef<HTMLDivElement>(null);

  // Auto-scroll to bottom when messages change
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  // When SSE streaming completes, finalize the last assistant message
  useEffect(() => {
    if (data && !loading) {
      setMessages((prev) => {
        const last = prev[prev.length - 1];
        if (last?.role === 'assistant') {
          return [...prev.slice(0, -1), { ...last, content: data, events: [...events] }];
        }
        return [...prev, { role: 'assistant', content: data, events: [...events] }];
      });
    }
  }, [loading]); // eslint-disable-line react-hooks/exhaustive-deps

  // During streaming, update assistant message with events and text
  useEffect(() => {
    if (loading || events.length > 0 || data) {
      setMessages((prev) => {
        const last = prev[prev.length - 1];
        if (last?.role === 'assistant') {
          return [...prev.slice(0, -1), { ...last, content: data, events: [...events] }];
        }
        return [...prev, { role: 'assistant', content: data, events: [...events] }];
      });
    }
  }, [data, events, loading]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || loading) return;

    const userMsg = input.trim();
    setMessages((prev) => [...prev, { role: 'user', content: userMsg }]);
    setInput('');
    setData('');
    setEvents([]);

    await start('/chat/', { query: userMsg });
  };

  const handleWikiLinkClick = (pageName: string) => {
    navigate(`/wiki?page=${encodeURIComponent(pageName)}`);
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: 'calc(100vh - 60px)', padding: '1rem' }}>
      <h2>Chat</h2>
      <div style={{ flex: 1, overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '8px' }}>
        {messages.map((msg, i) => (
          <ChatMessage
            key={i}
            role={msg.role}
            content={msg.content}
            events={msg.events}
            onWikiLinkClick={handleWikiLinkClick}
          />
        ))}
        {loading && <div style={{ padding: '8px', color: '#666' }}>Thinking...</div>}
        {error && <div style={{ padding: '8px', color: 'red' }}>Error: {error}</div>}
        <div ref={messagesEndRef} />
      </div>
      <form onSubmit={handleSubmit} style={{ display: 'flex', gap: '8px', marginTop: '8px' }}>
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask about your wiki..."
          style={{ flex: 1, padding: '8px', borderRadius: '4px', border: '1px solid #ccc' }}
          disabled={loading}
        />
        <button type="submit" disabled={loading || !input.trim()} style={{ padding: '8px 16px' }}>
          Send
        </button>
      </form>
    </div>
  );
};

export default Chat;
