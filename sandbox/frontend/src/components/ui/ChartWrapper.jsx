import React from 'react';

export default function ChartWrapper({
  title,
  subtitle,
  actions = null,
  children,
  className = '',
}) {
  return (
    <div className={`ui-chart-panel ${className}`.trim()}>
      <div className="ui-chart-header">
        <div className="ui-chart-header-left">
          <h3 className="ui-chart-title">{title}</h3>
          {subtitle && <p className="ui-chart-subtitle">{subtitle}</p>}
        </div>
        {actions && <div className="ui-chart-header-actions">{actions}</div>}
      </div>
      <div className="ui-chart-canvas">
        {children}
      </div>
    </div>
  );
}
