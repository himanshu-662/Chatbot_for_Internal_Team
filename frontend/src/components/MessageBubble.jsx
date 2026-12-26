import React, { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import {
  Shield,
  User,
  BookOpen,
  Zap,
  ThumbsUp,
  ThumbsDown,
  ChevronDown,
  ChevronUp,
  Copy,
  Check,
} from 'lucide-react';
import { FALLBACK_REFUSAL } from '../constants';

export default function MessageBubble({
  message,
  isStreaming,
  showDiagnosticsDefault,
  feedback,
  onFeedback,
}) {
  const [showCitations, setShowCitations] = useState(false);
  const [showDiagnostics, setShowDiagnostics] = useState(false);
  const [copied, setCopied] = useState(false);

  const isUser = message.role === 'user';
  const isRefusal = !isUser && message.content?.includes(FALLBACK_REFUSAL);
  const isError = !isUser && message.isError;
  const validCitations = (message.citations || []).filter(
    (c) => !isRefusal && (c.rerank_score ?? 0) > 0.01
  );

  const handleCopy = () => {
    navigator.clipboard?.writeText(message.content || '');
    setCopied(true);
    setTimeout(() => setCopied(false), 1600);
  };

  return (
    <div className={`msg-row ${isUser ? 'user' : 'assistant'}`}>
      {!isUser && (
        <div className="msg-avatar assistant">
          <Shield size={16} />
        </div>
      )}

      <div className="msg-content-wrap">
        <div
          className={`msg-bubble ${isRefusal ? 'refusal' : ''} ${
            isError ? 'error' : ''
          }`}
        >
          {isUser ? (
            <div>{message.content}</div>
          ) : (
            <>
              <ReactMarkdown>{message.content || ''}</ReactMarkdown>
              {isStreaming && <span className="streaming-cursor" />}
            </>
          )}
        </div>

        {!isUser && !isStreaming && !isError && (
          <>
            <div className="meta-bar">
              {validCitations.length > 0 && (
                <button
                  className={`meta-toggle ${showCitations ? 'active' : ''}`}
                  onClick={() => setShowCitations((v) => !v)}
                >
                  <BookOpen size={12} />
                  {validCitations.length} {validCitations.length === 1 ? 'Source' : 'Sources'}
                  {showCitations ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
                </button>
              )}

              {showDiagnosticsDefault && message.timings && (
                <button
                  className={`meta-toggle ${showDiagnostics ? 'active' : ''}`}
                  onClick={() => setShowDiagnostics((v) => !v)}
                >
                  <Zap size={12} />
                  {Math.round(message.timings.total_ms || 0)} ms
                  {showDiagnostics ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
                </button>
              )}

              <div className="feedback-group">
                <button className="fb-btn" onClick={handleCopy} title="Copy response">
                  {copied ? <Check size={13} color="#059669" /> : <Copy size={13} />}
                </button>
                <button
                  className={`fb-btn ${feedback === 'thumbs_up' ? 'active-up' : ''}`}
                  onClick={() => onFeedback(message, 'thumbs_up')}
                  title="Helpful"
                >
                  <ThumbsUp size={13} />
                </button>
                <button
                  className={`fb-btn ${feedback === 'thumbs_down' ? 'active-down' : ''}`}
                  onClick={() => onFeedback(message, 'thumbs_down')}
                  title="Needs review"
                >
                  <ThumbsDown size={13} />
                </button>
              </div>
            </div>

            {showCitations && validCitations.length > 0 && (
              <div className="detail-panel">
                <div className="section-label" style={{ padding: 0 }}>
                  Verified Source Passages
                </div>
                {validCitations.map((c, idx) => (
                  <div className="citation-item" key={idx}>
                    <div className="citation-head">
                      <span className="citation-file">
                        [{c.department?.toUpperCase()}] {c.filename}
                      </span>
                      <span className="score-pill">
                        {(c.rerank_score ?? 0).toFixed(4)}
                      </span>
                    </div>
                    {c.preview && (
                      <div className="citation-preview">“{c.preview}...”</div>
                    )}
                  </div>
                ))}
              </div>
            )}

            {showDiagnostics && message.timings && (
              <div className="detail-panel">
                <div className="section-label" style={{ padding: 0 }}>
                  Pipeline Latency Diagnostics
                </div>
                <div className="metrics-grid">
                  <div className="metric-box">
                    <div className="metric-label">Contextualize</div>
                    <div className="metric-value">
                      {Math.round(message.timings.contextualization_ms || 0)} ms
                    </div>
                  </div>
                  <div className="metric-box">
                    <div className="metric-label">Retrieval</div>
                    <div className="metric-value">
                      {Math.round(message.timings.retrieval_ms || 0)} ms
                    </div>
                  </div>
                  <div className="metric-box">
                    <div className="metric-label">Rerank</div>
                    <div className="metric-value">
                      {Math.round(message.timings.reranking_ms || 0)} ms
                    </div>
                  </div>
                  <div className="metric-box">
                    <div className="metric-label">Generation</div>
                    <div className="metric-value">
                      {Math.round(message.timings.generation_ms || 0)} ms
                    </div>
                  </div>
                  <div className="metric-box">
                    <div className="metric-label">Total</div>
                    <div className="metric-value">
                      {Math.round(message.timings.total_ms || 0)} ms
                    </div>
                  </div>
                </div>
                {message.standalone_query && (
                  <div style={{ fontSize: 11.5, color: 'var(--text-muted)' }}>
                    <strong>Standalone Query:</strong> “{message.standalone_query}”
                  </div>
                )}
              </div>
            )}
          </>
        )}
      </div>

      {isUser && (
        <div className="msg-avatar user">
          <User size={16} />
        </div>
      )}
    </div>
  );
}
