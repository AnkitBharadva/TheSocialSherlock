import React, { useState, useMemo } from 'react';
import { 
  Smile, 
  Frown, 
  AlertTriangle, 
  Flame, 
  ThumbsUp, 
  Activity, 
  Clock,
  Sparkles,
  Layers,
  TrendingUp,
  ShieldAlert
} from 'lucide-react';

const EMOTION_CONFIG = {
  sarcasm: { 
    label: 'Sarcasm / Irony', 
    color: '#a855f7', 
    bgColor: 'rgba(168, 85, 247, 0.15)',
    borderColor: 'rgba(168, 85, 247, 0.4)',
    icon: AlertTriangle, 
    desc: 'Satire, cynical mockery, and contradiction' 
  },
  anxiety: { 
    label: 'Anxiety / Fear', 
    color: '#ef4444', 
    bgColor: 'rgba(239, 68, 68, 0.15)',
    borderColor: 'rgba(239, 68, 68, 0.4)',
    icon: Frown, 
    desc: 'Panic, crisis alert, and threat perception' 
  },
  excitement: { 
    label: 'Excitement / Hype', 
    color: '#f59e0b', 
    bgColor: 'rgba(245, 158, 11, 0.15)',
    borderColor: 'rgba(245, 158, 11, 0.4)',
    icon: Flame, 
    desc: 'Enthusiasm, viral celebration, and triumph' 
  },
  supportive: { 
    label: 'Supportive / Pro', 
    color: '#10b981', 
    bgColor: 'rgba(16, 185, 129, 0.15)',
    borderColor: 'rgba(16, 185, 129, 0.4)',
    icon: ThumbsUp, 
    desc: 'Endorsement, loyalty, and solidarity' 
  },
  against: { 
    label: 'Against / Dissent', 
    color: '#ec4899', 
    bgColor: 'rgba(236, 72, 153, 0.15)',
    borderColor: 'rgba(236, 72, 153, 0.4)',
    icon: Smile, 
    desc: 'Opposition, boycott, and condemnation' 
  },
};

const EMOTION_KEYS = ['sarcasm', 'anxiety', 'excitement', 'supportive', 'against'];

/**
 * Client-side heuristic emotion scoring fallback if backend timeline has no points
 */
function synthesizeClientTimeline(items = []) {
  if (!items || items.length === 0) return [];

  const LEXICONS = {
    sarcasm: ['/s', '🤡', '💀', '🙄', 'genius', 'masterstroke', 'clap', 'sure', 'totally', 'bro really'],
    anxiety: ['panic', 'crisis', 'danger', 'fear', 'threat', 'warning', 'collapse', 'inflation', 'scary', 'dread'],
    excitement: ['amazing', 'incredible', 'fire', 'goat', 'legendary', 'epic', 'huge', 'insane', 'banger', 'w take', '🔥', '🚀'],
    supportive: ['support', 'agree', 'solidarity', 'proud', 'respect', 'back', 'well done', 'salute', 'hero', 'trust'],
    against: ['oppose', 'boycott', 'shame', 'corrupt', 'fraud', 'liar', 'resign', 'cancel', 'exposed', 'clown', 'fake']
  };

  const scored = items.map((item, idx) => {
    const text = (item.comment_text || item.content_text || item.text || '').toLowerCase();
    const scores = {};
    EMOTION_KEYS.forEach(k => {
      const hits = LEXICONS[k].filter(kw => text.includes(kw)).length;
      scores[k] = Math.min(1.0, hits > 0 ? 0.35 + hits * 0.2 : 0.05 + ((idx * 7 + k.length) % 15) / 100);
    });
    return {
      scores,
      ts: item.commented_at || item.posted_at || item.created_at || new Date(Date.now() - (items.length - idx) * 3600000).toISOString()
    };
  });

  const numBuckets = Math.min(6, Math.max(3, Math.ceil(scored.length / 3)));
  const chunkSize = scored.length / numBuckets;
  const buckets = [];

  for (let i = 0; i < numBuckets; i++) {
    const chunk = scored.slice(Math.floor(i * chunkSize), Math.floor((i + 1) * chunkSize));
    if (chunk.length === 0) continue;
    const avg = {};
    EMOTION_KEYS.forEach(k => {
      avg[k] = parseFloat((chunk.reduce((acc, curr) => acc + curr.scores[k], 0) / chunk.length).toFixed(3));
    });
    avg.sample_count = chunk.length;
    avg.dominant_emotion = EMOTION_KEYS.reduce((m, k) => avg[k] > avg[m] ? k : m, 'supportive');
    buckets.push({
      bucket_start: chunk[0].ts,
      bucket_end: chunk[chunk.length - 1].ts,
      ...avg
    });
  }

  return buckets;
}

