const API_BASE = '/api/v1';
const TOKEN_KEY = 'dms_auth_token_v1';

export function getToken() {
  try {
    return localStorage.getItem(TOKEN_KEY) || '';
  } catch (_) {
    return '';
  }
}

export function setToken(token) {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch (_) {
    // ignore
  }
}

export function clearToken() {
  setToken('');
}

function authHeaders(extra = {}) {
  const token = getToken();
  return token ? { Authorization: `Bearer ${token}`, ...extra } : { ...extra };
}

async function parseError(res, fallback) {
  try {
    const data = await res.json();
    if (data.detail) return data.detail;
  } catch (_) {
    // ignore
  }
  return `${fallback} (${res.status})`;
}

// =============================================================================
// SYSTEM & AUTH
// =============================================================================
export async function fetchHealth() {
  const res = await fetch(`${API_BASE}/health`);
  if (!res.ok) throw new Error(await parseError(res, 'Health check failed'));
  return res.json();
}

export async function fetchRoles() {
  const res = await fetch(`${API_BASE}/roles`);
  if (!res.ok) throw new Error(await parseError(res, 'Failed to load roles'));
  return res.json();
}

export async function registerUser({ email, fullName, password }) {
  const res = await fetch(`${API_BASE}/auth/register`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, full_name: fullName, password }),
  });
  if (!res.ok) throw new Error(await parseError(res, 'Registration failed'));
  const data = await res.json();
  setToken(data.access_token);
  return data;
}

export async function loginUser({ email, password }) {
  const res = await fetch(`${API_BASE}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) throw new Error(await parseError(res, 'Sign in failed'));
  const data = await res.json();
  setToken(data.access_token);
  return data;
}

export async function fetchMe() {
  const res = await fetch(`${API_BASE}/auth/me`, { headers: authHeaders() });
  if (!res.ok) throw new Error(await parseError(res, 'Session expired'));
  return res.json();
}

// =============================================================================
// SQLITE SESSIONS & MESSAGES
// =============================================================================
export async function listSessions() {
  const res = await fetch(`${API_BASE}/sessions`, { headers: authHeaders() });
  if (!res.ok) throw new Error(await parseError(res, 'Failed to load chats'));
  return res.json();
}

export async function createSession(title = 'New chat') {
  const res = await fetch(`${API_BASE}/sessions`, {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({ title }),
  });
  if (!res.ok) throw new Error(await parseError(res, 'Failed to create chat'));
  return res.json();
}

export async function renameSession(sessionId, title) {
  const res = await fetch(`${API_BASE}/sessions/${sessionId}`, {
    method: 'PATCH',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({ title }),
  });
  if (!res.ok) throw new Error(await parseError(res, 'Failed to rename chat'));
  return res.json();
}

export async function deleteSession(sessionId) {
  const res = await fetch(`${API_BASE}/sessions/${sessionId}`, {
    method: 'DELETE',
    headers: authHeaders(),
  });
  if (!res.ok) throw new Error(await parseError(res, 'Failed to delete chat'));
  return res.json();
}

export async function fetchSessionMessages(sessionId) {
  const res = await fetch(`${API_BASE}/sessions/${sessionId}/messages`, {
    headers: authHeaders(),
  });
  if (!res.ok) throw new Error(await parseError(res, 'Failed to load messages'));
  return res.json();
}

// =============================================================================
// DOCUMENTS, FEEDBACK & STREAMING CHAT
// =============================================================================
export async function fetchDocuments(role) {
  const q = role ? `?role=${encodeURIComponent(role)}` : '';
  const res = await fetch(`${API_BASE}/documents${q}`, { headers: authHeaders() });
  if (!res.ok) throw new Error(await parseError(res, 'Failed to load documents'));
  return res.json();
}

export async function uploadDocument(file, department) {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('department', department);
  const res = await fetch(`${API_BASE}/upload`, {
    method: 'POST',
    headers: authHeaders(),
    body: formData,
  });
  if (!res.ok) throw new Error(await parseError(res, 'Upload failed'));
  return res.json();
}

export async function submitFeedback({ messageId, rating, query, answer, role, citations, timings }) {
  const res = await fetch(`${API_BASE}/feedback`, {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({
      message_id: messageId,
      rating,
      query,
      answer,
      role,
      citations,
      timings,
    }),
  });
  if (!res.ok) throw new Error(await parseError(res, 'Failed to save feedback'));
  return res.json();
}

export async function streamChat({
  query,
  sessionId,
  role,
  chatHistory,
  onMetadata,
  onToken,
  onDone,
  signal,
}) {
  const res = await fetch(`${API_BASE}/chat`, {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({
      query,
      session_id: sessionId || null,
      role: role || null,
      chat_history: chatHistory || [],
      initial_k: 5,
      final_k: 3,
    }),
    signal,
  });

  if (!res.ok) throw new Error(await parseError(res, 'Chat request failed'));

  const reader = res.body.getReader();
  const decoder = new TextDecoder('utf-8');
  let buffer = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const lines = buffer.split('\n\n');
    buffer = lines.pop() || '';

    for (const chunk of lines) {
      const trimmed = chunk.trim();
      if (!trimmed.startsWith('data:')) continue;
      const jsonStr = trimmed.replace(/^data:\s*/, '');
      if (!jsonStr) continue;
      try {
        const evt = JSON.parse(jsonStr);
        if (evt.event === 'metadata' && onMetadata) onMetadata(evt);
        else if (evt.event === 'token' && onToken) onToken(evt.token);
        else if (evt.event === 'done' && onDone) onDone(evt);
      } catch (e) {
        console.warn('Malformed SSE event:', jsonStr, e);
      }
    }
  }
}

// =============================================================================
// ADMIN CONSOLE
// =============================================================================
export async function listAdminUsers() {
  const res = await fetch(`${API_BASE}/admin/users`, { headers: authHeaders() });
  if (!res.ok) throw new Error(await parseError(res, 'Failed to load users'));
  return res.json();
}

export async function updateAdminUserRole(userId, role) {
  const res = await fetch(`${API_BASE}/admin/users/${userId}/role`, {
    method: 'PATCH',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({ role }),
  });
  if (!res.ok) throw new Error(await parseError(res, 'Failed to update role'));
  return res.json();
}

export async function listAdminFeedback() {
  const res = await fetch(`${API_BASE}/admin/feedback`, { headers: authHeaders() });
  if (!res.ok) throw new Error(await parseError(res, 'Failed to load feedback log'));
  return res.json();
}

// =============================================================================
// LIVE YOUTUBE & DMS AI EDU TECH WEBSITE
// =============================================================================
export async function fetchYouTubeVideos(refresh = false, limit = 12) {
  const res = await fetch(
    `${API_BASE}/youtube/videos?refresh=${refresh ? 'true' : 'false'}&limit=${limit}`
  );
  if (!res.ok) throw new Error(await parseError(res, 'Failed to load YouTube videos'));
  return res.json();
}
