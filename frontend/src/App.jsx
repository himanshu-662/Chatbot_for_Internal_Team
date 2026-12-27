import React, { useState, useEffect, useRef, useMemo } from 'react';
import {
  Shield,
  Plus,
  Trash2,
  Send,
  Square,
  Download,
  FolderOpen,
  Sun,
  Moon,
  Menu,
  X,
  ArrowRight,
  Lock,
  Check,
  Search,
  Pencil,
  LogOut,
  Settings,
  Youtube,
} from 'lucide-react';
import { ROLE_META, SAMPLE_QUERIES, DEPT_OPTIONS } from './constants';
import {
  getToken,
  clearToken,
  fetchMe,
  fetchHealth,
  fetchRoles,
  listSessions,
  createSession,
  renameSession,
  deleteSession,
  fetchSessionMessages,
  streamChat,
  submitFeedback,
} from './api';
import AuthScreen from './components/AuthScreen';
import MessageBubble from './components/MessageBubble';
import DocumentsModal from './components/DocumentsModal';
import AdminConsoleModal from './components/AdminConsoleModal';
import HomeView from './components/HomeView';
import YouTubeSection from './components/YouTubeSection';

const THEME_KEY = 'dms_internal_docs_theme_v4';

function getInitials(name = 'U') {
  return name
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() || '')
    .join('');
}

