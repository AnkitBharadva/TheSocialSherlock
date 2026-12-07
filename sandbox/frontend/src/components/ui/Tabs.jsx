import React from 'react';

export default function Tabs({
  tabs = [], // [{ id, label, count, icon }]
  activeTab,
  onChange,
  className = '',
}) {
  return (
    <div className={`ui-tabs-wrapper ${className}`.trim()}>
      <div className="ui-tabs-nav" role="tablist">
        {tabs.map((tab) => {
          const isActive = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              role="tab"
              type="button"
              aria-selected={isActive}
              className={`ui-tab-btn ${isActive ? 'active' : ''}`}
              onClick={() => onChange(tab.id)}
            >
              {tab.icon && <span className="ui-tab-icon">{tab.icon}</span>}
              <span className="ui-tab-label">{tab.label}</span>
              {tab.count !== undefined && tab.count !== null && (
                <span className="ui-tab-count">{tab.count}</span>
              )}
            </button>
          );
        })}
      </div>
    </div>
  );
}
