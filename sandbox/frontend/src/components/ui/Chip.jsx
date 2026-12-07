import React from 'react';
import { FiX } from 'react-icons/fi';

export default function Chip({
  variant = 'type', // 'status' | 'type' | 'filter' | 'count'
  status = 'ok',     // 'ok' | 'warning' | 'critical' | 'running' | 'neutral'
  label,
  count,
  onRemove,
  className = '',
  children,
}) {
  const content = label || children;

  if (variant === 'status') {
    return (
      <span className={`ui-chip ui-chip-status status-${status} ${className}`.trim()}>
        <span className="ui-chip-dot" />
        <span className="ui-chip-text">{content}</span>
      </span>
    );
  }

  if (variant === 'filter') {
    return (
      <span className={`ui-chip ui-chip-filter ${className}`.trim()}>
        <span className="ui-chip-text">{content}</span>
        {onRemove && (
          <button
            type="button"
            className="ui-chip-remove"
            onClick={(e) => {
              e.stopPropagation();
              onRemove();
            }}
            aria-label="Remove filter"
          >
            <FiX size={11} />
          </button>
        )}
      </span>
    );
  }

  if (variant === 'count') {
    return (
      <span className={`ui-chip ui-chip-count ${className}`.trim()}>
        {count !== undefined ? count : content}
      </span>
    );
  }

  // Default: 'type' chip
  return (
    <span className={`ui-chip ui-chip-type ${className}`.trim()}>
      <span className="ui-chip-text">{content}</span>
    </span>
  );
}
