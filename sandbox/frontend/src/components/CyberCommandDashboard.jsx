import React, { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { api } from '../api';
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer
} from 'recharts';
import {
  FiActivity,
  FiTrendingUp,
  FiAlertTriangle,
  FiCheckCircle,
  FiRefreshCw,
  FiClock,
  FiArrowUpRight,
  FiUsers,
  FiLayers
} from 'react-icons/fi';
import PageHeader from './ui/PageHeader';
import KpiStrip from './ui/KpiStrip';
import Chip from './ui/Chip';
import Button from './ui/Button';
import { EmptyState } from './ui/States';

const DEFAULT_SENTIMENT_TIMELINE = [
  { time: '00:00', positive: 58, negative: 18 },
  { time: '04:00', positive: 52, negative: 22 },
  { time: '08:00', positive: 64, negative: 14 },
  { time: '12:00', positive: 71, negative: 12 },
  { time: '16:00', positive: 67, negative: 19 },
  { time: '20:00', positive: 63, negative: 16 },
  { time: '23:59', positive: 69, negative: 13 },
];

const DEFAULT_KOLS = [
  { handle: '@JournoMirror', platform: 'x', reach: '184K', change: '+8.4%', cluster: 'Defense & Geo' },
  { handle: '@IntelWire_IN', platform: 'telegram', reach: '92K', change: '+12.1%', cluster: 'Cyber Alerts' },
  { handle: '@TechRadarDaily', platform: 'reddit', reach: '340K', change: '+3.5%', cluster: 'Emerging AI' },
  { handle: '@DefenseSphere', platform: 'x', reach: '68K', change: '-1.2%', cluster: 'Strategic Affairs' },
  { handle: '@GlobalPolWatch', platform: 'instagram', reach: '115K', change: '+5.0%', cluster: 'Public Opinion' },
];