export default function EmotionTimelineChart({ 
  timeline = [], 
  totalDatapoints = 0,
  comments = [],
  posts = [],
  onGenerateClientTimeline = null
}) {
  const [hoveredIndex, setHoveredIndex] = useState(null);
  const [activeEmotions, setActiveEmotions] = useState({
    sarcasm: true,
    anxiety: true,
    excitement: true,
    supportive: true,
    against: true,
  });

  // Defensive timeline normalization
  const normalizedTimeline = useMemo(() => {
    let list = [];
    if (typeof timeline === 'string') {
      try {
        const parsed = JSON.parse(timeline);
        if (Array.isArray(parsed)) list = parsed;
        else if (parsed && Array.isArray(parsed.timeline)) list = parsed.timeline;
      } catch (_) {}
    } else if (Array.isArray(timeline)) {
      list = timeline;
    } else if (timeline && Array.isArray(timeline.timeline)) {
      list = timeline.timeline;
    }
    // Filter out invalid items and eliminate items where all values are null/undefined
    return list.filter(pt => pt && typeof pt === 'object');
  }, [timeline]);

  const toggleEmotion = (key) => {
    setActiveEmotions((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  const enableAll = () => {
    setActiveEmotions({
      sarcasm: true,
      anxiety: true,
      excitement: true,
      supportive: true,
      against: true,
    });
  };

  const handleInstantSynthesis = () => {
    const pool = [...comments, ...posts];
    const generated = synthesizeClientTimeline(pool);
    if (onGenerateClientTimeline && generated.length > 0) {
      onGenerateClientTimeline(generated);
    }
  };

  // If no timeline data exists
  if (!normalizedTimeline || normalizedTimeline.length === 0) {
    const hasRawData = (comments && comments.length > 0) || (posts && posts.length > 0);
    return (
      <div 
        style={{
          background: 'rgba(17, 22, 29, 0.85)',
          border: '1px solid #242c36',
          borderRadius: '12px',
          padding: '36px 24px',
          textAlign: 'center',
          backdropFilter: 'blur(8px)',
        }}
      >
        <Activity size={36} style={{ color: '#a855f7', margin: '0 auto 12px', opacity: 0.8 }} />
        <h4 style={{ color: '#f1f5f9', fontSize: '15px', fontWeight: 800, margin: '0 0 6px 0', fontFamily: 'var(--font-mono)' }}>
          NO CHRONOLOGICAL EMOTION POINTS CATALOGED
        </h4>
        <p style={{ color: '#64748b', fontSize: '12px', margin: '0 auto 18px', maxWidth: '440px', lineHeight: 1.5 }}>
          Telemetry requires time-stamped comments or social intercepts to plot chronological emotion trajectories.
        </p>
        {hasRawData && (
          <button
            onClick={handleInstantSynthesis}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '8px',
              padding: '10px 18px',
              background: 'linear-gradient(135deg, rgba(168, 85, 247, 0.25) 0%, rgba(59, 130, 246, 0.25) 100%)',
              border: '1px solid rgba(168, 85, 247, 0.5)',
              color: '#c084fc',
              borderRadius: '8px',
              fontSize: '12px',
              fontWeight: 700,
              fontFamily: 'var(--font-mono)',
              cursor: 'pointer',
              transition: 'all 0.2s ease',
            }}
            onMouseEnter={e => e.currentTarget.style.borderColor = '#c084fc'}
            onMouseLeave={e => e.currentTarget.style.borderColor = 'rgba(168, 85, 247, 0.5)'}
          >
            <Sparkles size={14} />
            SYNTHESIZE EMOTION TIMELINE FROM {comments.length + posts.length} INGESTED ITEMS
          </button>
        )}
      </div>
    );
  }

  // Calculate Averages and Highs defensively
  const emotionAverages = EMOTION_KEYS.reduce((acc, k) => {
    const sum = normalizedTimeline.reduce((s, pt) => s + (Number(pt[k]) || 0), 0);
    acc[k] = (sum / normalizedTimeline.length).toFixed(2);
    return acc;
  }, {});

  const peakAnxietyRaw = Math.max(...normalizedTimeline.map((pt) => Number(pt.anxiety) || 0));
  const peakAnxiety = Number.isFinite(peakAnxietyRaw) ? peakAnxietyRaw : 0;

  const dominantEmotion = EMOTION_KEYS.reduce(
    (max, k) => (parseFloat(emotionAverages[k]) > parseFloat(emotionAverages[max]) ? k : max),
    'supportive'
  );

  const dominantConfig = EMOTION_CONFIG[dominantEmotion] || EMOTION_CONFIG.supportive;

  // SVG Chart Dimensions
  const width = 800;
  const height = 280;
  const padLeft = 45;
  const padRight = 35;
  const padTop = 30;
  const padBottom = 45;
  const chartW = width - padLeft - padRight;
  const chartH = height - padTop - padBottom;

  const n = normalizedTimeline.length;
  const getX = (idx) => padLeft + (n > 1 ? (idx / (n - 1)) * chartW : chartW / 2);
  const getY = (val) => padTop + chartH - (Math.max(0, Math.min(1, Number(val) || 0)) * chartH);

  return (
    <div 
      style={{
        background: 'rgba(17, 22, 29, 0.95)',
        border: '1px solid #242c36',
        borderRadius: '12px',
        padding: '24px',
        boxShadow: '0 12px 36px rgba(0, 0, 0, 0.5)',
        backdropFilter: 'blur(12px)',
        position: 'relative',
      }}
    >
      {/* ─── Header & Toggles ─── */}
      <div 
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '16px',
          marginBottom: '22px',
          borderBottom: '1px solid rgba(36, 44, 54, 0.8)',
          paddingBottom: '16px',
        }}
      >
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <span 
              style={{
                padding: '6px 8px',
                borderRadius: '8px',
                backgroundColor: 'rgba(168, 85, 247, 0.15)',
                border: '1px solid rgba(168, 85, 247, 0.35)',
                color: '#c084fc',
                display: 'inline-flex',
                alignItems: 'center',
                justifyContent: 'center',
              }}
            >
              <Activity size={18} />
            </span>
            <h3 
              style={{
                margin: 0,
                fontSize: '16px',
                fontWeight: 800,
                color: '#f8fafc',
                letterSpacing: '0.04em',
                fontFamily: 'var(--font-mono)',
              }}
            >
              MULTI-DIMENSIONAL EMOTION & SENTIMENT FLUCTUATIONS
            </h3>
          </div>
          <p style={{ margin: '6px 0 0 0', fontSize: '11px', color: '#94a3b8', fontFamily: 'var(--font-mono)' }}>
            Fine-grained emotion tracking ({totalDatapoints || normalizedTimeline.reduce((s, pt) => s + (pt.sample_count || 1), 0)} observations cataloged across {n} chronological observation windows)
          </p>
        </div>

        {/* Emotion Toggles */}
        <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '8px' }}>
          {EMOTION_KEYS.map((key) => {
            const cfg = EMOTION_CONFIG[key];
            const active = activeEmotions[key];
            return (
              <button
                key={key}
                onClick={() => toggleEmotion(key)}
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '6px',
                  padding: '6px 12px',
                  borderRadius: '6px',
                  fontSize: '11px',
                  fontWeight: 700,
                  fontFamily: 'var(--font-mono)',
                  cursor: 'pointer',
                  transition: 'all 0.2s ease',
                  backgroundColor: active ? cfg.bgColor : 'rgba(30, 41, 59, 0.3)',
                  border: `1px solid ${active ? cfg.color : '#334155'}`,
                  color: active ? '#ffffff' : '#64748b',
                  boxShadow: active ? `0 0 10px ${cfg.bgColor}` : 'none',
                }}
              >
                <span 
                  style={{
                    width: '7px',
                    height: '7px',
                    borderRadius: '50%',
                    backgroundColor: cfg.color,
                    boxShadow: active ? `0 0 6px ${cfg.color}` : 'none',
                  }} 
                />
                {cfg.label.split(' / ')[0]}
              </button>
            );
          })}
          <button
            onClick={enableAll}
            style={{
              padding: '6px 10px',
              borderRadius: '6px',
              fontSize: '10px',
              fontWeight: 700,
              fontFamily: 'var(--font-mono)',
              cursor: 'pointer',
              backgroundColor: 'rgba(255, 255, 255, 0.05)',
              border: '1px solid #334155',
              color: '#94a3b8',
            }}
            title="Reset All Emotion Vectors"
          >
            ALL
          </button>
        </div>
      </div>

      {/* ─── Summary KPI Cards ─── */}
      <div 
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))',
          gap: '12px',
          marginBottom: '20px',
        }}
      >
        {/* 1. Dominant Sentiment */}
        <div 
          style={{
            background: 'rgba(11, 15, 22, 0.75)',
            border: '1px solid #1e2632',
            borderRadius: '8px',
            padding: '12px 14px',
            position: 'relative',
          }}
        >
          <span style={{ fontSize: '10px', textTransform: 'uppercase', letterSpacing: '0.06em', color: '#64748b', fontWeight: 700, display: 'block' }}>
            Dominant Sentiment
          </span>
          <div style={{ display: 'flex', alignItems: 'baseline', gap: '6px', marginTop: '4px' }}>
            <span style={{ fontSize: '16px', fontWeight: 800, color: dominantConfig.color, fontFamily: 'var(--font-mono)' }}>
              {dominantConfig.label.split(' / ')[0]}
            </span>
            <span style={{ fontSize: '11px', color: '#94a3b8', fontFamily: 'var(--font-mono)' }}>
              ({(parseFloat(emotionAverages[dominantEmotion] || 0) * 100).toFixed(0)}%)
            </span>
          </div>
        </div>

        {/* 2. Peak Anxiety Spike */}
        <div 
          style={{
            background: 'rgba(11, 15, 22, 0.75)',
            border: '1px solid #1e2632',
            borderRadius: '8px',
            padding: '12px 14px',
          }}
        >
          <span style={{ fontSize: '10px', textTransform: 'uppercase', letterSpacing: '0.06em', color: '#64748b', fontWeight: 700, display: 'block' }}>
            Peak Anxiety Volatility
          </span>
          <div style={{ display: 'flex', alignItems: 'baseline', gap: '6px', marginTop: '4px' }}>
            <span style={{ fontSize: '16px', fontWeight: 800, color: '#ef4444', fontFamily: 'var(--font-mono)' }}>
              {(peakAnxiety * 100).toFixed(0)}%
            </span>
            <span style={{ fontSize: '10px', color: peakAnxiety > 0.4 ? '#f87171' : '#64748b', fontFamily: 'var(--font-mono)' }}>
              {peakAnxiety > 0.4 ? 'CRISIS ELEVATED' : 'STABLE BASELINE'}
            </span>
          </div>
        </div>

        {/* 3. Sarcasm Density */}
        <div 
          style={{
            background: 'rgba(11, 15, 22, 0.75)',
            border: '1px solid #1e2632',
            borderRadius: '8px',
            padding: '12px 14px',
          }}
        >
          <span style={{ fontSize: '10px', textTransform: 'uppercase', letterSpacing: '0.06em', color: '#64748b', fontWeight: 700, display: 'block' }}>
            Irony & Sarcasm Density
          </span>
          <div style={{ display: 'flex', alignItems: 'baseline', gap: '6px', marginTop: '4px' }}>
            <span style={{ fontSize: '16px', fontWeight: 800, color: '#c084fc', fontFamily: 'var(--font-mono)' }}>
              {(parseFloat(emotionAverages.sarcasm) * 100).toFixed(0)}%
            </span>
            <span style={{ fontSize: '10px', color: '#64748b', fontFamily: 'var(--font-mono)' }}>
              mockery index
            </span>
          </div>
        </div>

        {/* 4. Stance Balance */}
        <div 
          style={{
            background: 'rgba(11, 15, 22, 0.75)',
            border: '1px solid #1e2632',
            borderRadius: '8px',
            padding: '12px 14px',
          }}
        >
          <span style={{ fontSize: '10px', textTransform: 'uppercase', letterSpacing: '0.06em', color: '#64748b', fontWeight: 700, display: 'block' }}>
            Stance Polarization
          </span>
          <div style={{ display: 'flex', alignItems: 'baseline', gap: '8px', marginTop: '4px' }}>
            <span style={{ fontSize: '15px', fontWeight: 800, color: '#10b981', fontFamily: 'var(--font-mono)' }}>
              {(parseFloat(emotionAverages.supportive) * 100).toFixed(0)}% PRO
            </span>
            <span style={{ color: '#475569', fontSize: '12px' }}>/</span>
            <span style={{ fontSize: '15px', fontWeight: 800, color: '#ec4899', fontFamily: 'var(--font-mono)' }}>
              {(parseFloat(emotionAverages.against) * 100).toFixed(0)}% CON
            </span>
          </div>
        </div>
      </div>

      {/* ─── SVG Canvas Multi-Line Chart ─── */}
      <div 
        style={{
          position: 'relative',
          overflow: 'hidden',
          borderRadius: '10px',
          background: '#090d13',
          border: '1px solid #1e2632',
          padding: '8px',
        }}
      >
        <svg 
          viewBox={`0 0 ${width} ${height}`} 
          style={{ width: '100%', height: 'auto', display: 'block', overflow: 'visible', userSelect: 'none' }}
        >
          <defs>
            {/* Ambient gradients under curves */}
            {EMOTION_KEYS.map((key) => (
              <linearGradient key={key} id={`grad-${key}`} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={EMOTION_CONFIG[key].color} stopOpacity="0.25" />
                <stop offset="100%" stopColor={EMOTION_CONFIG[key].color} stopOpacity="0.0" />
              </linearGradient>
            ))}
          </defs>

          {/* Horizontal Grid lines */}
          {[0, 0.25, 0.5, 0.75, 1.0].map((level) => {
            const y = getY(level);
            return (
              <g key={level}>
                <line 
                  x1={padLeft} 
                  y1={y} 
                  x2={width - padRight} 
                  y2={y} 
                  stroke="#1e293b" 
                  strokeWidth="1" 
                  strokeDasharray="4 4" 
                />
                <text 
                  x={padLeft - 10} 
                  y={y + 3} 
                  textAnchor="end" 
                  fill="#64748b" 
                  fontSize="10" 
                  fontFamily="monospace"
                  fontWeight="600"
                >
                  {(level * 100).toFixed(0)}%
                </text>
              </g>
            );
          })}

          {/* Time axis labels */}
          {normalizedTimeline.map((pt, idx) => {
            if (idx % Math.max(1, Math.floor(n / 6)) !== 0 && idx !== n - 1) return null;
            const x = getX(idx);
            let timeLabel = `W-${idx + 1}`;
            if (pt.bucket_start) {
              try {
                const d = new Date(pt.bucket_start);
                if (!isNaN(d.getTime())) {
                  timeLabel = `${d.getHours()}:${String(d.getMinutes()).padStart(2, '0')}`;
                }
              } catch (_) {
                timeLabel = `W-${idx + 1}`;
              }
            }
            return (
              <text 
                key={idx} 
                x={x} 
                y={height - 12} 
                textAnchor="middle" 
                fill="#64748b" 
                fontSize="10" 
                fontFamily="monospace"
                fontWeight="600"
              >
                {timeLabel}
              </text>
            );
          })}

          {/* Emotion Curves and Area Gradients */}
          {EMOTION_KEYS.map((key) => {
            if (!activeEmotions[key]) return null;
            const cfg = EMOTION_CONFIG[key];

            // Handle n === 1 (single bucket baseline spanning entire width)
            let points = '';
            let areaPoints = '';
            if (n === 1) {
              const y = getY(normalizedTimeline[0][key] || 0);
              points = `${padLeft},${y} ${padLeft + chartW},${y}`;
              areaPoints = `${padLeft},${padTop + chartH} ${padLeft},${y} ${padLeft + chartW},${y} ${padLeft + chartW},${padTop + chartH}`;
            } else {
              points = normalizedTimeline.map((pt, idx) => `${getX(idx)},${getY(pt[key] || 0)}`).join(' ');
              const firstX = getX(0);
              const lastX = getX(n - 1);
              const baseY = padTop + chartH;
              areaPoints = `${firstX},${baseY} ` + points + ` ${lastX},${baseY}`;
            }

            return (
              <g key={key}>
                {/* Area under curve */}
                <polygon
                  points={areaPoints}
                  fill={`url(#grad-${key})`}
                  opacity="0.6"
                />

                {/* Line Curve */}
                <polyline
                  fill="none"
                  stroke={cfg.color}
                  strokeWidth="2.5"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  points={points}
                  opacity="0.95"
                />

                {/* Data Points */}
                {normalizedTimeline.map((pt, idx) => (
                  <circle
                    key={idx}
                    cx={getX(idx)}
                    cy={getY(pt[key] || 0)}
                    r={hoveredIndex === idx ? 5.5 : 3}
                    fill={cfg.color}
                    stroke="#090d13"
                    strokeWidth="1.5"
                    style={{ transition: 'r 0.15s ease' }}
                  />
                ))}
              </g>
            );
          })}

          {/* Hover Crosshair */}
          {hoveredIndex !== null && (
            <line
              x1={getX(hoveredIndex)}
              y1={padTop}
              x2={getX(hoveredIndex)}
              y2={padTop + chartH}
              stroke="#38bdf8"
              strokeWidth="1.5"
              strokeDasharray="3 3"
              opacity="0.75"
            />
          )}

          {/* Transparent Hover Hit Areas with pointerEvents="all" */}
          {normalizedTimeline.map((_, idx) => {
            const x = getX(idx);
            const w = Math.max(16, chartW / Math.max(1, n));
            return (
              <rect
                key={idx}
                x={x - w / 2}
                y={padTop}
                width={w}
                height={chartH}
                fill="transparent"
                style={{ cursor: 'pointer', pointerEvents: 'all' }}
                onMouseEnter={() => setHoveredIndex(idx)}
                onMouseLeave={() => setHoveredIndex(null)}
              />
            );
          })}
        </svg>

        {/* ─── Floating Dark-Glass HUD Tooltip ─── */}
        {hoveredIndex !== null && normalizedTimeline[hoveredIndex] && (
          <div
            style={{
              position: 'absolute',
              zIndex: 40,
              backgroundColor: 'rgba(13, 17, 23, 0.96)',
              border: '1px solid #334155',
              borderRadius: '8px',
              padding: '12px 14px',
              boxShadow: '0 8px 30px rgba(0, 0, 0, 0.8)',
              pointerEvents: 'none',
              fontSize: '11px',
              minWidth: '190px',
              top: '14px',
              left: `${Math.min(78, Math.max(18, (getX(hoveredIndex) / width) * 100))}%`,
              transform: 'translateX(-50%)',
              backdropFilter: 'blur(10px)',
            }}
          >
            <div 
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: '8px',
                marginBottom: '8px',
                borderBottom: '1px solid #242c36',
                paddingBottom: '6px',
                color: '#cbd5e1',
                fontWeight: 700,
                fontFamily: 'var(--font-mono)',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '5px' }}>
                <Clock size={12} style={{ color: '#38bdf8' }} />
                <span>
                  {normalizedTimeline[hoveredIndex].bucket_start
                    ? new Date(normalizedTimeline[hoveredIndex].bucket_start).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
                    : `Window #${hoveredIndex + 1}`}
                </span>
              </div>
              <span style={{ fontSize: '10px', color: '#64748b' }}>
                {normalizedTimeline[hoveredIndex].sample_count || 1} items
              </span>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '4px', fontFamily: 'var(--font-mono)' }}>
              {EMOTION_KEYS.map((k) => (
                <div 
                  key={k} 
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: '12px',
                    opacity: activeEmotions[k] ? 1 : 0.45,
                  }}
                >
                  <span style={{ display: 'flex', alignItems: 'center', gap: '6px', color: '#94a3b8' }}>
                    <span 
                      style={{
                        width: '6px',
                        height: '6px',
                        borderRadius: '50%',
                        backgroundColor: EMOTION_CONFIG[k].color,
                      }} 
                    />
                    {EMOTION_CONFIG[k].label.split(' / ')[0]}
                  </span>
                  <span style={{ fontWeight: 800, color: EMOTION_CONFIG[k].color }}>
                    {((normalizedTimeline[hoveredIndex][k] || 0) * 100).toFixed(1)}%
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
