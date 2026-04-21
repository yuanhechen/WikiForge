import React from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

interface ChatMessageProps {
  role: 'user' | 'assistant';
  content: string;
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

const ChatMessage: React.FC<ChatMessageProps> = ({ role, content, onWikiLinkClick, onSaveAsWiki }) => {
  return (
    <div
      style={{
        padding: '12px 16px',
        margin: '8px 0',
        borderRadius: '8px',
        backgroundColor: role === 'user' ? '#f0f0f0' : '#e8f0fe',
        alignSelf: role === 'user' ? 'flex-end' : 'flex-start',
        maxWidth: '80%',
      }}
    >
      {role === 'assistant' ? (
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
      )}
      {role === 'assistant' && onSaveAsWiki && (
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
