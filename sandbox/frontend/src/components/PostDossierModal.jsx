import React, { useState, useEffect, useMemo } from 'react';
import {
  FiX,
  FiMessageSquare,
  FiHeart,
  FiShare2,
  FiEye,
  FiClock,
  FiUser,
  FiExternalLink,
  FiCopy,
  FiCheck,
  FiDownload,
  FiAlertTriangle,
  FiShield,
  FiSearch,
  FiFilter,
  FiZap,
  FiImage,
  FiTrendingUp,
  FiBarChart2,
  FiInfo,
  FiCheckCircle,
  FiMaximize2
} from 'react-icons/fi';
import { api } from '../api';

function formatTimestamp(isoStr) {
  if (!isoStr) return '—';
  try {
    const d = new Date(isoStr);
    return d.toLocaleString('en-US', {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      hour12: true,
    });
  } catch {
    return isoStr;
  }
}

function timeAgo(isoStr) {
  if (!isoStr) return '';
  try {
    const diffMs = Date.now() - new Date(isoStr).getTime();
    const diffSec = Math.floor(diffMs / 1000);
    if (diffSec < 60) return `${diffSec}s ago`;
    const diffMin = Math.floor(diffSec / 60);
    if (diffMin < 60) return `${diffMin}m ago`;
    const diffHrs = Math.floor(diffMin / 60);
    if (diffHrs < 24) return `${diffHrs}h ago`;
    const diffDays = Math.floor(diffHrs / 24);
    return `${diffDays}d ago`;
  } catch {
    return '';
  }
}

function getPlatformProfileUrl(platform, handle) {
  if (!handle) return '#';
  const clean = handle.replace(/^@/, '').trim();
  const p = (platform || '').toLowerCase();
  if (p === 'x' || p === 'twitter') return `https://x.com/${clean}`;
  if (p === 'reddit') return `https://reddit.com/user/${clean}`;
  if (p === 'instagram') return `https://instagram.com/${clean}`;
  if (p === 'telegram') return `https://t.me/${clean}`;
  if (p === 'youtube') return `https://youtube.com/@${clean}`;
  if (p === 'facebook') return `https://facebook.com/${clean}`;
  return '#';
}

