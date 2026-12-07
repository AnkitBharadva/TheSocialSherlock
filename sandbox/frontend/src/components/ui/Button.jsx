import React from 'react';

export default function Button({
  variant = 'secondary',
  size = 'md',
  icon = null,
  children,
  className = '',
  disabled = false,
  loading = false,
  type = 'button',
  onClick,
  ...props
}) {
  const baseClass = 'ui-btn';
  const variantClass = `ui-btn-${variant}`;
  const sizeClass = `ui-btn-${size}`;
  const loadingClass = loading ? 'ui-btn-loading' : '';

  const renderIcon = () => {
    if (!icon) return null;
    if (React.isValidElement(icon)) return icon;
    if (typeof icon === 'function') {
      const IconComponent = icon;
      return <IconComponent size={size === 'sm' ? 12 : 14} />;
    }
    return icon;
  };

  return (
    <button
      type={type}
      className={`${baseClass} ${variantClass} ${sizeClass} ${loadingClass} ${className}`.trim()}
      disabled={disabled || loading}
      onClick={onClick}
      {...props}
    >
      {loading ? (
        <span className="ui-btn-spinner" />
      ) : (
        icon && <span className="ui-btn-icon">{renderIcon()}</span>
      )}
      {children && <span className="ui-btn-label">{children}</span>}
    </button>
  );
}
