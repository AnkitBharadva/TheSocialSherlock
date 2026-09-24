import React, { useState, useEffect } from 'react';
import { BrowserRouter, Routes, Route, Navigate, Link, useLocation, useNavigate } from 'react-router-dom';
import {
  FiShield,
  FiUsers,
  FiDatabase,
  FiLayers,
  FiRadio,
  FiCpu,
  FiLogOut,
  FiActivity,
  FiSidebar,
  FiGlobe,
  FiMessageSquare,
  FiSend,
  FiYoutube,
  FiInstagram,
  FiFacebook,
  FiTwitter,
  FiUserPlus,
  FiSearch,
  FiCheck,
  FiCopy,
  FiRefreshCw,
  FiLock,
  FiUnlock,
  FiX,
  FiKey,
  FiAlertTriangle,
  FiMail,
  FiUserCheck,
  FiEye,
  FiEyeOff,
  FiArrowUp,
  FiArrowDown,
  FiFilter,
  FiTrendingUp,
  FiSettings,
  FiArchive,
  FiShare2
} from 'react-icons/fi';
import { api, saveAuth, getUser, logout, isAuthenticated } from './api';
import InvestigationVaultView from './components/InvestigationVaultView';
import PostgresVaultExplorer from './components/PostgresVaultExplorer';
import RealTimeTrendRadar from './components/RealTimeTrendRadar';
import CyberCommandDashboard from './components/CyberCommandDashboard';
import FleetStudio from './components/FleetStudio';
import FleetDataVault from './components/FleetDataVault';
import FleetNetworkGraph from './components/FleetNetworkGraph';
import FleetAutoSync from './components/FleetAutoSync';
import FleetProxyHub from './components/FleetProxyHub';
import FleetCookiePool from './components/FleetCookiePool';
import ConfigurationPanel from './components/ConfigurationPanel';

/* ═══════════════════════════════════════════════════════════════════════════
   TRINETRA — OSINT Intelligence Platform
   Full-featured React SPA with dashboard, scans, targets, chat, user mgmt
   ═══════════════════════════════════════════════════════════════════════════ */

