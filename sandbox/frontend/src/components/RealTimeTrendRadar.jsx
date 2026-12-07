import React, { useState, useEffect, useMemo } from 'react';
import IngestionSourcesModal from './IngestionSourcesModal';
import {
  FiZap,
  FiRefreshCw,
  FiSearch,
  FiSliders,
  FiChevronDown,
  FiChevronUp,
  FiArrowUpRight,
  FiExternalLink,
  FiClock,
  FiLayers,
  FiX
} from 'react-icons/fi';
import {
  FaTwitter,
  FaInstagram,
  FaRedditAlien,
  FaYoutube,
  FaTelegramPlane
} from 'react-icons/fa';

import PageHeader from './ui/PageHeader';
import KpiStrip from './ui/KpiStrip';
import Button from './ui/Button';
import Chip from './ui/Chip';
import Inspector from './ui/Inspector';

function getPlatformIcon(platform = '') {
  const p = platform.toLowerCase();
  if (p.includes('twitter') || p === 'x') return <FaTwitter size={12} />;
  if (p.includes('instagram')) return <FaInstagram size={12} />;
  if (p.includes('reddit')) return <FaRedditAlien size={12} />;
  if (p.includes('youtube')) return <FaYoutube size={12} />;
  if (p.includes('telegram')) return <FaTelegramPlane size={12} />;
  return null;
}

