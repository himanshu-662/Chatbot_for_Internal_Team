import React, { useEffect, useState, useRef } from 'react';
import {
  X,
  Users,
  Upload,
  MessageSquareWarning,
  FileText,
  ThumbsUp,
  ThumbsDown,
  RefreshCw,
} from 'lucide-react';
import { DEPT_OPTIONS, ROLE_META } from '../constants';
import {
  listAdminUsers,
  updateAdminUserRole,
  listAdminFeedback,
  uploadDocument,
} from '../api';

export default function AdminConsoleModal({ currentUser, onClose, onDataChanged }) {
  const [tab, setTab] = useState('users');
  const [users, setUsers] = useState([]);
  const [feedback, setFeedback] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  // Upload state
  const [department, setDepartment] = useState('public');
  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const fileRef = useRef(null);

  const loadTab = async (targetTab) => {
    setError('');
    setNotice('');
    if (targetTab === 'upload') return;
    setLoading(true);
    try {
      if (targetTab === 'users') {
        const res = await listAdminUsers();
        setUsers(res.users || []);
      } else if (targetTab === 'feedback') {
        const res = await listAdminFeedback();
        setFeedback(res.feedback || []);
      }
    } catch (e) {
      setError(e.message || 'Failed to load admin data');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadTab(tab);
  }, [tab]);

  const handleRoleChange = async (userId, nextRole) => {
    setError('');
    setNotice('');
    try {
      const res = await updateAdminUserRole(userId, nextRole);
      setUsers((prev) => prev.map((u) => (u.id === userId ? res.user : u)));
      setNotice(`Updated ${res.user.email} to ${nextRole}`);
    } catch (e) {
      setError(e.message || 'Failed to update role');
    }
  };

  const handleUpload = async () => {
    if (!file) return;
    setUploading(true);
    setError('');
    setNotice('');
    try {
      const res = await uploadDocument(file, department);
      setNotice(res.message);
      setFile(null);
      if (onDataChanged) onDataChanged();
    } catch (e) {
      setError(e.message || 'Upload failed');
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal modal-wide" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <div className="modal-title">Admin Console</div>
          <div style={{ display: 'flex', gap: 4 }}>
            {tab !== 'upload' && (
              <button className="btn btn-ghost btn-icon" onClick={() => loadTab(tab)} title="Refresh">
                <RefreshCw size={14} />
              </button>
            )}
            <button className="btn btn-ghost btn-icon" onClick={onClose} aria-label="Close">
              <X size={16} />
            </button>
          </div>
        </div>

        <div className="modal-tabs">
          <button
            className={`tab-btn ${tab === 'users' ? 'active' : ''}`}
            onClick={() => setTab('users')}
          >
            <Users size={13} /> Users & Roles
          </button>
          <button
            className={`tab-btn ${tab === 'upload' ? 'active' : ''}`}
            onClick={() => setTab('upload')}
          >
            <Upload size={13} /> Upload Document
          </button>
          <button
            className={`tab-btn ${tab === 'feedback' ? 'active' : ''}`}
            onClick={() => setTab('feedback')}
          >
            <MessageSquareWarning size={13} /> Feedback Audit
          </button>
        </div>

        <div className="modal-body">
          {error && <div className="alert alert-error">{error}</div>}
          {notice && <div className="alert alert-success">{notice}</div>}

          {tab === 'users' && (
            loading ? (
              <div className="muted-sm">Loading users from SQLite...</div>
            ) : (
              <div className="doc-table">
                {users.map((u) => (
                  <div className="doc-row" key={u.id}>
                    <div style={{ minWidth: 0 }}>
                      <div style={{ fontWeight: 500 }}>
                        {u.full_name} {u.id === currentUser?.id ? '(you)' : ''}
                      </div>
                      <div className="muted-sm">{u.email}</div>
                    </div>
                    <select
                      className="role-select-sm"
                      value={u.role}
                      disabled={u.id === currentUser?.id}
                      onChange={(e) => handleRoleChange(u.id, e.target.value)}
                    >
                      {Object.entries(ROLE_META).map(([k, v]) => (
                        <option key={k} value={k}>
                          {v.label}
                        </option>
                      ))}
                    </select>
                  </div>
                ))}
              </div>
            )
          )}

          {tab === 'upload' && (
            <>
              <div className="muted-sm">
                Upload a <strong>.pdf</strong>, <strong>.docx</strong>, or <strong>.txt</strong> into a department folder. ChromaDB and BM25 update immediately.
              </div>
              <select
                className="role-select"
                value={department}
                onChange={(e) => setDepartment(e.target.value)}
              >
                {DEPT_OPTIONS.map((d) => (
                  <option key={d} value={d}>
                    {d.toUpperCase()}
                  </option>
                ))}
              </select>
              <div
                className="dropzone"
                onClick={() => fileRef.current?.click()}
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => {
                  e.preventDefault();
                  const f = e.dataTransfer.files?.[0];
                  if (f) setFile(f);
                }}
              >
                <input
                  ref={fileRef}
                  type="file"
                  accept=".pdf,.docx,.txt"
                  style={{ display: 'none' }}
                  onChange={(e) => setFile(e.target.files?.[0] || null)}
                />
                <FileText size={24} style={{ color: 'var(--text-muted)', marginBottom: 6 }} />
                <div style={{ fontWeight: 500, fontSize: 13 }}>
                  {file ? file.name : 'Click or drop a file here'}
                </div>
                <div className="muted-sm" style={{ marginTop: 3 }}>
                  {file ? `${(file.size / 1024).toFixed(1)} KB` : 'PDF, DOCX, or TXT'}
                </div>
              </div>
              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8 }}>
                <button className="btn btn-primary" disabled={!file || uploading} onClick={handleUpload}>
                  {uploading ? 'Indexing...' : 'Upload & Index'}
                </button>
              </div>
            </>
          )}

          {tab === 'feedback' && (
            loading ? (
              <div className="muted-sm">Loading audit trail...</div>
            ) : feedback.length === 0 ? (
              <div className="muted-sm">No feedback recorded yet. Rate an assistant reply to see it here.</div>
            ) : (
              <div className="doc-table">
                {feedback.map((f) => (
                  <div className="source-item" key={f.id}>
                    <div className="source-head">
                      <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                        {f.rating === 'thumbs_up' ? (
                          <ThumbsUp size={12} style={{ color: 'var(--green)' }} />
                        ) : (
                          <ThumbsDown size={12} style={{ color: 'var(--red)' }} />
                        )}
                        <strong>{f.user_email}</strong>
                        <span className="tier-chip">{f.role}</span>
                      </span>
                      <span className="muted-sm">{new Date(f.created_at).toLocaleString()}</span>
                    </div>
                    {f.query && <div style={{ fontSize: 12.5 }}><strong>Q:</strong> {f.query}</div>}
                    {f.answer && (
                      <div className="source-preview">
                        {f.answer.slice(0, 180)}
                        {f.answer.length > 180 ? '...' : ''}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )
          )}
        </div>
      </div>
    </div>
  );
}
