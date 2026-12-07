import React, { useEffect, useRef } from 'react';
import { FiX } from 'react-icons/fi';

export default function Inspector({
  isOpen,
  onClose,
  title,
  subtitle = null,
  width = '480px',
  children,
  headerActions = null,
  className = '',
}) {
  const panelRef = useRef(null);

  useEffect(() => {
    const handleKeyDown = (e) => {
      if (e.key === 'Escape' && isOpen) {
        onClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <div className="ui-inspector-scrim" onClick={onClose}>
      <aside
        ref={panelRef}
        className={`ui-inspector-drawer ${className}`.trim()}
        style={{ width, maxWidth: '100vw' }}
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
      >
        {/* Header */}
        <div className="ui-inspector-header">
          <div className="ui-inspector-title-block">
            <h2 className="ui-inspector-title">{title}</h2>
            {subtitle && <p className="ui-inspector-subtitle">{subtitle}</p>}
          </div>
          <div className="ui-inspector-header-actions">
            {headerActions}
            <button
              type="button"
              className="ui-inspector-close-btn"
              onClick={onClose}
              title="Close panel (Esc)"
              aria-label="Close inspector"
            >
              <FiX size={16} />
            </button>
          </div>
        </div>

        {/* Scrollable Content */}
        <div className="ui-inspector-body">
          {children}
        </div>
      </aside>
    </div>
  );
}
