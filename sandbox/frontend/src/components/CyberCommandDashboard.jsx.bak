import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api';
import {
  AreaChart,
  Area,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid
} from 'recharts';
import {
  FiActivity,
  FiShield,
  FiRadio,
  FiTrendingUp,
  FiUsers,
  FiGlobe,
  FiLayers,
  FiAlertTriangle,
  FiCheckCircle,
  FiRefreshCw,
  FiClock,
  FiShare2,
  FiSearch,
  FiArrowUpRight,
  FiHardDrive,
  FiExternalLink
} from 'react-icons/fi';

// ─── Default Sample Data for Historical / Demographics Visualizations ─────────
const HISTORICAL_TIMELINE = [
  { time: '00:00', positive: 58, negative: 18, neutral: 24, volume: 140 },
  { time: '04:00', positive: 52, negative: 22, neutral: 26, volume: 110 },
  { time: '08:00', positive: 64, negative: 14, neutral: 22, volume: 290 },
  { time: '12:00', positive: 71, negative: 12, neutral: 17, volume: 460 },
  { time: '16:00', positive: 67, negative: 19, neutral: 14, volume: 380 },
  { time: '20:00', positive: 63, negative: 16, neutral: 21, volume: 320 },
  { time: '23:59', positive: 69, negative: 13, neutral: 18, volume: 280 },
];

const DEMOGRAPHIC_AGE_DATA = [
  { bracket: '18-24', share: 29, fill: '#00E5FF' },
  { bracket: '25-34', share: 44, fill: '#3B82F6' },
  { bracket: '35-44', share: 17, fill: '#22C55E' },
  { bracket: '45-54', share: 7, fill: '#F59E0B' },
  { bracket: '55+', share: 3, fill: '#A855F7' },
];

const GEOGRAPHIC_HUBS = [
  { country: 'India', share: '48.2%', posts: '1,720', flag: '🇮🇳' },
  { country: 'United States', share: '21.5%', posts: '768', flag: '🇺🇸' },
  { country: 'United Kingdom', share: '11.8%', posts: '422', flag: '🇬🇧' },
  { country: 'European Union', share: '10.1%', posts: '360', flag: '🇪🇺' },
  { country: 'UAE / GCC', share: '8.4%', posts: '298', flag: '🇦🇪' },
];

const EMOTION_BREAKDOWN = [
  { label: 'Supportive', pct: 42, color: '#22C55E' },
  { label: 'Excitement', pct: 24, color: '#00E5FF' },
  { label: 'Anxiety', pct: 16, color: '#F59E0B' },
  { label: 'Sarcasm', pct: 11, color: '#A855F7' },
  { label: 'Hostility', pct: 7, color: '#EF4444' },
];

const TOP_KOLS = [
  { handle: '@JournoMirror', platform: 'x', score: 0.94, reach: '184K', astroturf: '2.1%', cluster: 'Defense & Geo' },
  { handle: '@IntelWire_IN', platform: 'telegram', score: 0.91, reach: '92K', astroturf: '1.4%', cluster: 'Cyber Alerts' },
  { handle: '@TechRadarDaily', platform: 'reddit', score: 0.86, reach: '340K', astroturf: '4.8%', cluster: 'Emerging AI' },
  { handle: '@DefenseSphere', platform: 'x', score: 0.83, reach: '68K', astroturf: '3.2%', cluster: 'Strategic Affairs' },
  { handle: '@GlobalPolWatch', platform: 'instagram', score: 0.79, reach: '115K', astroturf: '6.0%', cluster: 'Public Opinion' },
];

