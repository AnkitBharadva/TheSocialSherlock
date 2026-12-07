import React, { useState, useRef, useEffect } from 'react';
import { Link, useLocation } from 'react-router-dom';
import {
  FiShield,
  FiActivity,
  FiTrendingUp,
  FiDatabase,
  FiRadio,
  FiArchive,
  FiShare2,
  FiRefreshCw,
  FiSettings,
  FiGlobe,
  FiLayers,
  FiMessageSquare,
  FiUsers,
  FiKey,
  FiSidebar,
  FiCheckCircle,
  FiAlertCircle,
  FiCpu
} from 'react-icons/fi';
import { getUser } from '../api';
import { useApp } from '../context/AppContext';

export default function Sidebar({ collapsed, onToggle }) {
  const location = useLocation();
  const user = getUser();
  const { healthData } = useApp();
  const [healthPopoverOpen, setHealthPopoverOpen] = useState(false);
  const healthRef = useRef(null);

  const isDegraded = healthData?.status === 'degraded';
  const statusColor = isDegraded ? 'var(--warning)' : 'var(--ok)';
  const statusLabel = isDegraded ? 'Degraded performance' : 'All systems operational';

  const navGroups = [
    {
      section: 'WORKSPACE',
      items: [
        { label: 'Command Center', path: '/', icon: <FiActivity size={16} /> },
        { label: 'Investigation Vault', path: '/investigate', icon: <FiShield size={16} /> },
        { label: 'Trend Radar', path: '/trends', icon: <FiTrendingUp size={16} /> },
        { label: 'Vault Explorer', path: '/vault', icon: <FiDatabase size={16} /> },
      ],
    },
    {
      section: 'COLLECTION',
      items: [
        { label: 'Collection Studio', path: '/fleet', icon: <FiRadio size={16} /> },
        { label: 'Data Vault', path: '/fleet/vault', icon: <FiArchive size={16} /> },
        { label: 'Network Intelligence', path: '/fleet/network', icon: <FiShare2 size={16} /> },
        { label: 'Auto-Sync', path: '/fleet/sync', icon: <FiRefreshCw size={16} /> },
      ],
    },
    {
      section: 'ADMIN',
      items: [
        { label: 'System Configuration', path: '/config', icon: <FiSettings size={16} /> },
        { label: 'Target Registry', path: '/targets', icon: <FiGlobe size={16} /> },
        { label: 'Scan Audit Logs', path: '/scans', icon: <FiLayers size={16} /> },
        { label: 'RAG Chat', path: '/chat', icon: <FiMessageSquare size={16} /> },
        ...(user?.role === 'superuser' ? [{ label: 'Users', path: '/users', icon: <FiUsers size={16} /> }] : []),
        { label: 'Sessions & Cookies', path: '/fleet/cookies', icon: <FiKey size={16} /> },
        { label: 'Proxy & Egress', path: '/fleet/proxies', icon: <FiShield size={16} /> },
      ],
    },
  ];

  useEffect(() => {
    const handleClickOutside = (e) => {
      if (healthRef.current && !healthRef.current.contains(e.target)) {
        setHealthPopoverOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  return (
    <aside className={`app-sidebar ${collapsed ? 'collapsed' : ''}`} aria-label="Main Navigation">
      {/* Brand Header */}
      <div className="sidebar-brand-container">
        <Link to="/" className="sidebar-brand-anchor" title="Social Sherlock — Home">
          <div className="brand-mark">
            <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2">
              <circle cx="11" cy="11" r="8" />
              <line x1="21" y1="21" x2="16.65" y2="16.65" />
              <circle cx="11" cy="11" r="3" fill="currentColor" stroke="none" />
            </svg>
          </div>
          {!collapsed && (
            <div className="brand-text-stack">
              <span className="brand-name">SOCIAL SHERLOCK</span>
              <span className="brand-subtitle">Social Intelligence</span>
            </div>
          )}
        </Link>
        <button
          type="button"
          className="sidebar-collapse-toggle"
          onClick={onToggle}
          title={collapsed ? 'Expand sidebar (Ctrl+B)' : 'Collapse sidebar (Ctrl+B)'}
          aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        >
          <FiSidebar size={14} style={{ transform: collapsed ? 'scaleX(-1)' : 'none' }} />
        </button>
      </div>

      {/* Nav Groups */}
      <nav className="sidebar-nav-scroll">
        {navGroups.map((group) => (
          <div key={group.section} className="sidebar-nav-group">
            {!collapsed && (
              <div className="sidebar-group-heading">
                {group.section}
              </div>
            )}
            <div className="sidebar-group-items">
              {group.items.map((item) => {
                const isActive = location.pathname === item.path ||
                  (item.path !== '/' && location.pathname.startsWith(item.path + '/'));
                return (
                  <Link
                    key={item.path}
                    to={item.path}
                    className={`sidebar-nav-item ${isActive ? 'active' : ''}`}
                    title={collapsed ? item.label : undefined}
                  >
                    <span className="sidebar-item-icon">{item.icon}</span>
                    {!collapsed && <span className="sidebar-item-label">{item.label}</span>}
                  </Link>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      {/* One-Line Health Footer & Popover */}
      <div className="sidebar-health-footer" ref={healthRef}>
        <button
          type="button"
          className="health-footer-btn"
          onClick={() => setHealthPopoverOpen(!healthPopoverOpen)}
          title="Click to view detailed system telemetry"
          aria-expanded={healthPopoverOpen}
        >
          <span className="health-status-dot" style={{ backgroundColor: statusColor }} />
          {!collapsed && (
            <>
              <span className="health-status-text">{statusLabel}</span>
              <span className="health-caret">›</span>
            </>
          )}
        </button>

        {healthPopoverOpen && (
          <div className="health-popover">
            <div className="health-popover-header">
              <span className="popover-title">SYSTEM STATUS</span>
              <span className={`popover-badge ${isDegraded ? 'warning' : 'ok'}`}>
                {isDegraded ? 'DEGRADED' : 'OPERATIONAL'}
              </span>
            </div>
            <div className="health-popover-list">
              <div className="health-service-row">
                <span className="service-name">PostgreSQL 16 (:5436)</span>
                <span className="service-status ok">Connected</span>
              </div>
              <div className="health-service-row">
                <span className="service-name">Qdrant Vector (:6333)</span>
                <span className="service-status ok">Ready</span>
              </div>
              <div className="health-service-row">
                <span className="service-name">FalkorDB Graph</span>
                <span className="service-status ok">Connected</span>
              </div>
              <div className="health-service-row">
                <span className="service-name">Fleet Workers</span>
                <span className="service-status">7 Personas</span>
              </div>
              <div className="health-service-row">
                <span className="service-name">Inference Gatekeeper</span>
                <span className="service-status">Agentic AI</span>
              </div>
            </div>
          </div>
        )}
      </div>
    </aside>
  );
}
