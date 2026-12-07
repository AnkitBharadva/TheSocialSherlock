import React from 'react';

export function StatCard({
  label,
  value,
  subtext,
  statusDot = null, // 'ok' | 'warning' | 'critical' | null
  className = '',
}) {
  return (
    <div className={`ui-kpi-cell ${className}`.trim()}>
      <div className="ui-kpi-label-row">
        {statusDot && <span className={`ui-kpi-dot status-${statusDot}`} />}
        <span className="ui-kpi-label">{label}</span>
      </div>
      <div className="ui-kpi-value">{value}</div>
      {subtext && <div className="ui-kpi-subtext">{subtext}</div>}
    </div>
  );
}

export default function KpiStrip({ items = [], children = null, className = '' }) {
  return (
    <div className={`ui-kpi-strip ${className}`.trim()}>
      {items.length > 0
        ? items.map((item, idx) => (
            <StatCard
              key={idx}
              label={item.label}
              value={item.value}
              subtext={item.subtext}
              statusDot={item.statusDot}
            />
          ))
        : children}
    </div>
  );
}
