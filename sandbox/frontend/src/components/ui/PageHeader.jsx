import React from 'react';
import { FiRefreshCw } from 'react-icons/fi';

export default function PageHeader({
  icon = null,
  title,
  subtitle,
  typeChip = null,
  freshness = null,
  onRefresh = null,
  refreshing = false,
  actions = null,
  children = null,
  className = '',
}) {
  return (
    <div className={`ui-page-header ${className}`.trim()}>
      <div className="ui-page-header-main">
        {/* Left: Icon + Title + Type Chip + Subtitle */}
        <div className="ui-page-header-identity">
          {icon && <div className="ui-page-header-icon">{icon}</div>}
          <div className="ui-page-header-titles">
            <div className="ui-page-header-title-row">
              <h1 className="ui-page-header-title">{title}</h1>
              {typeChip && <div className="ui-page-header-type">{typeChip}</div>}
            </div>
            {subtitle && <p className="ui-page-header-subtitle">{subtitle}</p>}
          </div>
        </div>

        {/* Right: Freshness + Actions (max 1 primary) */}
        <div className="ui-page-header-controls">
          {freshness && (
            <div className="ui-page-header-freshness">
              <span>{freshness}</span>
              {onRefresh && (
                <button
                  type="button"
                  className={`ui-page-header-refresh-btn ${refreshing ? 'spinning' : ''}`}
                  onClick={onRefresh}
                  disabled={refreshing}
                  title="Refresh data"
                  aria-label="Refresh data"
                >
                  <FiRefreshCw size={13} />
                </button>
              )}
            </div>
          )}
          {actions && <div className="ui-page-header-actions">{actions}</div>}
        </div>
      </div>

      {/* Optional sub-bar (filter bar or stat strip) */}
      {children && <div className="ui-page-header-sub">{children}</div>}
    </div>
  );
}