// ─── Login Page ──────────────────────────────────────────────────────────────
function LoginPage() {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();

  const handleLogin = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    try {
      const data = await api.login({ username, password });
      saveAuth(data);
      navigate('/');
    } catch (err) {
      setError(err.message || 'Login failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="login-container">
      <div className="login-card">
        <div style={{ textAlign: 'center', marginBottom: 24 }}>
          <div style={{
            width: 56, height: 56, borderRadius: 14,
            background: 'linear-gradient(135deg, var(--accent-cyan), var(--accent-blue))',
            display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
            fontSize: 28, fontWeight: 800, color: 'white', marginBottom: 16,
            boxShadow: '0 0 20px var(--accent-cyan-subtle)',
          }}>S</div>
        </div>
        <h1>SOCIAL SHERLOCK</h1>
        <p className="subtitle">AI-Driven Social Media Intelligence</p>
        {error && <div className="error-msg">{error}</div>}
        <form onSubmit={handleLogin}>
          <div className="input-group">
            <label>Username</label>
            <input className="input" value={username} onChange={e => setUsername(e.target.value)} placeholder="admin" required />
          </div>
          <div className="input-group">
            <label>Password</label>
            <input className="input" type="password" value={password} onChange={e => setPassword(e.target.value)} placeholder="••••••••" required />
          </div>
          <button className="btn btn-primary" type="submit" disabled={loading}>
            {loading ? '⏳ Authenticating...' : '🔐 Sign In'}
          </button>
        </form>
        <div style={{ textAlign: 'center', marginTop: 16, fontSize: 12, color: 'var(--text-muted)' }}>
          Default: admin / admin123
        </div>
      </div>
    </div>
  );
}

// ─── Dashboard Page ──────────────────────────────────────────────────────────
function DashboardPage() {
  const [stats, setStats] = useState(null);
  const [health, setHealth] = useState(null);

  useEffect(() => {
    api.getStats().then(setStats).catch(console.error);
    api.getHealth().then(setHealth).catch(console.error);
  }, []);

  return (
    <div>
      <h2 style={{ fontSize: 22, fontWeight: 700, marginBottom: 24 }}>📊 Command Dashboard</h2>

      {/* Stats Grid */}
      <div className="stats-grid">
        <div className="stat-card cyan">
          <div className="stat-icon cyan">🔍</div>
          <div>
            <div className="stat-value">{stats?.total_scans || 0}</div>
            <div className="stat-label">Total Scans</div>
          </div>
        </div>
        <div className="stat-card green">
          <div className="stat-icon green">✅</div>
          <div>
            <div className="stat-value">{stats?.completed_scans || 0}</div>
            <div className="stat-label">Completed</div>
          </div>
        </div>
        <div className="stat-card red">
          <div className="stat-icon red">⚠️</div>
          <div>
            <div className="stat-value">{stats?.high_threat_count || 0}</div>
            <div className="stat-label">High Threat</div>
          </div>
        </div>
        <div className="stat-card amber">
          <div className="stat-icon amber">🎯</div>
          <div>
            <div className="stat-value">{stats?.total_targets || 0}</div>
            <div className="stat-label">Targets</div>
          </div>
        </div>
        <div className="stat-card purple">
          <div className="stat-icon purple">👤</div>
          <div>
            <div className="stat-value">{stats?.total_users || 0}</div>
            <div className="stat-label">Users</div>
          </div>
        </div>
      </div>

      {/* Service Health */}
      <div className="card" style={{ marginBottom: 24 }}>
        <div className="card-header"><span className="card-title">🏥 Service Health</span></div>
        {health ? (
          <div style={{ display: 'flex', gap: 24, flexWrap: 'wrap' }}>
            {Object.entries(health.services || {}).map(([name, status]) => (
              <div key={name} style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <div style={{
                  width: 10, height: 10, borderRadius: '50%',
                  background: status === 'connected' || status === 'green' ? 'var(--accent-green)' : 'var(--accent-red)',
                  boxShadow: `0 0 8px ${status === 'connected' || status === 'green' ? 'var(--accent-green-glow)' : 'var(--accent-red-glow)'}`,
                }} />
                <span style={{ fontSize: 14, fontWeight: 500 }}>{name}</span>
                <span className={`badge ${status === 'connected' || status === 'green' ? 'green' : 'red'}`}>
                  {status}
                </span>
              </div>
            ))}
          </div>
        ) : <div style={{ color: 'var(--text-muted)' }}>Loading...</div>}
      </div>

      {/* Recent Scans */}
      <div className="card">
        <div className="card-header"><span className="card-title">🕐 Recent Scans</span></div>
        <table className="data-table">
          <thead>
            <tr><th>URL</th><th>Threat</th><th>Status</th><th>Time</th></tr>
          </thead>
          <tbody>
            {(stats?.recent_scans || []).map(scan => (
              <tr key={scan.id}>
                <td style={{ maxWidth: 300, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', fontFamily: 'var(--font-mono)', fontSize: 13 }}>
                  {scan.url || '—'}
                </td>
                <td>
                  <ThreatBadge score={scan.threat_score} />
                </td>
                <td><StatusBadge status={scan.status} /></td>
                <td style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                  {scan.created_at ? new Date(scan.created_at).toLocaleString() : '—'}
                </td>
              </tr>
            ))}
            {(!stats?.recent_scans || stats.recent_scans.length === 0) && (
              <tr><td colSpan={4} style={{ textAlign: 'center', color: 'var(--text-muted)', padding: 40 }}>No scans yet. Trigger your first scan from the Targets page.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

// ─── Targets Page ────────────────────────────────────────────────────────────
function TargetsPage() {
  const [targets, setTargets] = useState([]);
  const [url, setUrl] = useState('');
  const [platform, setPlatform] = useState('web');
  const [label, setLabel] = useState('');
  const [loading, setLoading] = useState(false);
  const user = getUser();

  const loadTargets = () => api.getTargets('active_only=false').then(setTargets).catch(console.error);
  useEffect(() => { loadTargets(); }, []);

  const addTarget = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      await api.createTarget({ url, platform, label: label || null });
      setUrl(''); setLabel('');
      loadTargets();
    } catch (err) { alert(err.message); }
    finally { setLoading(false); }
  };

  const scanTarget = async (target) => {
    try {
      const result = await api.triggerScan({ target_id: target.id, url: target.url });
      alert(`Scan triggered! ID: ${result.scan_id}`);
    } catch (err) { alert(err.message); }
  };

  const deleteTarget = async (id) => {
    if (!confirm('Deactivate this target?')) return;
    try { await api.deleteTarget(id); loadTargets(); }
    catch (err) { alert(err.message); }
  };

  const canWrite = user?.role === 'superuser' || user?.role === 'analyst';

  return (
    <div>
      <h2 style={{ fontSize: 22, fontWeight: 700, marginBottom: 24 }}>🎯 Target Management</h2>

      {canWrite && (
        <div className="card" style={{ marginBottom: 24 }}>
          <div className="card-header"><span className="card-title">Add New Target</span></div>
          <form onSubmit={addTarget} style={{ display: 'flex', gap: 12, flexWrap: 'wrap', alignItems: 'flex-end' }}>
            <div className="input-group" style={{ flex: 2, minWidth: 250 }}>
              <label>URL</label>
              <input className="input" value={url} onChange={e => setUrl(e.target.value)} placeholder="https://example.com" required />
            </div>
            <div className="input-group" style={{ flex: 1, minWidth: 150 }}>
              <label>Platform</label>
              <select value={platform} onChange={e => setPlatform(e.target.value)} style={{ padding: '10px 14px' }}>
                <option value="web">Web</option>
                <option value="twitter">Twitter / X</option>
                <option value="instagram">Instagram</option>
                <option value="telegram">Telegram</option>
                <option value="reddit">Reddit</option>
                <option value="youtube">YouTube</option>
                <option value="facebook">Facebook</option>
                <option value="discord">Discord</option>
              </select>
            </div>
            <div className="input-group" style={{ flex: 1, minWidth: 150 }}>
              <label>Label</label>
              <input className="input" value={label} onChange={e => setLabel(e.target.value)} placeholder="Optional name" />
            </div>
            <button className="btn btn-primary" type="submit" disabled={loading}>
              {loading ? '⏳' : '➕'} Add Target
            </button>
          </form>
        </div>
      )}

      <div className="card">
        <table className="data-table">
          <thead>
            <tr><th>URL</th><th>Platform</th><th>Label</th><th>Status</th><th>Actions</th></tr>
          </thead>
          <tbody>
            {targets.map(t => (
              <tr key={t.id}>
                <td style={{ fontFamily: 'var(--font-mono)', fontSize: 13, maxWidth: 300, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{t.url}</td>
                <td><PlatformBadge platform={t.platform} /></td>
                <td>{t.label || '—'}</td>
                <td>{t.is_active ? <span className="badge green">Active</span> : <span className="badge gray">Inactive</span>}</td>
                <td style={{ display: 'flex', gap: 8 }}>
                  <button className="btn btn-primary btn-sm" onClick={() => scanTarget(t)}>🔍 Scan</button>
                  {user?.role === 'superuser' && (
                    <button className="btn btn-danger btn-sm" onClick={() => deleteTarget(t.id)}>🗑️</button>
                  )}
                </td>
              </tr>
            ))}
            {targets.length === 0 && (
              <tr><td colSpan={5} style={{ textAlign: 'center', color: 'var(--text-muted)', padding: 40 }}>No targets configured.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

// ─── Scans Page ──────────────────────────────────────────────────────────────
function ScansPage() {
  const [scans, setScans] = useState([]);
  const [selectedScan, setSelectedScan] = useState(null);
  const [adhocUrl, setAdhocUrl] = useState('');

  useEffect(() => { api.getScans().then(setScans).catch(console.error); }, []);

  const viewDetail = async (id) => {
    try {
      const detail = await api.getScanDetail(id);
      setSelectedScan(detail);
    } catch (err) { alert(err.message); }
  };

  const triggerAdhoc = async () => {
    if (!adhocUrl) return;
    try {
      const result = await api.triggerScan({ url: adhocUrl });
      alert(`Scan triggered! ID: ${result.scan_id}`);
      setAdhocUrl('');
      api.getScans().then(setScans);
    } catch (err) { alert(err.message); }
  };

  return (
    <div>
      <h2 style={{ fontSize: 22, fontWeight: 700, marginBottom: 24 }}>🔍 Scan History</h2>

      {/* Adhoc Scan */}
      <div className="card" style={{ marginBottom: 24 }}>
        <div className="card-header"><span className="card-title">Quick Scan</span></div>
        <div style={{ display: 'flex', gap: 12 }}>
          <input className="input" value={adhocUrl} onChange={e => setAdhocUrl(e.target.value)} placeholder="Enter URL to scan..." style={{ flex: 1 }} />
          <button className="btn btn-primary" onClick={triggerAdhoc}>🚀 Launch Scan</button>
        </div>
      </div>

      {/* Scan Results Table */}
      <div className="card" style={{ marginBottom: 24 }}>
        <table className="data-table">
          <thead>
            <tr><th>URL</th><th>Platform</th><th>Type</th><th>Threat</th><th>Status</th><th>Duration</th><th>Actions</th></tr>
          </thead>
          <tbody>
            {scans.map(s => (
              <tr key={s.id}>
                <td style={{ fontFamily: 'var(--font-mono)', fontSize: 12, maxWidth: 250, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{s.source_url || '—'}</td>
                <td><PlatformBadge platform={s.platform} /></td>
                <td><span className="badge gray">{s.content_type || '—'}</span></td>
                <td><ThreatBadge score={s.threat_score} /></td>
                <td><StatusBadge status={s.status} /></td>
                <td style={{ fontSize: 12, fontFamily: 'var(--font-mono)' }}>{s.duration_seconds ? `${s.duration_seconds.toFixed(1)}s` : '—'}</td>
                <td><button className="btn btn-ghost btn-sm" onClick={() => viewDetail(s.id)}>📋 View</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Detail Panel */}
      {selectedScan && (
        <div className="card">
          <div className="card-header">
            <span className="card-title">📋 Scan Detail: {selectedScan.title || selectedScan.source_url}</span>
            <button className="btn btn-ghost btn-sm" onClick={() => setSelectedScan(null)}>✕ Close</button>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16, marginBottom: 16 }}>
            <div><strong>URL:</strong> <span style={{ fontFamily: 'var(--font-mono)', fontSize: 13 }}>{selectedScan.source_url}</span></div>
            <div><strong>Platform:</strong> <PlatformBadge platform={selectedScan.platform} /></div>
            <div><strong>Threat Score:</strong> <ThreatBadge score={selectedScan.threat_score} /></div>
            <div><strong>Status:</strong> <StatusBadge status={selectedScan.status} /></div>
          </div>
          {selectedScan.body_text && (
            <div style={{ marginBottom: 16 }}>
              <strong>Extracted Text (preview):</strong>
              <pre style={{ background: 'rgba(0,0,0,0.3)', padding: 12, borderRadius: 8, maxHeight: 200, overflow: 'auto', fontSize: 12, fontFamily: 'var(--font-mono)', whiteSpace: 'pre-wrap', marginTop: 8 }}>
                {selectedScan.body_text}
              </pre>
            </div>
          )}
          {selectedScan.logs?.length > 0 && (
            <div>
              <strong>Pipeline Logs:</strong>
              <table className="data-table" style={{ marginTop: 8 }}>
                <thead><tr><th>Node</th><th>Status</th><th>Duration</th><th>Error</th></tr></thead>
                <tbody>
                  {selectedScan.logs.map((log, i) => (
                    <tr key={i}>
                      <td><span className="badge cyan">{log.node}</span></td>
                      <td><StatusBadge status={log.status} /></td>
                      <td style={{ fontSize: 12, fontFamily: 'var(--font-mono)' }}>{log.duration_ms ? `${log.duration_ms}ms` : '—'}</td>
                      <td style={{ fontSize: 12, color: log.error ? 'var(--accent-red)' : 'var(--text-muted)' }}>{log.error || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

// ─── Chat Page ───────────────────────────────────────────────────────────────
function ChatPage() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [sessionId, setSessionId] = useState(null);

  const sendMessage = async (e) => {
    e.preventDefault();
    if (!input.trim() || loading) return;

    const userMsg = input.trim();
    setInput('');
    setMessages(prev => [...prev, { role: 'user', content: userMsg }]);
    setLoading(true);

    try {
      const result = await api.sendChat({
        message: userMsg,
        session_id: sessionId,
        top_k: 10,
      });
      setSessionId(result.session_id);
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: result.response,
        sources: result.sources,
      }]);
    } catch (err) {
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: `❌ Error: ${err.message}`,
      }]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="chat-container">
      <h2 style={{ fontSize: 22, fontWeight: 700, marginBottom: 16, flexShrink: 0 }}>
        🤖 Social Sherlock Intelligence Chat
      </h2>

      <div className="chat-messages" id="chatMessages">
        {messages.length === 0 && (
          <div style={{ textAlign: 'center', padding: 60, color: 'var(--text-muted)' }}>
            <div style={{ fontSize: 48, marginBottom: 16 }}>🛡️</div>
            <h3 style={{ color: 'var(--text-secondary)', marginBottom: 8 }}>Welcome to Social Sherlock</h3>
            <p>Ask questions about your social intelligence data.</p>
            <p style={{ fontSize: 13, marginTop: 12 }}>Try: "What trends have been detected across platforms?"</p>
          </div>
        )}

        {messages.map((msg, i) => (
          <div key={i} className={`chat-message ${msg.role}`}>
            <div style={{ whiteSpace: 'pre-wrap' }}>{msg.content}</div>
            {msg.sources?.length > 0 && (
              <div style={{ marginTop: 12, paddingTop: 8, borderTop: '1px solid var(--border-color)', fontSize: 12 }}>
                <strong>Sources ({msg.sources.length}):</strong>
                {msg.sources.slice(0, 5).map((s, j) => (
                  <div key={j} style={{ marginTop: 4, color: 'var(--text-muted)' }}>
                    [{j + 1}] {s.url} (relevance: {s.relevance})
                  </div>
                ))}
              </div>
            )}
          </div>
        ))}

        {loading && (
          <div className="chat-message assistant" style={{ opacity: 0.6 }}>
            ⏳ Analyzing intelligence data...
          </div>
        )}
      </div>

      <form className="chat-input-area" onSubmit={sendMessage}>
        <input
          className="input"
          value={input}
          onChange={e => setInput(e.target.value)}
          placeholder="Enter your intelligence query..."
          disabled={loading}
        />
        <button className="btn btn-primary" type="submit" disabled={loading || !input.trim()}>
          🔍 Analyze
        </button>
      </form>
    </div>
  );
}

// ─── Users Page (Superuser Only) ─────────────────────────────────────────────
function UsersPage() {
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [roleFilter, setRoleFilter] = useState('ALL');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [sortField, setSortField] = useState('created_at');
  const [sortDirection, setSortDirection] = useState('desc');
  const [showAddModal, setShowAddModal] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [copiedId, setCopiedId] = useState(null);
  const [actionLoadingId, setActionLoadingId] = useState(null);
  const [feedbackMsg, setFeedbackMsg] = useState(null);

  const currentUser = getUser();

  // Form states for new operator
  const [newUsername, setNewUsername] = useState('');
  const [newEmail, setNewEmail] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [newRole, setNewRole] = useState('analyst');
  const [provisionLoading, setProvisionLoading] = useState(false);

  const loadUsers = async () => {
    try {
      setRefreshing(true);
      const data = await api.getUsers();
      setUsers(Array.isArray(data) ? data : []);
    } catch (err) {
      console.error(err);
      setFeedbackMsg({ type: 'error', text: err.message || 'Failed to sync operator directory.' });
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    loadUsers();
  }, []);

  const handleSort = (field) => {
    if (sortField === field) {
      setSortDirection((prev) => (prev === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortField(field);
      setSortDirection('asc');
    }
  };

  const changeRole = async (userId, role) => {
    try {
      setActionLoadingId(userId);
      await api.updateUserRole(userId, role);
      setFeedbackMsg({ type: 'success', text: `Security clearance updated to ${role.toUpperCase()}.` });
      await loadUsers();
    } catch (err) {
      setFeedbackMsg({ type: 'error', text: err.message || 'Failed to modify role clearance.' });
    } finally {
      setActionLoadingId(null);
    }
  };

  const toggleActive = async (userId, currentStatus) => {
    try {
      setActionLoadingId(userId);
      await api.toggleUser(userId);
      setFeedbackMsg({ 
        type: 'success', 
        text: `Operator access status ${currentStatus ? 'suspended' : 're-activated'}.` 
      });
      await loadUsers();
    } catch (err) {
      setFeedbackMsg({ type: 'error', text: err.message || 'Failed to toggle operator access.' });
    } finally {
      setActionLoadingId(null);
    }
  };

  const handleCreateUser = async (e) => {
    e.preventDefault();
    if (!newUsername.trim() || !newPassword || !newEmail.trim()) {
      setFeedbackMsg({ type: 'error', text: 'All operator dossier credentials are required.' });
      return;
    }

    setProvisionLoading(true);
    setFeedbackMsg(null);
    try {
      await api.register({
        username: newUsername.trim(),
        email: newEmail.trim(),
        password: newPassword,
        role: newRole,
      });
      setFeedbackMsg({ 
        type: 'success', 
        text: `Operator @${newUsername.trim()} provisioned with ${newRole.toUpperCase()} clearance.` 
      });
      setNewUsername('');
      setNewEmail('');
      setNewPassword('');
      setNewRole('analyst');
      setShowAddModal(false);
      await loadUsers();
    } catch (err) {
      setFeedbackMsg({ type: 'error', text: err.message || 'Failed to provision operator dossier.' });
    } finally {
      setProvisionLoading(false);
    }
  };

  const handleCopy = (text, id) => {
    navigator.clipboard.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 2000);
  };

  // KPI Calculations
  const totalUsers = users.length;
  const activeUsers = users.filter((u) => u.is_active).length;
  const superusers = users.filter((u) => u.role === 'superuser').length;
  const analysts = users.filter((u) => u.role === 'analyst').length;
  const viewers = users.filter((u) => u.role === 'viewer').length;

  // Filtered & Sorted List
  const filteredUsers = users.filter((u) => {
    const q = searchQuery.toLowerCase().trim();
    const matchesSearch = !q || 
      (u.username && u.username.toLowerCase().includes(q)) ||
      (u.email && u.email.toLowerCase().includes(q)) ||
      (u.id && u.id.toLowerCase().includes(q));

    const matchesRole = roleFilter === 'ALL' || u.role === roleFilter;
    const matchesStatus = statusFilter === 'ALL' || 
      (statusFilter === 'active' && u.is_active) ||
      (statusFilter === 'disabled' && !u.is_active);

    return matchesSearch && matchesRole && matchesStatus;
  });

  const sortedUsers = [...filteredUsers].sort((a, b) => {
    let valA = a[sortField];
    let valB = b[sortField];
    if (sortField === 'username' || sortField === 'email' || sortField === 'role') {
      valA = (valA || '').toLowerCase();
      valB = (valB || '').toLowerCase();
      return sortDirection === 'asc' ? valA.localeCompare(valB) : valB.localeCompare(valA);
    }
    if (sortField === 'is_active') {
      const numA = a.is_active ? 1 : 0;
      const numB = b.is_active ? 1 : 0;
      return sortDirection === 'asc' ? numA - numB : numB - numA;
    }
    if (sortField === 'created_at') {
      const dateA = new Date(a.created_at || 0).getTime();
      const dateB = new Date(b.created_at || 0).getTime();
      return sortDirection === 'asc' ? dateA - dateB : dateB - dateA;
    }
    return 0;
  });

  return (
    <div className="users-view-wrapper">
      {/* ─── Header Operations Banner ─── */}
      <div className="users-header-banner">
        <div className="users-header-info">
          <div className="users-header-shield">
            <FiShield size={24} />
          </div>
          <div>
            <div className="users-header-tag">SOCIAL SHERLOCK // ACCESS CONTROL &amp; RBAC</div>
            <h1 className="users-header-title">Operator &amp; Personnel Directory</h1>
            <p className="users-header-subtitle">
              Manage authenticated intelligence dossiers, assign hierarchical clearance levels, and audit system authorization.
            </p>
          </div>
        </div>

        <div className="users-header-actions">
          <button 
            className="users-btn users-btn-secondary" 
            onClick={loadUsers} 
            disabled={refreshing}
            title="Synchronize user directory"
          >
            <FiRefreshCw size={13} className={refreshing ? 'spin-anim' : ''} />
            <span>{refreshing ? 'Syncing...' : 'Sync Registry'}</span>
          </button>
          
          <button 
            className={`users-btn users-btn-primary ${showAddModal ? 'active' : ''}`}
            onClick={() => setShowAddModal(!showAddModal)}
          >
            {showAddModal ? <FiX size={14} /> : <FiUserPlus size={14} />}
            <span>{showAddModal ? 'Close Form' : 'Provision Operator'}</span>
          </button>
        </div>
      </div>

      {/* ─── Feedback Notification Banner ─── */}
      {feedbackMsg && (
        <div className={`users-feedback-banner ${feedbackMsg.type}`}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            {feedbackMsg.type === 'success' ? <FiCheck size={16} /> : <FiAlertTriangle size={16} />}
            <span>{feedbackMsg.text}</span>
          </div>
          <button 
            onClick={() => setFeedbackMsg(null)}
            style={{ background: 'none', border: 'none', color: 'inherit', cursor: 'pointer', padding: 0 }}
          >
            <FiX size={14} />
          </button>
        </div>
      )}

      {/* ─── Provisioning Drawer Panel ─── */}
      {showAddModal && (
        <div className="users-provision-card">
          <div className="users-provision-header">
            <div className="users-provision-title">
              <FiKey size={16} color="#1f6cc6" />
              <span>COMMISSION NEW PERSONNEL DOSSIER</span>
            </div>
            <button
              onClick={() => setShowAddModal(false)}
              style={{ background: 'none', border: 'none', color: '#b0d1c6', cursor: 'pointer' }}
            >
              <FiX size={16} />
            </button>
          </div>

          <form onSubmit={handleCreateUser} style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <div className="users-provision-grid">
              <div className="users-input-box">
                <label>Operator Username / Call-sign</label>
                <input
                  type="text"
                  placeholder="e.g. agent.mirage"
                  value={newUsername}
                  onChange={(e) => setNewUsername(e.target.value)}
                  required
                />
              </div>

              <div className="users-input-box">
                <label>Official Email Address</label>
                <input
                  type="email"
                  placeholder="e.g. mirage@sherlock.vault"
                  value={newEmail}
                  onChange={(e) => setNewEmail(e.target.value)}
                  required
                />
              </div>

              <div className="users-input-box">
                <label>Access Key / Initial Password</label>
                <div className="users-input-box-pass">
                  <input
                    type={showPassword ? 'text' : 'password'}
                    placeholder="••••••••••••"
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    required
                  />
                  <button
                    type="button"
                    className="users-pass-toggle-btn"
                    onClick={() => setShowPassword(!showPassword)}
                    title={showPassword ? 'Hide password' : 'Show password'}
                    tabIndex={-1}
                  >
                    {showPassword ? <FiEyeOff size={14} /> : <FiEye size={14} />}
                  </button>
                </div>
              </div>

              <div className="users-input-box">
                <label>Security Clearance Tier</label>
                <select 
                  value={newRole} 
                  onChange={(e) => setNewRole(e.target.value)}
                >
                  <option value="analyst">Analyst (Scans, Targets &amp; Ingestion)</option>
                  <option value="viewer">Viewer (Read-Only Telemetry &amp; Dossiers)</option>
                  <option value="superuser">Superuser (Full Vault Administration)</option>
                </select>
              </div>
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px', marginTop: '6px' }}>
              <button
                type="button"
                className="users-btn users-btn-secondary"
                onClick={() => setShowAddModal(false)}
              >
                Cancel
              </button>
              <button
                type="submit"
                className="users-btn users-btn-primary"
                disabled={provisionLoading}
              >
                {provisionLoading ? (
                  <>
                    <FiRefreshCw size={13} className="spin-anim" />
                    <span>Provisioning...</span>
                  </>
                ) : (
                  <>
                    <FiCheck size={13} />
                    <span>Commit Clearance</span>
                  </>
                )}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* ─── KPI Metric Cards Deck ─── */}
      <div className="users-kpi-deck">
        {/* Total Personnel */}
        <div className="users-kpi-card">
          <div className="users-kpi-top">
            <span className="users-kpi-label">TOTAL OPERATORS</span>
            <div 
              className="users-kpi-icon-pill" 
              style={{ backgroundColor: 'rgba(31, 108, 198, 0.15)', color: '#1f6cc6', border: '1px solid rgba(31, 108, 198, 0.35)' }}
            >
              <FiUsers />
            </div>
          </div>
          <div className="users-kpi-value">{totalUsers}</div>
          <div className="users-kpi-subtext">
            <span>REGISTERED DOSSIERS</span>
          </div>
        </div>

        {/* Operational Status */}
        <div className="users-kpi-card">
          <div className="users-kpi-top">
            <span className="users-kpi-label">ACTIVE / OPERATIONAL</span>
            <div 
              className="users-kpi-icon-pill" 
              style={{ backgroundColor: 'rgba(68, 243, 67, 0.15)', color: '#44f343', border: '1px solid rgba(68, 243, 67, 0.35)' }}
            >
              <FiUserCheck />
            </div>
          </div>
          <div className="users-kpi-value" style={{ color: '#44f343' }}>{activeUsers}</div>
          <div className="users-kpi-subtext" style={{ color: '#44f343' }}>
            <span className="users-status-dot pulse" style={{ backgroundColor: '#44f343' }} />
            <span>{totalUsers > 0 ? ((activeUsers / totalUsers) * 100).toFixed(0) : 100}% OPERATIONAL RATE</span>
          </div>
        </div>

        {/* Master Clearances */}
        <div className="users-kpi-card">
          <div className="users-kpi-top">
            <span className="users-kpi-label">TIER-1 SUPERUSERS</span>
            <div 
              className="users-kpi-icon-pill" 
              style={{ backgroundColor: 'rgba(241, 157, 25, 0.15)', color: '#f19d19', border: '1px solid rgba(241, 157, 25, 0.35)' }}
            >
              <FiLock />
            </div>
          </div>
          <div className="users-kpi-value" style={{ color: '#f19d19' }}>{superusers}</div>
          <div className="users-kpi-subtext">
            <span>ADMINISTRATIVE ROOT CLEARANCES</span>
          </div>
        </div>

        {/* Analysts & Viewers */}
        <div className="users-kpi-card">
          <div className="users-kpi-top">
            <span className="users-kpi-label">ANALYSTS / VIEWERS</span>
            <div 
              className="users-kpi-icon-pill" 
              style={{ backgroundColor: 'rgba(176, 209, 198, 0.15)', color: '#b0d1c6', border: '1px solid rgba(176, 209, 198, 0.35)' }}
            >
              <FiActivity />
            </div>
          </div>
          <div className="users-kpi-value" style={{ color: '#b0d1c6' }}>{analysts} <span style={{ fontSize: '14px', color: '#728780' }}>/ {viewers}</span></div>
          <div className="users-kpi-subtext">
            <span>OPERATIONS &amp; TELEMETRY ACCESS</span>
          </div>
        </div>
      </div>

      {/* ─── Search & Clearance Filter Strip ─── */}
      <div className="users-filter-strip">
        <div className="users-search-input-wrap">
          <FiSearch size={14} color="#b0d1c6" />
          <input
            type="text"
            placeholder="Search by operator handle, email, or UUID..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
          {searchQuery && (
            <button
              onClick={() => setSearchQuery('')}
              style={{ background: 'none', border: 'none', color: '#728780', cursor: 'pointer', padding: 0 }}
            >
              <FiX size={13} />
            </button>
          )}
        </div>

        {/* Clearance Level Pills */}
        <div className="users-role-pills">
          <button
            className={`users-role-pill-btn ${roleFilter === 'ALL' ? 'active' : ''}`}
            onClick={() => setRoleFilter('ALL')}
          >
            ALL ({totalUsers})
          </button>
          <button
            className={`users-role-pill-btn ${roleFilter === 'superuser' ? 'active' : ''}`}
            onClick={() => setRoleFilter('superuser')}
            style={roleFilter === 'superuser' ? { color: '#f19d19', borderColor: '#f19d19', backgroundColor: 'rgba(241, 157, 25, 0.18)' } : {}}
          >
            SUPERUSER ({superusers})
          </button>
          <button
            className={`users-role-pill-btn ${roleFilter === 'analyst' ? 'active' : ''}`}
            onClick={() => setRoleFilter('analyst')}
          >
            ANALYST ({analysts})
          </button>
          <button
            className={`users-role-pill-btn ${roleFilter === 'viewer' ? 'active' : ''}`}
            onClick={() => setRoleFilter('viewer')}
            style={roleFilter === 'viewer' ? { color: '#b0d1c6', borderColor: '#b0d1c6', backgroundColor: 'rgba(176, 209, 198, 0.18)' } : {}}
          >
            VIEWER ({viewers})
          </button>
        </div>

        {/* Status Filter */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            style={{
              backgroundColor: 'rgba(8, 12, 20, 0.85)',
              border: '1px solid #444444',
              color: '#b0d1c6',
              padding: '6px 12px',
              borderRadius: '6px',
              fontSize: '11px',
              fontFamily: 'var(--font-mono)',
              fontWeight: 700,
              cursor: 'pointer',
              outline: 'none',
            }}
          >
            <option value="ALL">ALL STATUSES</option>
            <option value="active">OPERATIONAL ONLY</option>
            <option value="disabled">SUSPENDED ONLY</option>
          </select>

          <span 
            style={{ 
              fontSize: '11px', 
              fontFamily: 'var(--font-mono)', 
              color: '#728780',
              padding: '2px 8px',
              borderRadius: '4px',
              backgroundColor: 'rgba(255, 255, 255, 0.04)',
              border: '1px solid rgba(68, 68, 68, 0.5)'
            }}
          >
            {sortedUsers.length} OF {totalUsers}
          </span>
        </div>
      </div>

      {/* ─── Modern Operator Table ─── */}
      <div className="users-table-card">
        {loading ? (
          <div style={{ padding: '60px 20px', textAlign: 'center', color: '#b0d1c6', fontFamily: 'var(--font-mono)' }}>
            <FiRefreshCw size={24} className="spin-anim" style={{ marginBottom: '12px', color: '#1f6cc6' }} />
            <div>SYNCHRONIZING OPERATOR REGISTRY...</div>
          </div>
        ) : sortedUsers.length === 0 ? (
          <div className="users-empty-state">
            <FiShield size={36} color="#444444" />
            <div style={{ fontSize: '13px', fontWeight: 700, color: '#f8fafc' }}>
              [NO MATCHING OPERATOR DOSSIERS FOUND]
            </div>
            <div style={{ fontSize: '11px', color: '#728780', maxWidth: '380px' }}>
              No identity records matched your active filter criteria. Clear search queries or adjust clearance filters.
            </div>
            <button
              className="users-btn users-btn-secondary"
              onClick={() => { setSearchQuery(''); setRoleFilter('ALL'); setStatusFilter('ALL'); }}
              style={{ marginTop: '8px' }}
            >
              Reset Filters
            </button>
          </div>
        ) : (
          <table className="users-table">
            <thead>
              <tr>
                <th 
                  className={`sortable ${sortField === 'username' ? 'sorted' : ''}`}
                  onClick={() => handleSort('username')}
                  title="Click to sort by Operator Username"
                >
                  <div style={{ display: 'inline-flex', alignItems: 'center', gap: '5px' }}>
                    <span>OPERATOR DOSSIER</span>
                    {sortField === 'username' ? (
                      sortDirection === 'asc' ? <FiArrowUp size={12} /> : <FiArrowDown size={12} />
                    ) : null}
                  </div>
                </th>
                <th 
                  className={`sortable ${sortField === 'role' ? 'sorted' : ''}`}
                  onClick={() => handleSort('role')}
                  title="Click to sort by Security Clearance"
                >
                  <div style={{ display: 'inline-flex', alignItems: 'center', gap: '5px' }}>
                    <span>SECURITY CLEARANCE</span>
                    {sortField === 'role' ? (
                      sortDirection === 'asc' ? <FiArrowUp size={12} /> : <FiArrowDown size={12} />
                    ) : null}
                  </div>
                </th>
                <th 
                  className={`sortable ${sortField === 'is_active' ? 'sorted' : ''}`}
                  onClick={() => handleSort('is_active')}
                  title="Click to sort by Status"
                >
                  <div style={{ display: 'inline-flex', alignItems: 'center', gap: '5px' }}>
                    <span>ACCOUNT STATUS</span>
                    {sortField === 'is_active' ? (
                      sortDirection === 'asc' ? <FiArrowUp size={12} /> : <FiArrowDown size={12} />
                    ) : null}
                  </div>
                </th>
                <th 
                  className={`sortable ${sortField === 'created_at' ? 'sorted' : ''}`}
                  onClick={() => handleSort('created_at')}
                  title="Click to sort by Date"
                >
                  <div style={{ display: 'inline-flex', alignItems: 'center', gap: '5px' }}>
                    <span>COMMISSIONED DATE</span>
                    {sortField === 'created_at' ? (
                      sortDirection === 'asc' ? <FiArrowUp size={12} /> : <FiArrowDown size={12} />
                    ) : null}
                  </div>
                </th>
                <th style={{ textAlign: 'right' }}>ACTIONS</th>
              </tr>
            </thead>
            <tbody>
              {sortedUsers.map((u) => {
                const isUpdating = actionLoadingId === u.id;
                const roleClass = u.role === 'superuser' ? 'superuser' : u.role === 'analyst' ? 'analyst' : 'viewer';
                const isSelf = currentUser?.username && u.username === currentUser?.username;

                return (
                  <tr key={u.id}>
                    {/* Operator Dossier Info */}
                    <td>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                        <div className={`users-avatar ${roleClass}`}>
                          {(u.username || 'O')[0].toUpperCase()}
                        </div>
                        <div>
                          <div style={{ display: 'flex', alignItems: 'center', gap: '7px' }}>
                            <span style={{ fontWeight: 700, color: '#f8fafc', fontSize: '13.5px' }}>
                              @{u.username}
                            </span>
                            {isSelf && (
                              <span className="users-current-badge">YOU</span>
                            )}
                            <button
                              onClick={() => handleCopy(u.id, u.id)}
                              title="Copy UUID"
                              style={{
                                background: 'none',
                                border: 'none',
                                color: copiedId === u.id ? '#44f343' : '#728780',
                                cursor: 'pointer',
                                padding: 0,
                                display: 'inline-flex',
                                alignItems: 'center',
                                transition: 'color 0.15s',
                              }}
                            >
                              {copiedId === u.id ? <FiCheck size={11} /> : <FiCopy size={11} />}
                            </button>
                          </div>
                          <div style={{ display: 'flex', alignItems: 'center', gap: '5px', fontSize: '11.5px', color: '#b0d1c6', marginTop: '2px', fontFamily: 'var(--font-mono)' }}>
                            <FiMail size={11} color="#728780" />
                            <span>{u.email}</span>
                          </div>
                        </div>
                      </div>
                    </td>

                    {/* Security Clearance Dropdown */}
                    <td>
                      <select
                        className={`users-role-select ${roleClass}`}
                        value={u.role}
                        disabled={isUpdating}
                        onChange={(e) => changeRole(u.id, e.target.value)}
                        title="Change security clearance level"
                      >
                        <option value="superuser">★ SUPERUSER (Admin)</option>
                        <option value="analyst">◆ ANALYST (Operator)</option>
                        <option value="viewer">● VIEWER (Read-Only)</option>
                      </select>
                    </td>

                    {/* Account Status Pill */}
                    <td>
                      <span className={`users-status-pill ${u.is_active ? 'active' : 'disabled'}`}>
                        <span className={`users-status-dot ${u.is_active ? 'pulse' : ''}`} />
                        <span>{u.is_active ? 'OPERATIONAL' : 'SUSPENDED'}</span>
                      </span>
                    </td>

                    {/* Commissioned Date */}
                    <td>
                      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '11.5px', color: '#b0d1c6' }}>
                        {u.created_at ? new Date(u.created_at).toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' }) : '—'}
                      </span>
                      <div style={{ fontSize: '10px', color: '#728780', fontFamily: 'var(--font-mono)' }}>
                        {u.created_at ? new Date(u.created_at).toLocaleTimeString() : ''}
                      </div>
                    </td>

                    {/* Actions */}
                    <td style={{ textAlign: 'right' }}>
                      <button
                        className={`users-tbl-btn ${u.is_active ? 'danger' : 'success'}`}
                        onClick={() => !isSelf && toggleActive(u.id, u.is_active)}
                        disabled={isUpdating || isSelf}
                        title={isSelf ? 'Current operator session cannot be suspended' : u.is_active ? 'Suspend operator access' : 'Restore operational status'}
                      >
                        {isUpdating ? (
                          <FiRefreshCw size={12} className="spin-anim" />
                        ) : isSelf ? (
                          <>
                            <FiShield size={12} color="#44f343" />
                            <span>Protected</span>
                          </>
                        ) : u.is_active ? (
                          <>
                            <FiLock size={12} />
                            <span>Suspend</span>
                          </>
                        ) : (
                          <>
                            <FiUnlock size={12} />
                            <span>Activate</span>
                          </>
                        )}
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

// ─── Helper Components ───────────────────────────────────────────────────────
function ThreatBadge({ score }) {
  const s = score || 0;
  const level = s >= 0.7 ? 'high' : s >= 0.3 ? 'medium' : 'low';
  const color = level === 'high' ? 'red' : level === 'medium' ? 'amber' : 'green';
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
      <div className="threat-bar">
        <div className={`threat-fill ${level}`} style={{ width: `${s * 100}%` }} />
      </div>
      <span className={`badge ${color}`} style={{ fontSize: 11 }}>{(s * 100).toFixed(0)}%</span>
    </div>
  );
}

function StatusBadge({ status }) {
  const colorMap = { completed: 'green', failed: 'red', pending: 'amber', crawling: 'cyan', classifying: 'purple', parsing: 'cyan', started: 'cyan', fallback: 'amber' };
  return <span className={`badge ${colorMap[status] || 'gray'}`}>{status || '—'}</span>;
}

function PlatformBadge({ platform }) {
  const iconMap = {
    web: <FiGlobe size={12} />,
    discord: <FiMessageSquare size={12} />,
    telegram: <FiSend size={12} />,
    reddit: <FiMessageSquare size={12} />,
    youtube: <FiYoutube size={12} />,
    instagram: <FiInstagram size={12} />,
    facebook: <FiFacebook size={12} />,
    twitter: <FiTwitter size={12} />,
    x: <FiTwitter size={12} />
  };
  return (
    <span className="badge cyan" style={{ display: 'inline-flex', alignItems: 'center', gap: '5px' }}>
      {iconMap[platform] || <FiGlobe size={12} />} {platform || 'web'}
    </span>
  );
}

// ─── Sidebar ─────────────────────────────────────────────────────────────────
function Sidebar({ collapsed, onToggle }) {
  const location = useLocation();
  const navigate = useNavigate();
  const user = getUser();

  const handleLogout = () => { logout(); navigate('/login'); };

  const navGroups = [
    {
      section: 'Command & Analytics',
      items: [
        { label: 'Command Center', path: '/', icon: <FiActivity size={16} /> },
        { label: 'Investigation Vault', path: '/investigate', icon: <FiShield size={16} /> },
        { label: 'Real-Time Trend Radar', path: '/trends', icon: <FiTrendingUp size={16} /> },
        { label: 'Postgres Vault Explorer', path: '/vault', icon: <FiDatabase size={16} /> },
      ]
    },
    {
      section: 'Osam ScrapeFleet',
      items: [
        { label: 'Fleet Studio', path: '/fleet', icon: <FiRadio size={16} /> },
        { label: 'Data Vault', path: '/fleet/vault', icon: <FiArchive size={16} /> },
        { label: 'Network Intelligence', path: '/fleet/network', icon: <FiShare2 size={16} /> },
        { label: 'Auto-Sync Engine', path: '/fleet/sync', icon: <FiRefreshCw size={16} /> },
        { label: 'Proxy Hub', path: '/fleet/proxies', icon: <FiShield size={16} /> },
        { label: 'Cookie Pool', path: '/fleet/cookies', icon: <FiKey size={16} /> },
      ]
    },
    {
      section: 'System & Control',
      items: [
        { label: 'System Configuration', path: '/config', icon: <FiSettings size={16} /> },
        { label: 'Target Registry', path: '/targets', icon: <FiGlobe size={16} /> },
        { label: 'Scan Audit Logs', path: '/scans', icon: <FiLayers size={16} /> },
        { label: 'OSINT RAG Chat', path: '/chat', icon: <FiMessageSquare size={16} /> },
      ]
    }
  ];

  if (user?.role === 'superuser') {
    navGroups[2].items.push({ label: 'User Management', path: '/users', icon: <FiUsers size={16} /> });
  }

  return (
    <div className={`sidebar ${collapsed ? 'collapsed' : ''}`}>
      {/* Header with Title & Collapse Toggle */}
      <div className="sidebar-logo">
        <Link 
          to="/" 
          className="sidebar-brand-link" 
          title="Go to Main Dashboard"
        >
          <div className="logo-icon">
            <svg viewBox="0 0 28 28" width="20" height="20" fill="none" xmlns="http://www.w3.org/2000/svg">
              <path d="M14 6C8 6 3.5 11 2 14c1.5 3 6 8 12 8s10.5-5 12-8c-1.5-3-6-8-12-8z" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" fill="none"/>
              <circle cx="14" cy="14" r="4.5" stroke="currentColor" strokeWidth="1.6" fill="none"/>
              <circle cx="14" cy="14" r="1.8" fill="currentColor"/>
              <line x1="14" y1="2" x2="14" y2="6.5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"/>
              <line x1="9" y1="3.5" x2="10.5" y2="7" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round"/>
              <line x1="19" y1="3.5" x2="17.5" y2="7" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round"/>
            </svg>
          </div>
          
          {!collapsed && (
            <div className="sidebar-title-block">
              <h1 className="sidebar-brand-name">SOCIAL SHERLOCK</h1>
            </div>
          )}
        </Link>

        <button 
          id="sidebar-toggle-btn"
          className="sidebar-toggle-btn"
          onClick={onToggle}
          title={collapsed ? "Expand sidebar (Ctrl+B)" : "Collapse sidebar (Ctrl+B)"}
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
        >
          <FiSidebar size={15} style={{ transform: collapsed ? 'scaleX(-1)' : 'none', transition: 'transform 0.2s' }} />
        </button>
      </div>

      {/* Navigation Links Grouped */}
      <nav className="sidebar-nav">
        {navGroups.map((group, gIdx) => (
          <div key={group.section || gIdx} style={{ marginBottom: 14 }}>
            {!collapsed && (
              <div
                className="nav-section-label"
                style={{
                  padding: '6px 14px 4px',
                  fontSize: 10,
                  letterSpacing: '0.07em',
                  color: '#64748b',
                  textTransform: 'uppercase',
                  fontWeight: 700
                }}
              >
                {group.section}
              </div>
            )}
            {group.items.map(item => (
              <Link 
                key={item.path} 
                to={item.path}
                className={`nav-link ${location.pathname === item.path ? 'active' : ''}`}
                title={collapsed ? item.label : undefined}
              >
                <span className="nav-icon">{item.icon}</span> 
                {!collapsed && <span>{item.label}</span>}
              </Link>
            ))}
          </div>
        ))}
      </nav>

      {/* Cyber Hardware & Fleet Telemetry Deck */}
      {!collapsed ? (
        <div className="telemetry-card">
          <div className="telemetry-header">
            <div className="telemetry-title">
              <div className="telemetry-title-icon">
                <FiActivity size={12} />
              </div>
              <span>Platform Telemetry</span>
            </div>
            <div className="telemetry-badge-live">
              <span className="telemetry-dot"></span>
              <span>Online</span>
            </div>
          </div>
          <div className="telemetry-rows">
            <div className="telemetry-row">
              <span className="telemetry-label">
                <FiDatabase size={11} /> Database
              </span>
              <span className="telemetry-val green">PG16 • :5436</span>
            </div>
            <div className="telemetry-row">
              <span className="telemetry-label">
                <FiLayers size={11} /> Vector Store
              </span>
              <span className="telemetry-val green">Qdrant • :6333</span>
            </div>
            <div className="telemetry-row">
              <span className="telemetry-label">
                <FiRadio size={11} /> Fleet Workers
              </span>
              <span className="telemetry-val cyan">7 Personas</span>
            </div>
            <div className="telemetry-row">
              <span className="telemetry-label">
                <FiCpu size={11} /> Gatekeeper
              </span>
              <span className="telemetry-val purple">Agentic AI</span>
            </div>
          </div>
        </div>
      ) : (
        <div 
          className="telemetry-collapsed"
          onClick={onToggle}
          title="Platform Telemetry: PostgreSQL (5436) | Qdrant (6333) | 7 Fleet Workers | Agentic AI (Click to expand)"
        >
          <FiActivity size={16} color="#1f6cc6" />
          <span className="telemetry-dot"></span>
        </div>
      )}

      {/* User Management & Sign Out Footer */}
      {!collapsed ? (
        <div className="sidebar-footer">
          <div className="user-profile-bar">
            <div className="user-avatar-circle">
              {(user?.username || 'A')[0].toUpperCase()}
            </div>
            <div className="user-info-text">
              <div className="user-name">{user?.username || 'Analyst'}</div>
              <div className="user-role-tag">{user?.role || 'operator'}</div>
            </div>
          </div>
          <button className="sidebar-signout-btn" onClick={handleLogout} title="Sign Out">
            <FiLogOut size={14} />
            <span>Sign Out</span>
          </button>
        </div>
      ) : (
        <div className="sidebar-footer-collapsed">
          <div 
            className="user-avatar-circle"
            title={`User: ${user?.username || 'Analyst'} (${user?.role || 'operator'})`}
          >
            {(user?.username || 'O')[0].toUpperCase()}
          </div>
          <button 
            className="sidebar-signout-icon-btn" 
            onClick={handleLogout} 
            title="Sign Out"
          >
            <FiLogOut size={16} />
          </button>
        </div>
      )}
    </div>
  );
}


// ─── Protected Route ─────────────────────────────────────────────────────────
function ProtectedRoute({ children }) {
  // If no auth token, auto-assign default demo operator session so user doesn't get blocked
  if (!isAuthenticated()) {
    saveAuth({ access_token: 'demo_token', username: 'operator', role: 'superuser' });
  }
  return children;
}

// ─── App Root ────────────────────────────────────────────────────────────────
export default function App() {
  const [collapsed, setCollapsed] = useState(() => {
    return (localStorage.getItem('social_sherlock_sidebar_collapsed') ?? localStorage.getItem('trinetra_sidebar_collapsed')) === 'true';
  });

  const toggleSidebar = () => {
    setCollapsed(prev => {
      const next = !prev;
      localStorage.setItem('social_sherlock_sidebar_collapsed', String(next));
      return next;
    });
  };

  useEffect(() => {
    const handleKeyDown = (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'b') {
        e.preventDefault();
        toggleSidebar();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/*" element={
          <ProtectedRoute>
            <div className={`app-layout ${collapsed ? 'sidebar-collapsed' : ''}`}>
              <Sidebar collapsed={collapsed} onToggle={toggleSidebar} />
              <div className="main-content" style={{ padding: 0 }}>
                <Routes>
                  <Route path="/" element={<CyberCommandDashboard />} />
                  <Route path="/dashboard" element={<CyberCommandDashboard />} />
                  <Route path="/investigate" element={<InvestigationVaultView />} />
                  <Route path="/vault-investigation" element={<InvestigationVaultView />} />
                  <Route path="/trends" element={<RealTimeTrendRadar />} />
                  <Route path="/vault" element={<PostgresVaultExplorer />} />
                  <Route path="/database-vault" element={<PostgresVaultExplorer />} />
                  <Route path="/fleet" element={<FleetStudio />} />
                  <Route path="/fleet/vault" element={<FleetDataVault />} />
                  <Route path="/fleet/network" element={<FleetNetworkGraph />} />
                  <Route path="/fleet/sync" element={<FleetAutoSync />} />
                  <Route path="/fleet/proxies" element={<FleetProxyHub />} />
                  <Route path="/fleet/cookies" element={<FleetCookiePool />} />
                  <Route path="/config" element={<ConfigurationPanel />} />
                  <Route path="/targets" element={<TargetsPage />} />
                  <Route path="/scans" element={<ScansPage />} />
                  <Route path="/chat" element={<ChatPage />} />
                  <Route path="/users" element={<UsersPage />} />
                </Routes>
              </div>
            </div>
          </ProtectedRoute>
        } />
      </Routes>
    </BrowserRouter>
  );
}

