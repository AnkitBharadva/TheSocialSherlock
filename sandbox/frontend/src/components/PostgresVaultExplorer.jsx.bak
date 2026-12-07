import React, { useState, useEffect, useMemo } from 'react';
import {
  FiDatabase,
  FiShield,
  FiSearch,
  FiFilter,
  FiRefreshCw,
  FiExternalLink,
  FiCopy,
  FiCheck,
  FiEye,
  FiMessageSquare,
  FiTwitter,
  FiInstagram,
  FiSend,
  FiGlobe,
  FiChevronLeft,
  FiChevronRight,
  FiMaximize2,
  FiX,
  FiTag,
  FiActivity,
  FiLayers,
  FiRadio,
  FiCheckCircle,
  FiAlertTriangle,
  FiUser,
  FiClock,
  FiThumbsUp,
  FiFileText,
  FiShare2,
  FiSliders,
  FiZap,
  FiCalendar,
  FiHash,
  FiDownload,
  FiHeart,
  FiImage
} from 'react-icons/fi';
import { api } from '../api';
import PostDossierModal from './PostDossierModal';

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

const PLATFORM_CONFIG = {
  reddit: {
    label: 'Reddit',
    color: '#ff4500',
    bg: 'rgba(255, 69, 0, 0.12)',
    border: 'rgba(255, 69, 0, 0.35)',
    icon: <FiGlobe size={13} />,
  },
  x: {
    label: 'X (Twitter)',
    color: '#38bdf8',
    bg: 'rgba(56, 189, 248, 0.12)',
    border: 'rgba(56, 189, 248, 0.35)',
    icon: <FiTwitter size={13} />,
  },
  twitter: {
    label: 'X (Twitter)',
    color: '#38bdf8',
    bg: 'rgba(56, 189, 248, 0.12)',
    border: 'rgba(56, 189, 248, 0.35)',
    icon: <FiTwitter size={13} />,
  },
  telegram: {
    label: 'Telegram',
    color: '#22d3ee',
    bg: 'rgba(34, 211, 238, 0.12)',
    border: 'rgba(34, 211, 238, 0.35)',
    icon: <FiSend size={13} />,
  },
  instagram: {
    label: 'Instagram',
    color: '#ec4899',
    bg: 'rgba(236, 72, 153, 0.12)',
    border: 'rgba(236, 72, 153, 0.35)',
    icon: <FiInstagram size={13} />,
  },
  facebook: {
    label: 'Facebook',
    color: '#60a5fa',
    bg: 'rgba(96, 165, 250, 0.12)',
    border: 'rgba(96, 165, 250, 0.35)',
    icon: <FiShare2 size={13} />,
  },
  youtube: {
    label: 'YouTube',
    color: '#ef4444',
    bg: 'rgba(239, 68, 68, 0.12)',
    border: 'rgba(239, 68, 68, 0.35)',
    icon: <FiGlobe size={13} />,
  },
};

