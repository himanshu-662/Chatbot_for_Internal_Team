import React, { useState, useRef } from 'react';
import { X, UploadCloud, FileText, CheckCircle2, AlertCircle } from 'lucide-react';
import { DEPT_OPTIONS } from '../constants';
import { uploadDocument } from '../api';

export default function UploadModal({ role, onClose, onUploaded }) {
  const [department, setDepartment] = useState('public');
  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const inputRef = useRef(null);

  const handleSubmit = async () => {
    if (!file) return;
    setUploading(true);
    setError('');
    setResult(null);
    try {
      const res = await uploadDocument(file, department, role);
      setResult(res);
      setFile(null);
      if (onUploaded) onUploaded(res);
    } catch (e) {
      setError(e.message || 'Upload failed');
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <div className="modal-title">
            <UploadCloud size={18} color="#2563eb" />
            Admin Document Upload
          </div>
          <button className="btn btn-ghost btn-icon" onClick={onClose} aria-label="Close">
            <X size={18} />
          </button>
        </div>

        <div className="modal-body">
          <div style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.5 }}>
            Upload a <strong>.pdf</strong>, <strong>.docx</strong>, or <strong>.txt</strong> document into a departmental tier. ChromaDB and BM25 indices are updated incrementally right away.
          </div>

          <div>
            <div className="section-label" style={{ marginBottom: 6 }}>Target Department Tier</div>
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
          </div>

          <div
            className="dropzone"
            onClick={() => inputRef.current?.click()}
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              const f = e.dataTransfer.files?.[0];
              if (f) setFile(f);
            }}
          >
            <input
              ref={inputRef}
              type="file"
              accept=".pdf,.docx,.txt"
              style={{ display: 'none' }}
              onChange={(e) => setFile(e.target.files?.[0] || null)}
            />
            <FileText size={28} style={{ color: 'var(--accent)', marginBottom: 8 }} />
            <div style={{ fontSize: 13, fontWeight: 600 }}>
              {file ? file.name : 'Click or drag a file here to upload'}
            </div>
            <div style={{ fontSize: 11.5, color: 'var(--text-muted)', marginTop: 4 }}>
              {file
                ? `${(file.size / 1024).toFixed(1)} KB`
                : 'Supported formats: PDF, DOCX, TXT'}
            </div>
          </div>

          {error && (
            <div className="alert alert-error" style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
              <AlertCircle size={16} />
              <span>{error}</span>
            </div>
          )}

          {result && (
            <div className="alert alert-success" style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
              <CheckCircle2 size={16} />
              <span>{result.message}</span>
            </div>
          )}

          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 4 }}>
            <button className="btn btn-secondary" onClick={onClose}>
              Close
            </button>
            <button
              className="btn btn-primary"
              disabled={!file || uploading}
              onClick={handleSubmit}
            >
              {uploading ? 'Ingesting...' : 'Upload & Index'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
