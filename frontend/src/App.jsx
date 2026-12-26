import React, { useState, useEffect, useRef, useMemo } from 'react';
import {
  Shield,
  Plus,
  Trash2,
  Send,
  Square,
  Download,
  Upload,
  FolderOpen,
  Sun,
  Moon,
  Menu,
  X,
  ArrowRight,
  Lock,
  Check,
} from 'lucide-react';
import { ROLE_META, SAMPLE_QUERIES, DEPT_OPTIONS } from './constants';
import { fetchHealth, fetchRoles, streamChat, submitFeedback } from './api';
import MessageBubble from './components/MessageBubble';
import UploadModal from './components/UploadModal';
import DocumentsModal from './components/DocumentsModal';

const STORAGE_KEY = 'dms_internal_docs_sessions_v4';
const THEME_KEY = 'dms_internal_docs_theme_v4';

function makeThread(title = 'New chat') {
  return {
    id: `t_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
    title,
    messages: [],
  };
}

function loadSessions() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed) && parsed.length > 0) return parsed;
    }
  } catch (_) {
    // ignore
  }
  return [makeThread('New chat')];
}

export default function App() {
  const [sessions, setSessions] = useState(loadSessions);
  const [activeId, setActiveId] = useState(() => loadSessions()[0].id);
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
  const [showTimings, setShowTimings] = useState(true);
  const [theme, setTheme] = useState(() => localStorage.getItem(THEME_KEY) || 'light');
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [showUpload, setShowUpload] = useState(false);
  const [showDocs, setShowDocs] = useState(false);
  const [feedbackMap, setFeedbackMap] = useState({});
  const [toast, setToast] = useState('');

  const abortRef = useRef(null);
  const bottomRef = useRef(null);
  const inputRef = useRef(null);

  const activeSession = useMemo(
    () => sessions.find((s) => s.id === activeId) || sessions[0],
    [sessions, activeId]
  );

  const roleInfo = ROLE_META[role] || ROLE_META.all_employees;
  const allowedTiers = rolesMatrix[role] || ['public'];
  const isAdmin = role === 'admin';

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem(THEME_KEY, theme);
  }, [theme]);

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(sessions));
    } catch (_) {
      // ignore
    }
  }, [sessions]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [activeSession?.messages?.length, isStreaming]);

  // Ctrl+K / Cmd+K focuses the prompt input
  useEffect(() => {
    const onKey = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        inputRef.current?.focus();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const refreshStatus = async () => {
    try {
      const [h, r] = await Promise.all([fetchHealth(), fetchRoles()]);
      setHealth({ online: true, docs: h.vector_corpus_documents || 0 });
      if (r.roles) setRolesMatrix(r.roles);
    } catch (_) {
      setHealth({ online: false, docs: 0 });
    }
  };

  useEffect(() => {
    refreshStatus();
    const timer = setInterval(refreshStatus, 30000);
    return () => clearInterval(timer);
  }, []);

  const notify = (msg) => {
    setToast(msg);
    setTimeout(() => setToast(''), 2200);
  };

  const handleNewChat = () => {
    const t = makeThread('New chat');
    setSessions((prev) => [t, ...prev]);
    setActiveId(t.id);
    setSidebarOpen(false);
    setTimeout(() => inputRef.current?.focus(), 50);
  };

  const handleDelete = (id, e) => {
    e.stopPropagation();
    if (sessions.length <= 1) return;
    const next = sessions.filter((s) => s.id !== id);
    setSessions(next);
    if (activeId === id) setActiveId(next[0].id);
  };

  const patchSession = (id, fn) => {
    setSessions((prev) => prev.map((s) => (s.id === id ? fn(s) : s)));
  };

  const handleSend = async (override) => {
    const query = (override ?? input).trim();
    if (!query || isStreaming || !activeSession) return;

    const sid = activeSession.id;
    const userMsg = { id: `u_${Date.now()}`, role: 'user', content: query };
    const asstId = `a_${Date.now() + 1}`;
    const asstMsg = {
      id: asstId,
      role: 'assistant',
      content: '',
      citations: [],
      timings: null,
      standalone_query: '',
      streaming: true,
    };

    const history = activeSession.messages
      .filter((m) => !m.isError && (m.role === 'user' || m.role === 'assistant'))
      .map((m) => ({ role: m.role, content: m.content }));

    patchSession(sid, (s) => ({
      ...s,
      title:
        s.messages.length === 0
          ? query.length > 36
            ? `${query.slice(0, 36)}...`
            : query
          : s.title,
      messages: [...s.messages, userMsg, asstMsg],
    }));

    setInput('');
    if (inputRef.current) inputRef.current.style.height = 'auto';
    setIsStreaming(true);

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      await streamChat({
        query,
        role,
        chatHistory: history,
        signal: controller.signal,
        onMetadata: (evt) => {
          patchSession(sid, (s) => ({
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
          patchSession(sid, (s) => ({
            ...s,
            messages: s.messages.map((m) =>
              m.id === asstId ? { ...m, content: m.content + token } : m
            ),
          }));
        },
        onDone: (evt) => {
          patchSession(sid, (s) => ({
            ...s,
            messages: s.messages.map((m) =>
              m.id === asstId ? { ...m, timings: evt.timings || null, streaming: false } : m
            ),
          }));
        },
      });
    } catch (err) {
      patchSession(sid, (s) => ({
        ...s,
        messages: s.messages.map((m) =>
          m.id === asstId
            ? err.name === 'AbortError'
              ? { ...m, streaming: false, content: m.content || 'Stopped.' }
              : { ...m, streaming: false, isError: true, content: `Request failed: ${err.message}` }
            : m
        ),
      }));
    } finally {
      setIsStreaming(false);
      abortRef.current = null;
      patchSession(sid, (s) => ({
        ...s,
        messages: s.messages.map((m) => (m.id === asstId ? { ...m, streaming: false } : m)),
      }));
    }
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
      notify(rating === 'thumbs_up' ? 'Marked helpful' : 'Saved for review');
    } catch (_) {
      notify('Could not save feedback');
    }
  };

  const handleExport = (fmt) => {
    const msgs = activeSession?.messages || [];
    if (!msgs.length) return;
    const stamp = new Date().toISOString().slice(0, 10);
    const content =
      fmt === 'md'
        ? [
            `# DMS Solutions — ${activeSession.title}`,
            `Role: ${role}`,
            '',
            ...msgs.map((m) => `**${m.role === 'user' ? 'You' : 'Assistant'}:**\n\n${m.content}\n`),
          ].join('\n')
        : JSON.stringify({ role, title: activeSession.title, messages: msgs }, null, 2);

    const blob = new Blob([content], {
      type: fmt === 'md' ? 'text/markdown' : 'application/json',
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `dms_chat_${stamp}.${fmt}`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const prompts = SAMPLE_QUERIES[role] || SAMPLE_QUERIES.all_employees;

  return (
    <div className="app-shell">
      {sidebarOpen && <div className="sidebar-scrim" onClick={() => setSidebarOpen(false)} />}

      <aside className={`sidebar ${sidebarOpen ? 'open' : ''}`}>
        <div className="sidebar-top">
          <div className="brand">
            <div className="brand-mark">
              <Shield size={14} />
            </div>
            <span className="brand-name">DMS Internal Docs</span>
          </div>
          <button
            className="btn btn-ghost btn-icon mobile-only"
            onClick={() => setSidebarOpen(false)}
          >
            <X size={16} />
          </button>
        </div>

        <div className="sidebar-body">
          <div className="nav-group">
            <div className="nav-label">Role</div>
            <select
              className="role-select"
              value={role}
              onChange={(e) => {
                setRole(e.target.value);
                notify(`Switched to ${ROLE_META[e.target.value]?.label || e.target.value}`);
              }}
            >
              {Object.entries(ROLE_META).map(([k, v]) => (
                <option key={k} value={k}>
                  {v.label}
                </option>
              ))}
            </select>
          </div>

          <div className="nav-group">
            <div className="nav-label">Chats</div>
            <button className="nav-btn primary" onClick={handleNewChat}>
              <Plus size={14} />
              New chat
            </button>
            {sessions.map((s) => (
              <div
                key={s.id}
                className={`thread-row ${s.id === activeId ? 'active' : ''}`}
                onClick={() => {
                  setActiveId(s.id);
                  setSidebarOpen(false);
                }}
              >
                <span className="thread-name">{s.title}</span>
                {sessions.length > 1 && (
                  <button
                    className="icon-btn-sm"
                    onClick={(e) => handleDelete(s.id, e)}
                    title="Delete chat"
                  >
                    <Trash2 size={13} />
                  </button>
                )}
              </div>
            ))}
          </div>

          <div className="nav-group">
            <div className="nav-label">Library</div>
            <button className="nav-btn" onClick={() => setShowDocs(true)}>
              <FolderOpen size={14} />
              Browse accessible docs
            </button>
            {isAdmin && (
              <button className="nav-btn" onClick={() => setShowUpload(true)}>
                <Upload size={14} />
                Upload document
              </button>
            )}
            <button
              className="nav-btn"
              disabled={!activeSession?.messages?.length}
              onClick={() => handleExport('md')}
            >
              <Download size={14} />
              Export Markdown
            </button>
            <button
              className="nav-btn"
              disabled={!activeSession?.messages?.length}
              onClick={() => handleExport('json')}
            >
              <Download size={14} />
              Export JSON
            </button>
          </div>
        </div>

        <div className="sidebar-foot">
          <span className="status-line">
            <span className={`dot ${health.online ? 'on' : 'off'}`} />
            {health.online ? `${health.docs} chunks` : 'offline'}
          </span>
          <button
            className="btn btn-ghost"
            style={{ padding: '4px 6px', fontSize: 11.5 }}
            onClick={() => setShowTimings((v) => !v)}
          >
            Timings {showTimings ? 'on' : 'off'}
          </button>
        </div>
      </aside>

      <main className="main">
        <header className="topbar">
          <div className="topbar-left">
            <button
              className="btn btn-ghost btn-icon mobile-only"
              onClick={() => setSidebarOpen(true)}
            >
              <Menu size={17} />
            </button>
            <span className="topbar-title">{activeSession?.title}</span>
          </div>

          <div className="topbar-right">
            <span className="role-tag">
              <Lock size={11} />
              {roleInfo.label}
            </span>
            <button
              className="btn btn-ghost btn-icon"
              onClick={() => setTheme((t) => (t === 'light' ? 'dark' : 'light'))}
              title="Toggle light/dark mode"
            >
              {theme === 'light' ? <Moon size={15} /> : <Sun size={15} />}
            </button>
          </div>
        </header>

        <div className="feed">
          <div className="feed-inner">
            {activeSession?.messages?.length === 0 ? (
              <div className="empty">
                <h1>Search internal docs</h1>
                <p className="empty-sub">
                  Signed in as <strong>{roleInfo.label}</strong>. Answers are pulled only from
                  documents your role can read, with links back to each source file.
                </p>

                <div className="access-row">
                  <span className="access-label">Folders:</span>
                  {DEPT_OPTIONS.map((dept) => {
                    const ok = isAdmin || allowedTiers.includes(dept);
                    return (
                      <span key={dept} className={`folder-chip ${ok ? 'ok' : ''}`}>
                        {ok ? <Check size={10} /> : <Lock size={10} />}
                        {dept}
                      </span>
                    );
                  })}
                </div>

                <div className="prompt-heading">Try a question</div>
                <div className="prompt-list">
                  {prompts.map((q) => (
                    <button
                      key={q}
                      type="button"
                      className="prompt-item"
                      onClick={() => handleSend(q)}
                    >
                      <span>{q}</span>
                      <ArrowRight size={14} style={{ flexShrink: 0, color: 'var(--text-muted)' }} />
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              activeSession.messages.map((msg) => (
                <MessageBubble
                  key={msg.id}
                  message={msg}
                  isStreaming={Boolean(msg.streaming)}
                  showDiagnosticsDefault={showTimings}
                  feedback={feedbackMap[msg.id]}
                  onFeedback={handleFeedback}
                />
              ))
            )}
            <div ref={bottomRef} />
          </div>
        </div>

        <div className="composer-area">
          <div className="composer-box">
            <textarea
              ref={inputRef}
              rows={1}
              value={input}
              placeholder={`Ask about ${allowedTiers.join(', ')} docs...`}
              onChange={(e) => {
                setInput(e.target.value);
                e.target.style.height = 'auto';
                e.target.style.height = `${Math.min(e.target.scrollHeight, 140)}px`;
              }}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault();
                  handleSend();
                }
              }}
              disabled={isStreaming}
            />
            {isStreaming ? (
              <button
                className="btn btn-secondary btn-icon"
                onClick={() => abortRef.current?.abort()}
                title="Stop"
              >
                <Square size={12} fill="currentColor" />
              </button>
            ) : (
              <button
                className="btn btn-primary btn-icon"
                onClick={() => handleSend()}
                disabled={!input.trim()}
                title="Send"
              >
                <Send size={14} />
              </button>
            )}
          </div>
          <div className="composer-meta">
            <span>Enter to send · Shift+Enter for newline · Ctrl+K to focus</span>
            <span>Access filtered before generation</span>
          </div>
        </div>
      </main>

      {showUpload && (
        <UploadModal
          role={role}
          onClose={() => setShowUpload(false)}
          onUploaded={() => {
            refreshStatus();
            notify('Document indexed');
          }}
        />
      )}

      {showDocs && <DocumentsModal role={role} onClose={() => setShowDocs(false)} />}

      {toast && <div className="toast">{toast}</div>}
    </div>
  );
}
