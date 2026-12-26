import React, { useState, useEffect, useRef, useMemo } from 'react';
import {
  Shield,
  Plus,
  Trash2,
  MessageSquare,
  Send,
  Square,
  Download,
  UploadCloud,
  FolderLock,
  Sun,
  Moon,
  Menu,
  X,
  ArrowRight,
  Lock,
  Zap,
} from 'lucide-react';
import { ROLE_META, SAMPLE_QUERIES } from './constants';
import { fetchHealth, fetchRoles, streamChat, submitFeedback } from './api';
import MessageBubble from './components/MessageBubble';
import UploadModal from './components/UploadModal';
import DocumentsModal from './components/DocumentsModal';

const STORAGE_KEY = 'dms_rbac_chat_sessions_v1';
const THEME_KEY = 'dms_rbac_theme_v1';

function createThread(name = 'New Conversation') {
  return {
    id: `thread_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
    title: name,
    messages: [],
    createdAt: new Date().toISOString(),
  };
}

function loadInitialSessions() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed) && parsed.length > 0) return parsed;
    }
  } catch (_) {
    // ignore storage errors
  }
  return [createThread('General Thread')];
}

export default function App() {
  const [sessions, setSessions] = useState(loadInitialSessions);
  const [activeId, setActiveId] = useState(() => loadInitialSessions()[0].id);
  const [role, setRole] = useState('all_employees');
  const [rolesMatrix, setRolesMatrix] = useState({
    all_employees: ['public'],
    engineering: ['public', 'engineering'],
    hr: ['public', 'hr'],
    finance: ['public', 'finance'],
    management: ['public', 'engineering', 'hr', 'finance', 'management'],
    admin: ['public', 'engineering', 'hr', 'finance', 'management'],
  });
  const [health, setHealth] = useState({ online: false, docs: 0 });
  const [input, setInput] = useState('');
  const [isStreaming, setIsStreaming] = useState(false);
  const [showDiagnostics, setShowDiagnostics] = useState(true);
  const [theme, setTheme] = useState(() => localStorage.getItem(THEME_KEY) || 'light');
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [showUploadModal, setShowUploadModal] = useState(false);
  const [showDocsModal, setShowDocsModal] = useState(false);
  const [feedbackMap, setFeedbackMap] = useState({});
  const [toast, setToast] = useState('');

  const abortRef = useRef(null);
  const bottomRef = useRef(null);
  const textareaRef = useRef(null);

  const activeSession = useMemo(
    () => sessions.find((s) => s.id === activeId) || sessions[0],
    [sessions, activeId]
  );

  // Sync theme
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem(THEME_KEY, theme);
  }, [theme]);

  // Persist sessions
  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(sessions));
    } catch (_) {
      // ignore quota errors
    }
  }, [sessions]);

  // Auto-scroll on new messages
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [activeSession?.messages?.length, isStreaming]);

  // Initial backend health & role matrix load
  const refreshBackendStatus = async () => {
    try {
      const [h, r] = await Promise.all([fetchHealth(), fetchRoles()]);
      setHealth({ online: true, docs: h.vector_corpus_documents || 0 });
      if (r.roles) setRolesMatrix(r.roles);
    } catch (_) {
      setHealth({ online: false, docs: 0 });
    }
  };

  useEffect(() => {
    refreshBackendStatus();
    const timer = setInterval(refreshBackendStatus, 30000);
    return () => clearInterval(timer);
  }, []);

  const showToast = (msg) => {
    setToast(msg);
    setTimeout(() => setToast(''), 2600);
  };

  const roleInfo = ROLE_META[role] || ROLE_META.all_employees;
  const allowedTiers = rolesMatrix[role] || ['public'];
  const isAdmin = role === 'admin';

  const handleNewChat = () => {
    const t = createThread(`Thread ${sessions.length + 1}`);
    setSessions((prev) => [t, ...prev]);
    setActiveId(t.id);
    setSidebarOpen(false);
  };

  const handleDeleteChat = (id, e) => {
    e.stopPropagation();
    if (sessions.length <= 1) return;
    const remaining = sessions.filter((s) => s.id !== id);
    setSessions(remaining);
    if (activeId === id) setActiveId(remaining[0].id);
  };

  const updateSessionMessages = (sessionId, updater) => {
    setSessions((prev) =>
      prev.map((s) => (s.id === sessionId ? updater(s) : s))
    );
  };

  const handleSend = async (overrideText) => {
    const query = (overrideText ?? input).trim();
    if (!query || isStreaming || !activeSession) return;

    const sessionId = activeSession.id;
    const userMsg = {
      id: `usr_${Date.now()}`,
      role: 'user',
      content: query,
    };
    const asstId = `asst_${Date.now() + 1}`;
    const asstMsg = {
      id: asstId,
      role: 'assistant',
      content: '',
      citations: [],
      timings: null,
      standalone_query: '',
      streaming: true,
    };

    const historyForApi = activeSession.messages
      .filter((m) => !m.isError && (m.role === 'user' || m.role === 'assistant'))
      .map((m) => ({ role: m.role, content: m.content }));

    updateSessionMessages(sessionId, (s) => ({
      ...s,
      title:
        s.messages.length === 0
          ? query.length > 32
            ? `${query.slice(0, 32)}...`
            : query
          : s.title,
      messages: [...s.messages, userMsg, asstMsg],
    }));

    setInput('');
    if (textareaRef.current) textareaRef.current.style.height = 'auto';
    setIsStreaming(true);

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      await streamChat({
        query,
        role,
        chatHistory: historyForApi,
        signal: controller.signal,
        onMetadata: (evt) => {
          updateSessionMessages(sessionId, (s) => ({
            ...s,
            messages: s.messages.map((m) =>
              m.id === asstId
                ? {
                    ...m,
                    standalone_query: evt.standalone_query || '',
                    citations: evt.citations || [],
                  }
                : m
            ),
          }));
        },
        onToken: (token) => {
          updateSessionMessages(sessionId, (s) => ({
            ...s,
            messages: s.messages.map((m) =>
              m.id === asstId ? { ...m, content: m.content + token } : m
            ),
          }));
        },
        onDone: (evt) => {
          updateSessionMessages(sessionId, (s) => ({
            ...s,
            messages: s.messages.map((m) =>
              m.id === asstId
                ? { ...m, timings: evt.timings || null, streaming: false }
                : m
            ),
          }));
        },
      });
    } catch (err) {
      if (err.name === 'AbortError') {
        updateSessionMessages(sessionId, (s) => ({
          ...s,
          messages: s.messages.map((m) =>
            m.id === asstId
              ? { ...m, streaming: false, content: m.content || '*(Generation stopped)*' }
              : m
          ),
        }));
      } else {
        updateSessionMessages(sessionId, (s) => ({
          ...s,
          messages: s.messages.map((m) =>
            m.id === asstId
              ? {
                  ...m,
                  streaming: false,
                  isError: true,
                  content: `Unable to reach the knowledge API: ${err.message}`,
                }
              : m
          ),
        }));
      }
    } finally {
      setIsStreaming(false);
      abortRef.current = null;
      updateSessionMessages(sessionId, (s) => ({
        ...s,
        messages: s.messages.map((m) =>
          m.id === asstId ? { ...m, streaming: false } : m
        ),
      }));
    }
  };

  const handleStop = () => {
    abortRef.current?.abort();
  };

  const handleFeedback = async (msg, rating) => {
    setFeedbackMap((prev) => ({ ...prev, [msg.id]: rating }));
    const idx = activeSession.messages.findIndex((m) => m.id === msg.id);
    const prevUser = idx > 0 ? activeSession.messages[idx - 1]?.content || '' : '';
    try {
      await submitFeedback({
        messageId: msg.id,
        rating,
        query: prevUser,
        answer: msg.content,
        role,
        citations: msg.citations || [],
        timings: msg.timings || {},
      });
      showToast(
        rating === 'thumbs_up'
          ? 'Feedback logged as helpful'
          : 'Feedback logged for RAG review'
      );
    } catch (_) {
      showToast('Could not save feedback to backend');
    }
  };

  const handleExport = (format) => {
    const msgs = activeSession?.messages || [];
    if (!msgs.length) return;
    let content = '';
    let mime = 'text/plain';
    const stamp = new Date().toISOString().slice(0, 19).replace(/[:T]/g, '-');
    let filename = `dms_chat_${stamp}.${format}`;

    if (format === 'md') {
      mime = 'text/markdown';
      const lines = [
        `# DMS Solutions — Internal Knowledge Transcript`,
        `**Role:** \`${role.toUpperCase()}\``,
        `**Thread:** ${activeSession.title}`,
        `**Exported:** ${new Date().toLocaleString()}`,
        `\n---\n`,
      ];
      msgs.forEach((m, i) => {
        lines.push(`### ${i + 1}. ${m.role === 'user' ? 'User' : 'Assistant'}`);
        lines.push(`${m.content}\n`);
        if (m.citations?.length) {
          lines.push(`**Sources:**`);
          m.citations.forEach((c) => {
            lines.push(`- [${c.department?.toUpperCase()}] \`${c.filename}\` (${(c.rerank_score ?? 0).toFixed(4)})`);
          });
          lines.push('');
        }
      });
      content = lines.join('\n');
    } else {
      mime = 'application/json';
      content = JSON.stringify(
        {
          system: 'DMS Solutions Enterprise RBAC Knowledge Assistant',
          role,
          thread: activeSession.title,
          exported_at: new Date().toISOString(),
          messages: msgs,
        },
        null,
        2
      );
    }

    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const samples = SAMPLE_QUERIES[role] || SAMPLE_QUERIES.all_employees;

  return (
    <div className="app-shell">
      {sidebarOpen && (
        <div className="sidebar-scrim" onClick={() => setSidebarOpen(false)} />
      )}

      {/* Sidebar */}
      <aside className={`sidebar ${sidebarOpen ? 'open' : ''}`}>
        <div className="sidebar-header">
          <div className="brand">
            <div className="brand-icon">
              <Shield size={18} />
            </div>
            <div>
              <div className="brand-title">DMS Knowledge</div>
              <div className="brand-subtitle">RBAC Enterprise RAG</div>
            </div>
          </div>
          <button
            className="btn btn-ghost btn-icon mobile-menu-btn"
            onClick={() => setSidebarOpen(false)}
          >
            <X size={18} />
          </button>
        </div>

        <div className="sidebar-scroll">
          {/* Role Control */}
          <div className="sidebar-section">
            <div className="section-label">
              <span>Access Control Role</span>
              <Lock size={11} />
            </div>
            <select
              className="role-select"
              value={role}
              onChange={(e) => {
                setRole(e.target.value);
                showToast(`Switched role to ${e.target.value.toUpperCase()}`);
              }}
            >
              {Object.entries(ROLE_META).map(([key, meta]) => (
                <option key={key} value={key}>
                  {meta.label}
                </option>
              ))}
            </select>
            <div className="tier-chips">
              {allowedTiers.map((t) => (
                <span className="tier-chip" key={t}>
                  {t}
                </span>
              ))}
            </div>
          </div>

          {/* Threads */}
          <div className="sidebar-section">
            <div className="section-label">
              <span>Conversations</span>
              <span style={{ fontFamily: 'var(--font-mono)' }}>{sessions.length}</span>
            </div>
            <button className="btn btn-primary" onClick={handleNewChat} style={{ width: '100%' }}>
              <Plus size={15} />
              New Chat
            </button>
            <div className="thread-list">
              {sessions.map((s) => (
                <div
                  key={s.id}
                  className={`thread-item ${s.id === activeId ? 'active' : ''}`}
                  onClick={() => {
                    setActiveId(s.id);
                    setSidebarOpen(false);
                  }}
                >
                  <div className="thread-title">
                    <MessageSquare size={14} style={{ flexShrink: 0, opacity: 0.7 }} />
                    <span style={{ overflow: 'hidden', textOverflow: 'ellipsis' }}>
                      {s.title}
                    </span>
                  </div>
                  {sessions.length > 1 && (
                    <button
                      className="thread-delete"
                      onClick={(e) => handleDeleteChat(s.id, e)}
                      title="Delete thread"
                    >
                      <Trash2 size={13} />
                    </button>
                  )}
                </div>
              ))}
            </div>
          </div>

          {/* Knowledge Base & Admin */}
          <div className="sidebar-section">
            <div className="section-label">Knowledge Base</div>
            <button
              className="btn btn-secondary"
              style={{ width: '100%', justifyContent: 'flex-start' }}
              onClick={() => setShowDocsModal(true)}
            >
              <FolderLock size={15} />
              Authorized Documents
            </button>
            {isAdmin && (
              <button
                className="btn btn-secondary"
                style={{ width: '100%', justifyContent: 'flex-start' }}
                onClick={() => setShowUploadModal(true)}
              >
                <UploadCloud size={15} color="#2563eb" />
                Upload Document (Admin)
              </button>
            )}
          </div>

          {/* Export */}
          <div className="sidebar-section">
            <div className="section-label">Export Transcript</div>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 6 }}>
              <button
                className="btn btn-secondary"
                disabled={!activeSession?.messages?.length}
                onClick={() => handleExport('md')}
              >
                <Download size={13} />
                .MD
              </button>
              <button
                className="btn btn-secondary"
                disabled={!activeSession?.messages?.length}
                onClick={() => handleExport('json')}
              >
                <Download size={13} />
                .JSON
              </button>
            </div>
          </div>
        </div>

        <div className="sidebar-footer">
          <button
            className={`btn btn-secondary`}
            style={{ width: '100%', justifyContent: 'space-between', fontSize: 12 }}
            onClick={() => setShowDiagnostics((v) => !v)}
          >
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
              <Zap size={13} />
              Latency Diagnostics
            </span>
            <span
              style={{
                fontWeight: 700,
                color: showDiagnostics ? 'var(--success)' : 'var(--text-muted)',
              }}
            >
              {showDiagnostics ? 'ON' : 'OFF'}
            </span>
          </button>

          <div className="status-pill">
            <span className={`status-dot ${health.online ? 'online' : 'offline'}`} />
            <span>
              {health.online
                ? `API Online • ${health.docs} indexed chunks`
                : 'API Offline — Start FastAPI'}
            </span>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <button
              className="btn btn-ghost btn-icon mobile-menu-btn"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open menu"
            >
              <Menu size={19} />
            </button>
            <div className="topbar-title">{activeSession?.title || 'Internal Knowledge Assistant'}</div>
          </div>

          <div className="topbar-right">
            <span
              className="role-badge"
              style={{
                color: roleInfo.color,
                background: theme === 'dark' ? 'rgba(255,255,255,0.06)' : roleInfo.bg,
                borderColor: theme === 'dark' ? 'rgba(255,255,255,0.14)' : roleInfo.border,
              }}
            >
              <Shield size={11} />
              {roleInfo.label}
            </span>
            <button
              className="btn btn-ghost btn-icon"
              onClick={() => setTheme((t) => (t === 'light' ? 'dark' : 'light'))}
              title="Toggle theme"
            >
              {theme === 'light' ? <Moon size={17} /> : <Sun size={17} />}
            </button>
          </div>
        </header>

        <div className="chat-scroll">
          <div className="chat-container">
            {activeSession?.messages?.length === 0 ? (
              <div className="welcome">
                <div className="welcome-shield">
                  <Shield size={28} />
                </div>
                <h1>Enterprise Knowledge Assistant</h1>
                <p>
                  Strict <strong>Role-Based Access Control</strong> enforced at both dense vector and
                  BM25 retrieval layers before LLM generation. Currently viewing as{' '}
                  <strong>{roleInfo.label}</strong> ({roleInfo.description}).
                </p>

                <div className="sample-grid">
                  {samples.map((q) => (
                    <div
                      key={q}
                      className="sample-card"
                      onClick={() => handleSend(q)}
                    >
                      <div className="sample-card-text">{q}</div>
                      <div className="sample-card-hint">
                        Ask question <ArrowRight size={13} />
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              activeSession.messages.map((msg) => (
                <MessageBubble
                  key={msg.id}
                  message={msg}
                  isStreaming={Boolean(msg.streaming)}
                  showDiagnosticsDefault={showDiagnostics}
                  feedback={feedbackMap[msg.id]}
                  onFeedback={handleFeedback}
                />
              ))
            )}
            <div ref={bottomRef} />
          </div>
        </div>

        <div className="composer-wrap">
          <div className="composer">
            <textarea
              ref={textareaRef}
              rows={1}
              value={input}
              placeholder={`Ask a question as ${roleInfo.label}...`}
              onChange={(e) => {
                setInput(e.target.value);
                e.target.style.height = 'auto';
                e.target.style.height = `${Math.min(e.target.scrollHeight, 140)}px`;
              }}
              onKeyDown={handleKeyDown}
              disabled={isStreaming}
            />
            {isStreaming ? (
              <button
                className="btn btn-secondary btn-icon"
                onClick={handleStop}
                title="Stop streaming"
              >
                <Square size={14} fill="currentColor" />
              </button>
            ) : (
              <button
                className="btn btn-primary btn-icon"
                onClick={() => handleSend()}
                disabled={!input.trim()}
                title="Send message"
              >
                <Send size={15} />
              </button>
            )}
          </div>
          <div className="composer-hint">
            <span>Enter to send • Shift + Enter for newline</span>
            <span>Hybrid BM25 + Gemini Dense + FlashRank Reranker</span>
          </div>
        </div>
      </main>

      {showUploadModal && (
        <UploadModal
          role={role}
          onClose={() => setShowUploadModal(false)}
          onUploaded={() => {
            refreshBackendStatus();
            showToast('Document indexed & corpus reloaded');
          }}
        />
      )}

      {showDocsModal && (
        <DocumentsModal role={role} onClose={() => setShowDocsModal(false)} />
      )}

      {toast && (
        <div
          style={{
            position: 'fixed',
            bottom: 84,
            right: 24,
            background: '#0f172a',
            color: '#f8fafc',
            padding: '10px 14px',
            borderRadius: 10,
            fontSize: 12.5,
            fontWeight: 500,
            boxShadow: 'var(--shadow-lg)',
            zIndex: 120,
          }}
        >
          {toast}
        </div>
      )}
    </div>
  );
}