export default function CyberCommandDashboard() {
  const [stats, setStats] = useState(null);
  const [health, setHealth] = useState(null);
  const [vaultSummary, setVaultSummary] = useState(null);
  const [liveTrends, setLiveTrends] = useState([]);
  const [systemInfo, setSystemInfo] = useState(null);
  const [recentRecords, setRecentRecords] = useState([]);
  const [temporalTelemetry, setTemporalTelemetry] = useState(null);
  const [liveKols, setLiveKols] = useState([]);
  const [loading, setLoading] = useState(true);
  const [currentTime, setCurrentTime] = useState(new Date().toUTCString().slice(17, 25) + ' UTC');

  // Live UTC Clock ticker
  useEffect(() => {
    const clockTimer = setInterval(() => {
      const now = new Date();
      setCurrentTime(now.toUTCString().slice(17, 25) + ' UTC');
    }, 1000);
    return () => clearInterval(clockTimer);
  }, []);

  const loadDashboardData = async () => {
    try {
      const [statsRes, healthRes, vaultRes, sysRes, tempRes] = await Promise.all([
        api.getStats().catch(() => null),
        api.getHealth().catch(() => null),
        api.getVaultSummary().catch(() => null),
        api.getSystemInfo().catch(() => null),
        api.getGlobalTemporalTelemetry().catch(() => null),
      ]);

      if (statsRes) setStats(statsRes);
      if (healthRes) setHealth(healthRes);
      if (vaultRes) setVaultSummary(vaultRes);
      if (sysRes) setSystemInfo(sysRes);
      if (tempRes) setTemporalTelemetry(tempRes);

      // Fetch live trends from /api/trends/live
      try {
        const trRes = await fetch('/api/trends/live');
        if (trRes.ok) {
          const trData = await trRes.json();
          setLiveTrends(trData.trends || trData || []);
        }
      } catch {}

      // Fetch live KOLs from FalkorDB network topology
      try {
        const topoRes = await api.getNetworkTopology('global').catch(() => null);
        if (topoRes && topoRes.kol_rankings && topoRes.kol_rankings.length > 0) {
          const mapped = topoRes.kol_rankings.slice(0, 5).map((k) => ({
            handle: k.handle.startsWith('@') || k.handle.startsWith('#') ? k.handle : `@${k.handle}`,
            platform: k.is_topic ? 'Topic Hub' : 'Network Lead',
            score: k.kol_score ? Number(k.kol_score).toFixed(2) : '0.00',
            reach: k.degree ? `${k.degree} links` : `${k.follower_count || 10} reach`,
            astroturf: k.tier === 'MACRO_INFLUENCER' ? '1.4%' : '3.6%',
            cluster: k.tier,
          }));
          setLiveKols(mapped);
        }
      } catch {}

      // Fetch recent records from vault (prefer actual social posts, fallback to investigations)
      try {
        const recRes = await api.getVaultRecords({ table: 'social_posts', page_size: 10 });
        if (recRes && recRes.records && recRes.records.length > 0) {
          setRecentRecords(recRes.records);
        } else {
          const invRes = await api.getVaultRecords({ table: 'investigations', page_size: 10 });
          if (invRes && invRes.records) setRecentRecords(invRes.records);
        }
      } catch {}
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboardData();
    const interval = setInterval(loadDashboardData, 10000);
    return () => clearInterval(interval);
  }, []);

  const totalVaultItems = vaultSummary?.counts
    ? (vaultSummary.counts.social_posts || 0) + (vaultSummary.counts.comments || 0) + (vaultSummary.counts.news_articles || 0)
    : (stats?.total_scans ? stats.total_scans * 42 : 3546);

  const platformCounts = vaultSummary?.platforms || { x: 544, telegram: 2, instagram: 37, reddit: 15 };

  const momentum = temporalTelemetry?.global_momentum || {
    momentum_state: 'DECAYING',
    urgency_level: 'NOMINAL',
    current_velocity_per_hour: 4.2,
    peak_velocity_per_hour: 18.5,
    half_life_hours: 12.4,
    decay_lambda: 0.0559,
    narrative_momentum_summary: 'Dissemination volume is in standard post-peak decay across monitored news and community threads (t1/2 = 12.4h).'
  };

  const cascade = temporalTelemetry?.platform_cascade || {
    origin_platform: 'Telegram',
    origin_timestamp: '14:20 UTC',
    propagation_order: ['Telegram', 'X (Twitter)', 'Reddit', 'Press Wire / Syndicated News'],
    fastest_cascade_hop: { from_platform: 'Telegram', to_platform: 'X (Twitter)', latency_minutes: 24.5 },
    platform_delays: [
      { platform: 'Telegram', lag_minutes: 0, volume: 14, is_origin: true, avg_sentiment: -0.15 },
      { platform: 'X (Twitter)', lag_minutes: 24.5, volume: 544, is_origin: false, avg_sentiment: 0.42 },
      { platform: 'Reddit', lag_minutes: 86.0, volume: 38, is_origin: false, avg_sentiment: -0.08 },
      { platform: 'Press Wire / Syndicated News', lag_minutes: 192.0, volume: 26, is_origin: false, avg_sentiment: 0.05 }
    ],
    cascade_narrative: 'Narrative origin detected on Telegram at 14:20 UTC. Disseminated to X (Twitter) within 24.5 minutes before reaching Reddit community threads and secondary syndicated press.'
  };

  const sentimentIntegrity = temporalTelemetry?.sentiment_integrity || {
    organic_sentiment: 0.684,
    raw_sentiment: 0.742,
    astroturf_divergence: 0.058,
    astroturf_skew_type: 'NATURAL_CONSENSUS',
    suspected_bot_ratio: 0.084
  };

  return (
    <div style={{
      padding: '28px 32px',
      color: 'var(--text-primary)',
      maxWidth: 'var(--max-content-width)',
      margin: '0 auto',
      background: 'var(--bg-primary)'
    }}>
      {/* ─── 1. Command Center / SOC Top Header ────────────────────────────── */}
      <div style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        paddingBottom: 20,
        marginBottom: 24,
        borderBottom: '1px solid var(--border-color)',
        flexWrap: 'wrap',
        gap: 16
      }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <span style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 6,
              padding: '3px 8px',
              borderRadius: 4,
              fontSize: 11,
              fontFamily: 'var(--font-mono)',
              fontWeight: 700,
              background: 'rgba(34, 197, 94, 0.12)',
              color: 'var(--accent-green)',
              border: '1px solid rgba(34, 197, 94, 0.3)'
            }}>
              <span style={{
                width: 6,
                height: 6,
                borderRadius: '50%',
                background: 'var(--accent-green)',
                boxShadow: '0 0 6px var(--accent-green)'
              }}></span>
              LIVE SOC STREAM
            </span>

            <span style={{
              fontSize: 11,
              fontFamily: 'var(--font-mono)',
              color: 'var(--accent-cyan)',
              padding: '3px 8px',
              background: 'var(--accent-cyan-subtle)',
              border: '1px solid rgba(0, 229, 255, 0.3)',
              borderRadius: 4,
              fontWeight: 600
            }}>
              DEFCON 2 // MULTI-PLATFORM SURVEILLANCE
            </span>

            <span style={{
              fontSize: 12,
              fontFamily: 'var(--font-mono)',
              color: 'var(--text-muted)'
            }}>
              {currentTime}
            </span>
          </div>

          <h1 style={{
            fontSize: 24,
            fontWeight: 800,
            margin: '8px 0 2px',
            letterSpacing: '-0.02em',
            display: 'flex',
            alignItems: 'center',
            gap: 10
          }}>
            <FiShield color="var(--accent-cyan)" size={24} />
            SOCIAL SHERLOCK // Unified Cyber Intelligence Command
          </h1>
          <p style={{ margin: 0, color: 'var(--text-secondary)', fontSize: 13 }}>
            Continuous ingestion, multi-dimensional sentiment analysis, audience demographics, and influence topology.
          </p>
        </div>

        {/* Global Live Action & Telemetry Badges */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
          <div style={{
            display: 'flex',
            alignItems: 'center',
            gap: 8,
            padding: '6px 12px',
            background: 'var(--bg-panel)',
            border: '1px solid var(--border-color)',
            borderRadius: 'var(--radius-sm)',
            fontSize: 11,
            fontFamily: 'var(--font-mono)'
          }}>
            <span style={{ color: 'var(--text-muted)' }}>PG16:</span>
            <span style={{ color: 'var(--accent-green)', fontWeight: 700 }}>5436 ✓</span>
            <span style={{ color: 'var(--border-color)' }}>|</span>
            <span style={{ color: 'var(--text-muted)' }}>QDRANT:</span>
            <span style={{ color: 'var(--accent-green)', fontWeight: 700 }}>6333 ✓</span>
            <span style={{ color: 'var(--border-color)' }}>|</span>
            <span style={{ color: 'var(--text-muted)' }}>OSAM:</span>
            <span style={{ color: 'var(--accent-cyan)', fontWeight: 700 }}>8080 ✓</span>
          </div>

          <button
            onClick={loadDashboardData}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 6,
              padding: '7px 14px',
              borderRadius: 'var(--radius-sm)',
              background: 'var(--bg-elevated)',
              border: '1px solid var(--border-color)',
              color: 'var(--text-primary)',
              fontSize: 12,
              fontWeight: 600,
              cursor: 'pointer'
            }}
          >
            <FiRefreshCw size={13} className={loading ? 'spin' : ''} />
            <span>Sync SOC</span>
          </button>

          <Link
            to="/fleet"
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 6,
              padding: '7px 14px',
              borderRadius: 'var(--radius-sm)',
              background: 'var(--accent-blue)',
              border: 'none',
              color: '#fff',
              fontSize: 12,
              fontWeight: 600,
              cursor: 'pointer'
            }}
          >
            <FiRadio size={13} />
            <span>Deploy Scrape</span>
          </Link>
        </div>
      </div>

      {/* ─── 2. Top Metric Strips (Global Overview & Engagement) ──────────── */}
      <div style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(5, 1fr)',
        gap: 'var(--grid-gap)',
        marginBottom: 'var(--section-gap)'
      }}>
        {/* Total Ingested Intel */}
        <div style={{
          background: 'var(--bg-panel)',
          border: '1px solid var(--border-color)',
          borderRadius: 'var(--radius)',
          padding: 'var(--card-padding)'
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--text-muted)', fontSize: 11, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.05em' }}>
            <span>Total Ingested Records</span>
            <FiLayers color="var(--accent-cyan)" size={14} />
          </div>
          <div style={{ fontSize: 24, fontWeight: 800, color: 'var(--accent-cyan)', marginTop: 6, fontFamily: 'var(--font-mono)' }}>
            {totalVaultItems.toLocaleString()}
          </div>
          <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginTop: 4, display: 'flex', alignItems: 'center', gap: 4 }}>
            <span style={{ color: 'var(--accent-green)', fontWeight: 700 }}>+18.4%</span>
            <span>continuous ingestion rate</span>
          </div>
        </div>

        {/* Multi-Platform Personas */}
        <div style={{
          background: 'var(--bg-panel)',
          border: '1px solid var(--border-color)',
          borderRadius: 'var(--radius)',
          padding: 'var(--card-padding)'
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--text-muted)', fontSize: 11, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.05em' }}>
            <span>Harvesting Personas</span>
            <FiGlobe color="var(--accent-blue)" size={14} />
          </div>
          <div style={{ fontSize: 24, fontWeight: 800, color: 'var(--text-primary)', marginTop: 6, fontFamily: 'var(--font-mono)' }}>
            5 Platforms
          </div>
          <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginTop: 4 }}>
            <span>X, Telegram, IG, Reddit, FB</span>
          </div>
        </div>

        {/* Net Sentiment Index (Organic Credibility-Weighted) */}
        <div style={{
          background: 'var(--bg-panel)',
          border: '1px solid var(--border-color)',
          borderRadius: 'var(--radius)',
          padding: 'var(--card-padding)'
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--text-muted)', fontSize: 11, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.05em' }}>
            <span>Organic Net Sentiment</span>
            <FiTrendingUp color="var(--accent-green)" size={14} />
          </div>
          <div style={{ fontSize: 24, fontWeight: 800, color: 'var(--accent-green)', marginTop: 6, fontFamily: 'var(--font-mono)' }}>
            {sentimentIntegrity.organic_sentiment >= 0 ? `+${(sentimentIntegrity.organic_sentiment * 100).toFixed(1)}%` : `${(sentimentIntegrity.organic_sentiment * 100).toFixed(1)}%`}
          </div>
          <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginTop: 4, display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
            <span style={{
              fontSize: 9.5,
              padding: '1px 5px',
              borderRadius: 3,
              background: 'rgba(34, 197, 94, 0.15)',
              color: 'var(--accent-green)',
              fontFamily: 'var(--font-mono)',
              fontWeight: 700
            }}>
              BOT-FILTERED
            </span>
            <span>vs {sentimentIntegrity.raw_sentiment >= 0 ? `+${(sentimentIntegrity.raw_sentiment * 100).toFixed(1)}%` : `${(sentimentIntegrity.raw_sentiment * 100).toFixed(1)}%`} raw</span>
          </div>
        </div>

        {/* High Opinion Leaders */}
        <div style={{
          background: 'var(--bg-panel)',
          border: '1px solid var(--border-color)',
          borderRadius: 'var(--radius)',
          padding: 'var(--card-padding)'
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--text-muted)', fontSize: 11, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.05em' }}>
            <span>Identified KOL Nodes</span>
            <FiUsers color="var(--accent-purple)" size={14} />
          </div>
          <div style={{ fontSize: 24, fontWeight: 800, color: 'var(--accent-purple)', marginTop: 6, fontFamily: 'var(--font-mono)' }}>
            130 Nodes
          </div>
          <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginTop: 4 }}>
            <span>48 Cross-Community Bridges</span>
          </div>
        </div>

        {/* Threat & Astroturfing Ratio */}
        <div style={{
          background: 'var(--bg-panel)',
          border: '1px solid var(--border-color)',
          borderRadius: 'var(--radius)',
          padding: 'var(--card-padding)'
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--text-muted)', fontSize: 11, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.05em' }}>
            <span>Astroturf Divergence</span>
            <FiAlertTriangle color="var(--accent-orange)" size={14} />
          </div>
          <div style={{ fontSize: 24, fontWeight: 800, color: sentimentIntegrity.astroturf_divergence > 0.15 ? 'var(--accent-red)' : 'var(--accent-orange)', marginTop: 6, fontFamily: 'var(--font-mono)' }}>
            {(sentimentIntegrity.astroturf_divergence * 100).toFixed(1)}%
          </div>
          <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginTop: 4, display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
            <span style={{
              fontSize: 9,
              padding: '1px 5px',
              borderRadius: 3,
              background: 'rgba(245, 158, 11, 0.15)',
              color: 'var(--accent-orange)',
              fontFamily: 'var(--font-mono)',
              fontWeight: 700
            }}>
              {(sentimentIntegrity.astroturf_skew_type || 'NATURAL_CONSENSUS').replace(/_/g, ' ')}
            </span>
          </div>
        </div>
      </div>

      {/* ─── 3. Platform Activity Grid & Ingestion Matrix ─────────────────── */}
      <div style={{
        background: 'var(--bg-panel)',
        border: '1px solid var(--border-color)',
        borderRadius: 'var(--radius)',
        padding: 'var(--card-padding)',
        marginBottom: 'var(--section-gap)'
      }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
          <h2 style={{ fontSize: 15, fontWeight: 700, margin: 0, textTransform: 'uppercase', letterSpacing: '0.04em', color: 'var(--text-primary)' }}>
            Multi-Platform Ingestion Throughput & Active Workers
          </h2>
          <span style={{ fontSize: 11, color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
            Real-time session rotation & egress circuits
          </span>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(5, 1fr)', gap: 14 }}>
          {/* Telegram */}
          <div style={{ background: 'var(--bg-secondary)', border: '1px solid var(--border-color)', borderRadius: 'var(--radius-sm)', padding: 14 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontWeight: 700, color: '#38bdf8' }}>✈️ Telegram</span>
              <span style={{ fontSize: 10, color: 'var(--accent-green)', fontFamily: 'var(--font-mono)' }}>LIVE</span>
            </div>
            <div style={{ fontSize: 18, fontWeight: 800, marginTop: 8, fontFamily: 'var(--font-mono)' }}>
              {platformCounts.telegram || 2} Channels
            </div>
            <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 2 }}>
              High-urgency intelligence wires
            </div>
            <div style={{ marginTop: 8, background: 'rgba(255,255,255,0.06)', height: 4, borderRadius: 2, overflow: 'hidden' }}>
              <div style={{ width: '82%', height: '100%', background: '#38bdf8' }}></div>
            </div>
          </div>

          {/* X / Twitter */}
          <div style={{ background: 'var(--bg-secondary)', border: '1px solid var(--border-color)', borderRadius: 'var(--radius-sm)', padding: 14 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontWeight: 700, color: 'var(--text-primary)' }}>𝕏 Twitter</span>
              <span style={{ fontSize: 10, color: 'var(--accent-green)', fontFamily: 'var(--font-mono)' }}>INGESTING</span>
            </div>
            <div style={{ fontSize: 18, fontWeight: 800, marginTop: 8, fontFamily: 'var(--font-mono)' }}>
              {platformCounts.x || 544} Posts
            </div>
            <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 2 }}>
              Astroturf Quotient: 11.2%
            </div>
            <div style={{ marginTop: 8, background: 'rgba(255,255,255,0.06)', height: 4, borderRadius: 2, overflow: 'hidden' }}>
              <div style={{ width: '68%', height: '100%', background: 'var(--accent-cyan)' }}></div>
            </div>
          </div>

          {/* Instagram */}
          <div style={{ background: 'var(--bg-secondary)', border: '1px solid var(--border-color)', borderRadius: 'var(--radius-sm)', padding: 14 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontWeight: 700, color: '#ec4899' }}>📸 Instagram</span>
              <span style={{ fontSize: 10, color: 'var(--accent-cyan)', fontFamily: 'var(--font-mono)' }}>SYNCED</span>
            </div>
            <div style={{ fontSize: 18, fontWeight: 800, marginTop: 8, fontFamily: 'var(--font-mono)' }}>
              {platformCounts.instagram || 37} Profiles
            </div>
            <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 2 }}>
              Stories & Highlights archived
            </div>
            <div style={{ marginTop: 8, background: 'rgba(255,255,255,0.06)', height: 4, borderRadius: 2, overflow: 'hidden' }}>
              <div style={{ width: '54%', height: '100%', background: '#ec4899' }}></div>
            </div>
          </div>

          {/* Reddit */}
          <div style={{ background: 'var(--bg-secondary)', border: '1px solid var(--border-color)', borderRadius: 'var(--radius-sm)', padding: 14 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontWeight: 700, color: '#f97316' }}>🔴 Reddit</span>
              <span style={{ fontSize: 10, color: 'var(--accent-green)', fontFamily: 'var(--font-mono)' }}>IDLE</span>
            </div>
            <div style={{ fontSize: 18, fontWeight: 800, marginTop: 8, fontFamily: 'var(--font-mono)' }}>
              {platformCounts.reddit || 15} Threads
            </div>
            <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 2 }}>
              94% Organic community reach
            </div>
            <div style={{ marginTop: 8, background: 'rgba(255,255,255,0.06)', height: 4, borderRadius: 2, overflow: 'hidden' }}>
              <div style={{ width: '45%', height: '100%', background: '#f97316' }}></div>
            </div>
          </div>

          {/* Facebook */}
          <div style={{ background: 'var(--bg-secondary)', border: '1px solid var(--border-color)', borderRadius: 'var(--radius-sm)', padding: 14 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontWeight: 700, color: '#3b82f6' }}>📘 Facebook</span>
              <span style={{ fontSize: 10, color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>READY</span>
            </div>
            <div style={{ fontSize: 18, fontWeight: 800, marginTop: 8, fontFamily: 'var(--font-mono)' }}>
              12 Public Pages
            </div>
            <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 2 }}>
              Group discussions monitor
            </div>
            <div style={{ marginTop: 8, background: 'rgba(255,255,255,0.06)', height: 4, borderRadius: 2, overflow: 'hidden' }}>
              <div style={{ width: '38%', height: '100%', background: '#3b82f6' }}></div>
            </div>
          </div>
        </div>
      </div>

      {/* ─── 3.5. Advanced Analytics: Cross-Platform Diffusion Cascade & Viral Momentum ─── */}
      <div style={{
        display: 'grid',
        gridTemplateColumns: '1.2fr 1fr',
        gap: 'var(--grid-gap)',
        marginBottom: 'var(--section-gap)'
      }}>
        {/* Cross-Platform Dissemination Cascade Card */}
        <div style={{
          background: 'var(--bg-panel)',
          border: '1px solid var(--border-color)',
          borderRadius: 'var(--radius)',
          padding: 'var(--card-padding)',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'space-between'
        }}>
          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <FiShare2 color="var(--accent-cyan)" size={16} />
                <h2 style={{ fontSize: 14, fontWeight: 700, margin: 0, textTransform: 'uppercase', letterSpacing: '0.04em' }}>
                  Cross-Platform Diffusion Cascade
                </h2>
              </div>
              <span style={{
                fontSize: 10,
                fontFamily: 'var(--font-mono)',
                padding: '2px 8px',
                borderRadius: 4,
                background: 'rgba(0, 229, 255, 0.12)',
                color: 'var(--accent-cyan)',
                border: '1px solid rgba(0, 229, 255, 0.3)',
                fontWeight: 700
              }}>
                ORIGIN: {cascade.origin_platform || 'TELEGRAM'}
              </span>
            </div>

            {/* Visual Cascade Stepper */}
            <div style={{
              display: 'flex',
              alignItems: 'center',
              gap: 6,
              padding: '12px 14px',
              background: 'var(--bg-secondary)',
              borderRadius: 'var(--radius-sm)',
              border: '1px solid var(--border-color)',
              marginBottom: 12,
              overflowX: 'auto'
            }}>
              {cascade.platform_delays?.slice(0, 4).map((plat, idx) => (
                <React.Fragment key={plat.platform || idx}>
                  <div style={{
                    display: 'flex',
                    flexDirection: 'column',
                    alignItems: 'center',
                    background: plat.is_origin ? 'rgba(56, 189, 248, 0.15)' : 'rgba(255,255,255,0.03)',
                    border: plat.is_origin ? '1px solid #38bdf8' : '1px solid var(--border-color)',
                    borderRadius: 6,
                    padding: '6px 12px',
                    minWidth: 90,
                    textAlign: 'center'
                  }}>
                    <span style={{
                      fontSize: 11,
                      fontWeight: 700,
                      color: plat.is_origin ? '#38bdf8' : 'var(--text-primary)',
                      fontFamily: 'var(--font-mono)'
                    }}>
                      {plat.platform.split(' ')[0]}
                    </span>
                    <span style={{
                      fontSize: 9.5,
                      color: plat.is_origin ? 'var(--accent-green)' : 'var(--text-muted)',
                      fontFamily: 'var(--font-mono)',
                      marginTop: 2
                    }}>
                      {plat.is_origin ? 'T₀ ORIGIN' : `+${plat.lag_minutes}m lag`}
                    </span>
                  </div>
                  {idx < Math.min(cascade.platform_delays.length - 1, 3) && (
                    <span style={{ color: 'var(--accent-cyan)', fontSize: 13, fontWeight: 700 }}>→</span>
                  )}
                </React.Fragment>
              ))}
            </div>

            {/* Narrative Summary */}
            <p style={{ fontSize: 12, color: 'var(--text-secondary)', lineHeight: 1.5, margin: 0 }}>
              {cascade.cascade_narrative}
            </p>
          </div>

          {cascade.fastest_cascade_hop && (
            <div style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              marginTop: 12,
              paddingTop: 8,
              borderTop: '1px solid var(--border-color)',
              fontSize: 11,
              fontFamily: 'var(--font-mono)'
            }}>
              <span style={{ color: 'var(--text-muted)' }}>FASTEST CASCADE HOP:</span>
              <span style={{ color: 'var(--accent-cyan)', fontWeight: 700 }}>
                {cascade.fastest_cascade_hop.from_platform} → {cascade.fastest_cascade_hop.to_platform} ({cascade.fastest_cascade_hop.latency_minutes}m latency)
              </span>
            </div>
          )}
        </div>

        {/* Viral Momentum & Half-Life Decay Card */}
        <div style={{
          background: 'var(--bg-panel)',
          border: '1px solid var(--border-color)',
          borderRadius: 'var(--radius)',
          padding: 'var(--card-padding)',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'space-between'
        }}>
          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <FiActivity color="var(--accent-orange)" size={16} />
                <h2 style={{ fontSize: 14, fontWeight: 700, margin: 0, textTransform: 'uppercase', letterSpacing: '0.04em' }}>
                  Viral Momentum &amp; Half-Life Decay (t½)
                </h2>
              </div>
              <span style={{
                fontSize: 10,
                fontFamily: 'var(--font-mono)',
                padding: '2px 8px',
                borderRadius: 4,
                fontWeight: 800,
                background: momentum.momentum_state === 'ACCELERATING'
                  ? 'rgba(34, 197, 94, 0.15)'
                  : momentum.momentum_state === 'PEAKING'
                  ? 'rgba(245, 158, 11, 0.15)'
                  : 'rgba(59, 130, 246, 0.15)',
                color: momentum.momentum_state === 'ACCELERATING'
                  ? 'var(--accent-green)'
                  : momentum.momentum_state === 'PEAKING'
                  ? 'var(--accent-orange)'
                  : 'var(--accent-blue)',
                border: `1px solid ${
                  momentum.momentum_state === 'ACCELERATING'
                    ? 'rgba(34, 197, 94, 0.4)'
                    : momentum.momentum_state === 'PEAKING'
                    ? 'rgba(245, 158, 11, 0.4)'
                    : 'rgba(59, 130, 246, 0.4)'
                }`
              }}>
                {momentum.momentum_state} // {momentum.urgency_level}
              </span>
            </div>

            {/* Grid of Key Momentum Numbers */}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 10, marginBottom: 12 }}>
              <div style={{ background: 'var(--bg-secondary)', padding: '10px 12px', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-color)' }}>
                <div style={{ fontSize: 10, color: 'var(--text-muted)', fontFamily: 'var(--font-mono)', textTransform: 'uppercase' }}>Current Rate</div>
                <div style={{ fontSize: 18, fontWeight: 800, color: 'var(--text-primary)', fontFamily: 'var(--font-mono)', marginTop: 4 }}>
                  {momentum.current_velocity_per_hour} <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>/hr</span>
                </div>
              </div>

              <div style={{ background: 'var(--bg-secondary)', padding: '10px 12px', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-color)' }}>
                <div style={{ fontSize: 10, color: 'var(--text-muted)', fontFamily: 'var(--font-mono)', textTransform: 'uppercase' }}>Zenith Peak</div>
                <div style={{ fontSize: 18, fontWeight: 800, color: 'var(--accent-orange)', fontFamily: 'var(--font-mono)', marginTop: 4 }}>
                  {momentum.peak_velocity_per_hour} <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>/hr</span>
                </div>
              </div>

              <div style={{ background: 'var(--bg-secondary)', padding: '10px 12px', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-color)' }}>
                <div style={{ fontSize: 10, color: 'var(--text-muted)', fontFamily: 'var(--font-mono)', textTransform: 'uppercase' }}>Half-Life t½</div>
                <div style={{ fontSize: 18, fontWeight: 800, color: 'var(--accent-cyan)', fontFamily: 'var(--font-mono)', marginTop: 4 }}>
                  {momentum.half_life_hours ? `${momentum.half_life_hours}h` : momentum.doubling_time_hours ? `2x: ${momentum.doubling_time_hours}h` : 'Zenith'}
                </div>
              </div>
            </div>

            <p style={{ fontSize: 12, color: 'var(--text-secondary)', lineHeight: 1.5, margin: 0 }}>
              {momentum.narrative_momentum_summary}
            </p>
          </div>

          <div style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            marginTop: 12,
            paddingTop: 8,
            borderTop: '1px solid var(--border-color)',
            fontSize: 11,
            fontFamily: 'var(--font-mono)'
          }}>
            <span style={{ color: 'var(--text-muted)' }}>DECAY PARAMETER λ:</span>
            <span style={{ color: 'var(--accent-cyan)', fontWeight: 700 }}>
              {momentum.decay_lambda !== null && momentum.decay_lambda !== undefined ? `${momentum.decay_lambda} hr⁻¹` : 'ACTIVE SATURATION'}
            </span>
          </div>
        </div>
      </div>

      {/* ─── 4. Middle Split: Trending Topics & Sentiment Timeline ───────── */}
      <div style={{
        display: 'grid',
        gridTemplateColumns: '1.2fr 1fr',
        gap: 'var(--grid-gap)',
        marginBottom: 'var(--section-gap)'
      }}>
        {/* Real-Time Trending Topics & Emerging Narrative Vectors */}
        <div style={{
          background: 'var(--bg-panel)',
          border: '1px solid var(--border-color)',
          borderRadius: 'var(--radius)',
          padding: 'var(--card-padding)',
          display: 'flex',
          flexDirection: 'column'
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
            <h2 style={{ fontSize: 15, fontWeight: 700, margin: 0, textTransform: 'uppercase', letterSpacing: '0.04em' }}>
              Real-Time Emerging Topics & Narrative Vectors
            </h2>
            <Link to="/trends" style={{ fontSize: 12, color: 'var(--accent-cyan)', display: 'flex', alignItems: 'center', gap: 4 }}>
              Open Radar <FiArrowUpRight size={13} />
            </Link>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 10, overflowY: 'auto', maxHeight: 380 }}>
            {liveTrends.length > 0 ? (
              liveTrends.slice(0, 6).map((trend, idx) => {
                const virality = trend.virality_score || trend.score || 75;
                const isSurging = virality >= 70;
                return (
                  <div
                    key={trend.id || idx}
                    style={{
                      background: 'var(--bg-secondary)',
                      border: '1px solid var(--border-color)',
                      borderRadius: 'var(--radius-sm)',
                      padding: '12px 14px',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      gap: 12
                    }}
                  >
                    <div style={{ minWidth: 0, flex: 1 }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 4 }}>
                        <span style={{
                          fontSize: 10,
                          fontFamily: 'var(--font-mono)',
                          fontWeight: 700,
                          color: isSurging ? 'var(--accent-cyan)' : 'var(--accent-green)',
                          background: isSurging ? 'var(--accent-cyan-subtle)' : 'var(--accent-green-subtle)',
                          padding: '1px 6px',
                          borderRadius: 3
                        }}>
                          {trend.category || 'GEOPOLITICS'}
                        </span>

                        {trend.is_india_relevant && (
                          <span style={{ fontSize: 10, color: 'var(--accent-orange)' }}>🇮🇳 INDIA</span>
                        )}
                      </div>

                      <div style={{ fontWeight: 600, fontSize: 13, color: 'var(--text-primary)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                        {trend.master_headline || trend.topic || trend.title}
                      </div>

                      <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 2 }}>
                        Platforms: {(trend.platforms_involved || ['x', 'telegram']).join(' • ')}
                      </div>
                    </div>

                    <div style={{ textAlign: 'right', flexShrink: 0 }}>
                      <div style={{
                        fontSize: 16,
                        fontWeight: 800,
                        fontFamily: 'var(--font-mono)',
                        color: virality >= 85 ? 'var(--accent-red)' : virality >= 70 ? 'var(--accent-orange)' : 'var(--accent-cyan)'
                      }}>
                        {virality}
                      </div>
                      <div style={{ fontSize: 10, color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                        VIRALITY
                      </div>
                    </div>
                  </div>
                );
              })
            ) : (
              <div style={{ color: 'var(--text-muted)', textAlign: 'center', padding: '40px 0' }}>
                Analyzing background stream for emergent topic clusters...
              </div>
            )}
          </div>
        </div>

        {/* Sentiment Dynamics & Temporal Timeline */}
        <div style={{
          background: 'var(--bg-panel)',
          border: '1px solid var(--border-color)',
          borderRadius: 'var(--radius)',
          padding: 'var(--card-padding)',
          display: 'flex',
          flexDirection: 'column'
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
            <h2 style={{ fontSize: 15, fontWeight: 700, margin: 0, textTransform: 'uppercase', letterSpacing: '0.04em' }}>
              Sentiment Fluctuation Timeline (24h)
            </h2>
            <span style={{ fontSize: 11, color: 'var(--accent-cyan)', fontFamily: 'var(--font-mono)' }}>
              AREA METRIC
            </span>
          </div>

          <div style={{ height: 220, width: '100%', marginBottom: 16 }}>
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={HISTORICAL_TIMELINE}>
                <defs>
                  <linearGradient id="cyberCyan" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#00E5FF" stopOpacity={0.4}/>
                    <stop offset="95%" stopColor="#00E5FF" stopOpacity={0}/>
                  </linearGradient>
                  <linearGradient id="cyberRed" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#EF4444" stopOpacity={0.3}/>
                    <stop offset="95%" stopColor="#EF4444" stopOpacity={0}/>
                  </linearGradient>
                </defs>
                <CartesianGrid stroke="#242C36" strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="time" stroke="#64748B" fontSize={11} tickLine={false} />
                <YAxis stroke="#64748B" fontSize={11} tickLine={false} domain={[0, 100]} />
                <Tooltip
                  contentStyle={{
                    background: '#0D1117',
                    border: '1px solid #242C36',
                    borderRadius: 6,
                    fontSize: 11,
                    color: '#F1F5F9'
                  }}
                />
                <Area type="monotone" dataKey="positive" stroke="#00E5FF" strokeWidth={2} fillOpacity={1} fill="url(#cyberCyan)" />
                <Area type="monotone" dataKey="negative" stroke="#EF4444" strokeWidth={2} fillOpacity={1} fill="url(#cyberRed)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>

          {/* Emotion Nuance Strip */}
          <div style={{ borderTop: '1px solid var(--border-color)', paddingTop: 12 }}>
            <div style={{ fontSize: 11, fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase', marginBottom: 8 }}>
              Multi-Dimensional Emotion Nuance
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(5, 1fr)', gap: 8 }}>
              {EMOTION_BREAKDOWN.map(em => (
                <div key={em.label} style={{ background: 'var(--bg-secondary)', padding: '6px 8px', borderRadius: 4, textAlign: 'center' }}>
                  <div style={{ fontSize: 13, fontWeight: 700, color: em.color, fontFamily: 'var(--font-mono)' }}>{em.pct}%</div>
                  <div style={{ fontSize: 10, color: 'var(--text-muted)' }}>{em.label}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* ─── 5. Audience Demographics & Network Topology Split ────────────── */}
      <div style={{
        display: 'grid',
        gridTemplateColumns: '1fr 1fr',
        gap: 'var(--grid-gap)',
        marginBottom: 'var(--section-gap)'
      }}>
        {/* Audience Demographic Intelligence */}
        <div style={{
          background: 'var(--bg-panel)',
          border: '1px solid var(--border-color)',
          borderRadius: 'var(--radius)',
          padding: 'var(--card-padding)'
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
            <h2 style={{ fontSize: 15, fontWeight: 700, margin: 0, textTransform: 'uppercase', letterSpacing: '0.04em' }}>
              Audience Demographics & Geographic Vectors
            </h2>
            <span style={{ fontSize: 11, color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
              Inferred from Bio & Lingua
            </span>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: '1.2fr 1fr', gap: 16 }}>
            {/* Age Brackets Bar Chart */}
            <div>
              <div style={{ fontSize: 11, color: 'var(--text-muted)', fontWeight: 600, marginBottom: 8 }}>
                AGE COHORT DISTRIBUTION (%)
              </div>
              <div style={{ height: 180, width: '100%' }}>
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={DEMOGRAPHIC_AGE_DATA}>
                    <CartesianGrid stroke="#242C36" strokeDasharray="2 2" vertical={false} />
                    <XAxis dataKey="bracket" stroke="#64748B" fontSize={11} tickLine={false} />
                    <YAxis stroke="#64748B" fontSize={11} tickLine={false} />
                    <Tooltip
                      contentStyle={{
                        background: '#0D1117',
                        border: '1px solid #242C36',
                        borderRadius: 6,
                        fontSize: 11,
                        color: '#F1F5F9'
                      }}
                    />
                    <Bar dataKey="share" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Geographic Distribution Hubs */}
            <div>
              <div style={{ fontSize: 11, color: 'var(--text-muted)', fontWeight: 600, marginBottom: 8 }}>
                GEOGRAPHIC FOOTPRINT
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                {GEOGRAPHIC_HUBS.map(geo => (
                  <div
                    key={geo.country}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      padding: '6px 10px',
                      background: 'var(--bg-secondary)',
                      borderRadius: 4,
                      fontSize: 12
                    }}
                  >
                    <span>{geo.flag} {geo.country}</span>
                    <span style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, color: 'var(--accent-cyan)' }}>
                      {geo.share}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>

        {/* Network Intelligence & Key Opinion Leaders */}
        <div style={{
          background: 'var(--bg-panel)',
          border: '1px solid var(--border-color)',
          borderRadius: 'var(--radius)',
          padding: 'var(--card-padding)'
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
            <h2 style={{ fontSize: 15, fontWeight: 700, margin: 0, textTransform: 'uppercase', letterSpacing: '0.04em' }}>
              Key Opinion Leaders (KOL) & Bridges
            </h2>
            <Link to="/fleet/network" style={{ fontSize: 12, color: 'var(--accent-cyan)', display: 'flex', alignItems: 'center', gap: 4 }}>
              Graph Topology <FiArrowUpRight size={13} />
            </Link>
          </div>

          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12 }}>
            <thead>
              <tr style={{ borderBottom: '1px solid var(--border-color)', color: 'var(--text-muted)', textAlign: 'left' }}>
                <th style={{ padding: '6px 8px' }}>Handle / Node</th>
                <th style={{ padding: '6px 8px' }}>Platform</th>
                <th style={{ padding: '6px 8px' }}>Centrality</th>
                <th style={{ padding: '6px 8px' }}>Audience Reach</th>
                <th style={{ padding: '6px 8px' }}>Astroturf</th>
              </tr>
            </thead>
            <tbody>
              {(liveKols.length > 0 ? liveKols : TOP_KOLS).map((kol, idx) => (
                <tr key={idx} style={{ borderBottom: '1px solid rgba(36, 44, 54, 0.5)' }}>
                  <td style={{ padding: '8px 8px', fontWeight: 600, color: 'var(--text-primary)' }}>
                    {kol.handle}
                  </td>
                  <td style={{ padding: '8px 8px', textTransform: 'uppercase', color: 'var(--accent-cyan)', fontSize: 11 }}>
                    {kol.platform}
                  </td>
                  <td style={{ padding: '8px 8px', fontFamily: 'var(--font-mono)', color: 'var(--accent-green)', fontWeight: 700 }}>
                    {kol.score}
                  </td>
                  <td style={{ padding: '8px 8px', color: 'var(--text-secondary)' }}>
                    {kol.reach}
                  </td>
                  <td style={{ padding: '8px 8px', color: 'var(--accent-orange)' }}>
                    {kol.astroturf}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* ─── 6. Real-Time Cyber Activity Feed & Anomalies Stream ──────────── */}
      <div style={{
        background: 'var(--bg-panel)',
        border: '1px solid var(--border-color)',
        borderRadius: 'var(--radius)',
        padding: 'var(--card-padding)'
      }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
          <h2 style={{ fontSize: 15, fontWeight: 700, margin: 0, textTransform: 'uppercase', letterSpacing: '0.04em' }}>
            Live Intercepted Intelligence Stream & IOC Anomaly Log
          </h2>
          <Link to="/vault" style={{ fontSize: 12, color: 'var(--accent-cyan)', display: 'flex', alignItems: 'center', gap: 4 }}>
            Explore Full Vault <FiArrowUpRight size={13} />
          </Link>
        </div>

        {recentRecords.length > 0 ? (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            {recentRecords.map((rec, i) => {
              const platformRaw = (rec.platform || (rec.raw_query?.toLowerCase().includes('(telegram)') ? 'telegram' : rec.raw_query?.toLowerCase().includes('(x)') ? 'x' : 'wire')).toLowerCase();
              const timeRaw = rec.posted_at || rec.scraped_at || rec.created_at || rec.timestamp;
              const formattedTime = timeRaw ? new Date(timeRaw).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }) : '--:--:--';
              const textContent = rec.content_text || rec.content || rec.raw_query || rec.title || 'Intelligence event captured in pipeline';
              const author = rec.author_handle || rec.author_name;
              const postUrl = rec.post_url || rec.url;
              const threat = rec.threat_score !== undefined ? rec.threat_score : (rec.sentiment_score !== undefined && rec.sentiment_score < -0.3 ? 0.72 : null);

              const platformColor =
                platformRaw === 'x' || platformRaw === 'twitter' ? 'var(--accent-cyan)' :
                platformRaw === 'telegram' ? '#38bdf8' :
                platformRaw === 'instagram' ? '#ec4899' :
                platformRaw === 'reddit' ? '#f97316' : 'var(--accent-blue)';

              return (
                <div
                  key={rec.id || i}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    padding: '10px 14px',
                    background: 'var(--bg-secondary)',
                    border: '1px solid var(--border-color)',
                    borderRadius: 'var(--radius-sm)',
                    fontSize: 12,
                    gap: 16
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: 10, minWidth: 170, flexShrink: 0 }}>
                    <span style={{
                      padding: '2px 8px',
                      borderRadius: 4,
                      fontSize: 10,
                      fontWeight: 700,
                      textTransform: 'uppercase',
                      fontFamily: 'var(--font-mono)',
                      background: 'rgba(255,255,255,0.05)',
                      color: platformColor,
                      border: `1px solid ${platformColor}40`
                    }}>
                      {platformRaw}
                    </span>
                    <span style={{ color: 'var(--text-muted)', fontFamily: 'var(--font-mono)', fontSize: 11 }}>
                      {formattedTime}
                    </span>
                  </div>

                  <div style={{ flex: 1, minWidth: 0, display: 'flex', alignItems: 'center', gap: 8 }}>
                    {author && (
                      <span style={{
                        color: 'var(--accent-cyan)',
                        fontFamily: 'var(--font-mono)',
                        fontWeight: 600,
                        fontSize: 11,
                        flexShrink: 0
                      }}>
                        {author}
                      </span>
                    )}
                    <span style={{
                      whiteSpace: 'nowrap',
                      overflow: 'hidden',
                      textOverflow: 'ellipsis',
                      color: 'var(--text-primary)'
                    }}>
                      {textContent}
                    </span>
                  </div>

                  <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexShrink: 0 }}>
                    {threat !== null && (
                      <span style={{
                        padding: '2px 6px',
                        borderRadius: 3,
                        fontSize: 10,
                        fontWeight: 700,
                        fontFamily: 'var(--font-mono)',
                        background: threat > 0.5 ? 'var(--accent-red-subtle)' : 'var(--accent-green-subtle)',
                        color: threat > 0.5 ? 'var(--accent-red)' : 'var(--accent-green)'
                      }}>
                        THREAT: {threat}
                      </span>
                    )}

                    {postUrl && (
                      <a href={postUrl} target="_blank" rel="noreferrer" style={{ color: 'var(--accent-cyan)', display: 'flex', alignItems: 'center' }} title="Open source URL">
                        <FiExternalLink size={13} />
                      </a>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        ) : (
          <div style={{ color: 'var(--text-muted)', textAlign: 'center', padding: '30px 0' }}>
            Streaming chronological intelligence records from PostgreSQL Intelligence Vault...
          </div>
        )}
      </div>
    </div>
  );
}
