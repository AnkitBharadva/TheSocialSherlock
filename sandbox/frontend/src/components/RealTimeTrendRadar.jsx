import React, { useState, useEffect } from 'react';
import IngestionSourcesModal from './IngestionSourcesModal';
import {
  FiActivity,
  FiZap,
  FiTrendingUp,
  FiTrendingDown,
  FiGlobe,
  FiSearch,
  FiRefreshCw,
  FiClock,
  FiShield,
  FiExternalLink,
  FiSliders,
  FiLayers,
  FiFilter,
  FiCheckCircle,
  FiAlertTriangle,
  FiUser,
  FiHeart,
  FiRepeat,
  FiMessageSquare,
  FiEye
} from 'react-icons/fi';

export default function RealTimeTrendRadar({ onSelectTopicForVault }) {
  const [trends, setTrends] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [lastSweep, setLastSweep] = useState(null);
  const [error, setError] = useState(null);
  const [selectedTrajectory, setSelectedTrajectory] = useState('ALL');
  const [selectedCategory, setSelectedCategory] = useState('ALL');
  const [selectedPlatform, setSelectedPlatform] = useState('ALL');
  const [searchQuery, setSearchQuery] = useState('');
  const [activeModalTrend, setActiveModalTrend] = useState(null);
  const [scrapingStatus, setScrapingStatus] = useState({});
  const [activeScrapedResult, setActiveScrapedResult] = useState(null);
  const [expandedMasterIds, setExpandedMasterIds] = useState({});
  const [showSourceModal, setShowSourceModal] = useState(false);

  const toggleExpandMaster = (id) => {
    setExpandedMasterIds(prev => ({ ...prev, [id]: !prev[id] }));
  };

  const fetchTrends = async () => {
    try {
      setError(null);
      const res = await fetch('/api/trends/live');
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      setTrends(data.trends || []);
      setLastSweep(data.last_sweep_at);
    } catch (err) {
      console.error('Failed to fetch live trends:', err);
      setError('Unable to load live trends. Make sure backend is running.');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    fetchTrends();
    // Auto-refresh every 60 seconds
    const timer = setInterval(fetchTrends, 60000);
    return () => clearInterval(timer);
  }, []);

  const handleForceRefresh = async () => {
    setRefreshing(true);
    try {
      const res = await fetch('/api/trends/refresh', { method: 'POST' });
      if (res.ok) {
        const data = await res.json();
        setTrends(data.trends || []);
      }
    } catch (err) {
      console.error('Refresh failed:', err);
    } finally {
      setRefreshing(false);
    }
  };

  const handleDeepScrape = async (trend) => {
    const trendId = trend.trend_id;
    const rawPlat = (trend.platforms && trend.platforms[0]) || 'x';
    const plat = ['reddit', 'telegram', 'x', 'twitter'].includes(rawPlat.toLowerCase())
      ? (rawPlat.toLowerCase() === 'twitter' ? 'x' : rawPlat.toLowerCase())
      : 'x';
    setScrapingStatus(prev => ({ ...prev, [trendId]: 'running' }));
    try {
      const res = await fetch(`/api/trends/${trendId}/deep-scrape?platform=${plat}&posts_count=15`, {
        method: 'POST'
      });
      const data = await res.json();
      if (data.success && data.posts && data.posts.length > 0) {
        setScrapingStatus(prev => ({ ...prev, [trendId]: 'success' }));
      } else {
        setScrapingStatus(prev => ({ ...prev, [trendId]: 'done' }));
      }
      setActiveScrapedResult({ trend, data });
    } catch (err) {
      setScrapingStatus(prev => ({ ...prev, [trendId]: 'failed' }));
      setActiveScrapedResult({
        trend,
        data: { success: false, error: err.message || 'Scrape request failed', posts: [] }
      });
    }
  };

  // Filter trends
  const filteredTrends = trends.filter(t => {
    if (selectedTrajectory !== 'ALL' && t.trajectory !== selectedTrajectory) return false;
    if (selectedCategory !== 'ALL' && t.category !== selectedCategory) return false;
    if (selectedPlatform !== 'ALL') {
      if (selectedPlatform === 'INDIA') {
        if (!t.is_india_relevant && t.region !== 'IN') return false;
      } else {
        const matchPlat = (t.platforms || []).some(p => {
          if (selectedPlatform === 'x') return p === 'x' || p === 'twitter';
          return p === selectedPlatform;
        });
        if (!matchPlat) return false;
      }
    }
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase();
      const matchName = t.topic_name.toLowerCase().includes(q);
      const matchCategory = t.category.toLowerCase().includes(q);
      const matchSamples = t.sample_titles.some(s => s.toLowerCase().includes(q));
      if (!matchName && !matchCategory && !matchSamples) return false;
    }
    return true;
  });

  const getTrajectoryBadge = (traj) => {
    switch (traj) {
      case 'EMERGING':
        return (
          <span style={{
            background: 'rgba(16, 185, 129, 0.15)',
            color: '#10b981',
            border: '1px solid rgba(16, 185, 129, 0.4)',
            padding: '4px 10px',
            borderRadius: 8,
            fontSize: 11,
            fontWeight: 700,
            display: 'inline-flex',
            alignItems: 'center',
            gap: 5,
            boxShadow: '0 0 12px rgba(16, 185, 129, 0.2)'
          }}>
            <span style={{ width: 6, height: 6, borderRadius: '50%', background: '#10b981', animation: 'pulse 1.5s infinite' }}></span>
            ⚡ EMERGING BREAKOUT
          </span>
        );
      case 'VIRAL_SURGE':
        return (
          <span style={{
            background: 'rgba(249, 115, 22, 0.15)',
            color: '#f97316',
            border: '1px solid rgba(249, 115, 22, 0.4)',
            padding: '4px 10px',
            borderRadius: 8,
            fontSize: 11,
            fontWeight: 700,
            display: 'inline-flex',
            alignItems: 'center',
            gap: 5,
            boxShadow: '0 0 12px rgba(249, 115, 22, 0.2)'
          }}>
            <span style={{ width: 6, height: 6, borderRadius: '50%', background: '#f97316', animation: 'pulse 1s infinite' }}></span>
            🔥 VIRAL SURGE
          </span>
        );
      case 'PEAK_SATURATION':
        return (
          <span style={{
            background: 'rgba(168, 85, 247, 0.15)',
            color: '#a855f7',
            border: '1px solid rgba(168, 85, 247, 0.4)',
            padding: '4px 10px',
            borderRadius: 8,
            fontSize: 11,
            fontWeight: 700,
            display: 'inline-flex',
            alignItems: 'center',
            gap: 5
          }}>
            📈 PEAK SATURATION
          </span>
        );
      default:
        return (
          <span style={{
            background: 'rgba(148, 163, 184, 0.15)',
            color: '#94a3b8',
            border: '1px solid rgba(148, 163, 184, 0.3)',
            padding: '4px 10px',
            borderRadius: 8,
            fontSize: 11,
            fontWeight: 700,
            display: 'inline-flex',
            alignItems: 'center',
            gap: 5
          }}>
            📉 SUBSIDING
          </span>
        );
    }
  };

  const getPlatformIcon = (plat) => {
    switch (plat.toLowerCase()) {
      case 'reddit':
        return <span style={{ color: '#ff4500' }}>Reddit</span>;
      case 'telegram':
        return <span style={{ color: '#229ED9' }}>Telegram</span>;
      case 'youtube':
        return <span style={{ color: '#ef4444' }}>YouTube</span>;
      case 'google_trends':
        return <span style={{ color: '#4285f4' }}>Google Trends</span>;
      case 'press':
        return <span style={{ color: '#06b6d4' }}>Press Wire</span>;
      case 'x':
      case 'twitter':
        return <span style={{ color: '#38bdf8' }}>X (Twitter)</span>;
      default:
        return <span>{plat}</span>;
    }
  };

  return (
    <div className="trends-radar-container" style={{ padding: '24px 32px', maxWidth: 1400, margin: '0 auto' }}>
      
      {/* ── Top Header & Telemetry Deck ───────────────────────── */}
      <div style={{
        background: 'linear-gradient(135deg, rgba(17, 24, 39, 0.95), rgba(30, 41, 59, 0.85))',
        borderRadius: 16,
        border: '1px solid rgba(59, 130, 246, 0.25)',
        padding: '24px 28px',
        marginBottom: 24,
        boxShadow: '0 8px 32px rgba(0, 0, 0, 0.4)',
        position: 'relative',
        overflow: 'hidden'
      }}>
        <div style={{
          position: 'absolute',
          top: -40,
          right: -40,
          width: 200,
          height: 200,
          background: 'radial-gradient(circle, rgba(59, 130, 246, 0.15) 0%, transparent 70%)',
          pointerEvents: 'none'
        }} />

        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: 16 }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8 }}>
              <div style={{
                background: 'rgba(59, 130, 246, 0.2)',
                border: '1px solid rgba(59, 130, 246, 0.5)',
                width: 38,
                height: 38,
                borderRadius: 10,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: '#60a5fa'
              }}>
                <FiZap size={20} />
              </div>
              <div>
                <h1 style={{ margin: 0, fontSize: 24, fontWeight: 800, color: '#f8fafc', letterSpacing: '-0.02em' }}>
                  REAL-TIME TREND & TOPIC RADAR
                </h1>
                <p style={{ margin: 0, fontSize: 13, color: '#94a3b8' }}>
                  Continuous Autonomous Multi-Stream Ingestion • Chronological Momentum & Trajectory Prediction
                </p>
              </div>
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <div style={{
              background: 'rgba(15, 23, 42, 0.7)',
              border: '1px solid rgba(255, 255, 255, 0.08)',
              padding: '8px 14px',
              borderRadius: 10,
              fontSize: 12,
              color: '#94a3b8',
              display: 'flex',
              alignItems: 'center',
              gap: 8
            }}>
              <span style={{ width: 8, height: 8, borderRadius: '50%', background: '#10b981', boxShadow: '0 0 8px #10b981' }}></span>
              <span>Watcher: <strong>Continuous (15m cycle)</strong></span>
            </div>

            <button
              onClick={() => setShowSourceModal(true)}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: 8,
                padding: '8px 16px',
                borderRadius: 10,
                fontWeight: 600,
                fontSize: 13,
                cursor: 'pointer',
                background: 'rgba(30, 41, 59, 0.7)',
                border: '1px solid rgba(56, 189, 248, 0.4)',
                color: '#38bdf8',
                transition: 'all 0.2s'
              }}
              onMouseEnter={e => e.currentTarget.style.background = 'rgba(56, 189, 248, 0.15)'}
              onMouseLeave={e => e.currentTarget.style.background = 'rgba(30, 41, 59, 0.7)'}
            >
              <FiSliders size={14} />
              <span>Configure Streams</span>
            </button>

            <button
              onClick={handleForceRefresh}
              disabled={refreshing}
              className="btn btn-secondary"
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: 8,
                padding: '8px 16px',
                borderRadius: 10,
                fontWeight: 600,
                fontSize: 13,
                cursor: refreshing ? 'not-allowed' : 'pointer'
              }}
            >
              <FiRefreshCw size={14} className={refreshing ? 'spin' : ''} />
              {refreshing ? 'Scanning Feeds...' : 'Refresh Radar'}
            </button>
          </div>
        </div>

        {/* Telemetry Metrics Bar */}
        <div style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))',
          gap: 16,
          marginTop: 20,
          paddingTop: 16,
          borderTop: '1px solid rgba(255, 255, 255, 0.08)'
        }}>
          <div>
            <div style={{ fontSize: 11, color: '#64748b', textTransform: 'uppercase', fontWeight: 700 }}>Total Trends Tracked</div>
            <div style={{ fontSize: 20, fontWeight: 800, color: '#38bdf8', marginTop: 2 }}>{trends.length} Topics</div>
          </div>
          <div>
            <div style={{ fontSize: 11, color: '#64748b', textTransform: 'uppercase', fontWeight: 700 }}>Emerging Early Breakouts</div>
            <div style={{ fontSize: 20, fontWeight: 800, color: '#10b981', marginTop: 2 }}>
              {trends.filter(t => t.trajectory === 'EMERGING').length} Signals
            </div>
          </div>
          <div>
            <div style={{ fontSize: 11, color: '#64748b', textTransform: 'uppercase', fontWeight: 700 }}>Viral Surges Active</div>
            <div style={{ fontSize: 20, fontWeight: 800, color: '#f97316', marginTop: 2 }}>
              {trends.filter(t => t.trajectory === 'VIRAL_SURGE').length} Exploding
            </div>
          </div>
          <div>
            <div style={{ fontSize: 11, color: '#64748b', textTransform: 'uppercase', fontWeight: 700 }}>Streams Monitored</div>
            <div style={{ fontSize: 20, fontWeight: 800, color: '#c084fc', marginTop: 2 }}>9 Cross-Platform</div>
          </div>
        </div>
      </div>

      {/* ── Filters & Search Toolbar ──────────────────────────── */}
      <div style={{
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        flexWrap: 'wrap',
        gap: 14,
        marginBottom: 20
      }}>
        {/* Trajectory Pills */}
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          {[
            { id: 'ALL', label: 'All Trajectories' },
            { id: 'EMERGING', label: '⚡ Emerging' },
            { id: 'VIRAL_SURGE', label: '🔥 Viral Surge' },
            { id: 'PEAK_SATURATION', label: '📈 Peaking' },
            { id: 'SUBSIDING', label: '📉 Subsiding' },
          ].map(pill => (
            <button
              key={pill.id}
              onClick={() => setSelectedTrajectory(pill.id)}
              style={{
                background: selectedTrajectory === pill.id ? 'var(--accent-cyan, #06b6d4)' : 'rgba(30, 41, 59, 0.6)',
                color: selectedTrajectory === pill.id ? '#0f172a' : '#cbd5e1',
                border: '1px solid',
                borderColor: selectedTrajectory === pill.id ? 'transparent' : 'rgba(255, 255, 255, 0.08)',
                padding: '6px 14px',
                borderRadius: 20,
                fontSize: 12,
                fontWeight: 700,
                cursor: 'pointer',
                transition: 'all 0.2s'
              }}
            >
              {pill.label}
            </button>
          ))}
        </div>

        {/* Category & Search Filter */}
        <div style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
          <select
            value={selectedCategory}
            onChange={e => setSelectedCategory(e.target.value)}
            style={{
              background: 'rgba(30, 41, 59, 0.8)',
              border: '1px solid rgba(255, 255, 255, 0.1)',
              color: '#e2e8f0',
              padding: '8px 12px',
              borderRadius: 10,
              fontSize: 12,
              fontWeight: 600,
              outline: 'none'
            }}
          >
            <option value="ALL">All Categories</option>
            <option value="Tech & AI">Tech & AI</option>
            <option value="Geopolitics & Defense">Geopolitics & Defense</option>
            <option value="Markets & Finance">Markets & Finance</option>
            <option value="Cyber & Intelligence">Cyber & Intelligence</option>
            <option value="Global Discourse">Global Discourse</option>
          </select>

          <div style={{ position: 'relative' }}>
            <FiSearch size={14} style={{ position: 'absolute', left: 12, top: 11, color: '#64748b' }} />
            <input
              type="text"
              placeholder="Search trending topics..."
              value={searchQuery}
              onChange={e => setSearchQuery(e.target.value)}
              style={{
                background: 'rgba(30, 41, 59, 0.8)',
                border: '1px solid rgba(255, 255, 255, 0.1)',
                color: '#f8fafc',
                padding: '8px 14px 8px 34px',
                borderRadius: 10,
                fontSize: 12,
                outline: 'none',
                width: 220
              }}
            />
          </div>
        </div>

        {/* Platform Source Pills */}
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', width: '100%', alignItems: 'center', paddingTop: 6 }}>
          <span style={{ fontSize: 11, color: '#64748b', fontWeight: 700, marginRight: 4, letterSpacing: '0.05em' }}>
            PLATFORMS:
          </span>
          {[
            { id: 'ALL', label: 'All Sources', color: '#0ea5e9' },
            { id: 'INDIA', label: '🇮🇳 India Specific', color: '#f59e0b' },
            { id: 'reddit', label: '🔴 Reddit', color: '#ff4500' },
            { id: 'telegram', label: '✈️ Telegram', color: '#229ED9' },
            { id: 'youtube', label: '▶️ YouTube', color: '#ef4444' },
            { id: 'x', label: '𝕏 X (Twitter)', color: '#38bdf8' },
          ].map(p => {
            const count = p.id === 'ALL'
              ? trends.length
              : p.id === 'INDIA'
                ? trends.filter(t => t.is_india_relevant || t.region === 'IN').length
                : trends.filter(t => (t.platforms || []).some(plat => p.id === 'x' ? (plat === 'x' || plat === 'twitter') : plat === p.id)).length;
            const isSelected = selectedPlatform === p.id;
            return (
              <button
                key={p.id}
                onClick={() => setSelectedPlatform(p.id)}
                style={{
                  background: isSelected ? p.color : 'rgba(30, 41, 59, 0.5)',
                  color: isSelected ? '#ffffff' : '#94a3b8',
                  border: '1px solid',
                  borderColor: isSelected ? p.color : 'rgba(255, 255, 255, 0.08)',
                  padding: '4px 12px',
                  borderRadius: 16,
                  fontSize: 11,
                  fontWeight: 700,
                  cursor: 'pointer',
                  transition: 'all 0.2s',
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: 6
                }}
              >
                <span>{p.label}</span>
                <span style={{
                  background: isSelected ? 'rgba(0,0,0,0.25)' : 'rgba(255,255,255,0.08)',
                  padding: '1px 6px',
                  borderRadius: 10,
                  fontSize: 10
                }}>
                  {count}
                </span>
              </button>
            );
          })}
        </div>
      </div>

      {/* ── Trend Cards Grid ─────────────────────────────────── */}
      {loading ? (
        <div style={{ textAlign: 'center', padding: '80px 0', color: '#94a3b8' }}>
          <FiRefreshCw size={28} className="spin" style={{ marginBottom: 12, color: '#38bdf8' }} />
          <div style={{ fontSize: 16, fontWeight: 600 }}>Executing Continuous Multi-Stream Sweep...</div>
          <div style={{ fontSize: 13, color: '#64748b', marginTop: 4 }}>Aggregating Reddit Rising, Google Trends, and Global Breaking Wire streams</div>
        </div>
      ) : filteredTrends.length === 0 ? (
        <div style={{ textAlign: 'center', padding: '60px 0', color: '#64748b', background: 'rgba(30, 41, 59, 0.3)', borderRadius: 16 }}>
          <FiAlertTriangle size={32} style={{ marginBottom: 10, color: '#f59e0b' }} />
          <div style={{ fontSize: 15, fontWeight: 600, color: '#cbd5e1' }}>No trends match active filters</div>
          <div style={{ fontSize: 13, marginTop: 4 }}>Try clearing the search query or selecting 'All Trajectories'.</div>
        </div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(420px, 1fr))', gap: 18 }}>
          {filteredTrends.map((trend, idx) => {
            const scrapeState = scrapingStatus[trend.trend_id];

            return (
              <div
                key={trend.trend_id}
                style={{
                  background: 'rgba(23, 30, 46, 0.9)',
                  borderRadius: 14,
                  border: '1px solid rgba(255, 255, 255, 0.08)',
                  padding: '20px 22px',
                  display: 'flex',
                  flexDirection: 'column',
                  justifyContent: 'space-between',
                  transition: 'transform 0.2s, border-color 0.2s',
                  boxShadow: '0 4px 20px rgba(0, 0, 0, 0.25)'
                }}
              >
                <div>
                  {/* Card Header: Rank, Trajectory, Category */}
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                      <span style={{
                        background: 'rgba(59, 130, 246, 0.15)',
                        color: '#60a5fa',
                        fontSize: 12,
                        fontWeight: 800,
                        padding: '3px 8px',
                        borderRadius: 6,
                        border: '1px solid rgba(59, 130, 246, 0.3)'
                      }}>
                        #{idx + 1}
                      </span>
                      <span style={{ fontSize: 11, fontWeight: 700, color: '#94a3b8', textTransform: 'uppercase' }}>
                        {trend.category}
                      </span>
                      {trend.sub_trends_count > 1 && (
                        <span style={{
                          background: 'rgba(168, 85, 247, 0.2)',
                          color: '#c084fc',
                          fontSize: 10,
                          fontWeight: 800,
                          padding: '2px 8px',
                          borderRadius: 6,
                          border: '1px solid rgba(168, 85, 247, 0.4)',
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: 4
                        }}>
                          👑 MASTER ({trend.sub_trends_count} EVENTS)
                        </span>
                      )}
                      {(trend.is_india_relevant || trend.region === 'IN') && (
                        <span style={{
                          background: 'rgba(245, 158, 11, 0.18)',
                          color: '#fbbf24',
                          fontSize: 10,
                          fontWeight: 800,
                          padding: '2px 8px',
                          borderRadius: 6,
                          border: '1px solid rgba(245, 158, 11, 0.45)',
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: 4
                        }}>
                          🇮🇳 INDIA
                        </span>
                      )}
                    </div>

                    {getTrajectoryBadge(trend.trajectory)}
                  </div>

                  {/* Topic Title & Virality Meter */}
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', gap: 12, marginBottom: 8 }}>
                    <h3 style={{ margin: 0, fontSize: 19, fontWeight: 800, color: '#f8fafc', wordBreak: 'break-word' }}>
                      {trend.topic_name}
                    </h3>
                    <div style={{ textAlign: 'right', flexShrink: 0 }}>
                      <span style={{ fontSize: 18, fontWeight: 800, color: '#38bdf8' }}>
                        {trend.virality_score}
                      </span>
                      <span style={{ fontSize: 11, color: '#64748b' }}>/100</span>
                    </div>
                  </div>

                  {/* Groq Executive Intelligence Brief */}
                  {trend.executive_summary && (
                    <div style={{
                      fontSize: 12,
                      color: '#93c5fd',
                      lineHeight: 1.5,
                      background: 'rgba(30, 58, 138, 0.2)',
                      padding: '10px 12px',
                      borderRadius: 8,
                      borderLeft: '3px solid #3b82f6',
                      marginBottom: 12
                    }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 6, color: '#60a5fa', fontSize: 10, fontWeight: 800, textTransform: 'uppercase', marginBottom: 3 }}>
                        <span>⚡ Groq Executive Brief</span>
                      </div>
                      {trend.executive_summary}
                    </div>
                  )}

                  {/* Virality Progress Bar */}
                  <div style={{ width: '100%', height: 4, background: 'rgba(255, 255, 255, 0.06)', borderRadius: 2, overflow: 'hidden', marginBottom: 14 }}>
                    <div style={{
                      width: `${trend.virality_score}%`,
                      height: '100%',
                      background: trend.virality_score >= 80 ? 'linear-gradient(90deg, #f97316, #ef4444)' : 'linear-gradient(90deg, #38bdf8, #10b981)',
                      borderRadius: 2
                    }} />
                  </div>

                  {/* Velocity & Acceleration Telemetry */}
                  <div style={{
                    display: 'grid',
                    gridTemplateColumns: 'repeat(3, 1fr)',
                    gap: 8,
                    background: 'rgba(15, 23, 42, 0.6)',
                    padding: '10px 12px',
                    borderRadius: 10,
                    marginBottom: 14,
                    border: '1px solid rgba(255, 255, 255, 0.04)'
                  }}>
                    <div>
                      <div style={{ fontSize: 10, color: '#64748b', fontWeight: 700, textTransform: 'uppercase' }}>Velocity</div>
                      <div style={{ fontSize: 13, fontWeight: 700, color: '#38bdf8', marginTop: 2 }}>
                        ▲ +{trend.velocity_per_hour}/hr
                      </div>
                    </div>
                    <div>
                      <div style={{ fontSize: 10, color: '#64748b', fontWeight: 700, textTransform: 'uppercase' }}>Momentum</div>
                      <div style={{ fontSize: 13, fontWeight: 700, color: '#10b981', marginTop: 2 }}>
                        {trend.acceleration_factor}x Accel
                      </div>
                    </div>
                    <div>
                      <div style={{ fontSize: 10, color: '#64748b', fontWeight: 700, textTransform: 'uppercase' }}>Sentiment</div>
                      <div style={{ fontSize: 11, fontWeight: 700, color: trend.sentiment_score >= 0 ? '#34d399' : '#f87171', marginTop: 3 }}>
                        {trend.sentiment_label ? trend.sentiment_label.split(' ')[0] : 'BALANCED'}
                      </div>
                    </div>
                  </div>

                  {/* Expandable Sub-Events Drawer */}
                  {trend.sub_trends && trend.sub_trends.length > 1 && (
                    <div style={{ marginBottom: 14 }}>
                      <button
                        onClick={() => toggleExpandMaster(trend.trend_id)}
                        style={{
                          background: expandedMasterIds[trend.trend_id] ? 'rgba(59, 130, 246, 0.25)' : 'rgba(30, 41, 59, 0.7)',
                          border: '1px solid rgba(59, 130, 246, 0.4)',
                          color: '#38bdf8',
                          padding: '7px 12px',
                          borderRadius: 8,
                          fontSize: 11,
                          fontWeight: 700,
                          cursor: 'pointer',
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'space-between',
                          width: '100%',
                          transition: 'all 0.2s'
                        }}
                      >
                        <span style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                          <span>⚡</span>
                          <span>{trend.sub_trends.length} Sub-Events & Angles Nested</span>
                        </span>
                        <span style={{ fontSize: 10, color: '#94a3b8' }}>
                          {expandedMasterIds[trend.trend_id] ? '▲ Hide Facets' : '▼ View Facets'}
                        </span>
                      </button>

                      {expandedMasterIds[trend.trend_id] && (
                        <div style={{
                          marginTop: 8,
                          background: 'rgba(15, 23, 42, 0.85)',
                          borderRadius: 8,
                          padding: '10px',
                          border: '1px solid rgba(255, 255, 255, 0.08)',
                          display: 'flex',
                          flexDirection: 'column',
                          gap: 8,
                          maxHeight: 240,
                          overflowY: 'auto'
                        }}>
                          {trend.sub_trends.map((sub, sIdx) => (
                            <div key={sub.sub_id || sIdx} style={{
                              display: 'flex',
                              alignItems: 'flex-start',
                              justifyContent: 'space-between',
                              gap: 8,
                              fontSize: 11,
                              borderBottom: sIdx < trend.sub_trends.length - 1 ? '1px solid rgba(255, 255, 255, 0.05)' : 'none',
                              paddingBottom: 6
                            }}>
                              <div style={{ display: 'flex', alignItems: 'flex-start', gap: 6, flexWrap: 'wrap' }}>
                                <span style={{ flexShrink: 0, marginTop: 1 }}>
                                  {getPlatformIcon(sub.platform)}
                                </span>
                                <span style={{ color: '#e2e8f0', wordBreak: 'break-word', fontWeight: 500 }}>
                                  {sub.title}
                                </span>
                              </div>
                              {sub.url && (
                                <a
                                  href={sub.url}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  style={{ color: '#38bdf8', textDecoration: 'none', flexShrink: 0, padding: '2px 4px' }}
                                  title="Open original post"
                                >
                                  <FiExternalLink size={12} />
                                </a>
                              )}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )}

                  {/* Sample Headlines / Intercepts (for singletons) */}
                  {(!trend.sub_trends || trend.sub_trends.length <= 1) && trend.sample_titles && trend.sample_titles.length > 0 && (
                    <div style={{ marginBottom: 14 }}>
                      <div style={{ fontSize: 11, color: '#64748b', fontWeight: 700, textTransform: 'uppercase', marginBottom: 6 }}>
                        Primary Intercept
                      </div>
                      <div style={{
                        fontSize: 12,
                        color: '#cbd5e1',
                        lineHeight: 1.45,
                        background: 'rgba(0, 0, 0, 0.25)',
                        padding: '8px 10px',
                        borderRadius: 8,
                        borderLeft: '3px solid #38bdf8'
                      }}>
                        "{trend.sample_titles[0]}"
                      </div>
                    </div>
                  )}

                  {/* Platforms Spread */}
                  <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap', marginBottom: 14 }}>
                    <span style={{ fontSize: 11, color: '#64748b', fontWeight: 600 }}>Active Channels:</span>
                    {trend.platforms.map(p => (
                      <span
                        key={p}
                        style={{
                          fontSize: 11,
                          fontWeight: 600,
                          background: 'rgba(255, 255, 255, 0.05)',
                          padding: '2px 8px',
                          borderRadius: 6,
                          border: '1px solid rgba(255, 255, 255, 0.08)'
                        }}
                      >
                        {getPlatformIcon(p)}
                      </span>
                    ))}
                  </div>
                </div>

                {/* Card Actions Footer */}
                <div style={{
                  paddingTop: 14,
                  borderTop: '1px solid rgba(255, 255, 255, 0.06)',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  gap: 10
                }}>
                  <button
                    onClick={() => setActiveModalTrend(trend)}
                    style={{
                      background: 'none',
                      border: 'none',
                      color: '#94a3b8',
                      fontSize: 12,
                      fontWeight: 600,
                      cursor: 'pointer',
                      display: 'flex',
                      alignItems: 'center',
                      gap: 5
                    }}
                  >
                    <FiClock size={13} /> View Timeline
                  </button>

                  <div style={{ display: 'flex', gap: 8 }}>
                    {onSelectTopicForVault && (
                      <button
                        onClick={() => onSelectTopicForVault(trend.topic_name)}
                        className="btn btn-secondary"
                        style={{
                          padding: '6px 12px',
                          borderRadius: 8,
                          fontSize: 11,
                          fontWeight: 600,
                          display: 'flex',
                          alignItems: 'center',
                          gap: 5
                        }}
                        title="Search this trend in Vault"
                      >
                        <FiSearch size={12} /> Vault
                      </button>
                    )}

                    <button
                      onClick={() => handleDeepScrape(trend)}
                      disabled={scrapeState === 'running'}
                      className="btn btn-primary"
                      style={{
                        padding: '6px 12px',
                        borderRadius: 8,
                        fontSize: 11,
                        fontWeight: 700,
                        display: 'flex',
                        alignItems: 'center',
                        gap: 5,
                        background: scrapeState === 'success' ? '#10b981' : undefined
                      }}
                      title="Deep scrape this trending entity with Osam"
                    >
                      {scrapeState === 'running' ? (
                        <>
                          <FiRefreshCw size={12} className="spin" /> Scraping...
                        </>
                      ) : scrapeState === 'success' ? (
                        <>
                          <FiCheckCircle size={12} /> Scraped
                        </>
                      ) : (
                        <>
                          <FiZap size={12} /> Deep Scrape (OSAM)
                        </>
                      )}
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* ── OSAM Deep Scrape Results Modal ────────────────────── */}
      {activeScrapedResult && (
        <div
          className="modal-backdrop"
          onClick={() => setActiveScrapedResult(null)}
          style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(0, 0, 0, 0.8)',
            backdropFilter: 'blur(8px)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 99999,
            padding: 20
          }}
        >
          <div
            onClick={e => e.stopPropagation()}
            style={{
              background: '#0b1120',
              border: '1px solid rgba(56, 189, 248, 0.4)',
              borderRadius: 18,
              width: '100%',
              maxWidth: 780,
              maxHeight: '88vh',
              overflowY: 'auto',
              padding: '26px 30px',
              boxShadow: '0 25px 60px rgba(0, 0, 0, 0.75)',
              display: 'flex',
              flexDirection: 'column',
              gap: 18
            }}
          >
            {/* Modal Header */}
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', borderBottom: '1px solid rgba(255, 255, 255, 0.08)', paddingBottom: 16 }}>
              <div>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 4 }}>
                  <span style={{
                    background: 'rgba(56, 189, 248, 0.15)',
                    color: '#38bdf8',
                    border: '1px solid rgba(56, 189, 248, 0.3)',
                    borderRadius: 6,
                    padding: '2px 8px',
                    fontSize: 10,
                    fontWeight: 800,
                    letterSpacing: '0.05em',
                    textTransform: 'uppercase'
                  }}>
                    ⚡ OSAM ScrapeFleet Live Intercept
                  </span>
                  <span style={{ fontSize: 11, color: '#94a3b8' }}>
                    Platform: <strong style={{ color: '#38bdf8' }}>X (Twitter)</strong>
                  </span>
                </div>
                <h2 style={{ margin: 0, fontSize: 22, fontWeight: 800, color: '#f8fafc', wordBreak: 'break-all' }}>
                  {activeScrapedResult.data?.target || activeScrapedResult.trend?.suggested_scrape_target || activeScrapedResult.trend?.topic_name}
                </h2>
                <div style={{ fontSize: 12, color: '#94a3b8', marginTop: 4 }}>
                  Topic Cluster: <span style={{ color: '#cbd5e1' }}>{activeScrapedResult.trend?.topic_name}</span>
                </div>
              </div>

              <button
                onClick={() => setActiveScrapedResult(null)}
                style={{
                  background: 'rgba(255, 255, 255, 0.08)',
                  border: 'none',
                  color: '#94a3b8',
                  width: 32,
                  height: 32,
                  borderRadius: 8,
                  cursor: 'pointer',
                  fontSize: 16,
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center'
                }}
              >
                ✕
              </button>
            </div>

            {/* Ingestion Telemetry Strip */}
            <div style={{
              display: 'flex',
              gap: 12,
              flexWrap: 'wrap',
              background: 'rgba(15, 23, 42, 0.7)',
              padding: '12px 16px',
              borderRadius: 12,
              border: '1px solid rgba(255, 255, 255, 0.06)'
            }}>
              <div style={{ flex: '1 1 140px' }}>
                <div style={{ fontSize: 10, color: '#64748b', textTransform: 'uppercase', fontWeight: 700 }}>Posts Extracted</div>
                <div style={{ fontSize: 18, fontWeight: 800, color: '#10b981', marginTop: 2 }}>
                  {activeScrapedResult.data?.posts?.length || activeScrapedResult.data?.posts_count || 0}
                </div>
              </div>
              <div style={{ flex: '1 1 140px' }}>
                <div style={{ fontSize: 10, color: '#64748b', textTransform: 'uppercase', fontWeight: 700 }}>Vault Ingestion</div>
                <div style={{ fontSize: 14, fontWeight: 700, color: '#38bdf8', marginTop: 4, display: 'flex', alignItems: 'center', gap: 5 }}>
                  <FiCheckCircle size={14} color="#10b981" /> Stored to Vault
                </div>
              </div>
              <div style={{ flex: '1 1 140px' }}>
                <div style={{ fontSize: 10, color: '#64748b', textTransform: 'uppercase', fontWeight: 700 }}>Extraction Mode</div>
                <div style={{ fontSize: 13, fontWeight: 600, color: '#e2e8f0', marginTop: 4 }}>
                  {activeScrapedResult.data?.is_hashtag ? 'Hashtag Search Stream' : ((activeScrapedResult.data?.target || '').startsWith('@') ? 'Account Profile Timeline' : 'Keyword Search Stream')}
                </div>
              </div>
            </div>

            {/* Scraped Posts List */}
            {activeScrapedResult.data?.posts && activeScrapedResult.data.posts.length > 0 ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
                <div style={{ fontSize: 12, fontWeight: 700, color: '#cbd5e1', textTransform: 'uppercase', letterSpacing: '0.04em' }}>
                  Intercepted Tweets & Discussion Stream ({activeScrapedResult.data.posts.length})
                </div>

                {activeScrapedResult.data.posts.map((post, pIdx) => (
                  <div
                    key={pIdx}
                    style={{
                      background: 'rgba(23, 30, 46, 0.85)',
                      border: '1px solid rgba(255, 255, 255, 0.08)',
                      borderRadius: 12,
                      padding: '16px 18px',
                      display: 'flex',
                      flexDirection: 'column',
                      gap: 10
                    }}
                  >
                    {/* Post Header */}
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                        <div style={{
                          width: 28,
                          height: 28,
                          borderRadius: '50%',
                          background: 'rgba(56, 189, 248, 0.2)',
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'center',
                          color: '#38bdf8',
                          fontSize: 12,
                          fontWeight: 700
                        }}>
                          <FiUser size={14} />
                        </div>
                        <div>
                          <div style={{ fontSize: 13, fontWeight: 700, color: '#f8fafc' }}>
                            {post.author_name || post.author}
                          </div>
                          <div style={{ fontSize: 11, color: '#64748b' }}>
                            {post.author}
                          </div>
                        </div>
                      </div>

                      {post.posted_at && (
                        <span style={{ fontSize: 11, color: '#64748b' }}>
                          {new Date(post.posted_at).toLocaleString()}
                        </span>
                      )}
                    </div>

                    {/* Post Text */}
                    <div style={{
                      fontSize: 13,
                      lineHeight: 1.5,
                      color: '#e2e8f0',
                      background: 'rgba(0, 0, 0, 0.25)',
                      padding: '10px 12px',
                      borderRadius: 8,
                      borderLeft: '3px solid #38bdf8',
                      whiteSpace: 'pre-wrap',
                      wordBreak: 'break-word'
                    }}>
                      {post.content || post.snippet || "No text content captured."}
                    </div>

                    {/* Post Footer & Metrics */}
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', paddingTop: 6 }}>
                      <div style={{ display: 'flex', gap: 14, fontSize: 12, color: '#94a3b8' }}>
                        <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                          <FiHeart size={12} style={{ color: '#f43f5e' }} /> {post.metrics?.likes ?? 0}
                        </span>
                        <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                          <FiRepeat size={12} style={{ color: '#10b981' }} /> {post.metrics?.shares ?? 0}
                        </span>
                        <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                          <FiMessageSquare size={12} style={{ color: '#60a5fa' }} /> {post.metrics?.comments ?? 0}
                        </span>
                        {post.metrics?.views > 0 && (
                          <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                            <FiEye size={12} style={{ color: '#a855f7' }} /> {post.metrics?.views}
                          </span>
                        )}
                      </div>

                      {post.url && (
                        <a
                          href={post.url}
                          target="_blank"
                          rel="noreferrer"
                          style={{
                            color: '#38bdf8',
                            fontSize: 12,
                            fontWeight: 600,
                            textDecoration: 'none',
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: 4
                          }}
                        >
                          View on X <FiExternalLink size={12} />
                        </a>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              /* If 0 posts returned from Osam */
              <div style={{
                background: 'rgba(245, 158, 11, 0.08)',
                border: '1px solid rgba(245, 158, 11, 0.3)',
                borderRadius: 12,
                padding: '20px 22px',
                color: '#fde68a'
              }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 15, fontWeight: 700, marginBottom: 8, color: '#fbbf24' }}>
                  <FiAlertTriangle size={18} /> OSAM Discovery Finished
                </div>
                <p style={{ margin: 0, fontSize: 13, lineHeight: 1.5, color: '#fcd34d' }}>
                  Osam completed query execution for <strong>{activeScrapedResult.data?.target || activeScrapedResult.trend?.topic_name}</strong>.
                  X live search returned 0 fresh posts or rate limited this specific query.
                </p>

                {activeScrapedResult.trend?.sample_titles && activeScrapedResult.trend.sample_titles.length > 0 && (
                  <div style={{ marginTop: 14 }}>
                    <div style={{ fontSize: 12, fontWeight: 700, color: '#cbd5e1', marginBottom: 6 }}>
                      Captured Signal Ingestion Titles:
                    </div>
                    <ul style={{ margin: 0, paddingLeft: 18, fontSize: 12, color: '#94a3b8', lineHeight: 1.5 }}>
                      {activeScrapedResult.trend.sample_titles.map((title, sIdx) => (
                        <li key={sIdx} style={{ marginBottom: 4 }}>"{title}"</li>
                      ))}
                    </ul>
                  </div>
                )}

                <div style={{ marginTop: 16 }}>
                  <a
                    href={`https://x.com/search?q=${encodeURIComponent(activeScrapedResult.data?.target || activeScrapedResult.trend?.topic_name)}`}
                    target="_blank"
                    rel="noreferrer"
                    style={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: 6,
                      background: 'rgba(56, 189, 248, 0.2)',
                      color: '#38bdf8',
                      padding: '6px 14px',
                      borderRadius: 8,
                      fontSize: 12,
                      fontWeight: 600,
                      textDecoration: 'none',
                      border: '1px solid rgba(56, 189, 248, 0.4)'
                    }}
                  >
                    Open X Search in Browser <FiExternalLink size={12} />
                  </a>
                </div>
              </div>
            )}

            {/* Modal Actions Footer */}
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 10, paddingTop: 12, borderTop: '1px solid rgba(255, 255, 255, 0.08)' }}>
              {onSelectTopicForVault && (
                <button
                  onClick={() => {
                    onSelectTopicForVault(activeScrapedResult.trend?.topic_name);
                    setActiveScrapedResult(null);
                  }}
                  className="btn btn-secondary"
                  style={{
                    padding: '8px 16px',
                    borderRadius: 8,
                    fontSize: 12,
                    fontWeight: 600,
                    display: 'flex',
                    alignItems: 'center',
                    gap: 6
                  }}
                >
                  <FiSearch size={13} /> Search in Vault
                </button>
              )}
              <button
                onClick={() => setActiveScrapedResult(null)}
                className="btn btn-primary"
                style={{
                  padding: '8px 18px',
                  borderRadius: 8,
                  fontSize: 12,
                  fontWeight: 700
                }}
              >
                Done
              </button>
            </div>

          </div>
        </div>
      )}

      {activeModalTrend && (
        <div
          className="modal-backdrop"
          onClick={() => setActiveModalTrend(null)}
          style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(0, 0, 0, 0.75)',
            backdropFilter: 'blur(6px)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 99999,
            padding: 20
          }}
        >
          <div
            onClick={e => e.stopPropagation()}
            style={{
              background: '#0f172a',
              border: '1px solid rgba(59, 130, 246, 0.3)',
              borderRadius: 16,
              width: '100%',
              maxWidth: 620,
              maxHeight: '85vh',
              overflowY: 'auto',
              padding: '24px 28px',
              boxShadow: '0 20px 50px rgba(0, 0, 0, 0.6)'
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 16 }}>
              <div>
                <span style={{ fontSize: 11, fontWeight: 700, color: '#94a3b8', textTransform: 'uppercase' }}>
                  {activeModalTrend.category} • Chronological Evolution
                </span>
                <h2 style={{ margin: '4px 0 0', fontSize: 22, fontWeight: 800, color: '#f8fafc' }}>
                  {activeModalTrend.topic_name}
                </h2>
              </div>
              <button
                onClick={() => setActiveModalTrend(null)}
                style={{
                  background: 'rgba(255, 255, 255, 0.06)',
                  border: 'none',
                  color: '#94a3b8',
                  width: 30,
                  height: 30,
                  borderRadius: 8,
                  cursor: 'pointer',
                  fontSize: 16
                }}
              >
                ✕
              </button>
            </div>

            {/* Trajectory description */}
            <div style={{
              background: 'rgba(59, 130, 246, 0.1)',
              border: '1px solid rgba(59, 130, 246, 0.25)',
              borderRadius: 10,
              padding: '12px 14px',
              fontSize: 13,
              color: '#93c5fd',
              marginBottom: 20,
              lineHeight: 1.5
            }}>
              <strong>Predicted Trajectory:</strong> {activeModalTrend.trajectory_description}
            </div>

            {/* Chronological Milestones Stream */}
            <h4 style={{ margin: '0 0 14px', fontSize: 13, fontWeight: 700, color: '#e2e8f0', textTransform: 'uppercase' }}>
              Chronological Propagation Stream
            </h4>

            <div style={{ position: 'relative', paddingLeft: 24, borderLeft: '2px solid rgba(59, 130, 246, 0.3)', marginLeft: 8 }}>
              {activeModalTrend.chronological_milestones.map((m, mIdx) => (
                <div key={mIdx} style={{ position: 'relative', marginBottom: 20 }}>
                  <div style={{
                    position: 'absolute',
                    left: -31,
                    top: 2,
                    width: 12,
                    height: 12,
                    borderRadius: '50%',
                    background: mIdx === 0 ? '#10b981' : (mIdx === 1 ? '#38bdf8' : '#f97316'),
                    boxShadow: '0 0 8px currentColor'
                  }} />

                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 4 }}>
                    <span style={{ fontSize: 12, fontWeight: 800, color: '#f8fafc' }}>
                      {m.phase}
                    </span>
                    <span style={{ fontSize: 11, color: '#64748b' }}>
                      • {m.time_ago}
                    </span>
                  </div>
                  <div style={{ fontSize: 13, color: '#cbd5e1', lineHeight: 1.45 }}>
                    {m.description}
                  </div>
                </div>
              ))}
            </div>

            {/* Primary URLs / Direct Sources */}
            {activeModalTrend.primary_urls && activeModalTrend.primary_urls.length > 0 && (
              <div style={{ marginTop: 24, paddingTop: 16, borderTop: '1px solid rgba(255, 255, 255, 0.08)' }}>
                <h4 style={{ margin: '0 0 10px', fontSize: 12, fontWeight: 700, color: '#94a3b8', textTransform: 'uppercase' }}>
                  Primary Source Links
                </h4>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                  {activeModalTrend.primary_urls.map((u, uIdx) => (
                    <a
                      key={uIdx}
                      href={u}
                      target="_blank"
                      rel="noreferrer"
                      style={{
                        fontSize: 12,
                        color: '#38bdf8',
                        textDecoration: 'none',
                        display: 'flex',
                        alignItems: 'center',
                        gap: 6,
                        wordBreak: 'break-all'
                      }}
                    >
                      <FiExternalLink size={12} /> {u}
                    </a>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* ── Dynamic Ingestion Fleet Configuration Modal ──────── */}
      <IngestionSourcesModal
        isOpen={showSourceModal}
        onClose={() => setShowSourceModal(false)}
        onSweepTriggered={fetchTrends}
      />
    </div>
  );
}