export default function PostDossierModal({ postId, initialPost, onClose, onOpenOsam }) {
  const [activeTab, setActiveTab] = useState('thread'); // 'thread' | 'likers' | 'content' | 'raw'
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // Filters & Search for comments
  const [commentSearch, setCommentSearch] = useState('');
  const [botFilter, setBotFilter] = useState('all'); // 'all' | 'bot_only' | 'human_only'
  const [commentSort, setCommentSort] = useState('chronological'); // 'chronological' | 'newest' | 'toxicity'
  const [copied, setCopied] = useState(false);
  const [lightboxImage, setLightboxImage] = useState(null);

  useEffect(() => {
    let isMounted = true;
    if (!postId && !initialPost?.id) return;

    const idToFetch = postId || initialPost?.id;
    setLoading(true);
    setError(null);

    api.getPostFullDetails(idToFetch)
      .then((res) => {
        if (isMounted) {
          setData(res);
          setLoading(false);
        }
      })
      .catch((err) => {
        console.error('Failed to load post details:', err);
        if (isMounted) {
          setError(err.message || 'Failed to load post intelligence dossier');
          // If we had initialPost, fall back to presenting that
          if (initialPost) {
            setData({
              post: initialPost,
              comments: initialPost.comments || [],
              likers: initialPost.likers || [],
              likers_count: initialPost.likes_count || initialPost.current_metrics?.likes || initialPost.current_metrics?.upvotes || 0,
              engagers: [],
              engagement_summary: {
                likes: initialPost.likes_count || initialPost.current_metrics?.likes || 0,
                comments: initialPost.comments_count || initialPost.current_metrics?.comments || 0,
                shares: initialPost.shares_count || initialPost.current_metrics?.shares || 0,
                views: initialPost.views_count || initialPost.current_metrics?.views || 0,
              },
            });
          }
          setLoading(false);
        }
      });

    return () => {
      isMounted = false;
    };
  }, [postId, initialPost]);

  const post = data?.post || initialPost || {};
  const comments = data?.comments || [];
  const likers = data?.likers || [];
  const engagers = data?.engagers || [];
  const summary = data?.engagement_summary || {};
  const history = data?.engagement_history || [];

  const likesCount = summary.likes ?? post.likes_count ?? post.current_metrics?.likes ?? post.current_metrics?.upvotes ?? 0;
  const commentsCount = comments.length || summary.comments || post.comments_count || post.current_metrics?.comments || 0;
  const sharesCount = summary.shares ?? post.shares_count ?? post.current_metrics?.shares ?? post.current_metrics?.retweets ?? 0;
  const viewsCount = summary.views ?? post.views_count ?? post.current_metrics?.views ?? 0;

  // Filtered & Sorted comments
  const filteredComments = useMemo(() => {
    let result = [...comments];

    if (commentSearch.trim()) {
      const q = commentSearch.toLowerCase();
      result = result.filter((c) =>
        (c.comment_text && c.comment_text.toLowerCase().includes(q)) ||
        (c.author_handle && c.author_handle.toLowerCase().includes(q))
      );
    }

    if (botFilter === 'bot_only') {
      result = result.filter((c) => c.is_bot_suspected);
    } else if (botFilter === 'human_only') {
      result = result.filter((c) => !c.is_bot_suspected);
    }

    if (commentSort === 'newest') {
      result.sort((a, b) => new Date(b.commented_at || 0) - new Date(a.commented_at || 0));
    } else if (commentSort === 'toxicity') {
      result.sort((a, b) => (b.toxicity_score || 0) - (a.toxicity_score || 0));
    } else {
      // chronological
      result.sort((a, b) => new Date(a.commented_at || 0) - new Date(b.commented_at || 0));
    }

    return result;
  }, [comments, commentSearch, botFilter, commentSort]);

  const copyDossierJson = () => {
    const payload = JSON.stringify(data || post, null, 2);
    navigator.clipboard.writeText(payload);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const downloadJson = () => {
    const payload = JSON.stringify(data || post, null, 2);
    const blob = new Blob([payload], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `post_${post.post_id || post.id || 'dossier'}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="vault-modal-overlay" onClick={onClose} style={{ zIndex: 100000 }}>
      <div
        className="vault-modal-card"
        onClick={(e) => e.stopPropagation()}
        style={{
          maxWidth: '920px',
          width: '95vw',
          maxHeight: '90vh',
          display: 'flex',
          flexDirection: 'column',
          backgroundColor: '#0a0f1d',
          border: '1px solid rgba(31, 108, 198, 0.45)',
          boxShadow: '0 25px 70px rgba(0, 0, 0, 0.8), 0 0 40px rgba(31, 108, 198, 0.25)',
        }}
      >
        {/* Modal Header */}
        <div
          className="modal-header"
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            padding: '16px 22px',
            borderBottom: '1px solid rgba(255, 255, 255, 0.08)',
            background: 'rgba(15, 22, 38, 0.85)',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '14px' }}>
            <div
              style={{
                width: '40px',
                height: '40px',
                borderRadius: '8px',
                backgroundColor: 'rgba(31, 108, 198, 0.15)',
                border: '1px solid rgba(31, 108, 198, 0.4)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                fontSize: '18px',
                fontWeight: 800,
                color: '#38bdf8',
                fontFamily: 'var(--font-mono)',
              }}
            >
              {(post.platform || 'S')[0].toUpperCase()}
            </div>
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                <span
                  style={{
                    backgroundColor: 'rgba(56, 189, 248, 0.15)',
                    color: '#38bdf8',
                    border: '1px solid rgba(56, 189, 248, 0.35)',
                    padding: '2px 8px',
                    borderRadius: '4px',
                    fontSize: '10px',
                    fontWeight: 700,
                    fontFamily: 'var(--font-mono)',
                    textTransform: 'uppercase',
                  }}
                >
                  {post.platform || 'OSINT'}
                </span>
                <span style={{ fontSize: '15px', fontWeight: 800, color: '#f8fafc' }}>
                  POST INTELLIGENCE DOSSIER
                </span>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginTop: '3px' }}>
                <a
                  href={getPlatformProfileUrl(post.platform, post.author_handle)}
                  target="_blank"
                  rel="noreferrer"
                  style={{
                    fontSize: '12px',
                    color: '#38bdf8',
                    fontFamily: 'var(--font-mono)',
                    fontWeight: 600,
                    textDecoration: 'none',
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: '4px',
                  }}
                >
                  @{post.author_handle || 'anonymous'}
                  <FiExternalLink size={10} />
                </a>
                <span style={{ color: '#64748b', fontSize: '11px' }}>•</span>
                <span style={{ fontSize: '11px', color: '#94a3b8', fontFamily: 'var(--font-mono)' }}>
                  ID: <code style={{ color: '#cbd5e1' }}>{post.post_id || post.id?.slice(0, 12)}</code>
                </span>
              </div>
            </div>
          </div>

          {/* Action Tools */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            {post.post_url && (
              <a
                href={post.post_url}
                target="_blank"
                rel="noreferrer"
                style={{
                  backgroundColor: 'rgba(56, 189, 248, 0.12)',
                  border: '1px solid rgba(56, 189, 248, 0.35)',
                  padding: '5px 10px',
                  borderRadius: '6px',
                  color: '#38bdf8',
                  fontSize: '11px',
                  fontFamily: 'var(--font-mono)',
                  fontWeight: 700,
                  textDecoration: 'none',
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '4px',
                }}
              >
                <span>OPEN URL</span>
                <FiExternalLink size={11} />
              </a>
            )}

            {onOpenOsam && (
              <button
                type="button"
                onClick={() => onOpenOsam(post.author_handle, post.platform)}
                style={{
                  backgroundColor: 'rgba(245, 158, 11, 0.18)',
                  border: '1px solid rgba(245, 158, 11, 0.55)',
                  padding: '5px 10px',
                  borderRadius: '6px',
                  color: '#fbbf24',
                  fontSize: '11px',
                  fontFamily: 'var(--font-mono)',
                  fontWeight: 700,
                  cursor: 'pointer',
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '5px',
                }}
                title="Deep Scrape Account & Likers with Osam"
              >
                <FiZap size={12} color="#fbbf24" />
                <span>OSAM SCRAPE</span>
              </button>
            )}

            <button
              type="button"
              onClick={copyDossierJson}
              style={{
                backgroundColor: 'rgba(255, 255, 255, 0.05)',
                border: '1px solid rgba(255, 255, 255, 0.12)',
                padding: '5px 9px',
                borderRadius: '6px',
                color: copied ? '#44f343' : '#b0d1c6',
                cursor: 'pointer',
                display: 'inline-flex',
                alignItems: 'center',
                gap: '4px',
                fontSize: '11px',
                fontFamily: 'var(--font-mono)',
              }}
              title="Copy dossier JSON payload"
            >
              {copied ? <FiCheck size={12} /> : <FiCopy size={12} />}
              <span>{copied ? 'COPIED' : 'JSON'}</span>
            </button>

            <button
              type="button"
              onClick={onClose}
              style={{
                background: 'transparent',
                border: 'none',
                color: '#94a3b8',
                cursor: 'pointer',
                padding: '6px',
                borderRadius: '6px',
                display: 'flex',
                alignItems: 'center',
              }}
            >
              <FiX size={18} />
            </button>
          </div>
        </div>

        {/* Global Metric Quick Bar */}
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(4, 1fr)',
            gap: '1px',
            backgroundColor: 'rgba(255, 255, 255, 0.05)',
            borderBottom: '1px solid rgba(255, 255, 255, 0.08)',
          }}
        >
          <div style={{ backgroundColor: '#0d1322', padding: '10px 16px', display: 'flex', alignItems: 'center', gap: '10px' }}>
            <div style={{ color: '#ec4899', backgroundColor: 'rgba(236, 72, 153, 0.12)', padding: '7px', borderRadius: '6px' }}>
              <FiHeart size={16} />
            </div>
            <div>
              <div style={{ fontSize: '10px', color: '#94a3b8', fontFamily: 'var(--font-mono)', textTransform: 'uppercase' }}>Likes / Likers</div>
              <div style={{ fontSize: '15px', fontWeight: 800, color: '#f8fafc', fontFamily: 'var(--font-mono)' }}>
                {likesCount.toLocaleString()}
              </div>
            </div>
          </div>

          <div style={{ backgroundColor: '#0d1322', padding: '10px 16px', display: 'flex', alignItems: 'center', gap: '10px' }}>
            <div style={{ color: '#38bdf8', backgroundColor: 'rgba(56, 189, 248, 0.12)', padding: '7px', borderRadius: '6px' }}>
              <FiMessageSquare size={16} />
            </div>
            <div>
              <div style={{ fontSize: '10px', color: '#94a3b8', fontFamily: 'var(--font-mono)', textTransform: 'uppercase' }}>Comments Thread</div>
              <div style={{ fontSize: '15px', fontWeight: 800, color: '#f8fafc', fontFamily: 'var(--font-mono)' }}>
                {commentsCount.toLocaleString()}
              </div>
            </div>
          </div>

          <div style={{ backgroundColor: '#0d1322', padding: '10px 16px', display: 'flex', alignItems: 'center', gap: '10px' }}>
            <div style={{ color: '#44f343', backgroundColor: 'rgba(68, 243, 67, 0.12)', padding: '7px', borderRadius: '6px' }}>
              <FiShare2 size={16} />
            </div>
            <div>
              <div style={{ fontSize: '10px', color: '#94a3b8', fontFamily: 'var(--font-mono)', textTransform: 'uppercase' }}>Shares / Retweets</div>
              <div style={{ fontSize: '15px', fontWeight: 800, color: '#f8fafc', fontFamily: 'var(--font-mono)' }}>
                {sharesCount.toLocaleString()}
              </div>
            </div>
          </div>

          <div style={{ backgroundColor: '#0d1322', padding: '10px 16px', display: 'flex', alignItems: 'center', gap: '10px' }}>
            <div style={{ color: '#f19d19', backgroundColor: 'rgba(241, 157, 25, 0.12)', padding: '7px', borderRadius: '6px' }}>
              <FiEye size={16} />
            </div>
            <div>
              <div style={{ fontSize: '10px', color: '#94a3b8', fontFamily: 'var(--font-mono)', textTransform: 'uppercase' }}>Views / Reach</div>
              <div style={{ fontSize: '15px', fontWeight: 800, color: '#f8fafc', fontFamily: 'var(--font-mono)' }}>
                {viewsCount > 0 ? viewsCount.toLocaleString() : '—'}
              </div>
            </div>
          </div>
        </div>

        {/* Modal Navigation Tabs */}
        <div
          style={{
            display: 'flex',
            borderBottom: '1px solid rgba(255, 255, 255, 0.08)',
            backgroundColor: 'rgba(10, 14, 25, 0.95)',
            padding: '0 16px',
            gap: '8px',
          }}
        >
          <button
            type="button"
            onClick={() => setActiveTab('thread')}
            style={{
              padding: '12px 16px',
              backgroundColor: 'transparent',
              border: 'none',
              borderBottom: activeTab === 'thread' ? '2.5px solid #38bdf8' : '2.5px solid transparent',
              color: activeTab === 'thread' ? '#38bdf8' : '#94a3b8',
              fontWeight: 700,
              fontSize: '12px',
              fontFamily: 'var(--font-mono)',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '6px',
            }}
          >
            <FiMessageSquare size={13} />
            <span>FULL COMMENT THREAD</span>
            <span
              style={{
                backgroundColor: activeTab === 'thread' ? 'rgba(56, 189, 248, 0.2)' : 'rgba(255, 255, 255, 0.07)',
                padding: '1px 6px',
                borderRadius: '10px',
                fontSize: '10px',
              }}
            >
              {comments.length}
            </span>
          </button>

          <button
            type="button"
            onClick={() => setActiveTab('likers')}
            style={{
              padding: '12px 16px',
              backgroundColor: 'transparent',
              border: 'none',
              borderBottom: activeTab === 'likers' ? '2.5px solid #ec4899' : '2.5px solid transparent',
              color: activeTab === 'likers' ? '#ec4899' : '#94a3b8',
              fontWeight: 700,
              fontSize: '12px',
              fontFamily: 'var(--font-mono)',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '6px',
            }}
          >
            <FiHeart size={13} />
            <span>LIKERS &amp; ENGAGERS</span>
            <span
              style={{
                backgroundColor: activeTab === 'likers' ? 'rgba(236, 72, 153, 0.2)' : 'rgba(255, 255, 255, 0.07)',
                padding: '1px 6px',
                borderRadius: '10px',
                fontSize: '10px',
              }}
            >
              {likesCount > 0 ? likesCount : engagers.length}
            </span>
          </button>

          <button
            type="button"
            onClick={() => setActiveTab('content')}
            style={{
              padding: '12px 16px',
              backgroundColor: 'transparent',
              border: 'none',
              borderBottom: activeTab === 'content' ? '2.5px solid #44f343' : '2.5px solid transparent',
              color: activeTab === 'content' ? '#44f343' : '#94a3b8',
              fontWeight: 700,
              fontSize: '12px',
              fontFamily: 'var(--font-mono)',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '6px',
            }}
          >
            <FiImage size={13} />
            <span>POST CONTENT &amp; MEDIA</span>
            {post.media_assets?.length > 0 && (
              <span
                style={{
                  backgroundColor: 'rgba(68, 243, 67, 0.2)',
                  color: '#44f343',
                  padding: '1px 6px',
                  borderRadius: '10px',
                  fontSize: '10px',
                }}
              >
                {post.media_assets.length} MEDIA
              </span>
            )}
          </button>

          <button
            type="button"
            onClick={() => setActiveTab('multimodal')}
            style={{
              padding: '12px 16px',
              backgroundColor: 'transparent',
              border: 'none',
              borderBottom: activeTab === 'multimodal' ? '2.5px solid #c084fc' : '2.5px solid transparent',
              color: activeTab === 'multimodal' ? '#c084fc' : '#94a3b8',
              fontWeight: 700,
              fontSize: '12px',
              fontFamily: 'var(--font-mono)',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '6px',
            }}
          >
            <FiZap size={13} color={activeTab === 'multimodal' ? '#c084fc' : '#94a3b8'} />
            <span>MULTIMODAL INTELLIGENCE</span>
            {(post.visual_analysis || post.ocr_text || post.audio_transcript) && (
              <span
                style={{
                  backgroundColor: 'rgba(192, 132, 252, 0.2)',
                  color: '#c084fc',
                  padding: '1px 6px',
                  borderRadius: '10px',
                  fontSize: '10px',
                }}
              >
                QWEN3-VL
              </span>
            )}
          </button>

          <button
            type="button"
            onClick={() => setActiveTab('raw')}
            style={{
              padding: '12px 16px',
              backgroundColor: 'transparent',
              border: 'none',
              borderBottom: activeTab === 'raw' ? '2.5px solid #f19d19' : '2.5px solid transparent',
              color: activeTab === 'raw' ? '#f19d19' : '#94a3b8',
              fontWeight: 700,
              fontSize: '12px',
              fontFamily: 'var(--font-mono)',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '6px',
            }}
          >
            <FiBarChart2 size={13} />
            <span>RAW SCRAPED PAYLOAD</span>
          </button>
        </div>

        {/* Modal Scrollable Body */}
        <div style={{ padding: '20px 24px', overflowY: 'auto', flex: 1, backgroundColor: '#070a13' }}>
          {loading && !data ? (
            <div style={{ padding: '40px', textAlign: 'center', color: '#94a3b8', fontFamily: 'var(--font-mono)' }}>
              <div className="vault-spinner" style={{ margin: '0 auto 16px' }} />
              <div>Loading complete intelligence dossier from PostgreSQL vault...</div>
            </div>
          ) : null}

          {error && !data ? (
            <div
              style={{
                padding: '16px',
                backgroundColor: 'rgba(239, 68, 68, 0.1)',
                border: '1px solid rgba(239, 68, 68, 0.3)',
                borderRadius: '8px',
                color: '#f87171',
                fontSize: '13px',
                display: 'flex',
                alignItems: 'center',
                gap: '10px',
              }}
            >
              <FiAlertTriangle size={18} />
              <span>{error}</span>
            </div>
          ) : null}

          {/* TAB 1: FULL COMMENT THREAD */}
          {activeTab === 'thread' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
              {/* Thread Telemetry & Filter Bar */}
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  flexWrap: 'wrap',
                  gap: '12px',
                  backgroundColor: 'rgba(15, 23, 42, 0.7)',
                  border: '1px solid rgba(255, 255, 255, 0.08)',
                  padding: '12px 16px',
                  borderRadius: '8px',
                }}
              >
                {/* Search Bar */}
                <div style={{ position: 'relative', flex: 1, minWidth: '220px' }}>
                  <FiSearch size={13} style={{ position: 'absolute', left: '10px', top: '50%', transform: 'translateY(-50%)', color: '#64748b' }} />
                  <input
                    type="text"
                    placeholder="Search comments by text or handle..."
                    value={commentSearch}
                    onChange={(e) => setCommentSearch(e.target.value)}
                    style={{
                      width: '100%',
                      backgroundColor: '#0a0f1d',
                      border: '1px solid rgba(255, 255, 255, 0.12)',
                      padding: '7px 12px 7px 32px',
                      borderRadius: '6px',
                      color: '#f8fafc',
                      fontSize: '12px',
                      fontFamily: 'var(--font-mono)',
                      outline: 'none',
                    }}
                  />
                </div>

                {/* Bot Filter Pills */}
                <div style={{ display: 'flex', gap: '6px', alignItems: 'center' }}>
                  <button
                    type="button"
                    onClick={() => setBotFilter('all')}
                    style={{
                      padding: '5px 10px',
                      borderRadius: '5px',
                      fontSize: '11px',
                      fontFamily: 'var(--font-mono)',
                      fontWeight: 600,
                      cursor: 'pointer',
                      backgroundColor: botFilter === 'all' ? 'rgba(56, 189, 248, 0.2)' : 'rgba(255, 255, 255, 0.05)',
                      color: botFilter === 'all' ? '#38bdf8' : '#94a3b8',
                      border: botFilter === 'all' ? '1px solid rgba(56, 189, 248, 0.5)' : '1px solid rgba(255, 255, 255, 0.1)',
                    }}
                  >
                    All ({comments.length})
                  </button>

                  <button
                    type="button"
                    onClick={() => setBotFilter('bot_only')}
                    style={{
                      padding: '5px 10px',
                      borderRadius: '5px',
                      fontSize: '11px',
                      fontFamily: 'var(--font-mono)',
                      fontWeight: 600,
                      cursor: 'pointer',
                      backgroundColor: botFilter === 'bot_only' ? 'rgba(239, 68, 68, 0.25)' : 'rgba(255, 255, 255, 0.05)',
                      color: botFilter === 'bot_only' ? '#ef4444' : '#94a3b8',
                      border: botFilter === 'bot_only' ? '1px solid rgba(239, 68, 68, 0.5)' : '1px solid rgba(255, 255, 255, 0.1)',
                    }}
                  >
                    ⚠️ Bots ({summary.bot_comments_count ?? comments.filter(c => c.is_bot_suspected).length})
                  </button>

                  <button
                    type="button"
                    onClick={() => setBotFilter('human_only')}
                    style={{
                      padding: '5px 10px',
                      borderRadius: '5px',
                      fontSize: '11px',
                      fontFamily: 'var(--font-mono)',
                      fontWeight: 600,
                      cursor: 'pointer',
                      backgroundColor: botFilter === 'human_only' ? 'rgba(68, 243, 67, 0.2)' : 'rgba(255, 255, 255, 0.05)',
                      color: botFilter === 'human_only' ? '#44f343' : '#94a3b8',
                      border: botFilter === 'human_only' ? '1px solid rgba(68, 243, 67, 0.5)' : '1px solid rgba(255, 255, 255, 0.1)',
                    }}
                  >
                    Humans
                  </button>
                </div>

                {/* Sort selector */}
                <select
                  value={commentSort}
                  onChange={(e) => setCommentSort(e.target.value)}
                  style={{
                    backgroundColor: '#0a0f1d',
                    border: '1px solid rgba(255, 255, 255, 0.12)',
                    padding: '6px 10px',
                    borderRadius: '6px',
                    color: '#cbd5e1',
                    fontSize: '11.5px',
                    fontFamily: 'var(--font-mono)',
                    outline: 'none',
                    cursor: 'pointer',
                  }}
                >
                  <option value="chronological">Chronological (Oldest First)</option>
                  <option value="newest">Newest First</option>
                  <option value="toxicity">Highest Toxicity First</option>
                </select>
              </div>

              {/* Comments List */}
              {filteredComments.length === 0 ? (
                <div
                  style={{
                    padding: '40px 20px',
                    textAlign: 'center',
                    backgroundColor: 'rgba(15, 23, 42, 0.4)',
                    borderRadius: '8px',
                    border: '1px dashed rgba(255, 255, 255, 0.1)',
                  }}
                >
                  <FiMessageSquare size={32} color="#64748b" style={{ margin: '0 auto 10px' }} />
                  <div style={{ color: '#f8fafc', fontWeight: 600, fontSize: '14px' }}>No comments matched this filter</div>
                  <div style={{ color: '#94a3b8', fontSize: '12px', marginTop: '4px' }}>
                    {commentSearch ? `No comments contain query "${commentSearch}"` : 'This post does not currently have indexed comments in PostgreSQL.'}
                  </div>
                  {onOpenOsam && (
                    <button
                      type="button"
                      onClick={() => onOpenOsam(post.author_handle, post.platform)}
                      style={{
                        marginTop: '14px',
                        padding: '7px 14px',
                        backgroundColor: 'rgba(245, 158, 11, 0.15)',
                        border: '1px solid rgba(245, 158, 11, 0.4)',
                        borderRadius: '6px',
                        color: '#fbbf24',
                        cursor: 'pointer',
                        fontSize: '12px',
                        fontFamily: 'var(--font-mono)',
                        fontWeight: 700,
                      }}
                    >
                      ⚡ Ingest Entire Comment Thread via Osam
                    </button>
                  )}
                </div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                  {filteredComments.map((c, idx) => {
                    const commenterProfile = getPlatformProfileUrl(post.platform, c.author_handle);
                    const toxPct = Math.round((c.toxicity_score || 0) * 100);

                    return (
                      <div
                        key={c.id || idx}
                        style={{
                          backgroundColor: 'rgba(14, 20, 36, 0.75)',
                          border: c.is_bot_suspected
                            ? '1px solid rgba(239, 68, 68, 0.35)'
                            : '1px solid rgba(255, 255, 255, 0.07)',
                          borderRadius: '8px',
                          padding: '14px 18px',
                          transition: 'all 0.15s ease',
                        }}
                      >
                        {/* Commenter Meta Row */}
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '8px', flexWrap: 'wrap', gap: '8px' }}>
                          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                            <div
                              style={{
                                width: '26px',
                                height: '26px',
                                borderRadius: '50%',
                                backgroundColor: c.is_bot_suspected ? 'rgba(239, 68, 68, 0.2)' : 'rgba(56, 189, 248, 0.2)',
                                border: c.is_bot_suspected ? '1px solid #ef4444' : '1px solid #38bdf8',
                                display: 'flex',
                                alignItems: 'center',
                                justifyContent: 'center',
                                fontSize: '11px',
                                fontWeight: 700,
                                color: c.is_bot_suspected ? '#ef4444' : '#38bdf8',
                                fontFamily: 'var(--font-mono)',
                              }}
                            >
                              {(c.author_handle || 'U')[1] || 'U'}
                            </div>

                            <a
                              href={commenterProfile}
                              target="_blank"
                              rel="noreferrer"
                              style={{
                                color: '#38bdf8',
                                fontFamily: 'var(--font-mono)',
                                fontSize: '12px',
                                fontWeight: 700,
                                textDecoration: 'none',
                                display: 'inline-flex',
                                alignItems: 'center',
                                gap: '4px',
                              }}
                            >
                              @{c.author_handle || 'Anonymous'}
                              <FiExternalLink size={10} />
                            </a>

                            {c.is_bot_suspected ? (
                              <span
                                style={{
                                  backgroundColor: 'rgba(239, 68, 68, 0.15)',
                                  border: '1px solid rgba(239, 68, 68, 0.4)',
                                  color: '#ef4444',
                                  padding: '1px 6px',
                                  borderRadius: '3px',
                                  fontSize: '9.5px',
                                  fontFamily: 'var(--font-mono)',
                                  fontWeight: 700,
                                }}
                              >
                                ⚠️ BOT SUSPECTED
                              </span>
                            ) : (
                              <span
                                style={{
                                  backgroundColor: 'rgba(68, 243, 67, 0.1)',
                                  color: '#44f343',
                                  padding: '1px 6px',
                                  borderRadius: '3px',
                                  fontSize: '9.5px',
                                  fontFamily: 'var(--font-mono)',
                                  fontWeight: 600,
                                }}
                              >
                                VERIFIED HUMAN
                              </span>
                            )}
                          </div>

                          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                            {c.sentiment_score !== null && c.sentiment_score !== undefined && (
                              <span
                                style={{
                                  fontSize: '10px',
                                  fontFamily: 'var(--font-mono)',
                                  padding: '2px 6px',
                                  borderRadius: '4px',
                                  backgroundColor: c.sentiment_score > 0.1
                                    ? 'rgba(68, 243, 67, 0.15)'
                                    : c.sentiment_score < -0.1
                                    ? 'rgba(239, 68, 68, 0.15)'
                                    : 'rgba(255, 255, 255, 0.08)',
                                  color: c.sentiment_score > 0.1
                                    ? '#44f343'
                                    : c.sentiment_score < -0.1
                                    ? '#ef4444'
                                    : '#cbd5e1',
                                }}
                              >
                                SENTIMENT: {c.sentiment_score > 0 ? `+${c.sentiment_score.toFixed(2)}` : c.sentiment_score.toFixed(2)}
                              </span>
                            )}

                            {toxPct > 0 && (
                              <span
                                style={{
                                  fontSize: '10px',
                                  fontFamily: 'var(--font-mono)',
                                  color: toxPct > 50 ? '#ef4444' : '#f19d19',
                                  backgroundColor: toxPct > 50 ? 'rgba(239, 68, 68, 0.12)' : 'rgba(241, 157, 25, 0.12)',
                                  padding: '2px 6px',
                                  borderRadius: '4px',
                                }}
                                title={`Toxicity score: ${c.toxicity_score}`}
                              >
                                TOXICITY: {toxPct}%
                              </span>
                            )}

                            <span
                              style={{
                                color: '#64748b',
                                fontSize: '10.5px',
                                fontFamily: 'var(--font-mono)',
                                display: 'inline-flex',
                                alignItems: 'center',
                                gap: '4px',
                              }}
                              title={formatTimestamp(c.commented_at)}
                            >
                              <FiClock size={11} />
                              {timeAgo(c.commented_at) || formatTimestamp(c.commented_at)}
                            </span>
                          </div>
                        </div>

                        {/* Comment Verbatim Text */}
                        <div
                          style={{
                            color: '#e2e8f0',
                            fontSize: '13px',
                            lineHeight: '1.55',
                            whiteSpace: 'pre-line',
                            wordBreak: 'break-word',
                          }}
                        >
                          {c.comment_text}
                        </div>

                        {/* Emotion Scores Chips if available */}
                        {c.emotion_scores && Object.keys(c.emotion_scores).length > 0 && (
                          <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap', marginTop: '10px', paddingTop: '8px', borderTop: '1px solid rgba(255, 255, 255, 0.05)' }}>
                            {Object.entries(c.emotion_scores).map(([emo, score]) => (
                              <span
                                key={emo}
                                style={{
                                  fontSize: '9.5px',
                                  fontFamily: 'var(--font-mono)',
                                  padding: '1px 5px',
                                  borderRadius: '3px',
                                  backgroundColor: 'rgba(255, 255, 255, 0.05)',
                                  color: '#94a3b8',
                                }}
                              >
                                {emo}: {Math.round(score * 100)}%
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          {/* TAB 2: LIKERS & ENGAGERS */}
          {activeTab === 'likers' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '18px' }}>
              {/* Likers Overview Card */}
              <div
                style={{
                  backgroundColor: 'rgba(15, 23, 42, 0.75)',
                  border: '1px solid rgba(236, 72, 153, 0.3)',
                  borderRadius: '10px',
                  padding: '18px 22px',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  flexWrap: 'wrap',
                  gap: '14px',
                }}
              >
                <div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px', color: '#ec4899', fontSize: '12px', fontFamily: 'var(--font-mono)', fontWeight: 700 }}>
                    <FiHeart size={16} />
                    <span>RECORDED SOCIAL ENDORSEMENTS &amp; LIKERS</span>
                  </div>
                  <div style={{ fontSize: '26px', fontWeight: 800, color: '#f8fafc', fontFamily: 'var(--font-mono)', marginTop: '4px' }}>
                    {likesCount.toLocaleString()} <span style={{ fontSize: '13px', color: '#94a3b8', fontWeight: 500 }}>Total Post Likes</span>
                  </div>
                  <p style={{ margin: '4px 0 0 0', fontSize: '11.5px', color: '#94a3b8', maxWidth: '500px' }}>
                    Telemetry reflects accounts that liked, upvoted, or explicitly endorsed this post across {post.platform?.toUpperCase() || 'the network'}.
                  </p>
                </div>

                {onOpenOsam && (
                  <button
                    type="button"
                    onClick={() => onOpenOsam(post.author_handle, post.platform)}
                    style={{
                      padding: '8px 16px',
                      backgroundColor: 'rgba(236, 72, 153, 0.15)',
                      border: '1px solid rgba(236, 72, 153, 0.45)',
                      borderRadius: '6px',
                      color: '#ec4899',
                      fontSize: '12px',
                      fontFamily: 'var(--font-mono)',
                      fontWeight: 700,
                      cursor: 'pointer',
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: '6px',
                    }}
                  >
                    <FiZap size={14} />
                    <span>DEEP SCRAPE LIKERS LIST</span>
                  </button>
                )}
              </div>

              {/* Explicit Likers Scraped List (if present) */}
              {likers.length > 0 && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                  <div style={{ fontSize: '12px', fontWeight: 700, color: '#ec4899', fontFamily: 'var(--font-mono)', textTransform: 'uppercase' }}>
                    Explicit Scraped Likers ({likers.length})
                  </div>
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(240px, 1fr))', gap: '10px' }}>
                    {likers.map((lk, idx) => {
                      const uHandle = lk.username || lk.handle || 'user';
                      const pUrl = getPlatformProfileUrl(post.platform, uHandle);
                      return (
                        <div
                          key={idx}
                          style={{
                            backgroundColor: 'rgba(14, 20, 36, 0.8)',
                            border: '1px solid rgba(255, 255, 255, 0.08)',
                            borderRadius: '6px',
                            padding: '10px 14px',
                            display: 'flex',
                            alignItems: 'center',
                            justifyContent: 'space-between',
                          }}
                        >
                          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                            <div
                              style={{
                                width: '28px',
                                height: '28px',
                                borderRadius: '50%',
                                backgroundColor: 'rgba(236, 72, 153, 0.15)',
                                color: '#ec4899',
                                display: 'flex',
                                alignItems: 'center',
                                justifyContent: 'center',
                                fontSize: '11px',
                                fontWeight: 700,
                              }}
                            >
                              {uHandle[0]?.toUpperCase() || 'U'}
                            </div>
                            <div>
                              <div style={{ fontSize: '12px', fontWeight: 700, color: '#f8fafc', fontFamily: 'var(--font-mono)' }}>
                                {lk.full_name || uHandle}
                              </div>
                              <div style={{ fontSize: '10.5px', color: '#ec4899', fontFamily: 'var(--font-mono)' }}>
                                @{uHandle}
                              </div>
                            </div>
                          </div>

                          <a href={pUrl} target="_blank" rel="noreferrer" style={{ color: '#94a3b8' }}>
                            <FiExternalLink size={12} />
                          </a>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}

              {/* Interacting Accounts / Engagers Table */}
              <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <div style={{ fontSize: '12px', fontWeight: 700, color: '#38bdf8', fontFamily: 'var(--font-mono)', textTransform: 'uppercase' }}>
                    Interacting Engagers &amp; Commenters ({engagers.length} Unique Accounts)
                  </div>
                  <span style={{ fontSize: '11px', color: '#64748b', fontFamily: 'var(--font-mono)' }}>
                    Extracted from thread telemetry
                  </span>
                </div>

                {engagers.length === 0 ? (
                  <div
                    style={{
                      padding: '24px',
                      textAlign: 'center',
                      backgroundColor: 'rgba(15, 23, 42, 0.4)',
                      borderRadius: '8px',
                      color: '#94a3b8',
                      fontSize: '12.5px',
                    }}
                  >
                    No secondary interacting accounts indexed yet for this post.
                  </div>
                ) : (
                  <div style={{ overflowX: 'auto', backgroundColor: 'rgba(14, 20, 36, 0.8)', borderRadius: '8px', border: '1px solid rgba(255, 255, 255, 0.08)' }}>
                    <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left', fontSize: '12px', fontFamily: 'var(--font-mono)' }}>
                      <thead>
                        <tr style={{ borderBottom: '1px solid rgba(255, 255, 255, 0.08)', backgroundColor: '#090d18' }}>
                          <th style={{ padding: '10px 14px', color: '#94a3b8', fontWeight: 700 }}>ACCOUNT</th>
                          <th style={{ padding: '10px 14px', color: '#94a3b8', fontWeight: 700 }}>INTERACTION</th>
                          <th style={{ padding: '10px 14px', color: '#94a3b8', fontWeight: 700 }}>COMMENTS</th>
                          <th style={{ padding: '10px 14px', color: '#94a3b8', fontWeight: 700 }}>AVG TOXICITY</th>
                          <th style={{ padding: '10px 14px', color: '#94a3b8', fontWeight: 700 }}>BOT SUSPECTED</th>
                          <th style={{ padding: '10px 14px', color: '#94a3b8', fontWeight: 700, textAlign: 'right' }}>PROFILE</th>
                        </tr>
                      </thead>
                      <tbody>
                        {engagers.map((eg, idx) => {
                          const pUrl = getPlatformProfileUrl(post.platform, eg.handle);
                          const tox = Math.round((eg.avg_toxicity || 0) * 100);

                          return (
                            <tr
                              key={idx}
                              style={{
                                borderBottom: idx < engagers.length - 1 ? '1px solid rgba(255, 255, 255, 0.04)' : 'none',
                              }}
                            >
                              <td style={{ padding: '10px 14px', color: '#38bdf8', fontWeight: 600 }}>
                                @{eg.handle}
                              </td>
                              <td style={{ padding: '10px 14px', color: '#cbd5e1' }}>
                                {eg.interaction_type || 'commented'}
                              </td>
                              <td style={{ padding: '10px 14px', color: '#f8fafc', fontWeight: 700 }}>
                                {eg.comments_count}
                              </td>
                              <td style={{ padding: '10px 14px' }}>
                                <span style={{ color: tox > 40 ? '#ef4444' : '#b0d1c6' }}>
                                  {tox}%
                                </span>
                              </td>
                              <td style={{ padding: '10px 14px' }}>
                                {eg.is_bot_suspected ? (
                                  <span style={{ color: '#ef4444', backgroundColor: 'rgba(239, 68, 68, 0.15)', padding: '2px 6px', borderRadius: '3px', fontSize: '10px', fontWeight: 700 }}>
                                    YES
                                  </span>
                                ) : (
                                  <span style={{ color: '#44f343', fontSize: '10px' }}>
                                    CLEAN
                                  </span>
                                )}
                              </td>
                              <td style={{ padding: '10px 14px', textAlign: 'right' }}>
                                <a
                                  href={pUrl}
                                  target="_blank"
                                  rel="noreferrer"
                                  style={{
                                    color: '#38bdf8',
                                    textDecoration: 'none',
                                    display: 'inline-flex',
                                    alignItems: 'center',
                                    gap: '3px',
                                  }}
                                >
                                  <span>VIEW</span>
                                  <FiExternalLink size={10} />
                                </a>
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* TAB 3: POST CONTENT & MEDIA */}
          {activeTab === 'content' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '18px' }}>
              {/* Author & Source Card */}
              <div
                style={{
                  backgroundColor: 'rgba(15, 23, 42, 0.75)',
                  border: '1px solid rgba(255, 255, 255, 0.08)',
                  borderRadius: '10px',
                  padding: '18px 22px',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'flex-start',
                  flexWrap: 'wrap',
                  gap: '12px',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                  <div
                    style={{
                      width: '46px',
                      height: '46px',
                      borderRadius: '50%',
                      backgroundColor: 'rgba(56, 189, 248, 0.15)',
                      border: '1.5px solid #38bdf8',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      fontSize: '18px',
                      fontWeight: 800,
                      color: '#38bdf8',
                      fontFamily: 'var(--font-mono)',
                    }}
                  >
                    {(post.author_handle || 'U')[1]?.toUpperCase() || 'U'}
                  </div>
                  <div>
                    <div style={{ fontSize: '15px', fontWeight: 800, color: '#f8fafc' }}>
                      {post.author_name || post.author_handle}
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginTop: '2px' }}>
                      <a
                        href={getPlatformProfileUrl(post.platform, post.author_handle)}
                        target="_blank"
                        rel="noreferrer"
                        style={{ color: '#38bdf8', fontSize: '12px', fontFamily: 'var(--font-mono)', textDecoration: 'none' }}
                      >
                        @{post.author_handle}
                      </a>
                      <span style={{ color: '#64748b' }}>•</span>
                      <span style={{ color: '#b0d1c6', fontSize: '11px', fontFamily: 'var(--font-mono)' }}>
                        {post.platform?.toUpperCase()}
                      </span>
                    </div>
                  </div>
                </div>

                <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: '4px', fontSize: '11px', fontFamily: 'var(--font-mono)', color: '#94a3b8' }}>
                  <div>Posted: <strong style={{ color: '#cbd5e1' }}>{formatTimestamp(post.posted_at)}</strong></div>
                  <div>Scraped: <strong style={{ color: '#cbd5e1' }}>{formatTimestamp(post.scraped_at)}</strong></div>
                </div>
              </div>

              {/* Full Content Text */}
              <div
                style={{
                  backgroundColor: 'rgba(10, 14, 25, 0.95)',
                  border: '1px solid rgba(255, 255, 255, 0.08)',
                  borderRadius: '10px',
                  padding: '18px 22px',
                }}
              >
                <div style={{ fontSize: '11px', fontWeight: 700, color: '#38bdf8', fontFamily: 'var(--font-mono)', marginBottom: '8px', textTransform: 'uppercase' }}>
                  Verbatim Content Text
                </div>
                <div
                  style={{
                    fontSize: '14.5px',
                    color: '#f8fafc',
                    lineHeight: '1.65',
                    whiteSpace: 'pre-line',
                    wordBreak: 'break-word',
                  }}
                >
                  {post.content_text || 'No post text present.'}
                </div>
              </div>

              {/* Media Gallery (Images / Videos) */}
              {post.media_assets && post.media_assets.length > 0 && (
                <div
                  style={{
                    backgroundColor: 'rgba(15, 23, 42, 0.75)',
                    border: '1px solid rgba(68, 243, 67, 0.3)',
                    borderRadius: '10px',
                    padding: '18px 22px',
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px', color: '#44f343', fontSize: '12px', fontWeight: 700, fontFamily: 'var(--font-mono)', marginBottom: '12px' }}>
                    <FiImage size={15} />
                    <span>ATTACHED MEDIA ASSETS ({post.media_assets.length})</span>
                  </div>

                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(180px, 1fr))', gap: '12px' }}>
                    {post.media_assets.map((asset, mIdx) => {
                      const mUrl = typeof asset === 'string' ? asset : (asset.url || asset.local_path || '');
                      const isVideo = asset.type === 'video' || (typeof mUrl === 'string' && mUrl.match(/\.(mp4|webm|mov)$/i));

                      return (
                        <div
                          key={mIdx}
                          style={{
                            position: 'relative',
                            backgroundColor: '#070a12',
                            borderRadius: '8px',
                            overflow: 'hidden',
                            border: '1px solid rgba(255, 255, 255, 0.1)',
                            aspectRatio: '16/10',
                            display: 'flex',
                            alignItems: 'center',
                            justifyContent: 'center',
                            cursor: 'pointer',
                          }}
                          onClick={() => setLightboxImage(mUrl)}
                        >
                          {isVideo ? (
                            <div style={{ textAlign: 'center', color: '#38bdf8' }}>
                              <FiEye size={24} />
                              <div style={{ fontSize: '10px', marginTop: '4px' }}>VIDEO ASSET</div>
                            </div>
                          ) : (
                            <img
                              src={mUrl}
                              alt={`Media asset ${mIdx + 1}`}
                              style={{ width: '100%', height: '100%', objectFit: 'cover' }}
                              onError={(e) => {
                                e.currentTarget.style.display = 'none';
                                e.currentTarget.parentElement.innerHTML = `<span style="font-size:10px;color:#94a3b8;padding:10px;text-align:center;">Media URL: ${mUrl.slice(0, 30)}...</span>`;
                              }}
                            />
                          )}
                          <div
                            style={{
                              position: 'absolute',
                              bottom: '6px',
                              right: '6px',
                              backgroundColor: 'rgba(0,0,0,0.7)',
                              padding: '2px 6px',
                              borderRadius: '4px',
                              color: '#fff',
                              fontSize: '10px',
                            }}
                          >
                            <FiMaximize2 size={10} />
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}

              {/* Emotion & Demographics 2-Col Split */}
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '14px' }}>
                {/* Emotion Breakdown */}
                <div
                  style={{
                    backgroundColor: 'rgba(15, 23, 42, 0.75)',
                    border: '1px solid rgba(255, 255, 255, 0.08)',
                    borderRadius: '10px',
                    padding: '16px 20px',
                  }}
                >
                  <div style={{ fontSize: '11px', fontWeight: 700, color: '#f19d19', fontFamily: 'var(--font-mono)', marginBottom: '10px', textTransform: 'uppercase' }}>
                    Dominant Emotion &amp; Stance
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '12px' }}>
                    <span style={{ fontSize: '18px', fontWeight: 800, color: '#f8fafc', fontFamily: 'var(--font-mono)', textTransform: 'capitalize' }}>
                      {post.primary_emotion || 'Neutral Stance'}
                    </span>
                    {post.sentiment_score !== null && (
                      <span
                        style={{
                          fontSize: '11px',
                          fontFamily: 'var(--font-mono)',
                          padding: '2px 8px',
                          borderRadius: '4px',
                          backgroundColor: post.sentiment_score > 0.1 ? 'rgba(68, 243, 67, 0.15)' : 'rgba(239, 68, 68, 0.15)',
                          color: post.sentiment_score > 0.1 ? '#44f343' : '#ef4444',
                        }}
                      >
                        Score: {post.sentiment_score?.toFixed(2)}
                      </span>
                    )}
                  </div>

                  {post.emotion_scores && (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                      {Object.entries(post.emotion_scores).map(([emo, score]) => {
                        const pct = Math.round(score * 100);
                        return (
                          <div key={emo} style={{ fontSize: '11px', fontFamily: 'var(--font-mono)' }}>
                            <div style={{ display: 'flex', justifyContent: 'space-between', color: '#94a3b8', marginBottom: '2px' }}>
                              <span style={{ textTransform: 'capitalize' }}>{emo}</span>
                              <span style={{ color: '#cbd5e1' }}>{pct}%</span>
                            </div>
                            <div style={{ width: '100%', height: '4px', backgroundColor: 'rgba(255, 255, 255, 0.08)', borderRadius: '2px', overflow: 'hidden' }}>
                              <div style={{ width: `${pct}%`, height: '100%', backgroundColor: '#f19d19', borderRadius: '2px' }} />
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>

                {/* Demographics Card */}
                <div
                  style={{
                    backgroundColor: 'rgba(15, 23, 42, 0.75)',
                    border: '1px solid rgba(255, 255, 255, 0.08)',
                    borderRadius: '10px',
                    padding: '16px 20px',
                  }}
                >
                  <div style={{ fontSize: '11px', fontWeight: 700, color: '#38bdf8', fontFamily: 'var(--font-mono)', marginBottom: '10px', textTransform: 'uppercase' }}>
                    Author Profiling &amp; Demographics
                  </div>

                  <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', fontSize: '12px', fontFamily: 'var(--font-mono)' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', borderBottom: '1px solid rgba(255, 255, 255, 0.04)', paddingBottom: '6px' }}>
                      <span style={{ color: '#94a3b8' }}>Country / GEO:</span>
                      <span style={{ color: '#f8fafc', fontWeight: 600 }}>{post.author_demographics?.country || 'Global / India'}</span>
                    </div>
                    <div style={{ display: 'flex', justifyContent: 'space-between', borderBottom: '1px solid rgba(255, 255, 255, 0.04)', paddingBottom: '6px' }}>
                      <span style={{ color: '#94a3b8' }}>Age Bracket:</span>
                      <span style={{ color: '#f8fafc', fontWeight: 600 }}>{post.author_demographics?.age_bracket || '25-34'}</span>
                    </div>
                    <div style={{ display: 'flex', justifyContent: 'space-between', borderBottom: '1px solid rgba(255, 255, 255, 0.04)', paddingBottom: '6px' }}>
                      <span style={{ color: '#94a3b8' }}>Language:</span>
                      <span style={{ color: '#f8fafc', fontWeight: 600 }}>{post.author_demographics?.language || 'en'}</span>
                    </div>
                    <div style={{ display: 'flex', justifyContent: 'space-between', paddingBottom: '6px' }}>
                      <span style={{ color: '#94a3b8' }}>Sector Focus:</span>
                      <span style={{ color: '#38bdf8', fontWeight: 600 }}>{post.author_demographics?.interest || 'General / Defense'}</span>
                    </div>
                  </div>
                </div>
              </div>

              {/* Engagement Growth History (if snapshots exist) */}
              {history.length > 0 && (
                <div
                  style={{
                    backgroundColor: 'rgba(15, 23, 42, 0.75)',
                    border: '1px solid rgba(255, 255, 255, 0.08)',
                    borderRadius: '10px',
                    padding: '16px 20px',
                  }}
                >
                  <div style={{ fontSize: '11px', fontWeight: 700, color: '#44f343', fontFamily: 'var(--font-mono)', marginBottom: '8px', textTransform: 'uppercase' }}>
                    Time-Series Engagement Snapshots ({history.length} Points)
                  </div>
                  <div style={{ overflowX: 'auto' }}>
                    <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '11.5px', fontFamily: 'var(--font-mono)', textAlign: 'left' }}>
                      <thead>
                        <tr style={{ color: '#64748b', borderBottom: '1px solid rgba(255,255,255,0.06)' }}>
                          <th style={{ padding: '6px 10px' }}>TIMESTAMP</th>
                          <th style={{ padding: '6px 10px' }}>VIEWS</th>
                          <th style={{ padding: '6px 10px' }}>LIKES</th>
                          <th style={{ padding: '6px 10px' }}>COMMENTS</th>
                          <th style={{ padding: '6px 10px' }}>SHARES</th>
                        </tr>
                      </thead>
                      <tbody>
                        {history.map((h, hIdx) => (
                          <tr key={hIdx} style={{ borderBottom: '1px solid rgba(255,255,255,0.03)' }}>
                            <td style={{ padding: '6px 10px', color: '#cbd5e1' }}>{formatTimestamp(h.snapshot_at)}</td>
                            <td style={{ padding: '6px 10px', color: '#f19d19' }}>{h.views.toLocaleString()}</td>
                            <td style={{ padding: '6px 10px', color: '#ec4899' }}>{h.likes.toLocaleString()}</td>
                            <td style={{ padding: '6px 10px', color: '#38bdf8' }}>{h.comments.toLocaleString()}</td>
                            <td style={{ padding: '6px 10px', color: '#44f343' }}>{h.shares.toLocaleString()}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* TAB: MULTIMODAL INTELLIGENCE (QWEN3-VL & NEMOTRON) */}
          {activeTab === 'multimodal' && (() => {
            const va = typeof post.visual_analysis === 'string'
              ? (() => { try { return JSON.parse(post.visual_analysis); } catch { return {}; } })()
              : (post.visual_analysis || {});
            const ocr = va.ocr || {};
            const ocrBlocks = ocr.text_blocks || [];
            const entities = va.visual_entities || [];
            const people = va.people || [];
            const visualMsg = va.visual_message || {};
            const meme = va.meme_and_satire || {};
            const quality = va.image_quality || {};
            const contentType = va.content_type || {};
            const claims = va.claims_and_evidence || [];
            const uncertainties = va.uncertainties || [];
            const narrative = va.post_context_narrative || post.multimodal_context || '';
            const transcript = post.audio_transcript || '';

            return (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '18px' }}>
                {/* Engine Banner */}
                <div
                  style={{
                    backgroundColor: 'rgba(192, 132, 252, 0.08)',
                    border: '1px solid rgba(192, 132, 252, 0.35)',
                    borderRadius: '10px',
                    padding: '16px 20px',
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                    flexWrap: 'wrap',
                    gap: '12px',
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                    <div style={{ backgroundColor: 'rgba(192, 132, 252, 0.2)', padding: '8px', borderRadius: '8px', color: '#c084fc' }}>
                      <FiZap size={18} />
                    </div>
                    <div>
                      <div style={{ fontSize: '13px', fontWeight: 800, color: '#f8fafc', fontFamily: 'var(--font-mono)' }}>
                        TRINETRA-SENTINEL MULTIMODAL PERCEPTION
                      </div>
                      <div style={{ fontSize: '11px', color: '#cbd5e1' }}>
                        Qwen/Qwen3-VL-4B-Instruct (4-Bit NF4) &amp; nvidia/nemotron-3.5-asr-streaming-0.6b
                      </div>
                    </div>
                  </div>

                  <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                    {contentType.primary && (
                      <span style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', padding: '3px 8px', borderRadius: '4px', backgroundColor: 'rgba(56, 189, 248, 0.15)', color: '#38bdf8', border: '1px solid rgba(56, 189, 248, 0.3)' }}>
                        TYPE: {contentType.primary} {contentType.confidence ? `(${Math.round(contentType.confidence * 100)}%)` : ''}
                      </span>
                    )}
                    {visualMsg.stance && (
                      <span style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', padding: '3px 8px', borderRadius: '4px', backgroundColor: visualMsg.stance === 'SUPPORTIVE' ? 'rgba(68, 243, 67, 0.15)' : visualMsg.stance === 'AGAINST' ? 'rgba(239, 68, 68, 0.15)' : 'rgba(245, 158, 11, 0.15)', color: visualMsg.stance === 'SUPPORTIVE' ? '#44f343' : visualMsg.stance === 'AGAINST' ? '#ef4444' : '#fbbf24', border: '1px solid rgba(255, 255, 255, 0.1)' }}>
                        STANCE: {visualMsg.stance}
                      </span>
                    )}
                    {quality.overall && (
                      <span style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', padding: '3px 8px', borderRadius: '4px', backgroundColor: 'rgba(255, 255, 255, 0.08)', color: '#94a3b8' }}>
                        QUALITY: {quality.overall}
                      </span>
                    )}
                  </div>
                </div>

                {/* Visual Context Narrative */}
                {narrative && (
                  <div
                    style={{
                      backgroundColor: 'rgba(15, 23, 42, 0.75)',
                      border: '1px solid rgba(255, 255, 255, 0.08)',
                      borderRadius: '10px',
                      padding: '18px 22px',
                    }}
                  >
                    <div style={{ fontSize: '11px', fontWeight: 700, color: '#c084fc', fontFamily: 'var(--font-mono)', marginBottom: '8px', textTransform: 'uppercase' }}>
                      Multimodal Context Narrative
                    </div>
                    <div style={{ fontSize: '14px', color: '#f8fafc', lineHeight: '1.6', whiteSpace: 'pre-line' }}>
                      {narrative}
                    </div>
                  </div>
                )}

                {/* OCR & Transcription 2-Col Split */}
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '14px' }}>
                  {/* OCR Extraction */}
                  <div
                    style={{
                      backgroundColor: 'rgba(15, 23, 42, 0.75)',
                      border: '1px solid rgba(255, 255, 255, 0.08)',
                      borderRadius: '10px',
                      padding: '16px 20px',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '10px' }}>
                      <span style={{ fontSize: '11px', fontWeight: 700, color: '#38bdf8', fontFamily: 'var(--font-mono)', textTransform: 'uppercase' }}>
                        Extracted Visible OCR Text
                      </span>
                      {ocr.detected && (
                        <span style={{ fontSize: '10px', color: '#44f343', fontFamily: 'var(--font-mono)' }}>● TEXT DETECTED</span>
                      )}
                    </div>

                    <div style={{ backgroundColor: '#070a13', border: '1px solid rgba(255, 255, 255, 0.06)', borderRadius: '6px', padding: '12px', fontSize: '13px', color: '#cbd5e1', lineHeight: '1.5', minHeight: '60px', maxHeight: '160px', overflowY: 'auto', whiteSpace: 'pre-line' }}>
                      {post.ocr_text || ocr.full_text || 'No text detected inside visible media.'}
                    </div>

                    {/* Text Blocks with Translations if available */}
                    {ocrBlocks.length > 0 && (
                      <div style={{ marginTop: '12px', display: 'flex', flexDirection: 'column', gap: '6px' }}>
                        <div style={{ fontSize: '10px', color: '#94a3b8', fontFamily: 'var(--font-mono)', textTransform: 'uppercase' }}>
                          Detected Blocks ({ocrBlocks.length})
                        </div>
                        {ocrBlocks.slice(0, 5).map((tb, idx) => (
                          <div key={idx} style={{ backgroundColor: 'rgba(255, 255, 255, 0.03)', borderRadius: '4px', padding: '6px 8px', fontSize: '11px', fontFamily: 'var(--font-mono)' }}>
                            <div style={{ display: 'flex', justifyContent: 'space-between', color: '#38bdf8' }}>
                              <span>[{tb.script || 'LATIN'}] {tb.language || 'en'}</span>
                              {tb.confidence ? <span>{Math.round(tb.confidence * 100)}%</span> : null}
                            </div>
                            <div style={{ color: '#e2e8f0', marginTop: '2px' }}>{tb.text}</div>
                            {tb.translation_en && (
                              <div style={{ color: '#a7f3d0', fontSize: '10.5px', marginTop: '2px', fontStyle: 'italic' }}>
                                Translation: {tb.translation_en}
                              </div>
                            )}
                          </div>
                        ))}
                      </div>
                    )}
                  </div>

                  {/* Audio Transcription */}
                  <div
                    style={{
                      backgroundColor: 'rgba(15, 23, 42, 0.75)',
                      border: '1px solid rgba(255, 255, 255, 0.08)',
                      borderRadius: '10px',
                      padding: '16px 20px',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '10px' }}>
                      <span style={{ fontSize: '11px', fontWeight: 700, color: '#f19d19', fontFamily: 'var(--font-mono)', textTransform: 'uppercase' }}>
                        Nemotron ASR Audio Transcript
                      </span>
                      {transcript ? (
                        <span style={{ fontSize: '10px', color: '#44f343', fontFamily: 'var(--font-mono)' }}>● AUDIO TRANSCRIBED</span>
                      ) : (
                        <span style={{ fontSize: '10px', color: '#64748b', fontFamily: 'var(--font-mono)' }}>NO AUDIO TRACK</span>
                      )}
                    </div>

                    <div style={{ backgroundColor: '#070a13', border: '1px solid rgba(255, 255, 255, 0.06)', borderRadius: '6px', padding: '12px', fontSize: '13px', color: '#cbd5e1', lineHeight: '1.5', minHeight: '60px', maxHeight: '160px', overflowY: 'auto', whiteSpace: 'pre-line' }}>
                      {transcript || 'No spoken audio track detected in attached post media.'}
                    </div>

                    {meme.is_meme_or_satire && (
                      <div style={{ marginTop: '12px', backgroundColor: 'rgba(245, 158, 11, 0.08)', border: '1px solid rgba(245, 158, 11, 0.25)', borderRadius: '6px', padding: '8px 10px' }}>
                        <div style={{ fontSize: '10px', fontWeight: 700, color: '#fbbf24', fontFamily: 'var(--font-mono)' }}>
                          🎭 MEME / SATIRE DETECTED: {meme.format || 'MEME'}
                        </div>
                        {meme.template && <div style={{ fontSize: '11px', color: '#cbd5e1', marginTop: '2px' }}>Template: {meme.template}</div>}
                        {meme.explanation && <div style={{ fontSize: '11px', color: '#94a3b8', marginTop: '2px' }}>{meme.explanation}</div>}
                      </div>
                    )}
                  </div>
                </div>

                {/* Visual Entities & People */}
                {entities.length > 0 && (
                  <div
                    style={{
                      backgroundColor: 'rgba(15, 23, 42, 0.75)',
                      border: '1px solid rgba(255, 255, 255, 0.08)',
                      borderRadius: '10px',
                      padding: '16px 20px',
                    }}
                  >
                    <div style={{ fontSize: '11px', fontWeight: 700, color: '#44f343', fontFamily: 'var(--font-mono)', marginBottom: '10px', textTransform: 'uppercase' }}>
                      Observable Visual Entities &amp; Badges ({entities.length})
                    </div>
                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))', gap: '8px' }}>
                      {entities.map((ent, idx) => (
                        <div key={idx} style={{ backgroundColor: 'rgba(255, 255, 255, 0.03)', border: '1px solid rgba(255, 255, 255, 0.06)', borderRadius: '6px', padding: '8px 10px' }}>
                          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '10px', color: '#94a3b8', fontFamily: 'var(--font-mono)' }}>
                            <span>{ent.category}</span>
                            <span style={{ color: ent.visibility === 'CLEAR' ? '#44f343' : '#fbbf24' }}>{ent.visibility}</span>
                          </div>
                          <div style={{ fontSize: '13px', fontWeight: 700, color: '#f8fafc', marginTop: '3px' }}>
                            {ent.name}
                          </div>
                          {ent.evidence && (
                            <div style={{ fontSize: '10.5px', color: '#cbd5e1', marginTop: '3px' }}>
                              {ent.evidence}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            );
          })()}

          {/* TAB 4: RAW SCRAIPED PAYLOAD */}
          {activeTab === 'raw' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <div style={{ fontSize: '12px', fontWeight: 700, color: '#f19d19', fontFamily: 'var(--font-mono)' }}>
                  FULL VAULT JSON RECORD
                </div>
                <div style={{ display: 'flex', gap: '8px' }}>
                  <button
                    type="button"
                    onClick={copyDossierJson}
                    style={{
                      padding: '5px 10px',
                      backgroundColor: 'rgba(255, 255, 255, 0.05)',
                      border: '1px solid rgba(255, 255, 255, 0.12)',
                      borderRadius: '5px',
                      color: copied ? '#44f343' : '#b0d1c6',
                      fontSize: '11px',
                      fontFamily: 'var(--font-mono)',
                      cursor: 'pointer',
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: '4px',
                    }}
                  >
                    {copied ? <FiCheck size={11} /> : <FiCopy size={11} />}
                    <span>{copied ? 'COPIED' : 'COPY JSON'}</span>
                  </button>

                  <button
                    type="button"
                    onClick={downloadJson}
                    style={{
                      padding: '5px 10px',
                      backgroundColor: 'rgba(31, 108, 198, 0.15)',
                      border: '1px solid rgba(31, 108, 198, 0.35)',
                      borderRadius: '5px',
                      color: '#38bdf8',
                      fontSize: '11px',
                      fontFamily: 'var(--font-mono)',
                      cursor: 'pointer',
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: '4px',
                    }}
                  >
                    <FiDownload size={11} />
                    <span>DOWNLOAD .JSON</span>
                  </button>
                </div>
              </div>

              <pre
                style={{
                  backgroundColor: '#05070f',
                  border: '1px solid rgba(255, 255, 255, 0.08)',
                  borderRadius: '8px',
                  padding: '16px',
                  fontSize: '11.5px',
                  fontFamily: 'var(--font-mono)',
                  color: '#b0d1c6',
                  overflowX: 'auto',
                  maxHeight: '500px',
                }}
              >
                {JSON.stringify(data || post, null, 2)}
              </pre>
            </div>
          )}
        </div>

        {/* Lightbox / Media Zoom Modal */}
        {lightboxImage && (
          <div
            style={{
              position: 'fixed',
              top: 0,
              left: 0,
              right: 0,
              bottom: 0,
              backgroundColor: 'rgba(0, 0, 0, 0.9)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              zIndex: 100001,
              padding: '20px',
            }}
            onClick={() => setLightboxImage(null)}
          >
            <div style={{ position: 'relative', maxWidth: '90vw', maxHeight: '90vh' }}>
              <img
                src={lightboxImage}
                alt="Enlarged media asset"
                style={{ maxWidth: '100%', maxHeight: '90vh', borderRadius: '8px', objectFit: 'contain' }}
              />
              <button
                type="button"
                onClick={() => setLightboxImage(null)}
                style={{
                  position: 'absolute',
                  top: '-12px',
                  right: '-12px',
                  backgroundColor: '#ef4444',
                  border: 'none',
                  borderRadius: '50%',
                  width: '32px',
                  height: '32px',
                  color: '#fff',
                  cursor: 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                }}
              >
                <FiX size={16} />
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
