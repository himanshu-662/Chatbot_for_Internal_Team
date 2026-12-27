import React, { useEffect, useMemo, useState } from 'react';
import {
  ArrowRight,
  Lock,
  FileText,
  FolderOpen,
  ShieldCheck,
  MessageSquare,
  Search,
  BookOpen,
  Globe,
  Youtube,
  ExternalLink,
} from 'lucide-react';
import { DEPT_OPTIONS, ROLE_META } from '../constants';
import { fetchDocuments } from '../api';
import YouTubeSection from './YouTubeSection';

const DEPT_PROMPTS = {
  public: [
    'How many days of paid vacation do full-time employees receive?',
    'What are the official company holidays observed for 2026?',
    'What is the hybrid work schedule and in-office days?',
    'How much is the monthly wellness stipend and annual learning budget?',
  ],
  engineering: [
    'What is our backend microservice topology, Kafka retention, and database replication?',
    'What token auth and secret rotation policy is required for APIs?',
    'How do Blue-Green deployments and automatic rollbacks work in ArgoCD?',
    'What are our disaster recovery RTO targets for a full region loss?',
  ],
  hr: [
    'What are the base salary bands and RSU grants for Level 4 Staff Engineers?',
    'What is the formal 30-day Performance Improvement Plan (PIP) procedure?',
    'How do I report a grievance and what is the investigation SLA?',
    'How do geographic salary zones and equity vesting work?',
  ],
  finance: [
    'What is our annual AWS EDP spend commitment and enterprise discount rate?',
    'What are the approved Q3 budget allocations across departments?',
    'What are the hotel nightly limits and daily meal per-diem caps?',
    'Who must sign off on vendor contracts exceeding $50,000?',
  ],
  management: [
    'What are the negotiated cash and stock terms for Project Titan M&A?',
    'What were the key resolutions in the July 2026 Board meeting minutes?',
    'What is our Series C funding target, pre-money valuation, and IPO timeline?',
    'What is the planned Frankfurt subsidiary timeline for EU compliance?',
  ],
};

const RBAC_TEST_QUERY = {
  all_employees: 'What are the base salary bands for Level 4 Staff Engineers?',
  intern: 'What are the base salary bands for Level 4 Staff Engineers?',
  engineering: 'What are the base salary bands and RSU grants for Level 4 Staff Engineers?',
  hr: 'What is the total AWS cloud budget for Q3?',
  finance: 'What are the negotiated cash and stock terms for Project Titan M&A?',
};

function getGreeting() {
  const hr = new Date().getHours();
  if (hr < 12) return 'Good morning';
  if (hr < 18) return 'Good afternoon';
  return 'Good evening';
}

