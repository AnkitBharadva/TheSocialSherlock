import React from 'react';
import { FiActivity, FiClock, FiExternalLink, FiShare2, FiZap, FiLayers } from 'react-icons/fi';
import Chip from '../ui/Chip';

export default function TimelineTab({
  temporal = {},
  slicerMeta = null,
  newsList = [],
  socialList = [],
  cleanSnippet = (t) => t || '',
}) {
  const events = temporal?.chronological_events && temporal.chronological_events.length > 0
    ? temporal.chronological_events
    : [];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
      {/* Slicer Metadata banner (if Last 90 days ran) */}
      {slicerMeta && (
        <div
          style={{
            backgroundColor: 'var(--bg-surface)',
            border: '1px solid var(--border)',
            borderRadius: 'var(--radius-md)',
            padding: '12px 16px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            gap: '10px',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <FiLayers size={14} style={{ color: 'var(--accent)' }} />
            <span style={{ fontSize: '12px', fontWeight: 600, color: 'var(--text-primary)' }}>
              Temporal Partition Slicer ({slicerMeta.days_back || 90}-Day Archive Scan)
            </span>
          </div>
          <div style={{ display: 'flex', gap: '12px', fontSize: '11px', color: 'var(--text-secondary)' }}>
            <span><strong>{slicerMeta.slices_count || 13}</strong> Weekly Partitions</span>
            <span>•</span>
            <span><strong>{slicerMeta.harvested_posts || 0}</strong> Historical Posts</span>
            <span>•</span>
            <span><strong>{slicerMeta.harvested_news || 0}</strong> News Stories</span>
          </div>
        </div>
      )}

      {/* Trajectory & Momentum KPI Strip */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
          backgroundColor: 'var(--bg-surface)',
          border: '1px solid var(--border)',
          borderRadius: 'var(--radius-md)',
        }}
      >
        <div style={{ padding: '12px 16px', borderRight: '1px solid var(--border)' }}>
          <div style={{ fontSize: '10px', textTransform: 'uppercase', letterSpacing: '0.04em', color: 'var(--text-secondary)' }}>
            Peak Velocity
          </div>
          <div style={{ fontSize: '18px', fontWeight: 600, color: 'var(--text-primary)', fontVariantNumeric: 'tabular-nums', marginTop: '2px' }}>
            {temporal?.velocity_metrics?.peak_comment_velocity || 0} <span style={{ fontSize: '11px', color: 'var(--text-muted)' }}>/ window</span>
          </div>
        </div>

        <div style={{ padding: '12px 16px', borderRight: '1px solid var(--border)' }}>
          <div style={{ fontSize: '10px', textTransform: 'uppercase', letterSpacing: '0.04em', color: 'var(--text-secondary)' }}>
            Spread Duration
          </div>
          <div style={{ fontSize: '18px', fontWeight: 600, color: 'var(--text-primary)', fontVariantNumeric: 'tabular-nums', marginTop: '2px' }}>
            {temporal?.velocity_metrics?.spread_duration_hours || 0} <span style={{ fontSize: '11px', color: 'var(--text-muted)' }}>hrs</span>
          </div>
        </div>

        <div style={{ padding: '12px 16px', borderRight: '1px solid var(--border)' }}>
          <div style={{ fontSize: '10px', textTransform: 'uppercase', letterSpacing: '0.04em', color: 'var(--text-secondary)' }}>
            Momentum State
          </div>
          <div style={{ marginTop: '4px' }}>
            <Chip
              type="status"
              status={temporal?.momentum_metrics?.momentum_state === 'ACCELERATING' ? 'warning' : 'success'}
              label={temporal?.momentum_metrics?.momentum_state || 'Stable'}
            />
          </div>
        </div>

        <div style={{ padding: '12px 16px' }}>
          <div style={{ fontSize: '10px', textTransform: 'uppercase', letterSpacing: '0.04em', color: 'var(--text-secondary)' }}>
            Decay Half-Life (t½)
          </div>
          <div style={{ fontSize: '18px', fontWeight: 600, color: 'var(--text-primary)', fontVariantNumeric: 'tabular-nums', marginTop: '2px' }}>
            {temporal?.momentum_metrics?.half_life_hours ? `${temporal.momentum_metrics.half_life_hours}h` : 'At Peak'}
          </div>
        </div>
      </div>

      {/* Trajectory Narrative Synthesis */}
      <div
        style={{
          backgroundColor: 'var(--bg-surface)',
          border: '1px solid var(--border)',
          borderRadius: 'var(--radius-md)',
          padding: '16px 20px',
        }}
      >
        <div style={{ fontSize: '11px', textTransform: 'uppercase', letterSpacing: '0.04em', fontWeight: 600, color: 'var(--text-secondary)', marginBottom: '8px' }}>
          Chronological Propagation Synthesis
        </div>
        <p style={{ margin: 0, fontSize: '13px', lineHeight: 1.6, color: 'var(--text-primary)' }}>
          {temporal?.narrative_synthesis ||
            `Observation of ${newsList.length} press articles and ${socialList.length} community threads indicates chronological progression with an aggregate spread window of ${temporal?.velocity_metrics?.spread_duration_hours || 0} hours.`}
        </p>
      </div>

      {/* Chronological Event Log Stream */}
      <div
        style={{
          backgroundColor: 'var(--bg-surface)',
          border: '1px solid var(--border)',
          borderRadius: 'var(--radius-md)',
          padding: '16px 20px',
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '14px', borderBottom: '1px solid var(--border)', paddingBottom: '10px' }}>
          <h3 style={{ margin: 0, fontSize: '13px', fontWeight: 600, color: 'var(--text-primary)' }}>
            Chronological Observation Stream
          </h3>
          <span style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
            Sequenced observation events
          </span>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
          {events.length > 0 ? (
            events.map((ev, i) => (
              <div
                key={ev.id || i}
                style={{
                  backgroundColor: 'var(--bg-surface-2)',
                  border: '1px solid var(--border)',
                  borderRadius: 'var(--radius-sm)',
                  padding: '10px 14px',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'flex-start',
                  gap: '12px',
                }}
              >
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '4px' }}>
                    <Chip type="type" label={ev.badge || ev.event_type || 'Event'} />
                    <span style={{ fontSize: '11px', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                      {ev.timestamp}
                    </span>
                    {ev.author && (
                      <span style={{ fontSize: '11px', color: 'var(--text-secondary)', fontWeight: 500 }}>
                        {ev.author}
                      </span>
                    )}
                  </div>
                  <div style={{ fontSize: '13px', fontWeight: 500, color: 'var(--text-primary)', lineHeight: 1.4 }}>
                    {cleanSnippet(ev.title)}
                  </div>
                  {ev.snippet && (
                    <div style={{ fontSize: '12px', color: 'var(--text-secondary)', marginTop: '4px', lineHeight: 1.4 }}>
                      {cleanSnippet(ev.snippet)}
                    </div>
                  )}
                </div>

                {ev.url && (
                  <a
                    href={ev.url}
                    target="_blank"
                    rel="noreferrer"
                    className="ui-btn ui-btn-ghost ui-btn-sm"
                    style={{ textDecoration: 'none', padding: '3px 8px', fontSize: '11px', flexShrink: 0 }}
                  >
                    <span>Verify</span>
                    <FiExternalLink size={11} />
                  </a>
                )}
              </div>
            ))
          ) : (
            newsList.concat(socialList).slice(0, 10).map((item, i) => (
              <div
                key={i}
                style={{
                  backgroundColor: 'var(--bg-surface-2)',
                  border: '1px solid var(--border)',
                  borderRadius: 'var(--radius-sm)',
                  padding: '10px 14px',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'flex-start',
                  gap: '12px',
                }}
              >
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '4px' }}>
                    <Chip type="type" label={item.publisher_domain || item.platform?.toUpperCase() || 'WIRE'} />
                    <span style={{ fontSize: '11px', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                      {item.published_at ? new Date(item.published_at).toLocaleDateString() : (item.posted_at ? new Date(item.posted_at).toLocaleDateString() : 'Recorded')}
                    </span>
                  </div>
                  <div style={{ fontSize: '13px', color: 'var(--text-primary)', lineHeight: 1.4 }}>
                    {cleanSnippet(item.title || item.content_text?.slice(0, 120))}
                  </div>
                </div>

                {(item.url || item.post_url) && (
                  <a
                    href={item.url || item.post_url}
                    target="_blank"
                    rel="noreferrer"
                    className="ui-btn ui-btn-ghost ui-btn-sm"
                    style={{ textDecoration: 'none', padding: '3px 8px', fontSize: '11px', flexShrink: 0 }}
                  >
                    <span>Verify</span>
                    <FiExternalLink size={11} />
                  </a>
                )}
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
