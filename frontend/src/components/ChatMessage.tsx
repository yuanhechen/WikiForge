import React, { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import type { SSEEvent } from '../hooks/useSSE';

interface ChatMessageProps {
  role: 'user' | 'assistant';
  content: string;
  events?: SSEEvent[];
  onWikiLinkClick?: (pageName: string) => void;
  onSaveAsWiki?: () => void;
}

const WikiLinkRenderer: React.FC<{ children: React.ReactNode; onWikiLinkClick?: (pageName: string) => void }> = ({
  children,
  onWikiLinkClick,
}) => {
  const text = String(children);
  const parts = text.split(/\[\[([^\]]+)\]\]/g);
  return (
    <>
      {parts.map((part, i) =>
        i % 2 === 1 ? (
          <a
            key={i}
            href="#"
            onClick={(e) => {
              e.preventDefault();
              onWikiLinkClick?.(part);
            }}
            style={{ color: '#6366f1', textDecoration: 'underline', cursor: 'pointer' }}
          >
            {part}
          </a>
        ) : (
          part
        ),
      )}
    </>
  );
};

const ToolEventBlock: React.FC<{ event: SSEEvent }> = ({ event }) => {
  const [expanded, setExpanded] = useState(false);

  if (event.type === 'retrieval') {
    return (
      <div style={{
        padding: '6px 10px', margin: '4px 0', borderRadius: '6px',
        backgroundColor: '#f0fdf4', border: '1px solid #bbf7d0',
        fontSize: '13px', color: '#166534',
      }}>
        📎 Retrieved {event.count} pages: {event.pages.join(', ')}
      </div>
    );
  }

  if (event.type === 'tool_call') {
    const argsStr = Object.keys(event.arguments).length > 0
      ? Object.entries(event.arguments).map(([k, v]) => `${k}=${JSON.stringify(v)}`).join(', ')
      : '';
    return (
      <div style={{
        padding: '6px 10px', margin: '4px 0', borderRadius: '6px',
        backgroundColor: '#eff6ff', border: '1px solid #bfdbfe',
        fontSize: '13px', color: '#1e40af',
      }}>
        🔧 <strong>{event.tool}</strong>{argsStr ? `(${argsStr})` : ''}
      </div>
    );
  }

  if (event.type === 'tool_result') {
    const preview = event.content.length > 200
      ? event.content.slice(0, 200) + '...'
      : event.content;
    return (
      <div style={{
        margin: '2px 0 6px 0', borderRadius: '6px',
        border: event.is_error ? '1px solid #fca5a5' : '1px solid #e2e8f0',
        backgroundColor: event.is_error ? '#fef2f2' : '#f8fafc',
        fontSize: '13px',
      }}>
        <div
          onClick={() => setExpanded(!expanded)}
          style={{
            padding: '6px 10px', cursor: 'pointer',
            display: 'flex', justifyContent: 'space-between', alignItems: 'center',
          }}
        >
          <span style={{ color: event.is_error ? '#dc2626' : '#64748b' }}>
            {event.is_error ? '❌' : '✅'} {event.tool} result
          </span>
          <span style={{ fontSize: '11px', color: '#94a3b8' }}>
            {expanded ? '▼ collapse' : '▶ expand'}
          </span>
        </div>
        {expanded && (
          <pre style={{
            margin: 0, padding: '8px 10px',
            borderTop: `1px solid ${event.is_error ? '#fca5a5' : '#e2e8f0'}`,
            whiteSpace: 'pre-wrap', wordBreak: 'break-word',
            maxHeight: '300px', overflowY: 'auto',
            fontSize: '12px', color: '#334155',
          }}>
            {event.content}
          </pre>
        )}
        {!expanded && event.content && (
          <div style={{ padding: '0 10px 6px', color: '#94a3b8', fontSize: '12px', fontStyle: 'italic' }}>
            {preview}
          </div>
        )}
      </div>
    );
  }

  if (event.type === 'thinking') {
    return (
      <div style={{
        padding: '6px 10px', margin: '4px 0', borderRadius: '6px',
        backgroundColor: '#fefce8', border: '1px solid #fef08a',
        fontSize: '13px', color: '#854d0e', fontStyle: 'italic',
      }}>
        💭 {event.content.length > 300 ? event.content.slice(0, 300) + '...' : event.content}
      </div>
    );
  }

  return null;
};

const ChatMessage: React.FC<ChatMessageProps> = ({ role, content, events, onWikiLinkClick, onSaveAsWiki }) => {
  return (
    <div
      style={{
        padding: '12px 16px',
        margin: '8px 0',
        borderRadius: '8px',
        backgroundColor: role === 'user' ? '#f0f0f0' : '#e8f0fe',
        alignSelf: role === 'user' ? 'flex-end' : 'flex-start',
        maxWidth: '85%',
      }}
    >
      {/* Tool events (only for assistant messages) */}
      {role === 'assistant' && events && events.length > 0 && (
        <div style={{ marginBottom: content ? '10px' : 0 }}>
          {events.map((event, i) => (
            <ToolEventBlock key={i} event={event} />
          ))}
        </div>
      )}

      {/* Message content */}
      {content && (
        role === 'assistant' ? (
          <ReactMarkdown
            remarkPlugins={[remarkGfm]}
            components={{
              text: ({ children }) => <WikiLinkRenderer onWikiLinkClick={onWikiLinkClick}>{children}</WikiLinkRenderer>,
            }}
          >
            {content}
          </ReactMarkdown>
        ) : (
          <span>{content}</span>
        )
      )}

      {role === 'assistant' && onSaveAsWiki && content && (
        <button
          onClick={onSaveAsWiki}
          style={{
            marginTop: '8px',
            fontSize: '12px',
            color: '#6366f1',
            cursor: 'pointer',
            border: 'none',
            background: 'none',
          }}
        >
          Save as Wiki page
        </button>
      )}
    </div>
  );
};

export default ChatMessage;
