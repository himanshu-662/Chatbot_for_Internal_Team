import React, { useEffect, useState } from 'react';
import { X, FolderLock, FileText, RefreshCw } from 'lucide-react';
import { fetchDocuments } from '../api';

export default function DocumentsModal({ role, onClose }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await fetchDocuments(role);
      setData(res);
    } catch (e) {
      setError(e.message || 'Could not load documents');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [role]);

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <div className="modal-title">
            <FolderLock size={18} color="#2563eb" />
            Authorized Knowledge Base ({role.toUpperCase()})
          </div>
          <div style={{ display: 'flex', gap: 4 }}>
            <button className="btn btn-ghost btn-icon" onClick={load} title="Refresh">
              <RefreshCw size={15} />
            </button>
            <button className="btn btn-ghost btn-icon" onClick={onClose} aria-label="Close">
              <X size={18} />
            </button>
          </div>
        </div>

        <div className="modal-body">
          {loading && <div style={{ fontSize: 13, color: 'var(--text-muted)' }}>Loading authorized documents...</div>}
          {error && <div className="alert alert-error">{error}</div>}
          {data && !loading && (
            <>
              <div style={{ fontSize: 12.5, color: 'var(--text-secondary)' }}>
                Showing <strong>{data.total_documents}</strong> indexed documents accessible to your role across{' '}
                <strong>{data.authorized_tiers.map((t) => t.toUpperCase()).join(', ')}</strong>.
              </div>
              <div className="doc-table">
                {data.documents.map((doc) => (
                  <div className="doc-row" key={`${doc.department}/${doc.filename}`}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8, minWidth: 0 }}>
                      <FileText size={14} style={{ color: 'var(--accent)', flexShrink: 0 }} />
                      <span
                        style={{
                          fontFamily: 'var(--font-mono)',
                          fontSize: 12,
                          overflow: 'hidden',
                          textOverflow: 'ellipsis',
                          whiteSpace: 'nowrap',
                        }}
                      >
                        {doc.filename}
                      </span>
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexShrink: 0 }}>
                      <span className="tier-chip">{doc.department}</span>
                      <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                        {doc.chunks} chunks
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