function prettifyFilename(name = '') {
  return name
    .replace(/\.(pdf|docx|txt)$/i, '')
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

export default function HomeView({
  user,
  effectiveRole,
  allowedTiers,
  sessions,
  activeSessionId,
  onAsk,
  onSelectSession,
  onOpenDocs,
  onOpenYouTube,
}) {
  const [selectedDept, setSelectedDept] = useState('all');
  const [docsData, setDocsData] = useState({ total_documents: 0, documents: [] });

  const roleInfo = ROLE_META[effectiveRole] || ROLE_META.all_employees;
  const firstName = (user?.full_name || 'there').split(' ')[0];
  const isAdmin = effectiveRole === 'admin';

  useEffect(() => {
    setSelectedDept('all');
    let active = true;
    fetchDocuments(effectiveRole)
      .then((res) => {
        if (active) setDocsData(res);
      })
      .catch(() => {
        if (active) setDocsData({ total_documents: 0, documents: [] });
      });
    return () => {
      active = false;
    };
  }, [effectiveRole]);

  const unlockedDepts = useMemo(
    () => DEPT_OPTIONS.filter((d) => isAdmin || allowedTiers.includes(d)),
    [allowedTiers, isAdmin]
  );

  const visiblePrompts = useMemo(() => {
    if (selectedDept !== 'all' && DEPT_PROMPTS[selectedDept]) {
      return DEPT_PROMPTS[selectedDept].map((q) => ({ dept: selectedDept, text: q }));
    }
    const items = [];
    // Pick top prompts across unlocked tiers for balanced variety
    unlockedDepts.forEach((d) => {
      const list = DEPT_PROMPTS[d] || [];
      if (list[0]) items.push({ dept: d, text: list[0] });
    });
    if (items.length < 4) {
      unlockedDepts.forEach((d) => {
        const list = DEPT_PROMPTS[d] || [];
        for (let i = 1; i < list.length && items.length < 4; i++) {
          items.push({ dept: d, text: list[i] });
        }
      });
    }
    return items.slice(0, 6);
  }, [selectedDept, unlockedDepts]);

  const totalChunks = useMemo(
    () => (docsData.documents || []).reduce((sum, d) => sum + (d.chunks || 0), 0),
    [docsData.documents]
  );

  const recentThreads = useMemo(
    () =>
      (sessions || [])
        .filter((s) => s.id !== activeSessionId && (s.message_count || 0) > 0)
        .slice(0, 3),
    [sessions, activeSessionId]
  );

  const featuredDocs = useMemo(() => {
    const list = docsData.documents || [];
    if (selectedDept === 'all') return list.slice(0, 4);
    return list.filter((d) => d.department === selectedDept).slice(0, 4);
  }, [docsData.documents, selectedDept]);

  const rbacTestPrompt = RBAC_TEST_QUERY[effectiveRole];

  return (
    <div className="home">
      {/* DMS AI Edu Tech Cover Banner */}
      <div className="cover-banner">
        <div className="cover-banner-body">
          <div className="cover-eyebrow">
            <Globe size={12} /> DMS AI Edu Tech · Official Hub
          </div>
          <h1 className="cover-title">
            {getGreeting()}, {firstName}
          </h1>
          <p className="cover-sub">
            Career growth, B.Tech &amp; JNTUH exam prep, AI coding tutorials, and your{' '}
            <strong>{roleInfo.label}</strong> internal knowledge base —{' '}
            <strong>{docsData.total_documents || 0}</strong> docs ({totalChunks} passages) ready to
            search.
          </p>
          <div className="cover-actions">
            <a
              href="https://dmsaiedu.tech"
              target="_blank"
              rel="noopener noreferrer"
              className="btn btn-primary"
            >
              Visit dmsaiedu.tech <ExternalLink size={13} />
            </a>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={onOpenYouTube}
            >
              <Youtube size={14} className="yt-icon" /> Live YouTube Feed
            </button>
          </div>
        </div>
        <div className="cover-badges">
          <span className="cover-pill">B.Tech &amp; JNTUH Prep</span>
          <span className="cover-pill">AI &amp; Coding</span>
          <span className="cover-pill">ATS Resumes</span>
          <span className="cover-pill">Pre-LLM RBAC</span>
        </div>
      </div>

      {/* Quick Stats Row */}
      <div className="home-hero">
        <div className="home-stats">
          <button type="button" className="stat-card" onClick={onOpenDocs}>
            <FolderOpen size={15} />
            <div>
              <strong>{unlockedDepts.length} / {DEPT_OPTIONS.length}</strong>
              <span>Unlocked folders</span>
            </div>
          </button>
          <button type="button" className="stat-card" onClick={onOpenDocs}>
            <BookOpen size={15} />
            <div>
              <strong>{docsData.total_documents || 0} docs</strong>
              <span>{totalChunks} searchable chunks</span>
            </div>
          </button>
          <div className="stat-card static">
            <ShieldCheck size={15} style={{ color: 'var(--green)' }} />
            <div>
              <strong>Pre-LLM RBAC</strong>
              <span>Filtered before generation</span>
            </div>
          </div>
        </div>
      </div>

      {/* Category Filter Pills */}
      <div className="home-section">
        <div className="home-section-head">
          <span className="home-section-title">Explore by folder</span>
          {rbacTestPrompt && (
            <button
              type="button"
              className="link-btn"
              onClick={() => onAsk(rbacTestPrompt)}
              title="Verify restricted documents cannot leak"
            >
              Test access boundary →
            </button>
          )}
        </div>

        <div className="dept-tabs">
          <button
            type="button"
            className={`dept-tab ${selectedDept === 'all' ? 'active' : ''}`}
            onClick={() => setSelectedDept('all')}
          >
            All accessible
          </button>
          {DEPT_OPTIONS.map((dept) => {
            const unlocked = isAdmin || allowedTiers.includes(dept);
            return (
              <button
                key={dept}
                type="button"
                className={`dept-tab ${selectedDept === dept ? 'active' : ''} ${
                  unlocked ? '' : 'locked'
                }`}
                disabled={!unlocked}
                onClick={() => setSelectedDept(dept)}
                title={
                  unlocked
                    ? `Filter ${dept} suggestions`
                    : `Restricted — requires ${dept.toUpperCase()} role or higher`
                }
              >
                {!unlocked && <Lock size={10} />}
                {dept}
              </button>
            );
          })}
        </div>

        {/* Prompt Suggestion Grid */}
        <div className="suggest-grid" key={`prompts-${selectedDept}`}>
          {visiblePrompts.map((item) => (
            <button
              key={`${item.dept}-${item.text}`}
              type="button"
              className="suggest-card"
              onClick={() => onAsk(item.text)}
            >
              <span className="suggest-dept">{item.dept}</span>
              <span className="suggest-text">{item.text}</span>
              <span className="suggest-cta">
                Ask <ArrowRight size={13} />
              </span>
            </button>
          ))}
        </div>
      </div>

      {/* Featured Accessible Documents */}
      {featuredDocs.length > 0 && (
        <div className="home-section">
          <div className="home-section-head">
            <span className="home-section-title">
              {selectedDept === 'all' ? 'Documents you can search' : `${selectedDept} documents`}
            </span>
            <button type="button" className="link-btn" onClick={onOpenDocs}>
              View all ({docsData.total_documents}) →
            </button>
          </div>
          <div className="doc-card-grid" key={`docs-${selectedDept}`}>
            {featuredDocs.map((doc) => (
              <button
                key={`${doc.department}/${doc.filename}`}
                type="button"
                className="doc-mini-card"
                onClick={() =>
                  onAsk(`Summarize the key points from ${doc.filename}.`)
                }
              >
                <div className="doc-mini-top">
                  <FileText size={14} />
                  <span className="tier-chip">{doc.department}</span>
                </div>
                <div className="doc-mini-title">{prettifyFilename(doc.filename)}</div>
                <div className="doc-mini-meta">
                  <span>{doc.chunks} passages</span>
                  <span className="doc-mini-ask">
                    <Search size={11} /> Summarize
                  </span>
                </div>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Live YouTube & DMS AI Edu Tech Website Section */}
      <YouTubeSection limit={3} compact onOpenFull={onOpenYouTube} />

      {/* Recent Conversations */}
      {recentThreads.length > 0 && (
        <div className="home-section">
          <div className="home-section-head">
            <span className="home-section-title">Jump back in</span>
          </div>
          <div className="recent-list">
            {recentThreads.map((s) => (
              <button
                key={s.id}
                type="button"
                className="recent-item"
                onClick={() => onSelectSession(s.id)}
              >
                <MessageSquare size={14} style={{ color: 'var(--text-muted)', flexShrink: 0 }} />
                <span className="recent-title">{s.title}</span>
                <span className="recent-count">{s.message_count} msgs</span>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
