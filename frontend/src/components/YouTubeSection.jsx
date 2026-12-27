import React, { useEffect, useState } from 'react';
import {
  Youtube,
  ExternalLink,
  RefreshCw,
  Globe,
  Play,
  X,
  Mail,
} from 'lucide-react';
import { fetchYouTubeVideos } from '../api';

function formatDate(iso) {
  if (!iso) return '';
  try {
    return new Date(iso).toLocaleDateString(undefined, {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
    });
  } catch (_) {
    return iso.slice(0, 10);
  }
}

export default function YouTubeSection({ limit = 12, compact = false, onOpenFull }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');
  const [activeVideo, setActiveVideo] = useState(null);

  const load = async (forceRefresh = false) => {
    if (forceRefresh) setRefreshing(true);
    else setLoading(true);
    setError('');
    try {
      const res = await fetchYouTubeVideos(forceRefresh, limit);
      setData(res);
    } catch (e) {
      setError(e.message || 'Could not load live YouTube feed');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    load(false);
  }, [limit]);

  const website = data?.website || {
    name: 'DMS AI Edu Tech',
    url: 'https://dmsaiedu.tech',
    description:
      'B.Tech academic guidance, AI education, coding tutorials, ATS-friendly resumes, and placement preparation.',
    email: 'contact@dmsaiedu.tech',
    highlights: ['B.Tech & JNTUH Prep', 'AI & Coding', 'Placements & Resumes'],
  };

  const videos = data?.videos || [];

  return (
    <section className={`yt-section ${compact ? 'compact' : ''}`}>
      <div className="home-section-head">
        <div className="yt-heading-wrap">
          <Youtube size={16} className="yt-icon" />
          <span className="home-section-title">
            {data?.channel_title ? `${data.channel_title} — Live YouTube` : 'DMS AI Edu Tech — Live YouTube'}
          </span>
          {!loading && data && (
            <span className="yt-live-pill">
              <span className="dot on" /> LIVE
            </span>
          )}
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <button
            type="button"
            className="chip-btn"
            onClick={() => load(true)}
            disabled={refreshing || loading}
            title="Fetch latest videos from YouTube"
          >
            <RefreshCw size={11} className={refreshing ? 'spin' : ''} />
            {refreshing ? 'Refreshing...' : 'Refresh'}
          </button>
          {compact && onOpenFull && (
            <button type="button" className="link-btn" onClick={onOpenFull}>
              All videos →
            </button>
          )}
        </div>
      </div>

      {/* Featured DMS AI Edu Tech Website Card inside the YouTube Section */}
      <div className="dms-web-card">
        <div className="dms-web-info">
          <div className="dms-web-eyebrow">
            <Globe size={12} />
            Official Website
          </div>
          <div className="dms-web-title">{website.name}</div>
          <p className="dms-web-desc">{website.description}</p>
          <div className="dms-web-tags">
            {(website.highlights || []).map((tag) => (
              <span key={tag} className="tier-chip">
                {tag}
              </span>
            ))}
          </div>
        </div>
        <div className="dms-web-actions">
          <a
            href={website.url}
            target="_blank"
            rel="noopener noreferrer"
            className="btn btn-primary"
          >
            Visit dmsaiedu.tech <ExternalLink size={13} />
          </a>
          <a
            href={data?.channel_url || 'https://www.youtube.com/channel/UCBJZPHSyqkOIhB7LEJFxq2w'}
            target="_blank"
            rel="noopener noreferrer"
            className="btn btn-secondary"
          >
            <Youtube size={14} className="yt-icon" /> Channel
          </a>
          {website.email && (
            <a href={`mailto:${website.email}`} className="dms-web-mail">
              <Mail size={11} /> {website.email}
            </a>
          )}
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {loading ? (
        <div className="yt-grid">
          {Array.from({ length: compact ? 3 : 6 }).map((_, i) => (
            <div className="yt-card skeleton" key={i}>
              <div className="yt-thumb skel-block" />
              <div className="yt-body">
                <div className="skel-line" />
                <div className="skel-line short" />
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="yt-grid">
          {videos.map((v) => (
            <article className="yt-card" key={v.id}>
              <button
                type="button"
                className="yt-thumb-btn"
                onClick={() => setActiveVideo(v)}
                aria-label={`Play ${v.title}`}
              >
                <img
                  src={v.thumbnail}
                  alt={v.title}
                  className="yt-thumb"
                  loading="lazy"
                />
                <span className="yt-play-overlay">
                  <Play size={18} fill="currentColor" />
                </span>
              </button>
              <div className="yt-body">
                <div className="yt-date">{formatDate(v.published)}</div>
                <h3 className="yt-title">{v.title}</h3>
                <div className="yt-card-foot">
                  <button
                    type="button"
                    className="link-btn"
                    onClick={() => setActiveVideo(v)}
                  >
                    Watch preview
                  </button>
                  <a
                    href={v.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="yt-ext-link"
                  >
                    YouTube <ExternalLink size={11} />
                  </a>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}

      {data?.fetched_at && !loading && (
        <div className="muted-sm" style={{ textAlign: 'right' }}>
          Live feed synced {new Date(data.fetched_at).toLocaleTimeString()}
          {data.cached ? ' (cached)' : ''} · Channel ID: <code>{data.channel_id}</code>
        </div>
      )}

      {/* Embedded Video Preview Modal */}
      {activeVideo && (
        <div className="modal-backdrop" onClick={() => setActiveVideo(null)}>
          <div className="modal modal-wide" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <div className="modal-title" style={{ fontSize: 13.5 }}>
                <Youtube size={16} className="yt-icon" />
                <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  {activeVideo.title}
                </span>
              </div>
              <button
                type="button"
                className="btn btn-ghost btn-icon"
                onClick={() => setActiveVideo(null)}
              >
                <X size={16} />
              </button>
            </div>
            <div className="yt-embed-wrap">
              <iframe
                src={`${activeVideo.embed_url}?autoplay=1`}
                title={activeVideo.title}
                allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                allowFullScreen
              />
            </div>
            <div className="modal-body" style={{ paddingTop: 12 }}>
              <div className="muted-sm">Published {formatDate(activeVideo.published)}</div>
              {activeVideo.description && (
                <p style={{ margin: 0, fontSize: 12.5, color: 'var(--text-secondary)', lineHeight: 1.5 }}>
                  {activeVideo.description}
                </p>
              )}
              <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, flexWrap: 'wrap' }}>
                <a
                  href="https://dmsaiedu.tech"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="btn btn-secondary"
                >
                  <Globe size={13} /> DMS AI Edu Tech Website
                </a>
                <a
                  href={activeVideo.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="btn btn-primary"
                >
                  Open on YouTube <ExternalLink size={13} />
                </a>
              </div>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