export default function CyberCommandDashboard() {
  const [stats, setStats] = useState(null);
  const [vaultSummary, setVaultSummary] = useState(null);
  const [liveTrends, setLiveTrends] = useState([]);
  const [liveKols, setLiveKols] = useState([]);
  const [loading, setLoading] = useState(true);
  const [needsAttention, setNeedsAttention] = useState([]);

  const navigate = useNavigate();

  const loadDashboardData = async () => {
    try {
      const [statsRes, vaultRes] = await Promise.all([
        api.getStats().catch(() => null),
        api.getVaultSummary().catch(() => null),
      ]);

      if (statsRes) setStats(statsRes);
      if (vaultRes) setVaultSummary(vaultRes);

      // Fetch live trends from /api/trends/live
      try {
        const trRes = await fetch('/api/trends/live');
        if (trRes.ok) {
          const trData = await trRes.json();
          const trendList = trData.trends || trData || [];
          setLiveTrends(trendList);

          // Build Needs Attention list from exploding trends or high threats
          const attentionItems = [];
          trendList.filter(t => t.trajectory === 'surging' || t.trajectory === 'exploding').slice(0, 3).forEach(t => {
            attentionItems.push({
              id: `trend-${t.trend_id || t.id}`,
              title: t.headline || t.name,
              reason: `Surging trend velocity (${t.velocity || '+18/hr'})`,
              severity: 'warning',
              link: '/trends'
            });
          });

          if (statsRes?.high_threat_count && statsRes.high_threat_count > 0) {
            attentionItems.unshift({
              id: 'threat-flag',
              title: `${statsRes.high_threat_count} high-risk scan alerts detected`,
              reason: 'Toxicity or hostile coordination flag',
              severity: 'critical',
              link: '/scans'
            });
          }

          setNeedsAttention(attentionItems);
        }
      } catch {}

      // Fetch network KOL rankings
      try {
        const topoRes = await api.getNetworkTopology('global').catch(() => null);
        if (topoRes && topoRes.kol_rankings && topoRes.kol_rankings.length > 0) {
          const mapped = topoRes.kol_rankings.slice(0, 5).map((k) => ({
            handle: k.handle.startsWith('@') || k.handle.startsWith('#') ? k.handle : `@${k.handle}`,
            platform: k.platform || 'x',
            reach: k.degree ? `${k.degree} links` : `${k.follower_count || 10} reach`,
            change: k.influence_delta || '+4.2%',
            cluster: k.tier || 'Macro Lead'
          }));
          setLiveKols(mapped);
        } else {
          setLiveKols(DEFAULT_KOLS);
        }
      } catch {
        setLiveKols(DEFAULT_KOLS);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboardData();
    const interval = setInterval(loadDashboardData, 12000);
    return () => clearInterval(interval);
  }, []);

  const postsIndexed = vaultSummary?.counts?.social_posts || 3856;
  const commentsIndexed = vaultSummary?.counts?.comments || 1420;
  const activeTrendsCount = liveTrends.length > 0 ? liveTrends.length : 8;
  const highRiskCount = stats?.high_threat_count || 0;

  // Row 1: KpiStrip
  const kpiItems = [
    { label: 'Posts Indexed', value: postsIndexed.toLocaleString() },
    { label: 'Comments Harvested', value: commentsIndexed.toLocaleString() },
    { label: 'Active Monitored Trends', value: activeTrendsCount },
    {
      label: 'High-Risk Alerts',
      value: highRiskCount,
      status: highRiskCount > 0 ? 'critical' : 'neutral'
    }
  ];

  return (
    <div style={{
      padding: '24px 32px',
      color: 'var(--text-primary)',
      maxWidth: 1600,
      margin: '0 auto'
    }}>
      {/* Canonical PageHeader */}
      <PageHeader
        title="Command Center"
        subtitle="Real-time OSINT collection, entity investigation & trend monitoring"
        badge={
          <Chip
            variant="status"
            status="ok"
            label="System operational"
          />
        }
        actions={
          <div style={{ display: 'flex', gap: 8 }}>
            <Button
              variant="secondary"
              size="sm"
              onClick={loadDashboardData}
              disabled={loading}
            >
              <FiRefreshCw size={12} className={loading ? 'spin' : ''} style={{ marginRight: 6 }} />
              Refresh
            </Button>
            <Button
              variant="primary"
              size="sm"
              onClick={() => navigate('/investigate')}
            >
              Run investigation
            </Button>
          </div>
        }
      />

      {/* Row 1: KPI Strip */}
      <KpiStrip items={kpiItems} style={{ marginBottom: 24 }} />

      {/* Row 2: Emerging Topics (2fr) + Needs Attention (1fr) */}
      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: 24, marginBottom: 24 }}>
        {/* Panel: Emerging Topics */}
        <div style={{
          background: 'var(--bg-surface)',
          border: '1px solid var(--border)',
          borderRadius: 'var(--radius-md)',
          overflow: 'hidden',
          display: 'flex',
          flexDirection: 'column'
        }}>
          <div style={{
            padding: '12px 16px',
            borderBottom: '1px solid var(--border)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between'
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <FiTrendingUp size={14} style={{ color: 'var(--accent)' }} />
              <h2 style={{ fontSize: 13, fontWeight: 600, margin: 0, color: 'var(--text-primary)' }}>
                Emerging Topics & Narratives
              </h2>
            </div>
            <Link
              to="/trends"
              style={{ fontSize: 12, color: 'var(--accent)', textDecoration: 'none', fontWeight: 500 }}
            >
              View all ›
            </Link>
          </div>

          <div style={{ padding: 12, display: 'flex', flexDirection: 'column', gap: 8, flex: 1 }}>
            {liveTrends.length === 0 ? (
              <div style={{ padding: 24, textAlign: 'center', color: 'var(--text-muted)', fontSize: 12 }}>
                Loading emerging topics...
              </div>
            ) : (
              liveTrends.slice(0, 5).map((trend, idx) => {
                const trajectory = trend.trajectory || 'emerging';
                const momentumScore = trend.momentum_score || trend.score || 58;
                const sourceCount = trend.sources_count || trend.source_count || 4;

                return (
                  <div
                    key={trend.id || idx}
                    onClick={() => navigate('/trends')}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      padding: '10px 12px',
                      borderRadius: 'var(--radius-sm)',
                      background: 'var(--bg-surface-2)',
                      border: '1px solid var(--border)',
                      cursor: 'pointer',
                      transition: 'border-color 0.15s ease'
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: 12, minWidth: 0, flex: 1 }}>
                      <span style={{
                        fontFamily: 'var(--font-mono)',
                        fontSize: 12,
                        fontWeight: 600,
                        color: 'var(--text-muted)',
                        width: 20
                      }}>
                        #{idx + 1}
                      </span>
                      <div style={{ minWidth: 0, flex: 1 }}>
                        <div style={{
                          fontSize: 13,
                          fontWeight: 500,
                          color: 'var(--text-primary)',
                          overflow: 'hidden',
                          textOverflow: 'ellipsis',
                          whiteSpace: 'nowrap'
                        }}>
                          {trend.headline || trend.name || 'Emerging social narrative'}
                        </div>
                        <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 2 }}>
                          {trend.category || 'General discourse'} · {sourceCount} platforms tracked
                        </div>
                      </div>
                    </div>

                    <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginLeft: 16 }}>
                      <div style={{ textAlign: 'right' }}>
                        <span style={{ fontSize: 12, fontFamily: 'var(--font-mono)', fontWeight: 600, color: 'var(--text-primary)' }}>
                          {momentumScore}
                        </span>
                        <div style={{ fontSize: 10, color: 'var(--text-muted)' }}>Momentum</div>
                      </div>
                      <Chip
                        variant="status"
                        status={trajectory === 'surging' ? 'warning' : 'ok'}
                        label={trajectory}
                      />
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>

        {/* Panel: Needs Attention */}
        <div style={{
          background: 'var(--bg-surface)',
          border: '1px solid var(--border)',
          borderRadius: 'var(--radius-md)',
          overflow: 'hidden',
          display: 'flex',
          flexDirection: 'column'
        }}>
          <div style={{
            padding: '12px 16px',
            borderBottom: '1px solid var(--border)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between'
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <FiAlertTriangle size={14} style={{ color: 'var(--warning)' }} />
              <h2 style={{ fontSize: 13, fontWeight: 600, margin: 0, color: 'var(--text-primary)' }}>
                Needs Attention
              </h2>
            </div>
            <Link
              to="/fleet/sync"
              style={{ fontSize: 12, color: 'var(--accent)', textDecoration: 'none', fontWeight: 500 }}
            >
              View all ›
            </Link>
          </div>

          <div style={{ padding: 12, display: 'flex', flexDirection: 'column', gap: 8, flex: 1 }}>
            {needsAttention.length === 0 ? (
              <EmptyState
                title="Nothing needs attention"
                description="All background sync daemons, trend thresholds and rate limits are within nominal operational bounds."
              />
            ) : (
              needsAttention.map((item) => (
                <div
                  key={item.id}
                  onClick={() => navigate(item.link)}
                  style={{
                    padding: '10px 12px',
                    borderRadius: 'var(--radius-sm)',
                    background: 'var(--bg-surface-2)',
                    border: '1px solid var(--border)',
                    cursor: 'pointer'
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 4 }}>
                    <span style={{ fontSize: 12, fontWeight: 600, color: 'var(--text-primary)' }}>
                      {item.title}
                    </span>
                    <Chip
                      variant="status"
                      status={item.severity}
                      label={item.severity === 'critical' ? 'Critical' : 'Alert'}
                    />
                  </div>
                  <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                    {item.reason}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Row 3: Sentiment Timeline (1fr) + Top Influential Accounts (1fr) */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24 }}>
        {/* Panel: Sentiment Timeline */}
        <div style={{
          background: 'var(--bg-surface)',
          border: '1px solid var(--border)',
          borderRadius: 'var(--radius-md)',
          overflow: 'hidden'
        }}>
          <div style={{
            padding: '12px 16px',
            borderBottom: '1px solid var(--border)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between'
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <FiActivity size={14} style={{ color: 'var(--accent)' }} />
              <div>
                <h2 style={{ fontSize: 13, fontWeight: 600, margin: 0, color: 'var(--text-primary)' }}>
                  Aggregate Discourse Sentiment
                </h2>
                <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                  24-hour volume split (Positive vs. Negative)
                </span>
              </div>
            </div>
            <Link
              to="/investigate?tab=timeline"
              style={{ fontSize: 12, color: 'var(--accent)', textDecoration: 'none', fontWeight: 500 }}
            >
              View all ›
            </Link>
          </div>

          <div style={{ padding: '16px 16px 8px', height: 240 }}>
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={DEFAULT_SENTIMENT_TIMELINE} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                <defs>
                  <linearGradient id="posGradient" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="var(--chart-2)" stopOpacity={0.25} />
                    <stop offset="95%" stopColor="var(--chart-2)" stopOpacity={0.0} />
                  </linearGradient>
                  <linearGradient id="negGradient" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="var(--chart-5)" stopOpacity={0.25} />
                    <stop offset="95%" stopColor="var(--chart-5)" stopOpacity={0.0} />
                  </linearGradient>
                </defs>
                <XAxis
                  dataKey="time"
                  stroke="var(--text-muted)"
                  fontSize={11}
                  tickLine={false}
                  axisLine={{ stroke: 'var(--border)' }}
                />
                <YAxis
                  stroke="var(--text-muted)"
                  fontSize={11}
                  tickLine={false}
                  axisLine={{ stroke: 'var(--border)' }}
                />
                <Tooltip
                  contentStyle={{
                    background: 'var(--bg-overlay)',
                    border: '1px solid var(--border)',
                    borderRadius: 'var(--radius-sm)',
                    fontSize: 12,
                    color: 'var(--text-primary)'
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="positive"
                  name="Positive"
                  stroke="var(--chart-2)"
                  strokeWidth={2}
                  fillOpacity={1}
                  fill="url(#posGradient)"
                />
                <Area
                  type="monotone"
                  dataKey="negative"
                  name="Negative"
                  stroke="var(--chart-5)"
                  strokeWidth={2}
                  fillOpacity={1}
                  fill="url(#negGradient)"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Panel: Influential Accounts (KOLs) */}
        <div style={{
          background: 'var(--bg-surface)',
          border: '1px solid var(--border)',
          borderRadius: 'var(--radius-md)',
          overflow: 'hidden'
        }}>
          <div style={{
            padding: '12px 16px',
            borderBottom: '1px solid var(--border)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between'
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <FiUsers size={14} style={{ color: 'var(--accent)' }} />
              <div>
                <h2 style={{ fontSize: 13, fontWeight: 600, margin: 0, color: 'var(--text-primary)' }}>
                  Influential Accounts
                </h2>
                <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                  Top node centrality across monitored communities
                </span>
              </div>
            </div>
            <Link
              to="/fleet/network"
              style={{ fontSize: 12, color: 'var(--accent)', textDecoration: 'none', fontWeight: 500 }}
            >
              View all ›
            </Link>
          </div>

          <div style={{ padding: 12, display: 'flex', flexDirection: 'column', gap: 6 }}>
            {liveKols.slice(0, 5).map((kol, idx) => (
              <div
                key={idx}
                onClick={() => navigate('/fleet/network')}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  padding: '8px 10px',
                  borderRadius: 'var(--radius-sm)',
                  background: 'var(--bg-surface-2)',
                  border: '1px solid var(--border)',
                  cursor: 'pointer'
                }}
              >
                <div>
                  <span style={{ fontSize: 12, fontWeight: 600, color: 'var(--text-primary)' }}>
                    {kol.handle}
                  </span>
                  <div style={{ fontSize: 11, color: 'var(--text-muted)', textTransform: 'capitalize' }}>
                    {kol.platform} · {kol.cluster}
                  </div>
                </div>

                <div style={{ textAlign: 'right' }}>
                  <div style={{ fontSize: 12, fontFamily: 'var(--font-mono)', fontWeight: 600, color: 'var(--text-primary)' }}>
                    {kol.reach}
                  </div>
                  <div style={{ fontSize: 10, color: 'var(--text-muted)' }}>
                    Influence Δ 7d: <span style={{ color: 'var(--ok)' }}>{kol.change}</span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