export default function App() {
  const [authReady, setAuthReady] = useState(false);
  const [user, setUser] = useState(null);
  const [simulatedRole, setSimulatedRole] = useState(null);

  const [sessions, setSessions] = useState([]);
  const [activeId, setActiveId] = useState('');
  const [messages, setMessages] = useState([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [editingId, setEditingId] = useState('');
  const [editingTitle, setEditingTitle] = useState('');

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
  const [showDocs, setShowDocs] = useState(false);
  const [showAdmin, setShowAdmin] = useState(false);
  const [activeView, setActiveView] = useState('chat'); // 'chat' | 'youtube'
  const [feedbackMap, setFeedbackMap] = useState({});
  const [toast, setToast] = useState('');

  const abortRef = useRef(null);
  const bottomRef = useRef(null);
  const inputRef = useRef(null);

  const isActualAdmin = user?.role === 'admin';
  const effectiveRole = (isActualAdmin && simulatedRole) || user?.role || 'all_employees';
  const roleInfo = ROLE_META[effectiveRole] || ROLE_META.all_employees;
  const allowedTiers = rolesMatrix[effectiveRole] || ['public'];
  const activeSession = useMemo(
    () => sessions.find((s) => s.id === activeId) || null,
    [sessions, activeId]
  );

  const filteredSessions = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return sessions;
    return sessions.filter((s) => s.title.toLowerCase().includes(q));
  }, [sessions, searchQuery]);

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem(THEME_KEY, theme);
  }, [theme]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages.length, isStreaming]);

  // Global keyboard shortcuts
  useEffect(() => {
    const onKey = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        inputRef.current?.focus();
      } else if ((e.metaKey || e.ctrlKey) && e.shiftKey && e.key.toLowerCase() === 'o') {
        e.preventDefault();
        if (user) handleNewChat();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [user]);

  const notify = (msg) => {
    setToast(msg);
    setTimeout(() => setToast(''), 2300);
  };

  const refreshStatus = async () => {
    try {
      const [h, r] = await Promise.all([fetchHealth(), fetchRoles()]);
      setHealth({ online: true, docs: h.vector_corpus_documents || 0 });
      if (r.roles) setRolesMatrix(r.roles);
    } catch (_) {
      setHealth({ online: false, docs: 0 });
    }
  };

  const loadWorkspace = async () => {
    const sessRes = await listSessions();
    let list = sessRes.sessions || [];
    if (list.length === 0) {
      const created = await createSession('New chat');
      list = [created.session];
    }
    setSessions(list);
    setActiveId(list[0].id);
    const msgRes = await fetchSessionMessages(list[0].id);
    setMessages(msgRes.messages || []);
  };

  // Restore session from stored JWT on initial load
  useEffect(() => {
    (async () => {
      await refreshStatus();
      if (getToken()) {
        try {
          const me = await fetchMe();
          setUser(me.user);
          await loadWorkspace();
        } catch (_) {
          clearToken();
        }
      }
      setAuthReady(true);
    })();
  }, []);

  const handleAuthenticated = async (authedUser) => {
    setUser(authedUser);
    setSimulatedRole(null);
    await loadWorkspace();
    notify(`Signed in as ${authedUser.full_name}`);
  };

  const handleLogout = () => {
    clearToken();
    setUser(null);
    setSimulatedRole(null);
    setSessions([]);
    setActiveId('');
    setMessages([]);
    setActiveView('chat');
    setFeedbackMap({});
  };

  const selectSession = async (id) => {
    if (id === activeId) {
      setSidebarOpen(false);
      return;
    }
    setActiveId(id);
    setActiveView('chat');
    setSidebarOpen(false);
    try {
      const res = await fetchSessionMessages(id);
      setMessages(res.messages || []);
    } catch (_) {
      notify('Could not load messages');
    }
  };

  const handleNewChat = async () => {
    try {
      const res = await createSession('New chat');
      setSessions((prev) => [res.session, ...prev]);
      setActiveId(res.session.id);
      setMessages([]);
      setActiveView('chat');
      setSidebarOpen(false);
      setTimeout(() => inputRef.current?.focus(), 40);
    } catch (_) {
      notify('Could not create chat');
    }
  };

  const handleDelete = async (id, e) => {
    e.stopPropagation();
    try {
      await deleteSession(id);
      const remaining = sessions.filter((s) => s.id !== id);
      if (remaining.length === 0) {
        const res = await createSession('New chat');
        setSessions([res.session]);
        setActiveId(res.session.id);
        setMessages([]);
      } else {
        setSessions(remaining);
        if (activeId === id) {
          setActiveId(remaining[0].id);
          const m = await fetchSessionMessages(remaining[0].id);
          setMessages(m.messages || []);
        }
      }
    } catch (_) {
      notify('Failed to delete chat');
    }
  };

  const commitRename = async (id) => {
    const trimmed = editingTitle.trim();
    setEditingId('');
    if (!trimmed) return;
    try {
      const res = await renameSession(id, trimmed);
      setSessions((prev) => prev.map((s) => (s.id === id ? { ...s, title: res.session.title } : s)));
    } catch (_) {
      notify('Rename failed');
    }
  };

  const handleSend = async (override) => {
    const query = (override ?? input).trim();
    if (!query || isStreaming || !activeId) return;

    const history = messages
      .filter((m) => !m.isError && (m.role === 'user' || m.role === 'assistant'))
      .map((m) => ({ role: m.role, content: m.content }));

    const tempUserId = `u_${Date.now()}`;
    const tempAsstId = `a_${Date.now() + 1}`;
    setMessages((prev) => [
      ...prev,
      { id: tempUserId, role: 'user', content: query },
      {
        id: tempAsstId,
        role: 'assistant',
        content: '',
        citations: [],
        timings: null,
        standalone_query: '',
        streaming: true,
      },
    ]);

    if (activeSession?.title === 'New chat') {
      const nextTitle = query.length > 38 ? `${query.slice(0, 38)}...` : query;
      setSessions((prev) =>
        prev.map((s) => (s.id === activeId ? { ...s, title: nextTitle } : s))
      );
    }

    setInput('');
    if (inputRef.current) inputRef.current.style.height = 'auto';
    setIsStreaming(true);

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      await streamChat({
        query,
        sessionId: activeId,
        role: isActualAdmin ? effectiveRole : null,
        chatHistory: history,
        signal: controller.signal,
        onMetadata: (evt) => {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === tempAsstId
                ? {
                    ...m,
                    standalone_query: evt.standalone_query || '',
                    citations: evt.citations || [],
                  }
                : m
            )
          );
        },
        onToken: (token) => {
          setMessages((prev) =>
            prev.map((m) => (m.id === tempAsstId ? { ...m, content: m.content + token } : m))
          );
        },
        onDone: (evt) => {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === tempAsstId
                ? {
                    ...m,
                    id: evt.assistant_message_id || m.id,
                    timings: evt.timings || null,
                    streaming: false,
                  }
                : m
            )
          );
        },
      });
    } catch (err) {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === tempAsstId
            ? err.name === 'AbortError'
              ? { ...m, streaming: false, content: m.content || 'Stopped.' }
              : { ...m, streaming: false, isError: true, content: `Request failed: ${err.message}` }
            : m
        )
      );
    } finally {
      setIsStreaming(false);
      abortRef.current = null;
      setMessages((prev) => prev.map((m) => (m.streaming ? { ...m, streaming: false } : m)));
    }
  };

  const handleRegenerate = () => {
    const lastUser = [...messages].reverse().find((m) => m.role === 'user');
    if (lastUser) handleSend(lastUser.content);
  };

  const handleFeedback = async (msg, rating) => {
    setFeedbackMap((prev) => ({ ...prev, [msg.id]: rating }));
    const idx = messages.findIndex((m) => m.id === msg.id);
    const prevUser = idx > 0 ? messages[idx - 1]?.content || '' : '';
    try {
      await submitFeedback({
        messageId: msg.id,
        rating,
        query: prevUser,
        answer: msg.content,
        role: effectiveRole,
        citations: msg.citations || [],
        timings: msg.timings || {},
      });
      notify(rating === 'thumbs_up' ? 'Marked helpful' : 'Saved for admin review');
    } catch (_) {
      notify('Could not save feedback');
    }
  };

  const handleExport = (fmt) => {
    if (!messages.length) return;
    const stamp = new Date().toISOString().slice(0, 10);
    const title = activeSession?.title || 'chat';
    const content =
      fmt === 'md'
        ? [
            `# DMS Solutions — ${title}`,
            `User: ${user.email} (${effectiveRole})`,
            '',
            ...messages.map((m) => `**${m.role === 'user' ? 'You' : 'Assistant'}:**\n\n${m.content}\n`),
          ].join('\n')
        : JSON.stringify({ title, role: effectiveRole, user: user.email, messages }, null, 2);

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

  if (!authReady) {
    return (
      <div className="auth-page">
        <div className="muted-sm">Loading workspace...</div>
      </div>
    );
  }

  if (!user) {
    return <AuthScreen onAuthenticated={handleAuthenticated} />;
  }

  const lastAssistantId = [...messages].reverse().find((m) => m.role === 'assistant')?.id;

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
            <button className="nav-btn primary" onClick={handleNewChat}>
              <Plus size={14} />
              New chat
            </button>
            <div className="search-input-wrap">
              <Search size={13} />
              <input
                className="search-input"
                placeholder="Search chats..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
              />
            </div>
          </div>

          <div className="nav-group">
            <div className="nav-label">
              <span>Chats</span>
              <span>{filteredSessions.length}</span>
            </div>
            {filteredSessions.map((s) => (
              <div
                key={s.id}
                className={`thread-row ${s.id === activeId ? 'active' : ''}`}
                onClick={() => selectSession(s.id)}
              >
                {editingId === s.id ? (
                  <input
                    className="rename-input"
                    autoFocus
                    value={editingTitle}
                    onChange={(e) => setEditingTitle(e.target.value)}
                    onClick={(e) => e.stopPropagation()}
                    onBlur={() => commitRename(s.id)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') commitRename(s.id);
                      if (e.key === 'Escape') setEditingId('');
                    }}
                  />
                ) : (
                  <>
                    <span className="thread-name">{s.title}</span>
                    <span className="thread-actions">
                      <button
                        className="icon-btn-sm"
                        title="Rename"
                        onClick={(e) => {
                          e.stopPropagation();
                          setEditingId(s.id);
                          setEditingTitle(s.title);
                        }}
                      >
                        <Pencil size={11} />
                      </button>
                      <button
                        className="icon-btn-sm"
                        title="Delete"
                        onClick={(e) => handleDelete(s.id, e)}
                      >
                        <Trash2 size={12} />
                      </button>
                    </span>
                  </>
                )}
              </div>
            ))}
          </div>

          {isActualAdmin && (
            <div className="nav-group">
              <div className="nav-label">Simulate role (Admin)</div>
              <select
                className="role-select"
                value={effectiveRole}
                onChange={(e) => {
                  setSimulatedRole(e.target.value);
                  notify(`Viewing as ${ROLE_META[e.target.value]?.label}`);
                }}
              >
                {Object.entries(ROLE_META).map(([k, v]) => (
                  <option key={k} value={k}>
                    {v.label}
                  </option>
                ))}
              </select>
            </div>
          )}

          <div className="nav-group">
            <div className="nav-label">Tools</div>
            <button className="nav-btn" onClick={() => setShowDocs(true)}>
              <FolderOpen size={14} />
              Accessible documents
            </button>
            <button
              className={`nav-btn ${activeView === 'youtube' ? 'primary' : ''}`}
              onClick={() => {
                setActiveView('youtube');
                setSidebarOpen(false);
              }}
            >
              <Youtube size={14} />
              YouTube &amp; Edu Tech
            </button>
            {isActualAdmin && (
              <button className="nav-btn" onClick={() => setShowAdmin(true)}>
                <Settings size={14} />
                Admin console
              </button>
            )}
            <button className="nav-btn" disabled={!messages.length} onClick={() => handleExport('md')}>
              <Download size={14} />
              Export Markdown
            </button>
            <button className="nav-btn" disabled={!messages.length} onClick={() => handleExport('json')}>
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

        <div className="profile-card">
          <div className="profile-info">
            <div className="avatar-circle">{getInitials(user.full_name)}</div>
            <div style={{ minWidth: 0 }}>
              <div className="profile-name">{user.full_name}</div>
              <div className="profile-email">{user.email}</div>
            </div>
          </div>
          <button className="btn btn-ghost btn-icon" onClick={handleLogout} title="Sign out">
            <LogOut size={15} />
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
            <span className="topbar-title">
              {activeView === 'youtube'
                ? 'DMS AI Edu Tech — Live YouTube'
                : activeSession?.title || 'Internal Docs'}
            </span>
          </div>

          <div className="topbar-right">
            <span className="role-tag">
              <Lock size={11} />
              {roleInfo.label}
              {isActualAdmin && simulatedRole && simulatedRole !== 'admin' ? ' (preview)' : ''}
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
            {activeView === 'youtube' ? (
              <div className="home">
                <div className="home-section-head">
                  <button
                    type="button"
                    className="link-btn"
                    onClick={() => setActiveView('chat')}
                  >
                    ← Back to workspace
                  </button>
                </div>
                <YouTubeSection limit={12} />
              </div>
            ) : messages.length === 0 ? (
              <HomeView
                user={user}
                effectiveRole={effectiveRole}
                allowedTiers={allowedTiers}
                sessions={sessions}
                activeSessionId={activeId}
                onAsk={(q) => handleSend(q)}
                onSelectSession={(id) => selectSession(id)}
                onOpenDocs={() => setShowDocs(true)}
                onOpenYouTube={() => setActiveView('youtube')}
              />
            ) : (
              messages.map((msg) => (
                <MessageBubble
                  key={msg.id}
                  message={msg}
                  isStreaming={Boolean(msg.streaming)}
                  isLastAssistant={msg.id === lastAssistantId}
                  showDiagnosticsDefault={showTimings}
                  feedback={feedbackMap[msg.id]}
                  onFeedback={handleFeedback}
                  onRegenerate={handleRegenerate}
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
            <span>Enter to send · Shift+Enter newline · Ctrl+K focus · Ctrl+Shift+O new chat</span>
            <span>SQLite-backed history · JWT RBAC</span>
          </div>
        </div>
      </main>

      {showDocs && <DocumentsModal role={effectiveRole} onClose={() => setShowDocs(false)} />}

      {showAdmin && (
        <AdminConsoleModal
          currentUser={user}
          onClose={() => setShowAdmin(false)}
          onDataChanged={() => {
            refreshStatus();
            notify('Index updated');
          }}
        />
      )}

      {toast && <div className="toast">{toast}</div>}
    </div>
  );
}
