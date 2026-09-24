import React, { useState } from 'react';
import { 
  Smile, 
  Frown, 
  AlertTriangle, 
  Flame, 
  ThumbsUp, 
  Activity, 
  Info,
  Clock
} from 'lucide-react';

const EMOTION_CONFIG = {
  sarcasm: { label: 'Sarcasm / Irony', color: '#a855f7', icon: AlertTriangle, desc: 'Satire, cynical mockery, and contradiction' },
  anxiety: { label: 'Anxiety / Fear', color: '#ef4444', icon: Frown, desc: 'Panic, crisis alert, and threat perception' },
  excitement: { label: 'Excitement / Hype', color: '#f59e0b', icon: Flame, desc: 'Enthusiasm, viral celebration, and triumph' },
  supportive: { label: 'Supportive / Pro', color: '#10b981', icon: ThumbsUp, desc: 'Endorsement, loyalty, and solidarity' },
  against: { label: 'Against / Dissent', color: '#ec4899', icon: Smile, desc: 'Opposition, boycott, and condemnation' },
};

export default function EmotionTimelineChart({ timeline = [], totalDatapoints = 0 }) {
  const [hoveredIndex, setHoveredIndex] = useState(null);
  const [activeEmotions, setActiveEmotions] = useState({
    sarcasm: true,
    anxiety: true,
    excitement: true,
    supportive: true,
    against: true,
  });

  const toggleEmotion = (key) => {
    setActiveEmotions((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  if (!timeline || timeline.length === 0) {
    return (
      <div className="bg-slate-900/60 border border-slate-800 rounded-xl p-8 text-center text-slate-400">
        <Activity className="w-8 h-8 text-slate-500 mx-auto mb-3 animate-pulse" />
        <p className="font-semibold text-slate-300">No chronological emotion points cataloged</p>
        <p className="text-xs text-slate-500 mt-1">Telemetry will plot temporal fluctuations once comments are ingested.</p>
      </div>
    );
  }

  // Calculate stats
  const keys = ['sarcasm', 'anxiety', 'excitement', 'supportive', 'against'];
  const emotionAverages = keys.reduce((acc, k) => {
    const sum = timeline.reduce((s, pt) => s + (pt[k] || 0), 0);
    acc[k] = (sum / timeline.length).toFixed(2);
    return acc;
  }, {});

  const peakAnxiety = Math.max(...timeline.map((pt) => pt.anxiety || 0));
  const dominantEmotion = keys.reduce((max, k) => (parseFloat(emotionAverages[k]) > parseFloat(emotionAverages[max]) ? k : max), 'supportive');

  // Chart Dimensions
  const width = 800;
  const height = 260;
  const padLeft = 40;
  const padRight = 30;
  const padTop = 20;
  const padBottom = 40;
  const chartW = width - padLeft - padRight;
  const chartH = height - padTop - padBottom;

  const n = timeline.length;
  const getX = (idx) => padLeft + (n > 1 ? (idx / (n - 1)) * chartW : chartW / 2);
  const getY = (val) => padTop + chartH - (Math.max(0, Math.min(1, val)) * chartH);

  return (
    <div className="bg-slate-900/90 border border-slate-800 rounded-xl p-6 shadow-2xl backdrop-blur-md">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4 mb-6 border-b border-slate-800/80 pb-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="p-1.5 rounded-lg bg-indigo-500/10 border border-indigo-500/30 text-indigo-400">
              <Activity className="w-5 h-5" />
            </span>
            <h3 className="text-lg font-bold text-slate-100 tracking-wide">
              Multi-Dimensional Emotion & Sentiment Fluctuations
            </h3>
          </div>
          <p className="text-xs text-slate-400 mt-1">
            Fine-grained emotion tracking ({totalDatapoints} intercepts across chronological observation windows)
          </p>
        </div>

        {/* Emotion Toggles */}
        <div className="flex flex-wrap items-center gap-2">
          {keys.map((key) => {
            const cfg = EMOTION_CONFIG[key];
            const active = activeEmotions[key];
            return (
              <button
                key={key}
                onClick={() => toggleEmotion(key)}
                className={`px-2.5 py-1 rounded-md text-xs font-semibold flex items-center gap-1.5 transition-all border ${
                  active
                    ? 'border-transparent shadow-sm text-slate-950 font-bold'
                    : 'bg-slate-800/40 text-slate-400 border-slate-700/60 opacity-50 hover:opacity-80'
                }`}
                style={{ backgroundColor: active ? cfg.color : undefined }}
              >
                <span className="w-1.5 h-1.5 rounded-full bg-current" />
                {cfg.label.split(' / ')[0]}
              </button>
            );
          })}
        </div>
      </div>

      {/* Summary KPI Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-6">
        <div className="bg-slate-950/60 border border-slate-800/80 rounded-lg p-3">
          <span className="text-slate-400 text-[11px] block uppercase tracking-wider font-semibold">Dominant Sentiment</span>
          <span className="text-base font-bold text-slate-100 flex items-center gap-1.5 mt-0.5" style={{ color: EMOTION_CONFIG[dominantEmotion].color }}>
            {EMOTION_CONFIG[dominantEmotion].label.split(' / ')[0]}
            <span className="text-xs text-slate-400 font-normal">({emotionAverages[dominantEmotion]})</span>
          </span>
        </div>
        <div className="bg-slate-950/60 border border-slate-800/80 rounded-lg p-3">
          <span className="text-slate-400 text-[11px] block uppercase tracking-wider font-semibold">Peak Anxiety Spike</span>
          <span className="text-base font-bold text-red-400 mt-0.5 block">
            {(peakAnxiety * 100).toFixed(0)}%
            <span className="text-xs text-slate-500 font-normal ml-1">volatility index</span>
          </span>
        </div>
        <div className="bg-slate-950/60 border border-slate-800/80 rounded-lg p-3">
          <span className="text-slate-400 text-[11px] block uppercase tracking-wider font-semibold">Sarcasm Density</span>
          <span className="text-base font-bold text-purple-400 mt-0.5 block">
            {(parseFloat(emotionAverages.sarcasm) * 100).toFixed(0)}%
            <span className="text-xs text-slate-500 font-normal ml-1">avg irony</span>
          </span>
        </div>
        <div className="bg-slate-950/60 border border-slate-800/80 rounded-lg p-3">
          <span className="text-slate-400 text-[11px] block uppercase tracking-wider font-semibold">Stance Balance</span>
          <span className="text-base font-bold text-slate-200 mt-0.5 flex items-center gap-1">
            <span className="text-emerald-400">{(parseFloat(emotionAverages.supportive) * 100).toFixed(0)}%</span>
            <span className="text-slate-600">/</span>
            <span className="text-pink-400">{(parseFloat(emotionAverages.against) * 100).toFixed(0)}%</span>
          </span>
        </div>
      </div>

      {/* SVG Canvas Multi-Line Chart */}
      <div className="relative overflow-hidden rounded-lg bg-slate-950/70 border border-slate-800/60 p-2">
        <svg viewBox={`0 0 ${width} ${height}`} className="w-full h-auto overflow-visible select-none">
          {/* Horizontal Grid lines */}
          {[0, 0.25, 0.5, 0.75, 1.0].map((level) => {
            const y = getY(level);
            return (
              <g key={level}>
                <line x1={padLeft} y1={y} x2={width - padRight} y2={y} stroke="#334155" strokeWidth="1" strokeDasharray="3 3" opacity="0.4" />
                <text x={padLeft - 8} y={y + 3} textAnchor="end" fill="#64748b" fontSize="10" fontFamily="monospace">
                  {(level * 100).toFixed(0)}%
                </text>
              </g>
            );
          })}

          {/* Time axis labels */}
          {timeline.map((pt, idx) => {
            if (idx % Math.max(1, Math.floor(n / 5)) !== 0 && idx !== n - 1) return null;
            const x = getX(idx);
            let timeLabel = `T-${idx}`;
            if (pt.bucket_start) {
              const d = new Date(pt.bucket_start);
              timeLabel = `${d.getHours()}:${String(d.getMinutes()).padStart(2, '0')}`;
            }
            return (
              <text key={idx} x={x} y={height - 12} textAnchor="middle" fill="#64748b" fontSize="10" fontFamily="monospace">
                {timeLabel}
              </text>
            );
          })}

          {/* Emotion Curves */}
          {keys.map((key) => {
            if (!activeEmotions[key]) return null;
            const cfg = EMOTION_CONFIG[key];
            const points = timeline.map((pt, idx) => `${getX(idx)},${getY(pt[key] || 0)}`).join(' ');

            return (
              <g key={key}>
                {/* Curve line */}
                <polyline
                  fill="none"
                  stroke={cfg.color}
                  strokeWidth="2.5"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  points={points}
                  opacity="0.9"
                />
                {/* Data Points */}
                {timeline.map((pt, idx) => (
                  <circle
                    key={idx}
                    cx={getX(idx)}
                    cy={getY(pt[key] || 0)}
                    r={hoveredIndex === idx ? 5 : 2.5}
                    fill={cfg.color}
                    stroke="#020617"
                    strokeWidth="1.5"
                    className="transition-all cursor-pointer"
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
              stroke="#94a3b8"
              strokeWidth="1.5"
              strokeDasharray="2 2"
              opacity="0.7"
            />
          )}

          {/* Transparent Hover Hit Areas */}
          {timeline.map((_, idx) => {
            const x = getX(idx);
            const w = chartW / n;
            return (
              <rect
                key={idx}
                x={x - w / 2}
                y={padTop}
                width={w}
                height={chartH}
                fill="transparent"
                onMouseEnter={() => setHoveredIndex(idx)}
                onMouseLeave={() => setHoveredIndex(null)}
                className="cursor-pointer"
              />
            );
          })}
        </svg>

        {/* Hover Tooltip Overlay */}
        {hoveredIndex !== null && timeline[hoveredIndex] && (
          <div
            className="absolute z-30 bg-slate-900 border border-slate-700 rounded-lg p-3 shadow-2xl pointer-events-none text-xs"
            style={{
              left: `${Math.min(75, Math.max(15, (getX(hoveredIndex) / width) * 100))}%`,
              top: '15px',
            }}
          >
            <div className="flex items-center gap-1.5 text-slate-300 font-semibold mb-2 border-b border-slate-800 pb-1">
              <Clock className="w-3.5 h-3.5 text-indigo-400" />
              <span>{timeline[hoveredIndex].bucket_start ? new Date(timeline[hoveredIndex].bucket_start).toLocaleString() : `Window #${hoveredIndex + 1}`}</span>
              <span className="text-[10px] text-slate-500">({timeline[hoveredIndex].sample_count || 0} items)</span>
            </div>
            <div className="space-y-1 font-mono">
              {keys.map((k) => (
                <div key={k} className="flex items-center justify-between gap-4">
                  <span className="flex items-center gap-1 text-slate-400">
                    <span className="w-2 h-2 rounded-full" style={{ backgroundColor: EMOTION_CONFIG[k].color }} />
                    {EMOTION_CONFIG[k].label.split(' / ')[0]}
                  </span>
                  <span className="font-bold" style={{ color: EMOTION_CONFIG[k].color }}>
                    {((timeline[hoveredIndex][k] || 0) * 100).toFixed(1)}%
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
