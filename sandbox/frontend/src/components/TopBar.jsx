import React, { useState, useRef, useEffect } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import {
  FiSearch,
  FiClock,
  FiChevronDown,
  FiLogOut,
  FiCheck,
  FiActivity
} from 'react-icons/fi';
import { useApp } from '../context/AppContext';
import { getUser, logout } from '../api';

const ROUTE_CONTEXT_MAP = {
  '/': { group: 'Workspace', title: 'Command Center' },
  '/dashboard': { group: 'Workspace', title: 'Command Center' },
  '/investigate': { group: 'Workspace', title: 'Investigation Vault' },
  '/vault-investigation': { group: 'Workspace', title: 'Investigation Vault' },
  '/trends': { group: 'Workspace', title: 'Trend Radar' },
  '/vault': { group: 'Workspace', title: 'Vault Explorer' },
  '/database-vault': { group: 'Workspace', title: 'Vault Explorer' },
  '/fleet': { group: 'Collection', title: 'Collection Studio' },
  '/fleet/vault': { group: 'Collection', title: 'Data Vault' },
  '/fleet/network': { group: 'Collection', title: 'Network Intelligence' },
  '/fleet/sync': { group: 'Collection', title: 'Auto-Sync' },
  '/fleet/proxies': { group: 'Admin', title: 'Proxy & Egress' },
  '/fleet/cookies': { group: 'Admin', title: 'Sessions & Cookies' },
  '/config': { group: 'Admin', title: 'System Configuration' },
  '/targets': { group: 'Admin', title: 'Target Registry' },
  '/scans': { group: 'Admin', title: 'Scan Audit Logs' },
  '/chat': { group: 'Admin', title: 'RAG Chat' },
  '/users': { group: 'Admin', title: 'Users & Clearances' },
};

const TIME_OPTIONS = [
  { value: '1h', label: 'Last 1h' },
  { value: '24h', label: 'Last 24h' },
  { value: '7d', label: 'Last 7d' },
  { value: '30d', label: 'Last 30d' },
  { value: 'custom', label: 'Custom range' },
];

export default function TopBar() {
  const location = useLocation();
  const navigate = useNavigate();
  const { timeRange, setTimeRange, setIsSearchOpen } = useApp();
  const [timeDropdownOpen, setTimeDropdownOpen] = useState(false);
  const [userMenuOpen, setUserMenuOpen] = useState(false);

  const timeRef = useRef(null);
  const userRef = useRef(null);
  const user = getUser();

  const currentRoute = ROUTE_CONTEXT_MAP[location.pathname] || {
    group: 'Platform',
    title: location.pathname.replace('/', '').toUpperCase() || 'Overview'
  };

  const activeTimeLabel = TIME_OPTIONS.find(o => o.value === timeRange)?.label || 'Last 24h';

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  useEffect(() => {
    const handleClickOutside = (e) => {
      if (timeRef.current && !timeRef.current.contains(e.target)) {
        setTimeDropdownOpen(false);
      }
      if (userRef.current && !userRef.current.contains(e.target)) {
        setUserMenuOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  return (
    <header className="topbar">
      {/* Left: Breadcrumbs / Context */}
      <div className="topbar-left">
        <span className="topbar-breadcrumb-group">{currentRoute.group}</span>
        <span className="topbar-breadcrumb-sep">/</span>
        <span className="topbar-breadcrumb-title">{currentRoute.title}</span>
      </div>

      {/* Centre-Left: Global Command Search Trigger */}
      <div className="topbar-centre">
        <button
          type="button"
          className="topbar-search-trigger"
          onClick={() => setIsSearchOpen(true)}
          aria-label="Open search command palette"
        >
          <FiSearch size={14} className="topbar-search-icon" />
          <span className="topbar-search-placeholder">
            Search targets, posts, topics…
          </span>
          <kbd className="topbar-search-shortcut">⌘K</kbd>
        </button>
      </div>

      {/* Right Controls: Time Range Selector, Environment Status, User Menu */}
      <div className="topbar-right">
        {/* Global Time Range Selector */}
        <div className="topbar-popover-anchor" ref={timeRef}>
          <button
            type="button"
            className={`topbar-btn ${timeDropdownOpen ? 'active' : ''}`}
            onClick={() => setTimeDropdownOpen(!timeDropdownOpen)}
            title="Select global time horizon"
            aria-haspopup="true"
            aria-expanded={timeDropdownOpen}
          >
            <FiClock size={13} className="text-secondary" />
            <span className="topbar-time-val">{activeTimeLabel}</span>
            <FiChevronDown size={12} className={`topbar-chevron ${timeDropdownOpen ? 'open' : ''}`} />
          </button>

          {timeDropdownOpen && (
            <div className="topbar-dropdown time-dropdown">
              <div className="dropdown-header">TIME RANGE</div>
              {TIME_OPTIONS.map((opt) => (
                <button
                  key={opt.value}
                  type="button"
                  className={`dropdown-item ${timeRange === opt.value ? 'selected' : ''}`}
                  onClick={() => {
                    setTimeRange(opt.value);
                    setTimeDropdownOpen(false);
                  }}
                >
                  <span>{opt.label}</span>
                  {timeRange === opt.value && <FiCheck size={13} className="check-icon" />}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Environment Status Badge */}
        <div className="topbar-env-pill" title="Operational Environment: Production">
          <span className="env-dot" />
          <span className="env-label">Live</span>
        </div>

        {/* User Avatar Menu */}
        <div className="topbar-popover-anchor" ref={userRef}>
          <button
            type="button"
            className="topbar-user-btn"
            onClick={() => setUserMenuOpen(!userMenuOpen)}
            aria-label="User account menu"
            aria-haspopup="true"
            aria-expanded={userMenuOpen}
          >
            <div className="topbar-avatar">
              {(user?.username || 'A')[0].toUpperCase()}
            </div>
            <span className="topbar-username">{user?.username || 'Analyst'}</span>
            <FiChevronDown size={11} className={`topbar-chevron ${userMenuOpen ? 'open' : ''}`} />
          </button>

          {userMenuOpen && (
            <div className="topbar-dropdown user-dropdown">
              <div className="user-dropdown-profile">
                <div className="topbar-avatar large">
                  {(user?.username || 'A')[0].toUpperCase()}
                </div>
                <div className="user-details">
                  <span className="dropdown-username">{user?.username || 'Analyst'}</span>
                  <span className="dropdown-role">{user?.role || 'operator'}</span>
                </div>
              </div>
              <div className="dropdown-divider" />
              <button
                type="button"
                className="dropdown-item danger"
                onClick={handleLogout}
              >
                <FiLogOut size={13} />
                <span>Sign Out</span>
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