export default function PostgresVaultExplorer() {
  const [activeTab, setActiveTab] = useState('social_posts');
  const [summary, setSummary] = useState(null);
  const [loadingSummary, setLoadingSummary] = useState(true);

  // Table records state
  const [records, setRecords] = useState([]);
  const [totalCount, setTotalCount] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(1);
  const [loadingRecords, setLoadingRecords] = useState(true);

  // Filters
  const [searchTerm, setSearchTerm] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [platformFilter, setPlatformFilter] = useState('all');
  const [selectedInvestigationId, setSelectedInvestigationId] = useState('');
  const [investigationList, setInvestigationList] = useState([]);

  // Inspection drawer state
  const [inspectingItem, setInspectingItem] = useState(null);
  const [inspectingPost, setInspectingPost] = useState(null);
  const [copiedField, setCopiedField] = useState(null);

  // Osam Deep Scrape Modal State
  const [showOsamModal, setShowOsamModal] = useState(false);
  const [osamPlatform, setOsamPlatform] = useState('instagram');
  const [osamTarget, setOsamTarget] = useState('');
  const [osamMaxPosts, setOsamMaxPosts] = useState(20);
  const [osamMaxComments, setOsamMaxComments] = useState(10);
  const [osamYearFilter, setOsamYearFilter] = useState('');
  const [osamMonthFilter, setOsamMonthFilter] = useState('');
  const [osamDownloadMedia, setOsamDownloadMedia] = useState(true);
  const [osamLoading, setOsamLoading] = useState(false);
  const [osamResult, setOsamResult] = useState(null);
  const [osamError, setOsamError] = useState(null);

  const handleLaunchOsamScrape = async (e) => {
    if (e) e.preventDefault();
    if (!osamTarget.trim()) return;
    setOsamLoading(true);
    setOsamError(null);
    setOsamResult(null);

    try {
      const payload = {
        investigation_id: selectedInvestigationId || undefined,
        platform: osamPlatform,
        target: osamTarget.trim(),
        max_posts: parseInt(osamMaxPosts, 10) || 20,
        max_comments: parseInt(osamMaxComments, 10) || 10,
        download_media: osamDownloadMedia,
      };
      if (osamYearFilter) payload.year_filter = parseInt(osamYearFilter, 10);
      if (osamMonthFilter) payload.month_filter = parseInt(osamMonthFilter, 10);

      const res = await api.osamDeepScrape(payload);
      if (res && res.success) {
        setOsamResult(res);
        fetchSummary();
        fetchRecords();
      } else {
        setOsamError(res?.error || 'Scraping mission finished with no results');
      }
    } catch (err) {
      setOsamError(err.message || 'Failed to complete Osam scraping mission');
    } finally {
      setOsamLoading(false);
    }
  };

  const openOsamForAuthor = (handle, platform) => {
    const clean = (handle || '').replace(/^@/, '').trim();
    setOsamTarget(clean);
    if (platform && ['instagram', 'x', 'twitter', 'reddit', 'facebook', 'telegram'].includes(platform.toLowerCase())) {
      setOsamPlatform(platform.toLowerCase() === 'twitter' ? 'x' : platform.toLowerCase());
    }
    setOsamResult(null);
    setOsamError(null);
    setShowOsamModal(true);
  };

  // Debounce search input
  useEffect(() => {
    const handler = setTimeout(() => {
      setDebouncedSearch(searchTerm);
      setPage(1);
    }, 350);
    return () => clearTimeout(handler);
  }, [searchTerm]);

  // Load summary and investigations list
  const fetchSummary = async () => {
    setLoadingSummary(true);
    try {
      const data = await api.getVaultSummary();
      setSummary(data);
    } catch (err) {
      console.error('Failed to load vault summary:', err);
    } finally {
      setLoadingSummary(false);
    }
  };

  const fetchInvestigationsList = async () => {
    try {
      const res = await api.getVaultRecords({ table: 'investigations', page: 1, page_size: 50 });
      if (res && res.records) {
        setInvestigationList(res.records);
      }
    } catch (err) {
      console.error('Failed to load investigations list:', err);
    }
  };

  useEffect(() => {
    fetchSummary();
    fetchInvestigationsList();
  }, []);

  // Fetch records whenever tab, page, or filters change
  const fetchRecords = async () => {
    setLoadingRecords(true);
    try {
      const params = {
        table: activeTab,
        page,
        page_size: 20,
      };
      if (debouncedSearch) params.search = debouncedSearch;
      if (selectedInvestigationId) params.investigation_id = selectedInvestigationId;
      if (activeTab === 'social_posts' && platformFilter !== 'all') {
        params.platform = platformFilter;
      }

      const res = await api.getVaultRecords(params);
      if (res) {
        setRecords(res.records || []);
        setTotalCount(res.total || 0);
        setTotalPages(res.total_pages || 1);
      }
    } catch (err) {
      console.error('Failed to load vault records:', err);
      setRecords([]);
      setTotalCount(0);
    } finally {
      setLoadingRecords(false);
    }
  };

  useEffect(() => {
    fetchRecords();
  }, [activeTab, page, debouncedSearch, platformFilter, selectedInvestigationId]);

  const handleTabChange = (newTab) => {
    setActiveTab(newTab);
    setPage(1);
    setSearchTerm('');
    setPlatformFilter('all');
  };

  const copyToClipboard = (text, fieldKey) => {
    if (!text) return;
    navigator.clipboard.writeText(text);
    setCopiedField(fieldKey);
    setTimeout(() => setCopiedField(null), 1800);
  };

  return (
    <div className="vault-explorer-root">
      {/* ─── Top Header & Summary Stats Deck ─────────────────────────────── */}
      <div className="vault-explorer-header">
        <div className="vault-header-left">
          <div className="vault-badge-pg">
            <FiDatabase size={13} color="#44f343" />
            <span>POSTGRESQL 16 • PORT 5436</span>
          </div>
          <h1 className="vault-explorer-title">CENTRAL INTELLIGENCE VAULT EXPLORER</h1>
          <p className="vault-explorer-subtitle">
            Direct real-time inspection of all multi-platform intelligence assets, verified social posts, news articles, comments, and knowledge graph entities.
          </p>
        </div>
        <div className="vault-header-actions">
          <button
            className="vault-deep-scrape-header-btn"
            onClick={() => {
              setOsamResult(null);
              setOsamError(null);
              setShowOsamModal(true);
            }}
            title="Launch Osam ScrapeFleet Deep Scraping Mission"
          >
            <FiZap size={14} color="#fbbf24" />
            <span>Deep Scrape Profile</span>
          </button>
          <button
            className="vault-refresh-btn"
            onClick={() => {
              fetchSummary();
              fetchRecords();
            }}
            title="Refresh Vault Data"
          >
            <FiRefreshCw size={14} className={loadingSummary || loadingRecords ? 'spin' : ''} />
            <span>Sync Vault</span>
          </button>
        </div>
      </div>

      {/* ─── Live Vault Stats Grid ────────────────────────────────────────── */}
      <div className="vault-stats-grid">
        <div className={`vault-stat-card ${activeTab === 'investigations' ? 'active-stat' : ''}`} onClick={() => handleTabChange('investigations')}>
          <div className="stat-icon-wrap cyan">
            <FiShield size={18} />
          </div>
          <div className="stat-info">
            <div className="stat-label">Investigations</div>
            <div className="stat-number">{summary?.counts?.investigations ?? '—'}</div>
            <div className="stat-sub">Missions Launched</div>
          </div>
        </div>

        <div className={`vault-stat-card ${activeTab === 'social_posts' ? 'active-stat' : ''}`} onClick={() => handleTabChange('social_posts')}>
          <div className="stat-icon-wrap amber">
            <FiRadio size={18} />
          </div>
          <div className="stat-info">
            <div className="stat-label">Social Posts</div>
            <div className="stat-number">{summary?.counts?.social_posts ?? '—'}</div>
            <div className="stat-sub">
              {summary?.platforms ? `${summary.platforms.x || 0} X • ${summary.platforms.reddit || 0} Reddit • ${summary.platforms.telegram || 0} TG • ${summary.platforms.instagram || 0} IG` : 'Cross-Platform Fleet'}
            </div>
          </div>
        </div>

        <div className={`vault-stat-card ${activeTab === 'news_articles' ? 'active-stat' : ''}`} onClick={() => handleTabChange('news_articles')}>
          <div className="stat-icon-wrap blue">
            <FiFileText size={18} />
          </div>
          <div className="stat-info">
            <div className="stat-label">News Articles</div>
            <div className="stat-number">{summary?.counts?.news_articles ?? '—'}</div>
            <div className="stat-sub">MinHash Clustered</div>
          </div>
        </div>

        <div className={`vault-stat-card ${activeTab === 'comments' ? 'active-stat' : ''}`} onClick={() => handleTabChange('comments')}>
          <div className="stat-icon-wrap green">
            <FiMessageSquare size={18} />
          </div>
          <div className="stat-info">
            <div className="stat-label">Post Comments</div>
            <div className="stat-number">{summary?.counts?.comments ?? '—'}</div>
            <div className="stat-sub">Bot & Toxicity Audited</div>
          </div>
        </div>

        <div className={`vault-stat-card ${activeTab === 'knowledge_nodes' ? 'active-stat' : ''}`} onClick={() => handleTabChange('knowledge_nodes')}>
          <div className="stat-icon-wrap purple">
            <FiLayers size={18} />
          </div>
          <div className="stat-info">
            <div className="stat-label">Entities & Graph</div>
            <div className="stat-number">{summary?.counts?.knowledge_nodes ?? '—'}</div>
            <div className="stat-sub">{summary?.counts?.knowledge_edges || 0} Relationships</div>
          </div>
        </div>
      </div>

      {/* ─── Navigation Tabs & Filters Bar ────────────────────────────────── */}
      <div className="vault-controls-card">
        <div className="vault-tabs-row">
          <button
            className={`vault-tab-btn ${activeTab === 'social_posts' ? 'active' : ''}`}
            onClick={() => handleTabChange('social_posts')}
          >
            <FiRadio size={15} />
            <span>Social Posts</span>
            <span className="tab-pill-count">{summary?.counts?.social_posts || 0}</span>
          </button>
          <button
            className={`vault-tab-btn ${activeTab === 'investigations' ? 'active' : ''}`}
            onClick={() => handleTabChange('investigations')}
          >
            <FiShield size={15} />
            <span>Investigations</span>
            <span className="tab-pill-count">{summary?.counts?.investigations || 0}</span>
          </button>
          <button
            className={`vault-tab-btn ${activeTab === 'news_articles' ? 'active' : ''}`}
            onClick={() => handleTabChange('news_articles')}
          >
            <FiFileText size={15} />
            <span>News Articles</span>
            <span className="tab-pill-count">{summary?.counts?.news_articles || 0}</span>
          </button>
          <button
            className={`vault-tab-btn ${activeTab === 'comments' ? 'active' : ''}`}
            onClick={() => handleTabChange('comments')}
          >
            <FiMessageSquare size={15} />
            <span>Comments</span>
            <span className="tab-pill-count">{summary?.counts?.comments || 0}</span>
          </button>
          <button
            className={`vault-tab-btn ${activeTab === 'knowledge_nodes' ? 'active' : ''}`}
            onClick={() => handleTabChange('knowledge_nodes')}
          >
            <FiLayers size={15} />
            <span>Entities & Graph</span>
            <span className="tab-pill-count">{summary?.counts?.knowledge_nodes || 0}</span>
          </button>
        </div>

        {/* Filters and Search Row */}
        <div className="vault-filters-bar">
          <div className="vault-search-box">
            <FiSearch size={14} className="search-icon" />
            <input
              type="text"
              className="vault-search-input"
              placeholder={`Search ${activeTab.replace('_', ' ')} by keyword, author, or content...`}
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
            />
            {searchTerm && (
              <button className="clear-search-btn" onClick={() => setSearchTerm('')}>
                <FiX size={13} />
              </button>
            )}
          </div>

          {/* Social Platform Filter Pills */}
          {activeTab === 'social_posts' && (
            <div className="platform-filter-group">
              {['all', 'x', 'reddit', 'telegram', 'instagram'].map((plat) => {
                const conf = PLATFORM_CONFIG[plat];
                const isActive = platformFilter === plat;
                return (
                  <button
                    key={plat}
                    className={`plat-filter-chip ${isActive ? 'active' : ''}`}
                    onClick={() => {
                      setPlatformFilter(plat);
                      setPage(1);
                    }}
                    style={
                      isActive && conf
                        ? { borderColor: conf.color, color: conf.color, background: conf.bg }
                        : {}
                    }
                  >
                    {conf?.icon}
                    <span>{plat.toUpperCase()}</span>
                  </button>
                );
              })}
            </div>
          )}

          {/* Filter by Investigation Dropdown */}
          <div className="vault-select-group">
            <select
              className="vault-select"
              value={selectedInvestigationId}
              onChange={(e) => {
                setSelectedInvestigationId(e.target.value);
                setPage(1);
              }}
            >
              <option value="">All Investigations ({investigationList.length})</option>
              {investigationList.map((inv) => (
                <option key={inv.id} value={inv.id}>
                  {inv.raw_query.length > 40 ? `${inv.raw_query.substring(0, 40)}...` : inv.raw_query}
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>

      {/* ─── Main Records Content Area ───────────────────────────────────── */}
      <div className="vault-table-container">
        {loadingRecords ? (
          <div className="vault-loading-state">
            <div className="vault-spinner"></div>
            <div className="loading-text">Querying PostgreSQL Vault Tables...</div>
          </div>
        ) : records.length === 0 ? (
          <div className="vault-empty-state">
            <FiDatabase size={40} color="#728780" />
            <div className="empty-title">No records found</div>
            <div className="empty-sub">
              {debouncedSearch
                ? `No items in '${activeTab}' match query "${debouncedSearch}"`
                : `This table currently has no records.`}
            </div>
            {debouncedSearch && (
              <button className="reset-filter-btn" onClick={() => setSearchTerm('')}>
                Clear Search Filter
              </button>
            )}
          </div>
        ) : (
          <>
            {/* Table Header Summary */}
            <div className="table-meta-bar">
              <span className="records-count-text">
                Showing <strong>{records.length}</strong> of <strong>{totalCount}</strong> entries
              </span>
              <span className="table-page-text">
                Page {page} of {totalPages}
              </span>
            </div>

            {/* TAB: SOCIAL POSTS */}
            {activeTab === 'social_posts' && (
              <div className="vault-grid-cards">
                {records.map((post) => {
                  const platConf = PLATFORM_CONFIG[post.platform?.toLowerCase()] || PLATFORM_CONFIG.reddit;
                  const likesCount = post.likes_count ?? post.current_metrics?.likes ?? post.current_metrics?.upvotes ?? 0;
                  const commentsCount = post.comments_count ?? post.current_metrics?.comments ?? 0;
                  const sharesCount = post.shares_count ?? post.current_metrics?.shares ?? post.current_metrics?.retweets ?? 0;
                  const viewsCount = post.views_count ?? post.current_metrics?.views ?? 0;
                  const hasMedia = Boolean(post.media_assets && post.media_assets.length > 0);

                  return (
                    <div
                      key={post.id}
                      className="vault-social-card"
                      onClick={() => setInspectingPost(post)}
                      style={{ cursor: 'pointer' }}
                    >
                      <div className="card-top-row">
                        <div
                          className="card-platform-badge"
                          style={{
                            color: platConf.color,
                            background: platConf.bg,
                            borderColor: platConf.border,
                          }}
                        >
                          {platConf.icon}
                          <span>{platConf.label}</span>
                        </div>
                        {Boolean(post.current_metrics?.post_type === 'target_account' || post.current_metrics?.is_target_profile_post) && (
                          <div className="target-account-badge" title="Direct post from Target Person's Official Account">
                            🎯 TARGET PROFILE
                          </div>
                        )}
                        <div className="card-time-ago" title={formatTimestamp(post.posted_at || post.scraped_at)}>
                          <FiClock size={11} />
                          <span>{timeAgo(post.posted_at || post.scraped_at)}</span>
                        </div>
                      </div>

                      <div className="card-author-row">
                        <div className="author-avatar-badge">
                          {(post.author_handle || post.author_name || 'U')[1] || 'U'}
                        </div>
                        <div className="author-meta-block">
                          <div className="author-display-name">{post.author_name || post.author_handle}</div>
                          <div className="author-handle-text">
                            <span>{post.author_handle}</span>
                            <button
                              className="author-osam-trigger-btn"
                              onClick={(e) => {
                                e.stopPropagation();
                                openOsamForAuthor(post.author_handle, post.platform);
                              }}
                              title={`Deep Scrape ${post.author_handle} on ${post.platform} with Osam`}
                            >
                              <FiZap size={11} />
                            </button>
                          </div>
                        </div>
                      </div>

                      <div className="card-content-preview">
                        {post.content_text || 'No post text available.'}
                      </div>

                      {/* Media Thumbnails Strip if media assets scraped */}
                      {hasMedia && (
                        <div
                          style={{
                            display: 'flex',
                            gap: '6px',
                            overflowX: 'auto',
                            padding: '6px 0',
                            marginBottom: '6px',
                          }}
                          onClick={(e) => e.stopPropagation()}
                        >
                          {post.media_assets.slice(0, 3).map((m, mIdx) => {
                            const mUrl = typeof m === 'string' ? m : (m.url || m.local_path || '');
                            return (
                              <div
                                key={mIdx}
                                style={{
                                  width: '54px',
                                  height: '40px',
                                  borderRadius: '4px',
                                  overflow: 'hidden',
                                  backgroundColor: '#0a0e1a',
                                  border: '1px solid rgba(255, 255, 255, 0.1)',
                                  flexShrink: 0,
                                }}
                              >
                                <img
                                  src={mUrl}
                                  alt="Asset"
                                  style={{ width: '100%', height: '100%', objectFit: 'cover' }}
                                  onError={(e) => { e.currentTarget.style.display = 'none'; }}
                                />
                              </div>
                            );
                          })}
                          {post.media_assets.length > 3 && (
                            <div
                              style={{
                                width: '40px',
                                height: '40px',
                                borderRadius: '4px',
                                backgroundColor: 'rgba(255,255,255,0.06)',
                                display: 'flex',
                                alignItems: 'center',
                                justifyContent: 'center',
                                fontSize: '10px',
                                color: '#b0d1c6',
                                fontFamily: 'var(--font-mono)',
                                flexShrink: 0,
                              }}
                            >
                              +{post.media_assets.length - 3}
                            </div>
                          )}
                        </div>
                      )}

                      <div className="card-metrics-footer" style={{ flexWrap: 'wrap', gap: '6px' }}>
                        {/* Likers Count Chip */}
                        <div
                          className="metric-chip"
                          title="Likers & Upvotes Count"
                          style={{ backgroundColor: 'rgba(236, 72, 153, 0.1)', borderColor: 'rgba(236, 72, 153, 0.3)', color: '#ec4899' }}
                        >
                          <FiHeart size={11} color="#ec4899" />
                          <span style={{ fontWeight: 700 }}>{likesCount.toLocaleString()}</span>
                        </div>

                        {/* Comments Count Chip */}
                        <div
                          className="metric-chip"
                          title="Comments Count"
                          style={{ backgroundColor: 'rgba(56, 189, 248, 0.1)', borderColor: 'rgba(56, 189, 248, 0.3)', color: '#38bdf8' }}
                        >
                          <FiMessageSquare size={11} color="#38bdf8" />
                          <span style={{ fontWeight: 700 }}>{commentsCount.toLocaleString()}</span>
                        </div>

                        {/* Shares / Retweets */}
                        {sharesCount > 0 && (
                          <div className="metric-chip" title="Shares / Retweets">
                            <FiShare2 size={11} />
                            <span>{sharesCount.toLocaleString()}</span>
                          </div>
                        )}

                        {/* Views */}
                        {viewsCount > 0 && (
                          <div className="metric-chip" title="Views">
                            <FiEye size={11} />
                            <span>{viewsCount.toLocaleString()}</span>
                          </div>
                        )}

                        {/* Sentiment Chip */}
                        {post.sentiment_score !== null && post.sentiment_score !== undefined && (
                          <div
                            className={`sentiment-chip ${
                              post.sentiment_score > 0.1
                                ? 'positive'
                                : post.sentiment_score < -0.1
                                ? 'negative'
                                : 'neutral'
                            }`}
                          >
                            <span>
                              {post.sentiment_score > 0.1 ? 'Pos' : post.sentiment_score < -0.1 ? 'Neg' : 'Neu'} (
                              {post.sentiment_score.toFixed(2)})
                            </span>
                          </div>
                        )}

                        {/* Deep Thread Inspector Button */}
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            setInspectingPost(post);
                          }}
                          style={{
                            marginLeft: 'auto',
                            backgroundColor: 'rgba(56, 189, 248, 0.14)',
                            border: '1px solid rgba(56, 189, 248, 0.45)',
                            color: '#38bdf8',
                            borderRadius: '5px',
                            padding: '3px 8px',
                            fontSize: '10.5px',
                            fontFamily: 'var(--font-mono)',
                            fontWeight: 700,
                            cursor: 'pointer',
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: '4px',
                          }}
                          title="Open full comment thread, likers list, media gallery, and metrics"
                        >
                          <span>Thread & Likers</span>
                          <FiMessageSquare size={10} />
                        </button>

                        {post.post_url && (
                          <a
                            href={post.post_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="card-external-link"
                            onClick={(e) => e.stopPropagation()}
                            title="Open original post in new tab"
                          >
                            <FiExternalLink size={12} />
                          </a>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}

            {/* TAB: INVESTIGATIONS */}
            {activeTab === 'investigations' && (
              <div className="vault-table-wrapper">
                <table className="vault-data-table">
                  <thead>
                    <tr>
                      <th>Status</th>
                      <th>Investigation Mission</th>
                      <th>Scraped Articles</th>
                      <th>Social Posts</th>
                      <th>Entities in KG</th>
                      <th>Initiated At</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {records.map((inv) => (
                      <tr
                        key={inv.id}
                        onClick={() => setInspectingItem({ type: 'investigation', data: inv })}
                        className="clickable-row"
                      >
                        <td>
                          <span
                            className={`inv-status-chip ${
                              inv.status === 'COMPLETED'
                                ? 'green'
                                : inv.status === 'SCRAPING' || inv.status === 'DISCOVERING'
                                ? 'amber'
                                : 'red'
                            }`}
                          >
                            <span className="status-dot"></span>
                            <span>{inv.status}</span>
                          </span>
                        </td>
                        <td>
                          <div className="inv-query-title">{inv.raw_query}</div>
                          <div className="inv-query-normalized">{inv.normalized_query}</div>
                        </td>
                        <td>
                          <span className="count-pill blue">{inv.article_count} articles</span>
                        </td>
                        <td>
                          <span className="count-pill amber">{inv.post_count} posts</span>
                        </td>
                        <td>
                          <span className="count-pill purple">{inv.entity_count} entities</span>
                        </td>
                        <td className="timestamp-cell">
                          <div>{formatTimestamp(inv.created_at)}</div>
                          <div className="time-ago-sub">{timeAgo(inv.created_at)}</div>
                        </td>
                        <td>
                          <button
                            className="inspect-btn"
                            onClick={(e) => {
                              e.stopPropagation();
                              setInspectingItem({ type: 'investigation', data: inv });
                            }}
                          >
                            <FiEye size={12} />
                            <span>Inspect</span>
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {/* TAB: NEWS ARTICLES */}
            {activeTab === 'news_articles' && (
              <div className="vault-table-wrapper">
                <table className="vault-data-table">
                  <thead>
                    <tr>
                      <th>Publisher</th>
                      <th>Article Headline</th>
                      <th>Threat Score</th>
                      <th>Story Cluster</th>
                      <th>Published Date</th>
                      <th>Scraped</th>
                    </tr>
                  </thead>
                  <tbody>
                    {records.map((art) => (
                      <tr
                        key={art.id}
                        onClick={() => setInspectingItem({ type: 'news_article', data: art })}
                        className="clickable-row"
                      >
                        <td>
                          <span className="publisher-badge">{art.publisher_domain || 'news'}</span>
                        </td>
                        <td>
                          <div className="article-title-text">{art.title}</div>
                          {art.summary && <div className="article-summary-snippet">{art.summary}</div>}
                          {art.url && (
                            <a
                              href={art.url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="article-link-anchor"
                              onClick={(e) => e.stopPropagation()}
                            >
                              <FiExternalLink size={10} />
                              <span>{art.url.substring(0, 50)}...</span>
                            </a>
                          )}
                        </td>
                        <td>
                          <span
                            className={`threat-score-pill ${
                              art.threat_score > 0.6
                                ? 'high'
                                : art.threat_score > 0.3
                                ? 'medium'
                                : 'low'
                            }`}
                          >
                            {art.threat_score ? art.threat_score.toFixed(2) : '0.00'}
                          </span>
                        </td>
                        <td>
                          <span className="cluster-id-badge">{art.cluster_id ? `#${art.cluster_id.substring(0, 8)}` : '—'}</span>
                        </td>
                        <td className="timestamp-cell">{formatTimestamp(art.published_at)}</td>
                        <td className="timestamp-cell">{formatTimestamp(art.scraped_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {/* TAB: COMMENTS */}
            {activeTab === 'comments' && (
              <div className="vault-table-wrapper">
                <table className="vault-data-table">
                  <thead>
                    <tr>
                      <th>Author Handle</th>
                      <th>Comment Content</th>
                      <th>Bot Suspicion</th>
                      <th>Sentiment</th>
                      <th>Toxicity</th>
                      <th>Commented At</th>
                    </tr>
                  </thead>
                  <tbody>
                    {records.map((comm) => (
                      <tr
                        key={comm.id}
                        onClick={() => setInspectingItem({ type: 'comment', data: comm })}
                        className="clickable-row"
                      >
                        <td>
                          <span className="comment-author-badge">@{comm.author_handle || 'user'}</span>
                        </td>
                        <td>
                          <div className="comment-body-text">{comm.comment_text}</div>
                        </td>
                        <td>
                          {comm.is_bot_suspected ? (
                            <span className="bot-chip suspicious">
                              <FiAlertTriangle size={11} />
                              <span>Bot Flagged</span>
                            </span>
                          ) : (
                            <span className="bot-chip verified">
                              <FiCheckCircle size={11} />
                              <span>Human Verified</span>
                            </span>
                          )}
                        </td>
                        <td>
                          <span
                            className={`sentiment-chip ${
                              comm.sentiment_score > 0.1
                                ? 'positive'
                                : comm.sentiment_score < -0.1
                                ? 'negative'
                                : 'neutral'
                            }`}
                          >
                            {comm.sentiment_score !== null && comm.sentiment_score !== undefined
                              ? comm.sentiment_score.toFixed(2)
                              : '0.00'}
                          </span>
                        </td>
                        <td>
                          <span className="toxicity-score-val">
                            {comm.toxicity_score ? `${(comm.toxicity_score * 100).toFixed(0)}%` : '0%'}
                          </span>
                        </td>
                        <td className="timestamp-cell">{formatTimestamp(comm.commented_at || comm.scraped_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {/* TAB: KNOWLEDGE NODES */}
            {activeTab === 'knowledge_nodes' && (
              <div className="vault-table-wrapper">
                <table className="vault-data-table">
                  <thead>
                    <tr>
                      <th>Entity Label</th>
                      <th>Category</th>
                      <th>Connectivity Degree</th>
                      <th>Node Identifier</th>
                    </tr>
                  </thead>
                  <tbody>
                    {records.map((node) => (
                      <tr
                        key={node.id}
                        onClick={() => setInspectingItem({ type: 'knowledge_node', data: node })}
                        className="clickable-row"
                      >
                        <td>
                          <div className="entity-label-text">{node.label}</div>
                        </td>
                        <td>
                          <span
                            className={`category-pill ${
                              node.category === 'threat'
                                ? 'red'
                                : node.category === 'person'
                                ? 'blue'
                                : node.category === 'organization'
                                ? 'purple'
                                : node.category === 'location'
                                ? 'green'
                                : 'amber'
                            }`}
                          >
                            {node.category}
                          </span>
                        </td>
                        <td>
                          <span className="degree-score-pill">{node.degree || 0} links</span>
                        </td>
                        <td>
                          <code className="node-id-code">{node.node_id}</code>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {/* ─── Pagination Footer ─────────────────────────────────────── */}
            <div className="vault-pagination-footer">
              <button
                className="page-nav-btn"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                <FiChevronLeft size={14} />
                <span>Previous</span>
              </button>
              <div className="page-indicator">
                <span>Page </span>
                <span className="current-page-badge">{page}</span>
                <span> of {totalPages}</span>
              </div>
              <button
                className="page-nav-btn"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              >
                <span>Next</span>
                <FiChevronRight size={14} />
              </button>
            </div>
          </>
        )}
      </div>

      {/* ─── Cyber Post Intelligence Dossier Modal (Dedicated) ─────────── */}
      {inspectingPost && (
        <PostDossierModal
          postId={inspectingPost.id}
          initialPost={inspectingPost}
          onClose={() => setInspectingPost(null)}
          onOpenOsam={(handle, plat) => openOsamForAuthor(handle, plat)}
        />
      )}

      {inspectingItem && inspectingItem.type === 'social_post' && (
        <PostDossierModal
          postId={inspectingItem.data.id}
          initialPost={inspectingItem.data}
          onClose={() => setInspectingItem(null)}
          onOpenOsam={(handle, plat) => openOsamForAuthor(handle, plat)}
        />
      )}

      {/* ─── Cyber Record Inspector Drawer (Other Entities) ─────────────── */}
      {inspectingItem && inspectingItem.type !== 'social_post' && (
        <div className="vault-modal-overlay" onClick={() => setInspectingItem(null)}>
          <div className="vault-modal-card" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <div className="modal-title-wrap">
                <div className="modal-icon-chip">
                  <FiDatabase size={15} color="#44f343" />
                </div>
                <div>
                  <h3 className="modal-title">
                    {inspectingItem.type.replace('_', ' ').toUpperCase()} RECORD
                  </h3>
                  <div className="modal-id-subtitle">
                    UUID: <code>{inspectingItem.data.id}</code>
                    <button
                      className="copy-mini-btn"
                      onClick={() => copyToClipboard(inspectingItem.data.id, 'modal_uuid')}
                      title="Copy UUID to clipboard"
                    >
                      {copiedField === 'modal_uuid' ? <FiCheck size={11} color="#44f343" /> : <FiCopy size={11} />}
                    </button>
                  </div>
                </div>
              </div>
              <button className="modal-close-btn" onClick={() => setInspectingItem(null)}>
                <FiX size={16} />
              </button>
            </div>

            <div className="modal-body-content">

              {inspectingItem.type === 'investigation' && (
                <div className="inspector-fields-grid">
                  <div className="inspector-field full-width">
                    <div className="field-label">Mission Query</div>
                    <div className="field-val-block bold">{inspectingItem.data.raw_query}</div>
                  </div>
                  <div className="inspector-field">
                    <div className="field-label">Pipeline Status</div>
                    <div className="field-val">
                      <span className="inv-status-chip green">{inspectingItem.data.status}</span>
                    </div>
                  </div>
                  <div className="inspector-field">
                    <div className="field-label">Initiated At</div>
                    <div className="field-val">{formatTimestamp(inspectingItem.data.created_at)}</div>
                  </div>
                  <div className="inspector-field">
                    <div className="field-label">Articles Ingested</div>
                    <div className="field-val blue">{inspectingItem.data.article_count}</div>
                  </div>
                  <div className="inspector-field">
                    <div className="field-label">Social Posts Ingested</div>
                    <div className="field-val amber">{inspectingItem.data.post_count}</div>
                  </div>
                  <div className="inspector-field">
                    <div className="field-label">Entities Synthesized</div>
                    <div className="field-val purple">{inspectingItem.data.entity_count}</div>
                  </div>
                </div>
              )}

              {inspectingItem.type === 'news_article' && (
                <div className="inspector-fields-grid">
                  <div className="inspector-field full-width">
                    <div className="field-label">Article Headline</div>
                    <div className="field-val-block bold">{inspectingItem.data.title}</div>
                  </div>
                  <div className="inspector-field">
                    <div className="field-label">Publisher Domain</div>
                    <div className="field-val">{inspectingItem.data.publisher_domain}</div>
                  </div>
                  <div className="inspector-field">
                    <div className="field-label">Threat Score</div>
                    <div className="field-val amber">{inspectingItem.data.threat_score}</div>
                  </div>
                  <div className="inspector-field full-width">
                    <div className="field-label">Summary</div>
                    <div className="field-val-block">{inspectingItem.data.summary || 'No summary available.'}</div>
                  </div>
                  <div className="inspector-field full-width">
                    <div className="field-label">Article URL</div>
                    <div className="field-val">
                      <a href={inspectingItem.data.url} target="_blank" rel="noopener noreferrer" className="article-link-anchor">
                        <FiExternalLink size={12} />
                        <span>{inspectingItem.data.url}</span>
                      </a>
                    </div>
                  </div>
                </div>
              )}

              {inspectingItem.type === 'comment' && (
                <div className="inspector-fields-grid">
                  <div className="inspector-field">
                    <div className="field-label">Author Handle</div>
                    <div className="field-val cyan">@{inspectingItem.data.author_handle}</div>
                  </div>
                  <div className="inspector-field">
                    <div className="field-label">Bot Suspicion</div>
                    <div className="field-val">
                      {inspectingItem.data.is_bot_suspected ? 'Flagged as Bot' : 'Human Verified'}
                    </div>
                  </div>
                  <div className="inspector-field full-width">
                    <div className="field-label">Comment Text</div>
                    <div className="field-val-block">{inspectingItem.data.comment_text}</div>
                  </div>
                  <div className="inspector-field">
                    <div className="field-label">Sentiment Score</div>
                    <div className="field-val">{inspectingItem.data.sentiment_score}</div>
                  </div>
                  <div className="inspector-field">
                    <div className="field-label">Toxicity Score</div>
                    <div className="field-val">{inspectingItem.data.toxicity_score}</div>
                  </div>
                </div>
              )}

              {inspectingItem.type === 'knowledge_node' && (
                <div className="inspector-fields-grid">
                  <div className="inspector-field">
                    <div className="field-label">Label</div>
                    <div className="field-val bold">{inspectingItem.data.label}</div>
                  </div>
                  <div className="inspector-field">
                    <div className="field-label">Category</div>
                    <div className="field-val purple">{inspectingItem.data.category}</div>
                  </div>
                  <div className="inspector-field">
                    <div className="field-label">Degree (Connectivity)</div>
                    <div className="field-val amber">{inspectingItem.data.degree} links</div>
                  </div>
                  <div className="inspector-field">
                    <div className="field-label">Node Identifier</div>
                    <div className="field-val"><code>{inspectingItem.data.node_id}</code></div>
                  </div>
                  {inspectingItem.data.extra_data && (
                    <div className="inspector-field full-width">
                      <div className="field-label">Entity Metadata</div>
                      <pre className="json-field-val">
                        {JSON.stringify(inspectingItem.data.extra_data, null, 2)}
                      </pre>
                    </div>
                  )}
                </div>
              )}
            </div>

            <div className="modal-footer">
              <button className="btn btn-secondary" onClick={() => setInspectingItem(null)}>
                Close Inspector
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ─── OSAM SCRAPEFLEET DEEP SCRAPE MODAL ───────────────────────── */}
      {showOsamModal && (
        <div className="vault-modal-overlay modal-backdrop" onClick={() => !osamLoading && setShowOsamModal(false)}>
          <div className="osam-modal-dialog" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <div>
                <div className="osam-modal-badge">
                  <FiZap size={13} />
                  <span>OSAM SCRAPEFLEET • POSTGRESQL INGESTION</span>
                </div>
                <h2 className="modal-title">Deep Scrape Social Target</h2>
              </div>
              <button
                className="modal-close-btn"
                onClick={() => !osamLoading && setShowOsamModal(false)}
                disabled={osamLoading}
              >
                <FiX size={18} />
              </button>
            </div>

            <form onSubmit={handleLaunchOsamScrape}>
              <div className="modal-body">
                {/* Status / Feedback Banners */}
                {osamLoading && (
                  <div className="osam-status-box loading">
                    <FiRefreshCw size={18} className="spin" />
                    <div>
                      <div style={{ fontWeight: 700 }}>Deploying Osam Browser Agents...</div>
                      <div style={{ fontSize: '11.5px', opacity: 0.85 }}>
                        Acquiring exclusive cookie lease for {osamPlatform.toUpperCase()} target @{osamTarget}. Bypassing bot protections and persisting timeline directly to PostgreSQL.
                      </div>
                    </div>
                  </div>
                )}

                {osamResult && (
                  <div className="osam-status-box success">
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '4px' }}>
                      <FiCheckCircle size={16} />
                      <span style={{ fontWeight: 800 }}>Vault Ingestion Successful!</span>
                    </div>
                    <div style={{ fontSize: '12px' }}>
                      Successfully scraped and saved <strong>{osamResult.posts_ingested}</strong> posts and <strong>{osamResult.comments_ingested}</strong> comments directly into the PostgreSQL vault for <strong>@{osamResult.target}</strong> ({osamResult.platform.toUpperCase()}).
                    </div>
                  </div>
                )}

                {osamError && (
                  <div className="osam-status-box error">
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '4px' }}>
                      <FiAlertTriangle size={16} />
                      <span style={{ fontWeight: 800 }}>Scraping Alert</span>
                    </div>
                    <div style={{ fontSize: '12px' }}>{osamError}</div>
                  </div>
                )}

                {/* Target Platform & Handle */}
                <div className="osam-grid-2col">
                  <div className="osam-form-group">
                    <label className="osam-label">
                      <FiGlobe size={12} />
                      <span>Target Platform</span>
                    </label>
                    <select
                      className="osam-select"
                      value={osamPlatform}
                      onChange={(e) => setOsamPlatform(e.target.value)}
                      disabled={osamLoading}
                    >
                      <option value="instagram">Instagram</option>
                      <option value="x">X (Twitter)</option>
                      <option value="reddit">Reddit</option>
                      <option value="facebook">Facebook</option>
                      <option value="telegram">Telegram</option>
                    </select>
                  </div>

                  <div className="osam-form-group">
                    <label className="osam-label">
                      <FiUser size={12} />
                      <span>Username / Channel Handle</span>
                    </label>
                    <input
                      type="text"
                      className="osam-input"
                      placeholder="e.g. narendramodi"
                      value={osamTarget}
                      onChange={(e) => setOsamTarget(e.target.value)}
                      required
                      disabled={osamLoading}
                    />
                  </div>
                </div>

                {/* Post Volume Selection */}
                <div className="osam-form-group">
                  <label className="osam-label">
                    <FiLayers size={12} />
                    <span>Post Depth Volume (Default 15-20 minimum)</span>
                  </label>
                  <input
                    type="number"
                    className="osam-input"
                    min="1"
                    max="500"
                    value={osamMaxPosts}
                    onChange={(e) => setOsamMaxPosts(e.target.value)}
                    disabled={osamLoading}
                  />
                  <div className="osam-chips-row">
                    {[15, 20, 50, 100, 200].map((count) => (
                      <button
                        type="button"
                        key={count}
                        className={`osam-chip ${Number(osamMaxPosts) === count ? 'active' : ''}`}
                        onClick={() => setOsamMaxPosts(count)}
                        disabled={osamLoading}
                      >
                        {count} Posts
                      </button>
                    ))}
                  </div>
                </div>

                {/* Date / Year / Month Filtering (User Specified Requirement) */}
                <div className="osam-grid-2col">
                  <div className="osam-form-group">
                    <label className="osam-label">
                      <FiCalendar size={12} />
                      <span>Year Filter</span>
                    </label>
                    <select
                      className="osam-select"
                      value={osamYearFilter}
                      onChange={(e) => setOsamYearFilter(e.target.value)}
                      disabled={osamLoading}
                    >
                      <option value="">All Years (Full Timeline)</option>
                      <option value="2026">2026</option>
                      <option value="2025">2025</option>
                      <option value="2024">2024</option>
                      <option value="2023">2023</option>
                      <option value="2022">2022</option>
                      <option value="2021">2021</option>
                    </select>
                  </div>

                  <div className="osam-form-group">
                    <label className="osam-label">
                      <FiClock size={12} />
                      <span>Month Filter</span>
                    </label>
                    <select
                      className="osam-select"
                      value={osamMonthFilter}
                      onChange={(e) => setOsamMonthFilter(e.target.value)}
                      disabled={osamLoading}
                    >
                      <option value="">All Months</option>
                      <option value="1">01 - January</option>
                      <option value="2">02 - February</option>
                      <option value="3">03 - March</option>
                      <option value="4">04 - April</option>
                      <option value="5">05 - May</option>
                      <option value="6">06 - June</option>
                      <option value="7">07 - July</option>
                      <option value="8">08 - August</option>
                      <option value="9">09 - September</option>
                      <option value="10">10 - October</option>
                      <option value="11">11 - November</option>
                      <option value="12">12 - December</option>
                    </select>
                  </div>
                </div>

                {/* Comments & Media Row */}
                <div className="osam-grid-2col">
                  <div className="osam-form-group">
                    <label className="osam-label">
                      <FiMessageSquare size={12} />
                      <span>Max Comments per Post</span>
                    </label>
                    <input
                      type="number"
                      className="osam-input"
                      min="0"
                      max="100"
                      value={osamMaxComments}
                      onChange={(e) => setOsamMaxComments(e.target.value)}
                      disabled={osamLoading}
                    />
                  </div>

                  <div className="osam-form-group" style={{ display: 'flex', alignItems: 'flex-end' }}>
                    <label className="osam-checkbox-row" style={{ width: '100%' }}>
                      <input
                        type="checkbox"
                        checked={osamDownloadMedia}
                        onChange={(e) => setOsamDownloadMedia(e.target.checked)}
                        disabled={osamLoading}
                      />
                      <span style={{ fontSize: '12px', color: '#f8fafc' }}>
                        Download Photos & Media Assets
                      </span>
                    </label>
                  </div>
                </div>
              </div>

              <div className="modal-footer">
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setShowOsamModal(false)}
                  disabled={osamLoading}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="osam-launch-btn"
                  disabled={osamLoading || !osamTarget.trim()}
                >
                  {osamLoading ? (
                    <>
                      <FiRefreshCw size={14} className="spin" />
                      <span>Scraping & Ingesting...</span>
                    </>
                  ) : (
                    <>
                      <FiZap size={14} />
                      <span>Launch Osam Scrape</span>
                    </>
                  )}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
