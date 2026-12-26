const API_BASE = '/api/v1';

export async function fetchHealth() {
  const res = await fetch(`${API_BASE}/health`);
  if (!res.ok) throw new Error(`Health check failed (${res.status})`);
  return res.json();
}

export async function fetchRoles() {
  const res = await fetch(`${API_BASE}/roles`);
  if (!res.ok) throw new Error(`Failed to fetch roles (${res.status})`);
  return res.json();
}

export async function fetchDocuments(role) {
  const res = await fetch(`${API_BASE}/documents`, {
    headers: { 'X-User-Role': role },
  });
  if (!res.ok) throw new Error(`Failed to load documents (${res.status})`);
  return res.json();
}

export async function submitFeedback({
  messageId,
  rating,
  query,
  answer,
  role,
  citations,
  timings,
}) {
  const res = await fetch(`${API_BASE}/feedback`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-User-Role': role,
    },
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
  if (!res.ok) throw new Error(`Failed to submit feedback (${res.status})`);
  return res.json();
}

export async function uploadDocument(file, department, role) {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('department', department);

  const res = await fetch(`${API_BASE}/upload`, {
    method: 'POST',
    headers: { 'X-User-Role': role },
    body: formData,
  });

  if (!res.ok) {
    let detail = `Upload failed (${res.status})`;
    try {
      const err = await res.json();
      if (err.detail) detail = err.detail;
    } catch (_) {
      // ignore parse error
    }
    throw new Error(detail);
  }
  return res.json();
}

/**
 * Streams chat responses over SSE from POST /api/v1/chat.
 */
export async function streamChat({
  query,
  role,
  chatHistory,
  onMetadata,
  onToken,
  onDone,
  signal,
}) {
  const res = await fetch(`${API_BASE}/chat`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-User-Role': role,
    },
    body: JSON.stringify({
      query,
      role,
      chat_history: chatHistory,
      initial_k: 5,
      final_k: 3,
    }),
    signal,
  });

  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data.detail) msg = data.detail;
    } catch (_) {
      // ignore
    }
    throw new Error(msg);
  }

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
        if (evt.event === 'metadata' && onMetadata) {
          onMetadata(evt);
        } else if (evt.event === 'token' && onToken) {
          onToken(evt.token);
        } else if (evt.event === 'done' && onDone) {
          onDone(evt);
        }
      } catch (e) {
        console.warn('Malformed SSE event:', jsonStr, e);
      }
    }
  }
}
