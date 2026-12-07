import React from 'react';
import { FiAlertTriangle, FiInbox, FiRefreshCw } from 'react-icons/fi';
import Button from './Button';

export function EmptyState({
  icon = <FiInbox size={28} />,
  title = 'No items found',
  description = 'There are no active records matching this context.',
  actionLabel = null,
  onAction = null,
  secondaryAction = null,
  className = '',
}) {
  return (
    <div className={`ui-empty-state ${className}`.trim()}>
      <div className="ui-empty-icon">{icon}</div>
      <h3 className="ui-empty-title">{title}</h3>
      <p className="ui-empty-desc">{description}</p>
      {(actionLabel || secondaryAction) && (
        <div className="ui-empty-actions">
          {actionLabel && onAction && (
            <Button variant="primary" size="md" onClick={onAction}>
              {actionLabel}
            </Button>
          )}
          {secondaryAction}
        </div>
      )}
    </div>
  );
}

export function LoadingSkeleton({
  lines = 4,
  height = null,
  type = 'rows', // 'rows' | 'card' | 'chart'
  className = '',
}) {
  if (type === 'chart') {
    return (
      <div className={`ui-skeleton-chart ${className}`.trim()} style={{ height: height || 220 }}>
        <div className="ui-skeleton-bar" style={{ height: '40%' }} />
        <div className="ui-skeleton-bar" style={{ height: '70%' }} />
        <div className="ui-skeleton-bar" style={{ height: '55%' }} />
        <div className="ui-skeleton-bar" style={{ height: '85%' }} />
        <div className="ui-skeleton-bar" style={{ height: '60%' }} />
      </div>
    );
  }

  if (type === 'card') {
    return (
      <div className={`ui-skeleton-card ${className}`.trim()} style={{ height: height || 120 }}>
        <div className="ui-skeleton-line short" />
        <div className="ui-skeleton-line title" />
        <div className="ui-skeleton-line" />
      </div>
    );
  }

  // Default rows
  return (
    <div className={`ui-skeleton-container ${className}`.trim()}>
      {Array.from({ length: lines }).map((_, i) => (
        <div
          key={i}
          className="ui-skeleton-line"
          style={{ width: i === lines - 1 ? '60%' : '100%', height: height || 14 }}
        />
      ))}
    </div>
  );
}

export function ErrorState({
  title = 'Failed to load data',
  message = 'An unexpected error occurred while communicating with the pipeline.',
  isStale = false,
  onRetry = null,
  retrying = false,
  className = '',
}) {
  return (
    <div className={`ui-error-state ${className}`.trim()}>
      <div className="ui-error-icon">
        <FiAlertTriangle size={24} />
      </div>
      <div className="ui-error-content">
        <h4 className="ui-error-title">{title}</h4>
        <p className="ui-error-message">{message}</p>
        {isStale && (
          <p className="ui-error-stale-notice">
            Showing cached data from previous successful mission.
          </p>
        )}
      </div>
      {onRetry && (
        <Button
          variant="secondary"
          size="sm"
          icon={<FiRefreshCw size={12} className={retrying ? 'spinning' : ''} />}
          onClick={onRetry}
          disabled={retrying}
        >
          {retrying ? 'Retrying...' : 'Retry'}
        </Button>
      )}
    </div>
  );
}