export default function RealTimeTrendRadar({ onSelectTopicForVault }) {
  const [trends, setTrends] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [lastSweep, setLastSweep] = useState(null);
  const [error, setError] = useState(null);

  // Single filter row state
  const [selectedTrajectory, setSelectedTrajectory] = useState('ALL');
  const [selectedCategory, setSelectedCategory] = useState('ALL');
  const [selectedPlatform, setSelectedPlatform] = useState('ALL');
  const [searchQuery, setSearchQuery] = useState('');

  // Expandable sub-events map
  const [expandedSubEvents, setExpandedSubEvents] = useState({});
  const [expandedSummaries, setExpandedSummaries] = useState({});

  // Deep Scrape & Stream Modal State
  const [scrapingStatus, setScrapingStatus] = useState({});
  const [activeScrapedResult, setActiveScrapedResult] = useState(null);
  const [showSourceModal, setShowSourceModal] = useState(false);
  const [selectedTrendForInspector, setSelectedTrendForInspector] = useState(null);

  const toggleSubEvents = (id) => {
    setExpandedSubEvents((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  const toggleSummary = (id) => {
    setExpandedSummaries((prev) => ({ ...prev, [id]: !prev[id] }));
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
    setScrapingStatus((prev) => ({ ...prev, [trendId]: 'running' }));
    try {
      const res = await fetch(`/api/trends/${trendId}/deep-scrape?platform=${plat}&posts_count=15`, {
        method: 'POST',
      });
      const data = await res.json();
      if (data.success && data.posts && data.posts.length > 0) {
        setScrapingStatus((prev) => ({ ...prev, [trendId]: 'success' }));
      } else {
        setScrapingStatus((prev) => ({ ...prev, [trendId]: 'done' }));
      }
      setActiveScrapedResult({ trend, data });
    } catch (err) {
      setScrapingStatus((prev) => ({ ...prev, [trendId]: 'failed' }));
      setActiveScrapedResult({
        trend,
        data: { success: false, error: err.message || 'Scrape request failed', posts: [] },
      });
    }
  };

  // Categories list
  const categories = useMemo(() => {
    const set = new Set();
    trends.forEach((t) => {
      if (t.category) set.add(t.category);
    });
    return Array.from(set);
  }, [trends]);

  // Filter trends
  const filteredTrends = useMemo(() => {
    return trends.filter((t) => {
      if (selectedTrajectory !== 'ALL') {
        const mapped = t.trajectory || 'EMERGING';
        if (selectedTrajectory === 'EMERGING' && mapped !== 'EMERGING') return false;
        if (selectedTrajectory === 'SURGING' && mapped !== 'VIRAL_SURGE') return false;
        if (selectedTrajectory === 'PEAKING' && mapped !== 'PEAK_SATURATION') return false;
        if (selectedTrajectory === 'FADING' && mapped !== 'FADING' && mapped !== 'SUBSIDING') return false;
      }
      if (selectedCategory !== 'ALL' && t.category !== selectedCategory) return false;
      if (selectedPlatform !== 'ALL') {
        const match = (t.platforms || []).some((p) => p.toLowerCase() === selectedPlatform.toLowerCase());
        if (!match) return false;
      }
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase();
        const matchName = (t.topic_name || '').toLowerCase().includes(q);
        const matchCategory = (t.category || '').toLowerCase().includes(q);
        const matchSamples = (t.sample_titles || []).some((s) => s.toLowerCase().includes(q));
        if (!matchName && !matchCategory && !matchSamples) return false;
      }
      return true;
    });
  }, [trends, selectedTrajectory, selectedCategory, selectedPlatform, searchQuery]);

  const emergingCount = trends.filter((t) => t.trajectory === 'EMERGING').length;
  const surgingCount = trends.filter((t) => t.trajectory === 'VIRAL_SURGE').length;

  const getTrajectoryStatus = (traj) => {
    switch (traj) {
      case 'EMERGING':
        return { status: 'success', label: 'Emerging' };
      case 'VIRAL_SURGE':
        return { status: 'warning', label: 'Surging' };
      case 'PEAK_SATURATION':
        return { status: 'critical', label: 'Peaking' };
      default:
        return { status: 'neutral', label: 'Fading' };
    }
  };

  return (
    <div className="trends-radar-page" style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
      {/* ─── Canonical PageHeader (§8.4) ─── */}
      <PageHeader
        icon={<FiZap size={18} style={{ color: 'var(--accent)' }} />}
        title="Trend Radar"
        subtitle="Continuous multi-stream ingestion · Momentum & trajectory monitoring"
        freshness={lastSweep ? `Last sweep: ${new Date(lastSweep).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}` : 'Watcher: 15m cycle'}
        onRefresh={handleForceRefresh}
        refreshing={refreshing}
        actions={
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <Button
              variant="secondary"
              size="sm"
              icon={FiSliders}
              onClick={() => setShowSourceModal(true)}
            >
              Configure Streams
            </Button>
            <Button
              variant="ghost"
              size="sm"
              icon={FiRefreshCw}
              loading={refreshing}
              onClick={handleForceRefresh}
            >
              Refresh Radar
            </Button>
          </div>
        }
      />

      {/* ─── KPI Strip (§8.4) ─── */}
      <KpiStrip
        items={[
          {
            label: 'Total Trends Tracked',
            value: trends.length,
            subtext: 'Cross-platform narrative clusters',
          },
          {
            label: 'Emerging Breakouts',
            value: emergingCount,
            subtext: 'Early acceleration signals',
          },
          {
            label: 'Viral Surges Active',
            value: surgingCount,
            subtext: 'High velocity spikes',
            statusDot: surgingCount > 0 ? 'warning' : 'ok',
          },
          {
            label: 'Streams Monitored',
            value: '9 Streams',
            subtext: 'News Wire, X, Reddit, Telegram, YouTube',
          },
        ]}
      />

      {/* ─── Single Filter Row (§8.4) ─── */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: '12px',
          backgroundColor: 'var(--bg-surface)',
          border: '1px solid var(--border)',
          borderRadius: 'var(--radius-md)',
          padding: '8px 14px',
        }}
      >
        {/* Left: Trajectory Segmented Control */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
          {[
            { id: 'ALL', label: 'All' },
            { id: 'EMERGING', label: 'Emerging' },
            { id: 'SURGING', label: 'Surging' },
            { id: 'PEAKING', label: 'Peaking' },
            { id: 'FADING', label: 'Fading' },
          ].map((seg) => {
            const isActive = selectedTrajectory === seg.id;
            return (
              <button
                key={seg.id}
                type="button"
                onClick={() => setSelectedTrajectory(seg.id)}
                className={`ui-btn ui-btn-sm ${isActive ? 'ui-btn-secondary' : 'ui-btn-ghost'}`}
                style={{ fontSize: '11.5px', padding: '4px 10px' }}
              >
                {seg.label}
              </button>
            );
          })}
        </div>

        {/* Right: Category Dropdown + Platform Dropdown + Search Input */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
          {/* Category Dropdown */}
          <select
            value={selectedCategory}
            onChange={(e) => setSelectedCategory(e.target.value)}
            style={{
              backgroundColor: 'var(--bg-surface-2)',
              border: '1px solid var(--border)',
              borderRadius: 'var(--radius-sm)',
              padding: '4px 8px',
              fontSize: '12px',
              color: 'var(--text-primary)',
              outline: 'none',
              cursor: 'pointer',
            }}
          >
            <option value="ALL">All Categories</option>
            {categories.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>

          {/* Platform Dropdown with counts */}
          <select
            value={selectedPlatform}
            onChange={(e) => setSelectedPlatform(e.target.value)}
            style={{
              backgroundColor: 'var(--bg-surface-2)',
              border: '1px solid var(--border)',
              borderRadius: 'var(--radius-sm)',
              padding: '4px 8px',
              fontSize: '12px',
              color: 'var(--text-primary)',
              outline: 'none',
              cursor: 'pointer',
            }}
          >
            <option value="ALL">All Platforms</option>
            <option value="x">X / Twitter</option>
            <option value="reddit">Reddit</option>
            <option value="telegram">Telegram</option>
            <option value="youtube">YouTube</option>
            <option value="press">Press Wire</option>
          </select>

          {/* Search Input */}
          <div style={{ position: 'relative', width: '220px' }}>
            <FiSearch
              size={12}
              style={{
                position: 'absolute',
                left: '8px',
                top: '50%',
                transform: 'translateY(-50%)',
                color: 'var(--text-muted)',
              }}
            />
            <input
              type="text"
              placeholder="Search topics..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              style={{
                width: '100%',
                backgroundColor: 'var(--bg-surface-2)',
                border: '1px solid var(--border)',
                borderRadius: 'var(--radius-sm)',
                padding: '4px 8px 4px 26px',
                fontSize: '12px',
                color: 'var(--text-primary)',
                outline: 'none',
              }}
            />
          </div>
        </div>
      </div>

      {/* ─── Responsive Grid (§8.4) ─── */}
      {filteredTrends.length === 0 ? (
        <div
          style={{
            backgroundColor: 'var(--bg-surface)',
            border: '1px solid var(--border)',
            borderRadius: 'var(--radius-md)',
            padding: '48px 24px',
            textAlign: 'center',
            color: 'var(--text-secondary)',
          }}
        >
          <p style={{ margin: 0, fontSize: '13px' }}>
            No trend vectors matched the selected criteria.
          </p>
        </div>
      ) : (
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fill, minmax(min(100%, 420px), 1fr))',
            gap: '16px',
            alignItems: 'stretch',
          }}
        >
          {filteredTrends.map((t, idx) => {
            const trendId = t.trend_id || `trend-${idx}`;
            const rank = idx + 1;
            const traj = getTrajectoryStatus(t.trajectory);
            const score = Math.round(t.virality_score ?? t.momentum_score ?? t.score ?? 50);
            const velocity = Number(t.velocity_per_hour ?? t.velocity_score ?? t.velocity ?? t.growth_rate ?? 0);
            const momentumVal = t.acceleration_factor ?? t.momentum ?? (score / 40);
            const summaryText = t.executive_summary || t.summary || '';
            const subEvents = (t.related_observations || t.sample_titles || []).filter(
              (obs) => obs && obs.trim().toLowerCase() !== (t.topic_name || '').trim().toLowerCase()
            );
            const isSubExpanded = Boolean(expandedSubEvents[trendId]);
            const isSummaryExpanded = Boolean(expandedSummaries[trendId]);
            const scrapeState = scrapingStatus[trendId];

            return (
              <div
                key={trendId}
                style={{
                  backgroundColor: 'var(--bg-surface)',
                  border: '1px solid var(--border)',
                  borderRadius: 'var(--radius-md)',
                  padding: '16px',
                  display: 'flex',
                  flexDirection: 'column',
                  justifyContent: 'space-between',
                  gap: '12px',
                  transition: 'border-color 0.15s ease',
                }}
              >
                {/* Card Header: Category + Momentum Score (Labelled!) + Status */}
                <div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '8px' }}>
                    <span style={{ fontSize: '11px', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                      #{rank} · {t.category || 'General'}
                    </span>
                    <span
                      style={{
                        fontSize: '11px',
                        color: 'var(--text-primary)',
                        fontVariantNumeric: 'tabular-nums',
                        fontWeight: 600,
                      }}
                      title="Momentum score calculated across multi-platform velocity and engagement acceleration (0-100)"
                    >
                      Momentum score {score}/100
                    </span>
                  </div>

                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '8px' }}>
                    <h3
                      style={{
                        margin: 0,
                        fontSize: '14px',
                        fontWeight: 600,
                        color: 'var(--text-primary)',
                        lineHeight: 1.4,
                      }}
                    >
                      {t.topic_name}
                    </h3>
                    <Chip type="status" status={traj.status} label={traj.label} />
                  </div>
                </div>

                <div style={{ height: '1px', backgroundColor: 'var(--border)' }} />

                {/* Card Body: Summary + Metrics */}
                <div style={{ display: 'flex', flexDirection: 'column', gap: '10px', flex: 1 }}>
                  {summaryText && (
                    <div>
                      <p
                        style={{
                          margin: 0,
                          fontSize: '12px',
                          color: 'var(--text-secondary)',
                          lineHeight: 1.5,
                          overflow: isSummaryExpanded ? 'visible' : 'hidden',
                          textOverflow: isSummaryExpanded ? 'unset' : 'ellipsis',
                          display: isSummaryExpanded ? 'block' : '-webkit-box',
                          WebkitLineClamp: isSummaryExpanded ? 'unset' : 3,
                          WebkitBoxOrient: 'vertical',
                        }}
                      >
                        {summaryText}
                      </p>
                      {summaryText.length > 150 && (
                        <button
                          type="button"
                          onClick={() => toggleSummary(trendId)}
                          style={{
                            background: 'none',
                            border: 'none',
                            padding: 0,
                            color: 'var(--accent)',
                            fontSize: '11px',
                            cursor: 'pointer',
                            marginTop: '2px',
                          }}
                        >
                          {isSummaryExpanded ? 'Show less' : 'Show more'}
                        </button>
                      )}
                    </div>
                  )}

                  {/* Velocity + Momentum metrics row */}
                  <div
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: '12px',
                      fontSize: '11px',
                      color: 'var(--text-secondary)',
                      fontVariantNumeric: 'tabular-nums',
                    }}
                  >
                    <span>
                      Velocity: <strong style={{ color: 'var(--text-primary)' }}>+{velocity.toFixed(1)}/hr</strong>
                    </span>
                    <span>•</span>
                    <span>
                      Momentum: <strong style={{ color: 'var(--text-primary)' }}>{Number(momentumVal).toFixed(1)}×</strong>
                    </span>
                  </div>

                  {/* Sources row */}
                  <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
                    <span style={{ fontSize: '11px', color: 'var(--text-muted)' }}>Sources:</span>
                    {(t.platforms || ['x']).map((p) => (
                      <span
                        key={p}
                        style={{
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: '4px',
                          fontSize: '11px',
                          color: 'var(--text-secondary)',
                        }}
                      >
                        {getPlatformIcon(p)}
                        <span>{p.toUpperCase()}</span>
                      </span>
                    ))}
                  </div>

                  {/* Sub-events expander */}
                  {subEvents.length > 0 && (
                    <div>
                      <button
                        type="button"
                        onClick={() => toggleSubEvents(trendId)}
                        style={{
                          background: 'none',
                          border: 'none',
                          padding: 0,
                          color: 'var(--text-secondary)',
                          fontSize: '11px',
                          cursor: 'pointer',
                          display: 'flex',
                          alignItems: 'center',
                          gap: '4px',
                        }}
                      >
                        <span>{subEvents.length} related observations</span>
                        {isSubExpanded ? <FiChevronUp size={12} /> : <FiChevronDown size={12} />}
                      </button>

                      {isSubExpanded && (
                        <div
                          style={{
                            marginTop: '6px',
                            padding: '8px 10px',
                            backgroundColor: 'var(--bg-surface-2)',
                            borderRadius: 'var(--radius-sm)',
                            border: '1px solid var(--border)',
                            display: 'flex',
                            flexDirection: 'column',
                            gap: '4px',
                          }}
                        >
                          {subEvents.map((title, sIdx) => (
                            <div key={sIdx} style={{ fontSize: '11px', color: 'var(--text-primary)', lineHeight: 1.4 }}>
                              • {title}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )}
                </div>

                {/* Card Footer: Action Buttons (§8.4) */}
                <div
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    borderTop: '1px solid var(--border)',
                    paddingTop: '10px',
                    gap: '8px',
                  }}
                >
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      if (onSelectTopicForVault) {
                        onSelectTopicForVault(t.topic_name);
                      } else {
                        window.location.href = `/investigate?query=${encodeURIComponent(t.topic_name)}`;
                      }
                    }}
                  >
                    View timeline
                  </Button>

                  <Button
                    variant="secondary"
                    size="sm"
                    loading={scrapeState === 'running'}
                    onClick={() => handleDeepScrape(t)}
                  >
                    {scrapeState === 'running' ? 'Collecting...' : 'Deep scrape →'}
                  </Button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Stream Config Modal */}
      {showSourceModal && (
        <IngestionSourcesModal onClose={() => setShowSourceModal(false)} />
      )}

      {/* Deep Scrape Inspector Drawer */}
      <Inspector
        isOpen={Boolean(activeScrapedResult)}
        onClose={() => setActiveScrapedResult(null)}
        width="560px"
        title="Deep Scrape Findings"
        subtitle={activeScrapedResult?.trend?.topic_name}
      >
        {activeScrapedResult && (
          <div style={{ padding: '16px', display: 'flex', flexDirection: 'column', gap: '14px' }}>
            <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
              <Chip type="type" label={activeScrapedResult.data?.platform || 'Multi-platform'} />
              <Chip type="count" label={`${activeScrapedResult.data?.posts?.length || 0} posts indexed`} />
            </div>

            {activeScrapedResult.data?.posts && activeScrapedResult.data.posts.length > 0 ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                {activeScrapedResult.data.posts.map((p, idx) => (
                  <div
                    key={idx}
                    style={{
                      backgroundColor: 'var(--bg-surface-2)',
                      border: '1px solid var(--border)',
                      borderRadius: 'var(--radius-sm)',
                      padding: '10px 12px',
                    }}
                  >
                    <div style={{ fontSize: '11px', fontWeight: 600, color: 'var(--text-primary)', marginBottom: '4px' }}>
                      @{p.author_handle || 'anonymous'}
                    </div>
                    <p style={{ margin: 0, fontSize: '12px', color: 'var(--text-secondary)', lineHeight: 1.4 }}>
                      {p.content_text || p.title}
                    </p>
                  </div>
                ))}
              </div>
            ) : (
              <p style={{ fontSize: '12px', color: 'var(--text-secondary)' }}>
                {activeScrapedResult.data?.error || 'No posts returned from deep scrape.'}
              </p>
            )}
          </div>
        )}
      </Inspector>
    </div>
  );
}
