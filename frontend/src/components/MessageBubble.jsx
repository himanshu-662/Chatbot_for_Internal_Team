import React, { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import {
  FileText,
  ThumbsUp,
  ThumbsDown,
  Copy,
  Check,
  ChevronDown,
  ChevronUp,
  RotateCcw,
} from 'lucide-react';
import { FALLBACK_REFUSAL } from '../constants';

function CodeBlock({ children }) {
  const [copied, setCopied] = useState(false);
  const text = String(children).replace(/\n$/, '');
  const handleCopy = () => {
    navigator.clipboard?.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 1400);
  };
  return (
    <div className="code-wrap">
      <button type="button" className="code-copy" onClick={handleCopy}>
        {copied ? <Check size={12} /> : <Copy size={12} />}
        <span>{copied ? 'Copied' : 'Copy'}</span>
      </button>
      <pre>
        <code>{children}</code>
      </pre>
    </div>
  );
}

export default function MessageBubble({
  message,
  isStreaming,
  isLastAssistant,
  showDiagnosticsDefault,
  feedback,
  onFeedback,
  onRegenerate,
}) {
  const [openSources, setOpenSources] = useState(false);
  const [copied, setCopied] = useState(false);

  const isUser = message.role === 'user';
  const isRefusal = !isUser && message.content?.includes(FALLBACK_REFUSAL);
  const isError = !isUser && message.isError;
  const sources = (message.citations || []).filter(
    (c) => !isRefusal && (c.rerank_score ?? 0) > 0.01
  );

  const handleCopy = () => {
    navigator.clipboard?.writeText(message.content || '');
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <div className={`msg ${isUser ? 'user' : 'assistant'}`}>
      {!isUser && <div className="msg-role">Assistant</div>}

      <div
        className={`msg-body ${isRefusal ? 'refusal' : ''} ${
          isError ? 'error' : ''
        }`}
      >
        {isUser ? (
          message.content
        ) : (
          <>
            <ReactMarkdown
              components={{
                pre: ({ children }) => <CodeBlock>{children?.props?.children ?? children}</CodeBlock>,
              }}
            >
              {message.content || ''}
            </ReactMarkdown>
            {isStreaming && <span className="cursor" />}
          </>
        )}
      </div>

      {!isUser && !isStreaming && !isError && (
        <>
          <div className="msg-foot">
            {sources.length > 0 && (
              <button
                className={`chip-btn ${openSources ? 'active' : ''}`}
                onClick={() => setOpenSources((v) => !v)}
              >
                <FileText size={12} />
                {sources.length} {sources.length === 1 ? 'source' : 'sources'}
                {openSources ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
              </button>
            )}

            {showDiagnosticsDefault && message.timings && (
              <span className="timing-inline">
                {Math.round(message.timings.contextualization_ms || 0)}ms rewrite ·{' '}
                {Math.round(message.timings.retrieval_ms || 0)}ms search ·{' '}
                {Math.round(message.timings.reranking_ms || 0)}ms rerank ·{' '}
                {((message.timings.total_ms || 0) / 1000).toFixed(2)}s total
              </span>
            )}

            <div className="fb-wrap">
              {isLastAssistant && onRegenerate && (
                <button className="fb-btn" onClick={onRegenerate} title="Regenerate response">
                  <RotateCcw size={13} />
                </button>
              )}
              <button className="fb-btn" onClick={handleCopy} title="Copy">
                {copied ? <Check size={13} /> : <Copy size={13} />}
              </button>
              <button
                className={`fb-btn ${feedback === 'thumbs_up' ? 'up' : ''}`}
                onClick={() => onFeedback(message, 'thumbs_up')}
                title="Helpful"
              >
                <ThumbsUp size={13} />
              </button>
              <button
                className={`fb-btn ${feedback === 'thumbs_down' ? 'down' : ''}`}
                onClick={() => onFeedback(message, 'thumbs_down')}
                title="Not helpful"
              >
                <ThumbsDown size={13} />
              </button>
            </div>
          </div>

          {openSources && sources.length > 0 && (
            <div className="sources-drawer">
              {sources.map((c, idx) => (
                <div className="source-item" key={idx}>
                  <div className="source-head">
                    <span>
                      <strong>{c.department?.toUpperCase()}</strong> / {c.filename}
                    </span>
                    <span className="source-score">
                      score {(c.rerank_score ?? 0).toFixed(3)}
                    </span>
                  </div>
                  {c.preview && (
                    <div className="source-preview">“{c.preview}...”</div>
                  )}
                </div>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
}
