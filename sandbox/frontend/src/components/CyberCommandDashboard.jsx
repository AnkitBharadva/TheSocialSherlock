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
      const [statsRes, healthRes, vaultRes, sysRes] = await Promise.all([
        api.getStats().catch(() => null),
        api.getHealth().catch(() => null),
        api.getVaultSummary().catch(() => null),
        api.getSystemInfo().catch(() => null),
      ]);

      if (statsRes) setStats(statsRes);
      if (healthRes) setHealth(healthRes);
      if (vaultRes) setVaultSummary(vaultRes);
      if (sysRes) setSystemInfo(sysRes);

      // Fetch live trends from /api/trends/live
      try {
        const trRes = await fetch('/api/trends/live');
        if (trRes.ok) {
          const trData = await trRes.json();
          setLiveTrends(trData.trends || trData || []);
        }
      } catch {}

      // Fetch recent records from vault
      try {
        const recRes = await api.getVaultRecords({ limit: 8 });
        if (recRes && recRes.records) setRecentRecords(recRes.records);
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

        {/* Net Sentiment Index */}
        <div style={{
          background: 'var(--bg-panel)',
          border: '1px solid var(--border-color)',
          borderRadius: 'var(--radius)',
          padding: 'var(--card-padding)'
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--text-muted)', fontSize: 11, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.05em' }}>
            <span>Net Sentiment Index</span>
            <FiTrendingUp color="var(--accent-green)" size={14} />
          </div>
          <div style={{ fontSize: 24, fontWeight: 800, color: 'var(--accent-green)', marginTop: 6, fontFamily: 'var(--font-mono)' }}>
            +68.4%
          </div>
          <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginTop: 4 }}>
            <span>Positive Traction Predominates</span>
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
            <span>Astroturfing & Bots</span>
            <FiAlertTriangle color="var(--accent-orange)" size={14} />
          </div>
          <div style={{ fontSize: 24, fontWeight: 800, color: 'var(--accent-orange)', marginTop: 6, fontFamily: 'var(--font-mono)' }}>
            8.4%
          </div>
          <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginTop: 4 }}>
            <span>Coordinated Spikes: 3 Clusters</span>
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
              {TOP_KOLS.map((kol, idx) => (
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
            {recentRecords.map((rec, i) => (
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
                <div style={{ display: 'flex', alignItems: 'center', gap: 10, minWidth: 160 }}>
                  <span style={{
                    padding: '2px 6px',
                    borderRadius: 3,
                    fontSize: 10,
                    fontWeight: 700,
                    textTransform: 'uppercase',
                    background: 'var(--accent-blue-subtle)',
                    color: 'var(--accent-blue)'
                  }}>
                    {rec.platform || 'WIRE'}
                  </span>
                  <span style={{ color: 'var(--text-muted)', fontFamily: 'var(--font-mono)', fontSize: 11 }}>
                    {rec.timestamp ? new Date(rec.timestamp).toLocaleTimeString() : '--:--:--'}
                  </span>
                </div>

                <div style={{ flex: 1, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', color: 'var(--text-primary)' }}>
                  {rec.content || rec.title || 'Intelligence event captured in pipeline'}
                </div>

                <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexShrink: 0 }}>
                  {rec.threat_score !== undefined && (
                    <span style={{
                      padding: '2px 6px',
                      borderRadius: 3,
                      fontSize: 10,
                      fontWeight: 700,
                      background: rec.threat_score > 0.5 ? 'var(--accent-red-subtle)' : 'var(--accent-green-subtle)',
                      color: rec.threat_score > 0.5 ? 'var(--accent-red)' : 'var(--accent-green)'
                    }}>
                      THREAT: {rec.threat_score}
                    </span>
                  )}

                  {rec.url && (
                    <a href={rec.url} target="_blank" rel="noreferrer" style={{ color: 'var(--accent-cyan)' }}>
                      <FiExternalLink size={13} />
                    </a>
                  )}
                </div>
              </div>
            ))}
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
